"""Atomic, ephemeral report-v1 workflow over the existing SessionStore."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import timedelta

from maintenance_platform.contracts.domain import SessionContext
from maintenance_platform.contracts.enums import FlowCode, ScreenCode
from maintenance_platform.contracts.report_workflow import (
    DraftReview, GuidedReport, MaterialSearch, ReportDocument, ReportIntakeAnalysis, ReportIssue, ReportRequest, ReportResponse,
    ReportSnapshot, ReportSummary,
)
from maintenance_platform.rules.policy import (
    POLICY_VERSION, PolicyExternalResult, PolicyRequest, PolicyText, SafetyConcern, allows_urgent_handoff, evaluate_policy,
)
from maintenance_platform.interpretation.service import UnavailableAdapter
from maintenance_platform.rules.report_workflow import report_issues, report_sections
from maintenance_platform.store.memory import (
    MemorySession, ReportReceipt, ReportSessionData, RequestIdConflict,
    SessionExpired, SessionUnavailable,
)
from .session_service import COPY_VERSION, SessionService
from .report_search import ReportSearchService, SearchFault
from .report_intake import infer_intake
from .guided_report import GuidedReportService


@dataclass(frozen=True, slots=True)
class ReportResult:
    response: ReportResponse
    status_code: int = 200


def fingerprint(request: ReportRequest) -> str:
    raw = json.dumps(request.model_dump(mode="json", exclude_none=True), sort_keys=True,
                     ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def report_error(code: str, *, request_id=None, issues=()) -> ReportResponse:
    return ReportResponse(request_id=request_id, outcome="failed", error_code=code,
                          field_issues=list(issues), input_disposition="not_received")


class ReportWorkflowService:
    def __init__(self, business: SessionService, adapter=None, *, search_assistance_enabled: bool = True,
                 public_references_enabled: bool = False):
        self.business = business
        self.search = ReportSearchService(business, adapter)
        self.guided = GuidedReportService(business, adapter, public_references_enabled=public_references_enabled)
        self.search_assistance_enabled = search_assistance_enabled
        self.intake_enabled = adapter is not None and not isinstance(adapter, UnavailableAdapter)

    def start(self, request: ReportRequest) -> ReportResult:
        if request.operation != "start_session":
            return ReportResult(report_error("UNKNOWN_OPERATION", request_id=request.request_id), 400)
        now = self.business.clock()
        browse = request.mode == "browse"

        def factory():
            context = SessionContext(
                session_id=self.business.id_factory("session"), created_at=now,
                last_activity_at=now, idle_expires_at=now + timedelta(minutes=60),
                absolute_expires_at=now + timedelta(hours=24),
                current_flow=FlowCode.KNOWLEDGE if browse else FlowCode.SITUATION,
                current_screen=ScreenCode.SC_05 if browse else ScreenCode.SC_02,
                state_code="N-01", policy_version=POLICY_VERSION,
                copy_version=COPY_VERSION, knowledge_catalog_version=self.business.repository.catalog_version,
            )
            session = MemorySession(context=context, workflow_contract="report-v1",
                report_workflow=ReportSessionData(browse=browse, guided=GuidedReport() if request.mode == "guided" else None,
                                                 lookup=self.guided.initial_lookup() if browse else None))
            return session, self._response(session, request)

        try:
            response = self.business.store.start_once(request_id=request.request_id,
                payload_fingerprint=fingerprint(request), now=now, factory=factory)
            return ReportResult(response)
        except RequestIdConflict:
            return ReportResult(report_error("REQUEST_ID_CONFLICT", request_id=request.request_id), 409)
        except (SessionExpired, SessionUnavailable):
            return ReportResult(report_error("SESSION_UNAVAILABLE", request_id=request.request_id), 410)

    def operate(self, request: ReportRequest) -> ReportResult:
        if request.operation in {"start_session", "end_session"}:
            return ReportResult(report_error("UNKNOWN_OPERATION", request_id=request.request_id), 400)
        try:
            result = self.business.store.transact(request.session_id, now=self.business.clock(),
                callback=lambda session: self._transaction(session, request))
            snapshot = result.response.snapshot
            if (request.operation in {"begin_guided_report", "answer_guided_report"} and not result.response.replayed
                    and snapshot and snapshot.guided and snapshot.guided.stage in {"analyzing", "finding"}):
                return self._infer_guided(request, result.response.version, snapshot.guided)
            if (request.operation == "analyze_report_intake" and not result.response.replayed and
                    snapshot and snapshot.intake and snapshot.intake.status == "pending"):
                return self._infer_intake(request, result.response.version, result.response.session.last_activity_at)
            if request.operation == "request_search_assistance" and result.status_code == 200 and not result.response.replayed and result.response.snapshot and result.response.snapshot.assistance and result.response.snapshot.assistance.status == "pending":
                return self._infer(request, result.response)
            return result
        except (SessionExpired, SessionUnavailable):
            return ReportResult(report_error("SESSION_UNAVAILABLE", request_id=request.request_id), 410)

    def end(self, request: ReportRequest) -> ReportResult:
        if request.operation != "end_session":
            return ReportResult(report_error("UNKNOWN_OPERATION", request_id=request.request_id), 400)

        def finish(session):
            error = self._guard(session, request)
            if error is not None:
                return error, False
            data = session.report_workflow
            if request.request_id in data.receipts:
                return self._conflict(session, request, "REQUEST_ID_CONFLICT"), False
            return ReportResult(ReportResponse(request_id=request.request_id, outcome="ended",
                                input_disposition="accepted")), True

        try:
            return self.business.store.transact_and_end(request.session_id, now=self.business.clock(), callback=finish)
        except (SessionExpired, SessionUnavailable):
            return ReportResult(report_error("SESSION_UNAVAILABLE", request_id=request.request_id), 410)

    def _guard(self, session, request, *, check_version=True):
        if session.workflow_contract != "report-v1" or session.report_workflow is None:
            return ReportResult(report_error("CONTRACT_MISMATCH", request_id=request.request_id), 409)
        if check_version and request.expected_version != session.report_workflow.version:
            return self._conflict(session, request, "STALE_VERSION")
        return None

    def _conflict(self, session, request, code):
        return ReportResult(ReportResponse(request_id=request.request_id, outcome="conflict",
            state_code=session.context.state_code, version=session.report_workflow.version,
            allowed_operations=["sync_session_state", "end_session"], error_code=code), 409)

    def _allowed(self, session):
        data = session.report_workflow
        actions = ["sync_session_state", "end_session"]
        if session.context.state_code.startswith("B-"):
            return [*actions, "restart_after_hold"]
        if data.guided is not None:
            operation = {"intake": "begin_guided_report", "question": "answer_guided_report",
                         "candidates": "compose_guided_draft", "draft": "update_guided_author"}.get(data.guided.stage)
            return [*actions, operation] if operation else actions
        if data.browse:
            actions.append("lookup_materials")
        if not data.browse:
            actions.append("update_report")
        if self.intake_enabled and not data.browse and data.record is None and not data.intake_attempted:
            actions.append("analyze_report_intake")
        if data.material_review_pending:
            return [*actions, "review_report_materials"]
        searchable = data.browse or data.summary is not None and data.summary.confirmed
        if searchable and self.search_assistance_enabled:
            # Even an as-yet-unreserved request is cancelled by this version barrier.
            actions.append("discard_search_assistance")
        if searchable and not (data.assistance and data.assistance.status == "pending"):
            actions.append("search_materials")
            if self.search_assistance_enabled:
                actions.append("request_search_assistance")
        if self.search_assistance_enabled and data.assistance is not None and data.assistance.status == "review_ready":
            actions.append("apply_search_assistance")
        if data.search is not None and not data.browse:
            actions.append("select_material")
        if data.selections:
            actions.append("remove_material")
        if data.record is not None and not report_issues(data.record):
            actions.append("prepare_summary")
        if data.summary is not None and not data.summary.confirmed:
            actions.append("confirm_summary")
        if data.summary is not None and data.summary.confirmed:
            actions.append("build_report_draft")
        if data.draft is not None and data.review is None:
            actions.append("acknowledge_draft_review")
        return actions

    def _response(self, session, request, *, outcome="completed", issues=(), disposition="accepted"):
        data = session.report_workflow
        snapshot = None
        if not session.context.state_code.startswith("B-"):
            snapshot = ReportSnapshot(record=data.record, record_version=data.record_version,
                issues=report_issues(data.record) if data.record else [], summary=data.summary,
                draft=data.draft, review=data.review, search=data.search,
                selections=data.selections or None, evidence_selection_refs=[s.selection_id for s in data.selections],
                assistance=data.assistance, browse=True if data.browse else None,
                intake=data.intake if data.record is None else None,
                material_review_pending=True if data.material_review_pending else None,
                guided=data.guided, lookup=data.lookup)
        return ReportResponse(request_id=request.request_id, outcome=outcome,
            state_code=session.context.state_code, session=session.context, version=data.version,
            allowed_operations=self._allowed(session), snapshot=snapshot,
            field_issues=list(issues), input_disposition=disposition)

    def _touch(self, session):
        now = self.business.clock()
        session.context = session.context.model_copy(update={"last_activity_at": now,
            "idle_expires_at": min(now + timedelta(minutes=60), session.context.absolute_expires_at)})

    @staticmethod
    def _screen(record):
        texts = []

        def collect(value, path):
            if isinstance(value, str):
                texts.append(PolicyText(field_key=path, value=value))
            elif isinstance(value, dict):
                for name, child in value.items():
                    collect(child, f"{path}.{name}")
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    collect(child, f"{path}.{index}")

        collect(record.model_dump(mode="json"), "record")
        return evaluate_policy(PolicyRequest(text_fields=tuple(texts),
            safety_concern=record.safety.safety_concern,
            immediate_risk_concern=record.safety.immediate_risk_concern))

    def _transaction(self, session, request):
        error = self._guard(session, request, check_version=False)
        if error is not None:
            return error, False
        data = session.report_workflow
        search_changed = self.search.refresh(session)
        if self.guided.refresh(session) or search_changed:
            data.version += 1
            for old in data.receipts.values():
                old.response = None
        signature = fingerprint(request)
        receipt = data.receipts.get(request.request_id)
        if receipt is not None:
            if receipt.fingerprint != signature:
                return self._conflict(session, request, "REQUEST_ID_CONFLICT"), False
            if receipt.version != data.version or receipt.response is None:
                return self._conflict(session, request, "STALE_VERSION"), False
            self._touch(session)
            response = receipt.response.model_copy(update={"replayed": True, "session": session.context}, deep=True)
            return ReportResult(response), True
        if request.operation == "sync_session_state":
            self._touch(session)
            return ReportResult(self._response(session, request)), True
        error = self._guard(session, request)
        if error is not None:
            return error, False
        if request.operation not in self._allowed(session):
            return self._conflict(session, request, "OPERATION_NOT_ALLOWED"), False
        if len(data.receipts) >= 128:
            return ReportResult(report_error("RECEIPT_LIMIT", request_id=request.request_id), 429), False

        outcome, disposition = "completed", "accepted"
        handoff_allowed = None
        screening = request.record or request.search or request.assistance_input
        evaluation = self._screen(screening) if screening is not None else None
        if request.narrative is not None:
            safety = request.intake_safety
            texts = (PolicyText("narrative", request.narrative),)
            if request.operation == "answer_guided_report":
                texts = (PolicyText("observation", data.guided.observation), *texts)
            evaluation = evaluate_policy(PolicyRequest(text_fields=texts,
                safety_concern=safety.safety_concern if safety else SafetyConcern.UNKNOWN,
                immediate_risk_concern=safety.immediate_risk_concern if safety else False))
        elif request.lookup_query or (request.author_role and request.author_role.strip()):
            field = "lookup_query" if request.lookup_query else "author_role"
            evaluation = evaluate_policy(PolicyRequest(text_fields=(PolicyText(field, getattr(request, field)),),
                                                       safety_concern=SafetyConcern.UNKNOWN))
        if evaluation is not None:
            if evaluation.external_result == PolicyExternalResult.REENTRY_REQUIRED:
                # Do not commit the rejected record, even partly, or cache its values.
                return ReportResult(ReportResponse(request_id=request.request_id, outcome="needs_input",
                    error_code="POLICY_REENTRY", version=data.version, input_disposition="discarded",
                    field_issues=[ReportIssue(field_path=i.field_key, code="prohibited") for i in evaluation.prohibited_issues]), 422), False
            if evaluation.external_result == PolicyExternalResult.BLOCKED:
                if request.handoff_requested and allows_urgent_handoff(evaluation):
                    handoff_allowed = True
                data.record = data.summary = data.draft = data.review = None
                self.search.clear(data)
                self._clear_intake(data)
                data.lookup = None
                if data.guided is not None:
                    data.guided = GuidedReport()
                session.context = session.context.model_copy(update={"state_code": evaluation.decision_code.value})
                outcome, disposition = "blocked", "discarded"
        if outcome != "blocked":
            try:
                self._apply_operation(session, request)
            except SearchFault as exc:
                if exc.status == 409:
                    return self._conflict(session, request, exc.code), False
                return ReportResult(report_error(exc.code, request_id=request.request_id), exc.status), False
            if request.operation == "update_report" and report_issues(data.record):
                outcome = "needs_input"

        data.version += 1
        # Keep content-free receipts for stale ID detection, not old record snapshots.
        for old in data.receipts.values():
            old.response = None
        self._touch(session)
        response = self._response(session, request, outcome=outcome, disposition=disposition)
        if handoff_allowed:
            response.handoff_allowed = True
        data.receipts[request.request_id] = ReportReceipt(signature, data.version, response.model_copy(deep=True))
        return ReportResult(response), True

    def _apply_operation(self, session, request):
        data = session.report_workflow
        if request.operation not in {"request_search_assistance", "apply_search_assistance", "discard_search_assistance"}:
            data.assistance = None
        if request.operation == "update_report":
            self.search.clear(data)
            if data.intake is not None and (data.intake.status != "review_ready" or
                    data.intake.source != request.record.original_description or data.summary is not None):
                self._clear_intake(data)
            data.record = request.record.model_copy(deep=True)
            data.record_version += 1
            data.summary = data.draft = data.review = None
            issues = report_issues(data.record)
            state = "E-02" if any(i.code == "conflicting" for i in issues) else "E-01" if issues else "N-03"
            screen = "SC-03" if issues else "SC-04"
            session.context = session.context.model_copy(update={"state_code": state, "current_screen": screen})
        elif request.operation == "restart_after_hold":
            data.record = data.summary = data.draft = data.review = None
            self.search.clear(data)
            data.lookup = self.guided.initial_lookup() if data.browse else None
            screen = ScreenCode.SC_05 if data.browse else ScreenCode.SC_02
            session.context = session.context.model_copy(update={"state_code": "N-01", "current_screen": screen})
        elif request.operation == "prepare_summary":
            self.search.clear(data)
            data.summary = ReportSummary(summary_id=self.business.id_factory("report-summary"),
                summary_version=data.next_summary_version, record_version=data.record_version,
                entry_refs=[e.entry_id for e in data.record.entries])
            data.next_summary_version += 1
            data.draft = data.review = None
            session.context = session.context.model_copy(update={"state_code": "N-03", "current_screen": "SC-04"})
        elif request.operation == "confirm_summary":
            if not self._current_summary(data) or report_issues(data.record):
                raise SearchFault("STALE_SUMMARY")
            data.summary = data.summary.model_copy(update={"confirmed": True})
            session.context = session.context.model_copy(update={"state_code": "N-04", "current_screen": "SC-04"})
            if data.intake is not None and data.intake.status == "review_ready":
                self._prepare_material_review(session)
                self._clear_intake(data)
        elif request.operation == "build_report_draft":
            if not self._current_summary(data) or not data.summary.confirmed or report_issues(data.record):
                raise SearchFault("STALE_SUMMARY")
            data.draft = ReportDocument(draft_id=self.business.id_factory("report-draft"),
                draft_version=data.next_draft_version, record_version=data.record_version,
                summary_id=data.summary.summary_id, summary_version=data.summary.summary_version,
                sections=report_sections(data.record, [s.selection_id for s in data.selections]))
            data.next_draft_version += 1
            data.review = None
            session.context = session.context.model_copy(update={"state_code": "N-03", "current_screen": "SC-07"})
        elif request.operation == "acknowledge_draft_review":
            if not self._current_summary(data) or not data.summary.confirmed or report_issues(data.record) or (
                data.draft.record_version != data.record_version
                or data.draft.summary_id != data.summary.summary_id
                or data.draft.summary_version != data.summary.summary_version
                or data.draft.sections != report_sections(data.record, [s.selection_id for s in data.selections])
            ):
                raise SearchFault("STALE_DRAFT")
            data.review = DraftReview(draft_id=data.draft.draft_id, draft_version=data.draft.draft_version)
        elif request.operation == "search_materials":
            data.lookup = None
            self.search.search(session, request.search)
        elif request.operation == "select_material":
            self.search.select(session, request)
        elif request.operation == "remove_material":
            if not any(s.selection_id == request.selection_id for s in data.selections):
                raise SearchFault("STALE_SELECTION")
            data.selections = [s for s in data.selections if s.selection_id != request.selection_id]
            self.search.invalidate_draft(data)
        elif request.operation == "request_search_assistance":
            self.search.reserve(data, request)
        elif request.operation == "discard_search_assistance":
            data.assistance = None
        elif request.operation == "apply_search_assistance":
            data.lookup = None
            self.search.apply(session, request)
        elif request.operation == "analyze_report_intake":
            data.intake = ReportIntakeAnalysis(status="pending", source=request.narrative)
            data.intake_attempted = True
        elif request.operation == "review_report_materials":
            decisions = request.material_decisions
            match_ids = {card.match_id for card in data.search.cards}
            if len(decisions) != len(match_ids) or {decision.match_id for decision in decisions} != match_ids:
                raise SearchFault("MATERIAL_REVIEW_INCOMPLETE", 422)
            for decision in decisions:
                if decision.decision == "accept":
                    self.search.select(session, decision)
            accepted = {selection.match_id for selection in data.selections}
            data.search = data.search.model_copy(update={"cards": [card for card in data.search.cards if card.match_id in accepted]})
            data.material_review_pending = False
        elif request.operation == "lookup_materials":
            self.search.clear(data)
            data.lookup = self.guided.lookup(request.lookup_query)
            session.context = session.context.model_copy(update={"knowledge_catalog_version": data.lookup.catalog_version})
        elif request.operation == "begin_guided_report":
            data.guided = GuidedReport(stage="analyzing", observation=request.narrative)
        elif request.operation == "answer_guided_report":
            data.guided = data.guided.model_copy(update={"stage": "finding", "answer": request.narrative})
        elif request.operation == "compose_guided_draft":
            data.guided = self.guided.compose(data.guided, request.material_decisions)
            session.context = session.context.model_copy(update={"current_screen": ScreenCode.SC_07})
        elif request.operation == "update_guided_author":
            data.guided = data.guided.model_copy(update={"author_role": request.author_role.strip() or None})

    def _infer_guided(self, request, version, pending):
        def current(session):
            data = session.report_workflow
            return data is not None and data.version == version and data.guided == pending

        def cancelled():
            try:
                return self.business.store.transact(request.session_id, now=self.business.clock(),
                    callback=lambda session: (not current(session), False))
            except (SessionExpired, SessionUnavailable):
                return True

        output = self.guided.find(pending, cancelled)

        def publish(session):
            if not current(session):
                return self._conflict(session, request, "STALE_GUIDED_REPORT"), False
            session.report_workflow.guided = output
            self.guided.refresh(session)
            committed = session.report_workflow.guided
            question = committed.stage == "question"
            session.context = session.context.model_copy(update={"state_code": "E-01" if question else "N-03",
                "current_screen": ScreenCode.SC_03 if question else ScreenCode.SC_06,
                "knowledge_catalog_version": self.business.repository.catalog_version})
            self._touch(session)
            response = self._response(session, request, outcome="needs_input" if question else "completed")
            session.report_workflow.receipts[request.request_id].response = response.model_copy(deep=True)
            return ReportResult(response), True

        return self.business.store.transact(request.session_id, now=self.business.clock(), callback=publish)

    @staticmethod
    def _clear_intake(data):
        data.intake = None
        data.intake_material_ids = ()
        data.intake_catalog_version = None

    def _prepare_material_review(self, session):
        data = session.report_workflow
        repository = self.business.repository
        catalog_version = repository.catalog_version
        records = {record.knowledge_id: record for record in repository.list_active()}
        cards = []
        if data.intake_catalog_version == catalog_version:
            cards = [self.search.material(records[key], self.business.id_factory("report-match"))
                     for key in data.intake_material_ids if key in records]
        data.search = MaterialSearch(query_id=self.business.id_factory("report-query"), catalog_version=catalog_version,
            summary_id=data.summary.summary_id, summary_version=data.summary.summary_version, cards=cards)
        data.material_review_pending = True
        session.context = session.context.model_copy(update={"knowledge_catalog_version": catalog_version})

    def _infer_intake(self, request, version, reference_time):
        repository = self.business.repository
        catalog_version = repository.catalog_version
        catalog = [record for record in repository.list_active() if record.equipment_scope == "sea_water_cooling_strainer"][:16]

        def current(session):
            data = session.report_workflow
            return data is not None and data.version == version and data.intake is not None and data.intake.status == "pending"

        def cancelled():
            try:
                return self.business.store.transact(request.session_id, now=self.business.clock(),
                    callback=lambda session: (not current(session), False))
            except (SessionExpired, SessionUnavailable):
                return True

        output, ids = infer_intake(self.search.adapter, request.narrative, reference_time, catalog, cancelled)

        def publish(session):
            if not current(session):
                return self._conflict(session, request, "STALE_INTAKE"), False
            data = session.report_workflow
            data.intake = output
            data.intake_material_ids = ids
            data.intake_catalog_version = catalog_version
            self._touch(session)
            response = self._response(session, request)
            data.receipts[request.request_id].response = response.model_copy(deep=True)
            return ReportResult(response), True

        return self.business.store.transact(request.session_id, now=self.business.clock(), callback=publish)

    def _infer(self, request, reserved):
        draft, version = reserved.snapshot.assistance, reserved.version
        def current(session):
            data = session.report_workflow
            return data is not None and data.version == version and data.assistance is not None and data.assistance.assistance_id == draft.assistance_id and data.assistance.status == "pending"
        def cancelled():
            try:
                return self.business.store.transact(request.session_id, now=self.business.clock(), callback=lambda s: (not current(s), False))
            except (SessionExpired, SessionUnavailable):
                return True
        output = self.search.infer(draft, cancelled)
        def publish(session):
            if not current(session):
                return self._conflict(session, request, "STALE_ASSISTANCE"), False
            session.report_workflow.assistance = output
            self._touch(session)
            response = self._response(session, request)
            session.report_workflow.receipts[request.request_id].response = response.model_copy(deep=True)
            return ReportResult(response), True
        return self.business.store.transact(request.session_id, now=self.business.clock(), callback=publish)

    @staticmethod
    def _current_summary(data):
        return data.record is not None and data.summary is not None and (
            data.summary.record_version == data.record_version
            and data.summary.entry_refs == [e.entry_id for e in data.record.entries]
        )
