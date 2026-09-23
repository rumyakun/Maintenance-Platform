"""A-01 orchestration for the approved phase-5 HTTP operations."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Callable
from uuid import uuid4

from pydantic import ValidationError

from maintenance_platform.contracts.domain import (
    EvidenceMatch,
    EvidenceSelection,
    KnowledgeQuery,
    PolicyDecision,
    ReportDraft,
    SessionContext,
    SituationSummary,
)
from maintenance_platform.contracts.enums import (
    AllowedAction,
    ConfirmationState,
    DecisionCode,
    DraftState,
    EntryMode,
    ErrorCategory,
    ErrorCode,
    FlowCode,
    InputDisposition,
    MaterialKind,
    OperationCode,
    Outcome,
    RecordStatus,
    RetryMode,
    ScreenCode,
    StateCode,
)
from maintenance_platform.contracts.transport import (
    CurrentVersions,
    ErrorDetail,
    ExpectedVersions,
    FieldIssue,
    ObjectEffect,
    RequestEnvelope,
    ResponseEnvelope,
)
from maintenance_platform.knowledge import (
    KnowledgeRepository,
    synthetic_knowledge_repository,
)
from maintenance_platform.rules import (
    POLICY_VERSION,
    DerivedObjectKind,
    DerivedReference,
    EvidenceAccessRequest,
    FieldResolution,
    KnowledgeSearchRequest,
    ReportDraftRequest,
    SelectedEvidenceContext,
    SessionVersions,
    SituationFieldState,
    TransitionRequest,
    allowed_actions_for,
    check_request_preconditions,
    confirm_summary,
    evaluate_evidence_access,
    evaluate_policy,
    evaluate_situation_progress,
    evaluate_transition,
    plan_report_draft,
    plan_situation_revision,
    search_knowledge,
)
from maintenance_platform.rules.policy import (
    BoundaryEvaluation,
    PolicyExternalResult,
    PolicyRequest,
    PolicyText,
)
from maintenance_platform.store import (
    CachedOperation,
    MemorySession,
    SessionExpired,
    SessionStore,
    SessionUnavailable,
)

from .payloads import (
    ChooseFlowPayload,
    EvidenceOpenPayload,
    EvidenceRemovePayload,
    EvidenceSelectPayload,
    KnowledgeSearchPayload,
    PolicyInputPayload,
    RestartPayload,
    StartPayload,
    SituationUpdatePayload,
    SummaryPayload,
    parse_operation_payload,
)


CONTRACT_VERSION = "v1"
COPY_VERSION = "copy-2026-09-17.1"

Clock = Callable[[], datetime]
IdFactory = Callable[[str], str]


@dataclass(frozen=True, slots=True)
class ServiceResult:
    status_code: int
    response: ResponseEnvelope


@dataclass(frozen=True, slots=True)
class OperationPlan:
    outcome: Outcome
    state_code: StateCode
    screen: ScreenCode
    allowed_actions: tuple[AllowedAction, ...]
    input_disposition: InputDisposition
    data: dict[str, object] | None = None
    effects: tuple[ObjectEffect, ...] = ()


class OperationRejected(Exception):
    def __init__(
        self,
        *,
        status_code: int,
        error_code: ErrorCode,
        category: ErrorCategory,
        field_key: str | None = None,
        issue_code: str | None = None,
        retry_mode: RetryMode = RetryMode.NEW_REQUEST,
    ) -> None:
        self.status_code = status_code
        self.error_code = error_code
        self.category = category
        self.field_key = field_key
        self.issue_code = issue_code
        self.retry_mode = retry_mode
        super().__init__(error_code.value)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _opaque_id(kind: str) -> str:
    return f"{kind}-{uuid4().hex}"


def _fingerprint(request: RequestEnvelope) -> str:
    canonical = json.dumps(
        request.model_dump(mode="json", exclude_none=True),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _expected_versions(value: ExpectedVersions | None) -> SessionVersions:
    if value is None:
        return SessionVersions()
    return SessionVersions(**value.model_dump())


def _current_versions(value: SessionVersions) -> CurrentVersions:
    return CurrentVersions(
        summary_version=value.summary_version,
        knowledge_version=value.knowledge_version,
        selection_version=value.selection_version,
        draft_version=value.draft_version,
        policy_version=value.policy_version,
        catalog_version=value.catalog_version,
    )


class SessionService:
    def __init__(
        self,
        *,
        store: SessionStore | None = None,
        repository: KnowledgeRepository | None = None,
        clock: Clock = _utc_now,
        id_factory: IdFactory = _opaque_id,
    ) -> None:
        self.store = store or SessionStore()
        self.repository = repository or synthetic_knowledge_repository()
        self.clock = clock
        self.id_factory = id_factory

    def start(self, request: RequestEnvelope) -> ServiceResult:
        if request.operation != OperationCode.START_SESSION:
            return self.route_error(request, ErrorCode.UNKNOWN_OPERATION)
        if request.contract_version != CONTRACT_VERSION:
            return self.route_error(request, ErrorCode.REQUEST_MALFORMED)
        try:
            payload = parse_operation_payload(request.operation, request.payload)
        except ValidationError as exc:
            return self._payload_validation_error(request, exc)
        assert isinstance(payload, StartPayload)

        fingerprint = _fingerprint(request)
        cached = self.store.start_cache_entry(request.request_id)
        if cached is not None:
            if cached.payload_fingerprint != fingerprint:
                return self._standalone_error(
                    request=request,
                    status_code=409,
                    code=ErrorCode.REQUEST_ID_REUSE_CONFLICT,
                    category=ErrorCategory.CONFLICT,
                    retry_mode=RetryMode.NEW_REQUEST,
                )
            return ServiceResult(
                status_code=200,
                response=cached.response.model_copy(update={"replayed": True}, deep=True),
            )

        now = self.clock()
        session_id = self.id_factory("session")
        context = SessionContext(
            session_id=session_id,
            created_at=now,
            last_activity_at=now,
            idle_expires_at=now + timedelta(minutes=60),
            absolute_expires_at=now + timedelta(hours=24),
            current_flow=payload.initial_flow,
            current_screen=ScreenCode.SC_01,
            state_code=StateCode.N_01,
            policy_version=POLICY_VERSION,
            copy_version=COPY_VERSION,
            knowledge_catalog_version=self.repository.catalog_version,
        )
        response = ResponseEnvelope(
            contract_version=CONTRACT_VERSION,
            request_id=request.request_id,
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_01,
            current_screen=ScreenCode.SC_01,
            allowed_actions=list(allowed_actions_for(StateCode.N_01)),
            session=context,
            data={"flow": FlowCode(payload.initial_flow).value},
            effects=[
                ObjectEffect(
                    effect="created",
                    object_type="session",
                    object_id=session_id,
                )
            ],
            input_disposition=InputDisposition.ACCEPTED,
            replayed=False,
        )
        self.store.create(
            request_id=request.request_id,
            payload_fingerprint=fingerprint,
            session=MemorySession(context=context),
            response=response,
        )
        return ServiceResult(status_code=200, response=response)

    def operate(self, request: RequestEnvelope) -> ServiceResult:
        if request.operation in {OperationCode.START_SESSION, OperationCode.END_SESSION}:
            return self.route_error(request, ErrorCode.UNKNOWN_OPERATION)
        if request.contract_version != CONTRACT_VERSION:
            return self.route_error(request, ErrorCode.REQUEST_MALFORMED)
        try:
            payload = parse_operation_payload(request.operation, request.payload)
        except ValidationError as exc:
            return self._payload_validation_error(request, exc)

        now = self.clock()
        fingerprint = _fingerprint(request)
        try:
            return self.store.transact(
                request.session_id or "",
                now=now,
                callback=lambda session: self._operate_transaction(
                    session,
                    request=request,
                    payload=payload,
                    fingerprint=fingerprint,
                    now=now,
                ),
            )
        except SessionExpired:
            return self._session_missing_error(request, expired=True)
        except SessionUnavailable:
            return self._session_missing_error(request, expired=False)

    def end(self, request: RequestEnvelope) -> ServiceResult:
        if request.operation != OperationCode.END_SESSION:
            return self.route_error(request, ErrorCode.UNKNOWN_OPERATION)
        if request.contract_version != CONTRACT_VERSION:
            return self.route_error(request, ErrorCode.REQUEST_MALFORMED)
        try:
            parse_operation_payload(request.operation, request.payload)
        except ValidationError as exc:
            return self._payload_validation_error(request, exc)

        now = self.clock()
        def finish(session: MemorySession) -> tuple[ServiceResult, bool]:
            existing = session.requests.get(request.request_id)
            if existing is not None:
                return self._request_reuse_error(request, session), False
            precondition = check_request_preconditions(
                current_state=StateCode(session.context.state_code),
                expected_state=request.expected_state_code,
                current_versions=session.versions(),
                expected_versions=_expected_versions(request.expected_versions),
            )
            if not precondition.accepted:
                return (
                    self._conflict_error(
                        request,
                        session,
                        precondition.error_code
                        or ErrorCode.STATE_TRANSITION_CONFLICT,
                        precondition.field_key,
                    ),
                    False,
                )
            return (
                ServiceResult(
                    status_code=200,
                    response=ResponseEnvelope(
                        contract_version=CONTRACT_VERSION,
                        request_id=request.request_id,
                        outcome=Outcome.ENDED,
                        allowed_actions=[],
                        effects=[
                            ObjectEffect(
                                effect="deleted",
                                object_type="session",
                                object_id=session.context.session_id,
                            )
                        ],
                        input_disposition=InputDisposition.ACCEPTED,
                        replayed=False,
                    ),
                ),
                True,
            )

        try:
            return self.store.transact_and_end(
                request.session_id or "", now=now, callback=finish
            )
        except SessionExpired:
            return self._session_missing_error(request, expired=True)
        except SessionUnavailable:
            return self._session_missing_error(request, expired=False)

    def route_error(
        self,
        request: RequestEnvelope,
        code: ErrorCode,
    ) -> ServiceResult:
        return self._standalone_error(
            request=request,
            status_code=400,
            code=code,
            category=ErrorCategory.CONTRACT,
            retry_mode=RetryMode.NEW_REQUEST,
        )

    def _operate_transaction(
        self,
        session: MemorySession,
        *,
        request: RequestEnvelope,
        payload: object,
        fingerprint: str,
        now: datetime,
    ) -> tuple[ServiceResult, bool]:
        existing = session.requests.get(request.request_id)
        if existing is not None:
            if (
                existing.operation != OperationCode(request.operation).value
                or existing.payload_fingerprint != fingerprint
            ):
                return self._request_reuse_error(request, session), False
            if existing.state_code != session.context.state_code:
                return self._conflict_error(
                    request,
                    session,
                    ErrorCode.STATE_TRANSITION_CONFLICT,
                    "state_code",
                ), False
            guard = check_request_preconditions(
                current_state=StateCode(session.context.state_code),
                expected_state=StateCode(existing.state_code),
                current_versions=session.versions(),
                expected_versions=existing.replay_guard_versions,
            )
            if not guard.accepted:
                return self._conflict_error(
                    request,
                    session,
                    guard.error_code or ErrorCode.STATE_TRANSITION_CONFLICT,
                    guard.field_key,
                ), False
            return ServiceResult(
                status_code=200,
                response=existing.response.model_copy(
                    update={"replayed": True}, deep=True
                ),
            ), False

        policy = self._evaluate_operation_policy(payload, now)
        if policy is not None and policy[0].external_result == PolicyExternalResult.REENTRY_REQUIRED:
            evaluation, decision = policy
            issues = [
                FieldIssue(
                    field_key=issue.field_key,
                    issue_code=issue.category.value,
                )
                for issue in evaluation.prohibited_issues
            ]
            return self._error_for_session(
                request=request,
                session=session,
                status_code=422,
                code=ErrorCode.INPUT_REENTRY_REQUIRED,
                category=ErrorCategory.INPUT,
                retry_mode=RetryMode.NEW_REQUEST,
                field_issues=issues,
                policy_decision=decision,
                input_disposition=InputDisposition.DISCARDED,
            ), False

        if policy is not None and policy[0].external_result == PolicyExternalResult.BLOCKED:
            evaluation, decision = policy
            state = StateCode(evaluation.decision_code.value)
            session.policy_decision = decision
            session.context = session.context.model_copy(
                update={"state_code": state}, deep=True
            )
            plan = OperationPlan(
                outcome=Outcome.BLOCKED,
                state_code=state,
                screen=ScreenCode(session.context.current_screen),
                allowed_actions=evaluation.allowed_actions,
                input_disposition=evaluation.input_disposition,
                data={"trigger_codes": [code.value for code in evaluation.trigger_codes]},
            )
            return self._commit_plan(
                session,
                request=request,
                fingerprint=fingerprint,
                plan=plan,
                now=now,
                policy_decision=decision,
            ), True

        current_state = StateCode(session.context.state_code)
        hold_operations = {
            OperationCode.ACKNOWLEDGE_POLICY_NOTICE,
            OperationCode.RESTART_AFTER_HOLD,
            OperationCode.SYNC_SESSION_STATE,
        }
        if current_state in {StateCode.B_01, StateCode.B_02, StateCode.B_03} and (
            request.operation not in hold_operations
        ):
            # A new screen-side allow result never releases a server hold or
            # auto-runs the originally requested business operation.
            plan = OperationPlan(
                outcome=Outcome.BLOCKED,
                state_code=current_state,
                screen=ScreenCode(session.context.current_screen),
                allowed_actions=allowed_actions_for(current_state),
                input_disposition=InputDisposition.NOT_COMMITTED,
            )
            return self._commit_plan(
                session,
                request=request,
                fingerprint=fingerprint,
                plan=plan,
                now=now,
                policy_decision=session.policy_decision,
            ), True

        precondition = check_request_preconditions(
            current_state=StateCode(session.context.state_code),
            expected_state=request.expected_state_code,
            current_versions=session.versions(),
            expected_versions=_expected_versions(request.expected_versions),
        )
        if not precondition.accepted:
            return self._conflict_error(
                request,
                session,
                precondition.error_code or ErrorCode.STATE_TRANSITION_CONFLICT,
                precondition.field_key,
            ), False

        try:
            plan = self._dispatch(session, request, payload, now)
        except OperationRejected as exc:
            field_issues = None
            if exc.field_key is not None:
                field_issues = [
                    FieldIssue(
                        field_key=exc.field_key,
                        issue_code=exc.issue_code or exc.error_code.value,
                    )
                ]
            return self._error_for_session(
                request=request,
                session=session,
                status_code=exc.status_code,
                code=exc.error_code,
                category=exc.category,
                retry_mode=exc.retry_mode,
                field_issues=field_issues,
            ), False

        decision = policy[1] if policy is not None else None
        if decision is not None:
            session.policy_decision = decision
        return self._commit_plan(
            session,
            request=request,
            fingerprint=fingerprint,
            plan=plan,
            now=now,
            policy_decision=decision,
        ), True

    def _commit_plan(
        self,
        session: MemorySession,
        *,
        request: RequestEnvelope,
        fingerprint: str,
        plan: OperationPlan,
        now: datetime,
        policy_decision: PolicyDecision | None,
    ) -> ServiceResult:
        idle_expiry = min(
            now + timedelta(minutes=60), session.context.absolute_expires_at
        )
        session.context = session.context.model_copy(
            update={
                "last_activity_at": now,
                "idle_expires_at": idle_expiry,
                "state_code": plan.state_code,
                "current_screen": plan.screen,
            },
            deep=True,
        )
        response = ResponseEnvelope(
            contract_version=CONTRACT_VERSION,
            request_id=request.request_id,
            outcome=plan.outcome,
            state_code=plan.state_code,
            current_screen=plan.screen,
            allowed_actions=list(plan.allowed_actions),
            policy_decision=policy_decision,
            session=session.context,
            data=plan.data,
            effects=list(plan.effects),
            input_disposition=plan.input_disposition,
            replayed=False,
        )
        session.requests[request.request_id] = CachedOperation(
            operation=OperationCode(request.operation).value,
            payload_fingerprint=fingerprint,
            state_code=StateCode(plan.state_code).value,
            replay_guard_versions=session.versions(),
            response=response.model_copy(deep=True),
        )
        return ServiceResult(status_code=200, response=response)

    def _dispatch(
        self,
        session: MemorySession,
        request: RequestEnvelope,
        payload: object,
        now: datetime,
    ) -> OperationPlan:
        operation = request.operation
        if operation == OperationCode.CHOOSE_FLOW:
            assert isinstance(payload, ChooseFlowPayload)
            return self._choose_flow(session, payload)
        if operation in {OperationCode.SUBMIT_SITUATION, OperationCode.ANSWER_FOLLOWUP}:
            assert isinstance(payload, SituationUpdatePayload)
            return self._update_situation(session, operation, payload)
        if operation == OperationCode.PREPARE_SUMMARY:
            assert isinstance(payload, SummaryPayload)
            return self._prepare_summary(session, payload)
        if operation == OperationCode.CONFIRM_SUMMARY:
            return self._confirm_summary(session, request, now)
        if operation == OperationCode.REVISE_SITUATION:
            return self._revise_situation(session, request)
        if operation == OperationCode.SEARCH_KNOWLEDGE:
            assert isinstance(payload, KnowledgeSearchPayload)
            return self._search(session, payload, now)
        if operation == OperationCode.OPEN_EVIDENCE:
            assert isinstance(payload, EvidenceOpenPayload)
            return self._open_evidence(session, payload)
        if operation == OperationCode.SELECT_EVIDENCE:
            assert isinstance(payload, EvidenceSelectPayload)
            return self._select_evidence(session, payload, now)
        if operation == OperationCode.REMOVE_EVIDENCE:
            assert isinstance(payload, EvidenceRemovePayload)
            return self._remove_evidence(session, payload)
        if operation == OperationCode.BUILD_REPORT_DRAFT:
            return self._build_report(session, request, now)
        if operation == OperationCode.ACKNOWLEDGE_DRAFT_REVIEW:
            return self._acknowledge_draft(session, request)
        if operation == OperationCode.ACKNOWLEDGE_POLICY_NOTICE:
            return self._acknowledge_policy(session)
        if operation == OperationCode.RESTART_AFTER_HOLD:
            assert isinstance(payload, RestartPayload)
            return self._restart_after_hold(session, payload)
        if operation == OperationCode.SYNC_SESSION_STATE:
            return self._sync(session)
        raise OperationRejected(
            status_code=400,
            error_code=ErrorCode.UNKNOWN_OPERATION,
            category=ErrorCategory.CONTRACT,
        )

    def _choose_flow(
        self, session: MemorySession, payload: ChooseFlowPayload
    ) -> OperationPlan:
        transition = evaluate_transition(
            TransitionRequest(
                current_state=StateCode(session.context.state_code),
                operation=OperationCode.CHOOSE_FLOW,
                target_state=StateCode.N_01,
            )
        )
        if not transition.accepted:
            raise self._state_conflict()
        screen = (
            ScreenCode.SC_02
            if payload.flow == FlowCode.SITUATION
            else ScreenCode.SC_05
        )
        session.context = session.context.model_copy(
            update={"current_flow": payload.flow}, deep=True
        )
        return OperationPlan(
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_01,
            screen=screen,
            allowed_actions=transition.allowed_actions,
            input_disposition=InputDisposition.ACCEPTED,
            data={"flow": FlowCode(payload.flow).value},
        )

    def _update_situation(
        self,
        session: MemorySession,
        operation: OperationCode,
        payload: SituationUpdatePayload,
    ) -> OperationPlan:
        current = StateCode(session.context.state_code)
        allowed_states = (
            {StateCode.N_01, StateCode.N_02, StateCode.E_01, StateCode.E_02}
            if operation == OperationCode.SUBMIT_SITUATION
            else {StateCode.N_02, StateCode.E_01, StateCode.E_02}
        )
        if current not in allowed_states:
            raise self._state_conflict()
        for item in payload.field_states:
            session.field_resolutions[item.field_key] = item.resolution
        progress = evaluate_situation_progress(
            tuple(
                SituationFieldState(field_key=key, resolution=value)
                for key, value in session.field_resolutions.items()
            ),
            can_continue=True,
        )
        return OperationPlan(
            outcome=progress.outcome,
            state_code=progress.state_code,
            screen=(
                ScreenCode.SC_04
                if progress.state_code == StateCode.N_03
                else ScreenCode.SC_03
            ),
            allowed_actions=progress.allowed_actions,
            input_disposition=progress.input_disposition,
            data={
                "missing_field_keys": list(progress.missing_field_keys),
                "unknown_field_keys": list(progress.unknown_field_keys),
                "conflicting_field_keys": list(progress.conflicting_field_keys),
            },
        )

    def _prepare_summary(
        self, session: MemorySession, payload: SummaryPayload
    ) -> OperationPlan:
        progress = evaluate_situation_progress(
            tuple(
                SituationFieldState(field_key=key, resolution=value)
                for key, value in session.field_resolutions.items()
            )
        )
        if progress.state_code != StateCode.N_03:
            raise OperationRejected(
                status_code=422,
                error_code=ErrorCode.REQUIRED_FIELD_MISSING,
                category=ErrorCategory.INPUT,
                field_key="situation_fields",
            )
        current_state = StateCode(session.context.state_code)
        if current_state != StateCode.N_03 or session.summary is not None:
            transition = evaluate_transition(
                TransitionRequest(
                    current_state=current_state,
                    operation=OperationCode.PREPARE_SUMMARY,
                    target_state=StateCode.N_03,
                )
            )
            if not transition.accepted:
                raise self._state_conflict()
        version = session.next_summary_version
        summary_id = self.id_factory("summary")
        session.summary = SituationSummary(
            summary_id=summary_id,
            summary_version=version,
            intake_id=payload.intake_id,
            observed_refs=payload.observed_refs,
            received_refs=payload.received_refs,
            estimated_refs=payload.estimated_refs,
            unknown_refs=payload.unknown_refs,
            conflict_groups=payload.conflict_groups,
            reporting_status_ref=payload.reporting_status_ref,
            performed_action_refs=payload.performed_action_refs,
            confirmation_state=ConfirmationState.DRAFT,
        )
        session.next_summary_version = version + 1
        self._clear_downstream(session)
        return OperationPlan(
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_03,
            screen=ScreenCode.SC_04,
            allowed_actions=allowed_actions_for(StateCode.N_03),
            input_disposition=InputDisposition.ACCEPTED,
            data={"summary_id": summary_id, "summary_version": version},
            effects=(
                ObjectEffect(
                    effect="created",
                    object_type="situation_summary",
                    object_id=summary_id,
                    object_version=version,
                ),
            ),
        )

    def _confirm_summary(
        self, session: MemorySession, request: RequestEnvelope, now: datetime
    ) -> OperationPlan:
        if session.summary is None:
            raise self._summary_conflict()
        expected = (
            request.expected_versions.summary_version
            if request.expected_versions is not None
            else None
        )
        plan = confirm_summary(
            current_state=StateCode(session.context.state_code),
            current_summary_version=session.summary.summary_version,
            expected_summary_version=expected,
        )
        if not plan.accepted:
            raise self._summary_conflict()
        session.summary = SituationSummary(
            **session.summary.model_dump(exclude={"confirmation_state", "confirmed_at"}),
            confirmation_state=ConfirmationState.CONFIRMED,
            confirmed_at=now,
        )
        return OperationPlan(
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_04,
            screen=ScreenCode.SC_04,
            allowed_actions=plan.allowed_actions,
            input_disposition=InputDisposition.ACCEPTED,
            data={
                "summary_id": session.summary.summary_id,
                "summary_version": session.summary.summary_version,
                "confirmation_state": ConfirmationState.CONFIRMED.value,
            },
            effects=(
                ObjectEffect(
                    effect="updated",
                    object_type="situation_summary",
                    object_id=session.summary.summary_id,
                    object_version=session.summary.summary_version,
                ),
            ),
        )

    def _revise_situation(
        self, session: MemorySession, request: RequestEnvelope
    ) -> OperationPlan:
        if session.summary is None:
            raise self._summary_conflict()
        expected = (
            request.expected_versions.summary_version
            if request.expected_versions is not None
            else None
        )
        derived = self._derived_references(session)
        plan = plan_situation_revision(
            current_state=StateCode(session.context.state_code),
            current_summary_id=session.summary.summary_id,
            current_summary_version=session.summary.summary_version,
            expected_summary_version=expected,
            derived_references=derived,
        )
        if not plan.accepted:
            raise self._summary_conflict()
        old_summary = session.summary
        session.summary = SituationSummary(
            **old_summary.model_dump(exclude={"confirmation_state", "confirmed_at"}),
            confirmation_state=ConfirmationState.INVALIDATED,
        )
        session.next_summary_version = plan.next_summary_version or (
            old_summary.summary_version + 1
        )
        effects = tuple(
            ObjectEffect(
                effect=effect.disposition.value,
                object_type=effect.object_kind.value,
                object_id=effect.object_id,
            )
            for effect in plan.effects
        )
        self._clear_downstream(session)
        return OperationPlan(
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_02,
            screen=ScreenCode.SC_03,
            allowed_actions=plan.allowed_actions,
            input_disposition=InputDisposition.ACCEPTED,
            data={"next_summary_version": session.next_summary_version},
            effects=effects,
        )

    def _search(
        self,
        session: MemorySession,
        payload: KnowledgeSearchPayload,
        now: datetime,
    ) -> OperationPlan:
        summary = session.summary
        search_request = KnowledgeSearchRequest(
            query_id="pending-query",
            entry_mode=payload.entry_mode,
            knowledge_category=payload.knowledge_category,
            equipment_scope=payload.equipment_scope,
            phenomenon_codes=tuple(payload.phenomenon_codes),
            context_codes=tuple(payload.context_codes),
            query_terms=tuple(payload.query_terms),
            summary_id=(summary.summary_id if payload.entry_mode == EntryMode.FROM_SUMMARY and summary else None),
            summary_version=(summary.summary_version if payload.entry_mode == EntryMode.FROM_SUMMARY and summary else None),
            current_summary_version=(summary.summary_version if payload.entry_mode == EntryMode.FROM_SUMMARY and summary else None),
            summary_confirmation_state=(summary.confirmation_state if payload.entry_mode == EntryMode.FROM_SUMMARY and summary else None),
            expected_catalog_version=session.context.knowledge_catalog_version,
        )
        evaluation = search_knowledge(search_request, self.repository)
        if not evaluation.accepted and evaluation.outcome == Outcome.CONFLICT:
            raise OperationRejected(
                status_code=409,
                error_code=evaluation.error_code or ErrorCode.KNOWLEDGE_VERSION_CONFLICT,
                category=ErrorCategory.CONFLICT,
                field_key=evaluation.conflict_field_key,
            )
        if not evaluation.accepted:
            raise OperationRejected(
                status_code=422,
                error_code=evaluation.error_code or ErrorCode.REQUIRED_FIELD_MISSING,
                category=ErrorCategory.INPUT,
                field_key=evaluation.conflict_field_key,
            )

        query_id = self.id_factory("query")
        query = KnowledgeQuery(
            query_id=query_id,
            entry_mode=payload.entry_mode,
            question_text=payload.question_text,
            knowledge_category=payload.knowledge_category,
            summary_id=(summary.summary_id if payload.entry_mode == EntryMode.FROM_SUMMARY and summary else None),
            summary_version=(summary.summary_version if payload.entry_mode == EntryMode.FROM_SUMMARY and summary else None),
            context_observation_refs=(payload.context_observation_refs or None),
            excluded_context_codes=payload.excluded_context_codes,
            catalog_version=evaluation.catalog_version,
            created_at=now,
        )
        invalidated = self._clear_downstream(session)
        session.knowledge_query = query
        matches: dict[str, EvidenceMatch] = {}
        created_effects: list[ObjectEffect] = [
            ObjectEffect(
                effect="created", object_type="knowledge_query", object_id=query_id
            )
        ]
        match_data: list[dict[str, object]] = []
        for item in evaluation.matches:
            match_id = self.id_factory("match")
            match = EvidenceMatch(
                match_id=match_id,
                query_id=query_id,
                knowledge_id=item.knowledge_id,
                knowledge_version=item.knowledge_version,
                relevance_level=item.relevance_level,
                match_reason_codes=list(item.match_reason_codes),
                applicability_display=item.applicability_display,
                limitation_refs=list(item.limitation_refs),
                display_order=item.display_order,
                created_at=now,
            )
            matches[match_id] = match
            created_effects.append(
                ObjectEffect(
                    effect="created",
                    object_type="evidence_match",
                    object_id=match_id,
                    object_version=match.knowledge_version,
                )
            )
            match_data.append(
                {
                    "match_id": match_id,
                    "knowledge_id": match.knowledge_id,
                    "knowledge_version": match.knowledge_version,
                    "relevance_level": match.relevance_level,
                    "applicability_display": match.applicability_display,
                    "display_order": match.display_order,
                    "limitation_refs": match.limitation_refs,
                }
            )
        session.evidence_matches = matches
        return OperationPlan(
            outcome=evaluation.outcome,
            state_code=evaluation.state_code,
            screen=ScreenCode.SC_05,
            allowed_actions=evaluation.allowed_actions,
            input_disposition=evaluation.input_disposition,
            data={"query_id": query_id, "matches": match_data},
            effects=tuple((*invalidated, *created_effects)),
        )

    def _open_evidence(
        self, session: MemorySession, payload: EvidenceOpenPayload
    ) -> OperationPlan:
        match = session.evidence_matches.get(payload.match_id)
        if match is None:
            raise self._knowledge_conflict("match_id")
        record = next(
            (
                item
                for item in self.repository.list_active()
                if item.knowledge_id == match.knowledge_id
                and item.record_version == match.knowledge_version
            ),
            None,
        )
        if record is None:
            raise self._knowledge_conflict("knowledge_version")
        access = evaluate_evidence_access(
            EvidenceAccessRequest(material_kind=MaterialKind.SYNTHETIC_VALIDATION)
        )
        return OperationPlan(
            outcome=access.outcome,
            state_code=access.state_code,
            screen=ScreenCode.SC_06,
            allowed_actions=access.allowed_actions,
            input_disposition=access.input_disposition,
            data={
                "match_id": match.match_id,
                "knowledge_id": record.knowledge_id,
                "knowledge_version": record.record_version,
                "title": record.title,
                "summary_text": record.summary_text,
                "material_kind": MaterialKind.SYNTHETIC_VALIDATION.value,
                "review_state": "synthetic_only",
                "limitations": list(record.limitations),
                "source_access_applicable": access.source_access_applicable,
            },
        )

    def _select_evidence(
        self,
        session: MemorySession,
        payload: EvidenceSelectPayload,
        now: datetime,
    ) -> OperationPlan:
        if session.summary is None or session.summary.confirmation_state != ConfirmationState.CONFIRMED:
            raise self._summary_conflict()
        match = session.evidence_matches.get(payload.match_id)
        if match is None:
            raise self._knowledge_conflict("match_id")
        if not payload.limitation_acknowledged:
            raise OperationRejected(
                status_code=422,
                error_code=ErrorCode.REQUIRED_FIELD_MISSING,
                category=ErrorCategory.INPUT,
                field_key="limitation_acknowledged",
            )
        previous = next(
            (
                item
                for item in session.evidence_selections.values()
                if item.match_id == match.match_id
            ),
            None,
        )
        selection_id = previous.selection_id if previous else self.id_factory("selection")
        selection = EvidenceSelection(
            selection_id=selection_id,
            match_id=match.match_id,
            summary_id=session.summary.summary_id,
            summary_version=session.summary.summary_version,
            selected_at=now,
            limitation_acknowledged=True,
        )
        session.evidence_selections[selection_id] = selection
        session.selection_version = (session.selection_version or 0) + 1
        if session.report_draft is not None:
            session.report_draft = None
        return OperationPlan(
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_03,
            screen=ScreenCode.SC_06,
            allowed_actions=(
                AllowedAction.REVIEW_EVIDENCE,
                AllowedAction.REMOVE_EVIDENCE,
                AllowedAction.BUILD_REPORT,
                AllowedAction.END_SESSION,
            ),
            input_disposition=InputDisposition.ACCEPTED,
            data={
                "selection_id": selection_id,
                "selection_version": session.selection_version,
            },
            effects=(
                ObjectEffect(
                    effect="updated" if previous else "created",
                    object_type="evidence_selection",
                    object_id=selection_id,
                    object_version=session.selection_version,
                ),
            ),
        )

    def _remove_evidence(
        self, session: MemorySession, payload: EvidenceRemovePayload
    ) -> OperationPlan:
        if payload.selection_id not in session.evidence_selections:
            raise self._knowledge_conflict("selection_id")
        session.evidence_selections.pop(payload.selection_id)
        session.selection_version = (session.selection_version or 0) + 1
        effects = [
            ObjectEffect(
                effect="removed",
                object_type="evidence_selection",
                object_id=payload.selection_id,
                object_version=session.selection_version,
            )
        ]
        if session.report_draft is not None:
            effects.append(
                ObjectEffect(
                    effect="invalidated",
                    object_type="report_draft",
                    object_id=session.report_draft.draft_id,
                    object_version=session.report_draft.draft_version,
                )
            )
            session.report_draft = None
        return OperationPlan(
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_03,
            screen=ScreenCode.SC_06,
            allowed_actions=(
                AllowedAction.REVIEW_EVIDENCE,
                AllowedAction.BUILD_REPORT,
                AllowedAction.END_SESSION,
            ),
            input_disposition=InputDisposition.ACCEPTED,
            data={"selection_version": session.selection_version},
            effects=tuple(effects),
        )

    def _build_report(
        self, session: MemorySession, request: RequestEnvelope, now: datetime
    ) -> OperationPlan:
        if session.summary is None:
            raise self._summary_conflict()
        selected_contexts: list[SelectedEvidenceContext] = []
        records = {item.knowledge_id: item for item in self.repository.list_active()}
        for selection in session.evidence_selections.values():
            match = session.evidence_matches.get(selection.match_id)
            if match is None:
                raise self._knowledge_conflict("match_id")
            record = records.get(match.knowledge_id)
            if record is None:
                raise self._knowledge_conflict("knowledge_version")
            selected_contexts.append(
                SelectedEvidenceContext(
                    selection_id=selection.selection_id,
                    summary_id=selection.summary_id,
                    summary_version=selection.summary_version,
                    knowledge_id=match.knowledge_id,
                    selected_knowledge_version=match.knowledge_version,
                    current_knowledge_version=record.record_version,
                    material_kind=MaterialKind.SYNTHETIC_VALIDATION,
                    record_status=RecordStatus.ACTIVE,
                    limitation_acknowledged=selection.limitation_acknowledged,
                )
            )
        expected_draft = (
            request.expected_versions.draft_version
            if request.expected_versions is not None
            else None
        )
        result = plan_report_draft(
            ReportDraftRequest(
                summary=session.summary,
                expected_summary_version=session.summary.summary_version,
                selected_evidence=tuple(selected_contexts),
                current_draft_version=(
                    session.report_draft.draft_version
                    if session.report_draft is not None
                    else None
                ),
                expected_draft_version=expected_draft,
            )
        )
        if not result.accepted:
            raise OperationRejected(
                status_code=409 if result.outcome == Outcome.CONFLICT else 422,
                error_code=result.error_code or ErrorCode.SUMMARY_VERSION_CONFLICT,
                category=(
                    ErrorCategory.CONFLICT
                    if result.outcome == Outcome.CONFLICT
                    else ErrorCategory.INPUT
                ),
                field_key=result.conflict_field_key,
            )
        draft_id = self.id_factory("draft")
        rendered_sections = {
            section.copy_template_key: ",".join(section.reference_ids)
            for section in result.sections
        }
        draft = ReportDraft(
            draft_id=draft_id,
            draft_version=result.next_draft_version or 1,
            summary_id=result.summary_id,
            summary_version=result.summary_version,
            observation_refs=list(result.observation_refs),
            unknown_refs=list(result.unknown_refs),
            evidence_selection_refs=(list(result.evidence_selection_refs) or None),
            performed_action_refs=list(result.performed_action_refs),
            rendered_sections=rendered_sections,
            draft_state=DraftState.REVIEW_ONLY,
            generated_at=now,
        )
        old_draft = session.report_draft
        session.report_draft = draft
        effects: list[ObjectEffect] = []
        if old_draft is not None:
            effects.append(
                ObjectEffect(
                    effect="invalidated",
                    object_type="report_draft",
                    object_id=old_draft.draft_id,
                    object_version=old_draft.draft_version,
                )
            )
        effects.append(
            ObjectEffect(
                effect="created",
                object_type="report_draft",
                object_id=draft_id,
                object_version=draft.draft_version,
            )
        )
        return OperationPlan(
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_03,
            screen=ScreenCode.SC_07,
            allowed_actions=result.allowed_actions,
            input_disposition=InputDisposition.ACCEPTED,
            data={
                "draft_id": draft_id,
                "draft_version": draft.draft_version,
                "summary_id": draft.summary_id,
                "summary_version": draft.summary_version,
                "rendered_sections": rendered_sections,
                "draft_state": DraftState.REVIEW_ONLY.value,
            },
            effects=tuple(effects),
        )

    def _acknowledge_draft(
        self, session: MemorySession, request: RequestEnvelope
    ) -> OperationPlan:
        if session.report_draft is None:
            raise self._summary_conflict("draft_version")
        expected = (
            request.expected_versions.draft_version
            if request.expected_versions is not None
            else None
        )
        if expected != session.report_draft.draft_version:
            raise self._summary_conflict("draft_version")
        return OperationPlan(
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_03,
            screen=ScreenCode.SC_07,
            allowed_actions=(
                AllowedAction.EDIT_SITUATION,
                AllowedAction.REMOVE_EVIDENCE,
                AllowedAction.END_SESSION,
            ),
            input_disposition=InputDisposition.ACCEPTED,
            data={"review_acknowledged": True},
        )

    def _acknowledge_policy(self, session: MemorySession) -> OperationPlan:
        current = StateCode(session.context.state_code)
        if current not in {StateCode.B_01, StateCode.B_02, StateCode.B_03}:
            raise self._state_conflict()
        return OperationPlan(
            outcome=Outcome.BLOCKED,
            state_code=current,
            screen=ScreenCode(session.context.current_screen),
            allowed_actions=allowed_actions_for(current),
            input_disposition=InputDisposition.NOT_COMMITTED,
            data={"notice_acknowledged": True},
        )

    def _restart_after_hold(
        self, session: MemorySession, payload: RestartPayload
    ) -> OperationPlan:
        current = StateCode(session.context.state_code)
        target_state = StateCode(payload.target_state)
        transition = evaluate_transition(
            TransitionRequest(
                current_state=current,
                operation=OperationCode.RESTART_AFTER_HOLD,
                target_state=target_state,
            )
        )
        if not transition.accepted:
            raise self._state_conflict()
        if target_state == StateCode.N_01:
            session.field_resolutions.clear()
            session.summary = None
            self._clear_downstream(session)
            session.next_summary_version = 1
        session.policy_decision = None
        return OperationPlan(
            outcome=Outcome.COMPLETED,
            state_code=target_state,
            screen=(
                ScreenCode.SC_01
                if target_state == StateCode.N_01
                else ScreenCode.SC_03
            ),
            allowed_actions=transition.allowed_actions,
            input_disposition=InputDisposition.NOT_COMMITTED,
        )

    def _sync(self, session: MemorySession) -> OperationPlan:
        state = StateCode(session.context.state_code)
        return OperationPlan(
            outcome=Outcome.COMPLETED,
            state_code=state,
            screen=ScreenCode(session.context.current_screen),
            allowed_actions=allowed_actions_for(state),
            input_disposition=InputDisposition.NOT_COMMITTED,
            data={"current_versions": _current_versions(session.versions()).model_dump(mode="json")},
        )

    def _evaluate_operation_policy(
        self, payload: object, now: datetime
    ) -> tuple[BoundaryEvaluation, PolicyDecision] | None:
        policy_payload = getattr(payload, "policy", None)
        if policy_payload is None:
            return None
        assert isinstance(policy_payload, PolicyInputPayload)
        text_fields = [
            PolicyText(field_key=item.field_key, value=item.value)
            for item in policy_payload.text_fields
        ]
        if isinstance(payload, KnowledgeSearchPayload) and payload.question_text:
            if not any(item.field_key == "question_text" for item in text_fields):
                text_fields.append(
                    PolicyText(field_key="question_text", value=payload.question_text)
                )
        evaluation = evaluate_policy(
            PolicyRequest(
                text_fields=tuple(text_fields),
                safety_concern=policy_payload.safety_concern,
                immediate_risk_concern=policy_payload.immediate_risk_concern,
                attachment_field_keys=tuple(policy_payload.attachment_field_keys),
            )
        )
        decision = PolicyDecision(
            decision_id=self.id_factory("policy"),
            decision_code=evaluation.decision_code,
            trigger_codes=(
                [code.value for code in evaluation.trigger_codes]
                if evaluation.trigger_codes
                else None
            ),
            allowed_actions=list(evaluation.allowed_actions),
            policy_version=evaluation.policy_version,
            evaluated_at=now,
        )
        return evaluation, decision

    def _derived_references(
        self, session: MemorySession
    ) -> tuple[DerivedReference, ...]:
        if session.summary is None:
            return ()
        version = session.summary.summary_version
        refs: list[DerivedReference] = []
        if session.knowledge_query is not None:
            refs.append(
                DerivedReference(
                    DerivedObjectKind.KNOWLEDGE_QUERY,
                    session.knowledge_query.query_id,
                    version,
                )
            )
        refs.extend(
            DerivedReference(DerivedObjectKind.EVIDENCE_MATCH, item.match_id, version)
            for item in session.evidence_matches.values()
        )
        refs.extend(
            DerivedReference(
                DerivedObjectKind.EVIDENCE_SELECTION, item.selection_id, version
            )
            for item in session.evidence_selections.values()
        )
        if session.report_draft is not None:
            refs.append(
                DerivedReference(
                    DerivedObjectKind.REPORT_DRAFT,
                    session.report_draft.draft_id,
                    version,
                )
            )
        return tuple(refs)

    def _clear_downstream(
        self, session: MemorySession
    ) -> tuple[ObjectEffect, ...]:
        effects: list[ObjectEffect] = []
        if session.knowledge_query is not None:
            effects.append(
                ObjectEffect(
                    effect="invalidated",
                    object_type="knowledge_query",
                    object_id=session.knowledge_query.query_id,
                )
            )
        effects.extend(
            ObjectEffect(
                effect="invalidated",
                object_type="evidence_match",
                object_id=item.match_id,
                object_version=item.knowledge_version,
            )
            for item in session.evidence_matches.values()
        )
        effects.extend(
            ObjectEffect(
                effect="invalidated",
                object_type="evidence_selection",
                object_id=item.selection_id,
            )
            for item in session.evidence_selections.values()
        )
        if session.report_draft is not None:
            effects.append(
                ObjectEffect(
                    effect="invalidated",
                    object_type="report_draft",
                    object_id=session.report_draft.draft_id,
                    object_version=session.report_draft.draft_version,
                )
            )
        session.knowledge_query = None
        session.evidence_matches.clear()
        session.evidence_selections.clear()
        session.report_draft = None
        session.selection_version = None
        return tuple(effects)

    def _payload_validation_error(
        self, request: RequestEnvelope, exc: ValidationError
    ) -> ServiceResult:
        issues = []
        for error in exc.errors(include_input=False):
            location = ".".join(str(item) for item in error["loc"])
            issues.append(
                FieldIssue(
                    field_key=f"payload.{location}" if location else "payload",
                    issue_code="VALUE_FORMAT_INVALID",
                )
            )
        if request.session_id is None:
            return self._standalone_error(
                request=request,
                status_code=422,
                code=ErrorCode.VALUE_FORMAT_INVALID,
                category=ErrorCategory.INPUT,
                retry_mode=RetryMode.NEW_REQUEST,
                field_issues=issues,
            )
        try:
            return self.store.transact(
                request.session_id,
                now=self.clock(),
                callback=lambda session: (
                    self._error_for_session(
                        request=request,
                        session=session,
                        status_code=422,
                        code=ErrorCode.VALUE_FORMAT_INVALID,
                        category=ErrorCategory.INPUT,
                        retry_mode=RetryMode.NEW_REQUEST,
                        field_issues=issues,
                        input_disposition=InputDisposition.NOT_RECEIVED,
                    ),
                    False,
                ),
            )
        except SessionExpired:
            return self._session_missing_error(request, expired=True)
        except SessionUnavailable:
            return self._session_missing_error(request, expired=False)

    def _request_reuse_error(
        self, request: RequestEnvelope, session: MemorySession
    ) -> ServiceResult:
        return self._error_for_session(
            request=request,
            session=session,
            status_code=409,
            code=ErrorCode.REQUEST_ID_REUSE_CONFLICT,
            category=ErrorCategory.CONFLICT,
            retry_mode=RetryMode.NEW_REQUEST,
        )

    def _conflict_error(
        self,
        request: RequestEnvelope,
        session: MemorySession,
        code: ErrorCode,
        field_key: str | None,
    ) -> ServiceResult:
        issues = (
            [FieldIssue(field_key=field_key, issue_code=code.value)]
            if field_key
            else None
        )
        return self._error_for_session(
            request=request,
            session=session,
            status_code=409,
            code=code,
            category=ErrorCategory.CONFLICT,
            retry_mode=RetryMode.NEW_REQUEST,
            field_issues=issues,
        )

    def _error_for_session(
        self,
        *,
        request: RequestEnvelope,
        session: MemorySession,
        status_code: int,
        code: ErrorCode,
        category: ErrorCategory,
        retry_mode: RetryMode,
        field_issues: list[FieldIssue] | None = None,
        policy_decision: PolicyDecision | None = None,
        input_disposition: InputDisposition = InputDisposition.NOT_COMMITTED,
    ) -> ServiceResult:
        state = StateCode(session.context.state_code)
        return ServiceResult(
            status_code=status_code,
            response=ResponseEnvelope(
                contract_version=CONTRACT_VERSION,
                request_id=request.request_id,
                outcome=(
                    Outcome.CONFLICT if status_code == 409 else Outcome.FAILED
                ),
                state_code=state,
                current_screen=session.context.current_screen,
                allowed_actions=list(allowed_actions_for(state)),
                policy_decision=policy_decision,
                session=session.context,
                effects=[],
                input_disposition=input_disposition,
                error=ErrorDetail(
                    code=code,
                    category=category,
                    message_key=f"error.{code.value.lower()}",
                    retryable=retry_mode == RetryMode.SAME_REQUEST,
                    retry_mode=retry_mode,
                    field_issues=field_issues,
                    current_versions=_current_versions(session.versions()),
                    recovery_actions=list(allowed_actions_for(state)),
                ),
                replayed=False,
            ),
        )

    def _standalone_error(
        self,
        *,
        request: RequestEnvelope,
        status_code: int,
        code: ErrorCode,
        category: ErrorCategory,
        retry_mode: RetryMode,
        field_issues: list[FieldIssue] | None = None,
    ) -> ServiceResult:
        return ServiceResult(
            status_code=status_code,
            response=ResponseEnvelope(
                contract_version=CONTRACT_VERSION,
                request_id=request.request_id,
                outcome=(
                    Outcome.CONFLICT if status_code == 409 else Outcome.FAILED
                ),
                allowed_actions=[],
                effects=[],
                input_disposition=InputDisposition.NOT_RECEIVED,
                error=ErrorDetail(
                    code=code,
                    category=category,
                    message_key=f"error.{code.value.lower()}",
                    retryable=retry_mode == RetryMode.SAME_REQUEST,
                    retry_mode=retry_mode,
                    field_issues=field_issues,
                    recovery_actions=[],
                ),
                replayed=False,
            ),
        )

    def _session_missing_error(
        self, request: RequestEnvelope, *, expired: bool
    ) -> ServiceResult:
        code = ErrorCode.SESSION_EXPIRED if expired else ErrorCode.SESSION_UNAVAILABLE
        return self._standalone_error(
            request=request,
            status_code=410,
            code=code,
            category=ErrorCategory.SESSION,
            retry_mode=RetryMode.NEW_SESSION,
        )

    @staticmethod
    def _state_conflict() -> OperationRejected:
        return OperationRejected(
            status_code=409,
            error_code=ErrorCode.STATE_TRANSITION_CONFLICT,
            category=ErrorCategory.CONFLICT,
            field_key="state_code",
        )

    @staticmethod
    def _summary_conflict(field_key: str = "summary_version") -> OperationRejected:
        return OperationRejected(
            status_code=409,
            error_code=ErrorCode.SUMMARY_VERSION_CONFLICT,
            category=ErrorCategory.CONFLICT,
            field_key=field_key,
        )

    @staticmethod
    def _knowledge_conflict(field_key: str) -> OperationRejected:
        return OperationRejected(
            status_code=409,
            error_code=ErrorCode.KNOWLEDGE_VERSION_CONFLICT,
            category=ErrorCategory.CONFLICT,
            field_key=field_key,
        )
