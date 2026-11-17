"""Report-owned search, selection and source-bound candidate checks."""
from __future__ import annotations

import json

from maintenance_platform.contracts.enums import ConfirmationState, EntryMode, KnowledgeCategory
from maintenance_platform.contracts.report_workflow import MaterialSearch, MaterialSelection, ReportMaterial, SearchAssistance
from maintenance_platform.interpretation.search_conditions import PROMPT, schema_for_question, validate_candidates
from maintenance_platform.interpretation.source_rules import EmojiGuard, OutputFault, segments
from maintenance_platform.interpretation.service import RUNTIME_CODES, RuntimeFault, UnavailableAdapter
from maintenance_platform.rules.knowledge import KnowledgeSearchRequest, search_knowledge


class SearchFault(ValueError):
    def __init__(self, code, status=409):
        self.code, self.status = code, status


class ReportSearchService:
    def __init__(self, business, adapter=None):
        self.business, self.adapter = business, adapter or UnavailableAdapter()
        self.emoji = EmojiGuard()

    @staticmethod
    def clear(data):
        data.search = data.assistance = None
        data.selections = []
        data.material_review_pending = False

    @staticmethod
    def invalidate_draft(data):
        data.draft = data.review = None

    @staticmethod
    def material(record, match_id):
        # The current repository boundary only exposes approved synthetic records.
        return ReportMaterial(match_id=match_id, knowledge_id=record.knowledge_id,
            knowledge_version=record.record_version, title=record.title, summary_text=record.summary_text,
            applicability_conditions=list(record.applicability_conditions), limitations=list(record.limitations))

    def refresh(self, session):
        """Discard stale cards/selections before they can be displayed or reviewed."""
        data = session.report_workflow
        if data.search is None:
            return False
        repository = self.business.repository
        catalog = repository.catalog_version
        records = {r.knowledge_id: r for r in repository.list_active()}
        stale = data.search.catalog_version != catalog or any(
            card.knowledge_id not in records or self.material(records[card.knowledge_id], card.match_id) != card
            for card in data.search.cards)
        if stale:
            self.clear(data)
            self.invalidate_draft(data)
        if session.context.knowledge_catalog_version != catalog:
            session.context = session.context.model_copy(update={"knowledge_catalog_version": catalog})
        return stale

    def search(self, session, conditions):
        data, summary = session.report_workflow, session.report_workflow.summary
        if not data.browse and (summary is None or not summary.confirmed):
            raise SearchFault("STALE_SUMMARY")
        repository = self.business.repository
        catalog = repository.catalog_version
        session.context = session.context.model_copy(update={"knowledge_catalog_version": catalog})
        evaluation = search_knowledge(KnowledgeSearchRequest(query_id="pending-query",
            entry_mode=EntryMode.DIRECT if data.browse else EntryMode.FROM_SUMMARY,
            knowledge_category=KnowledgeCategory(conditions.category), equipment_scope="sea_water_cooling_strainer",
            query_terms=tuple(conditions.terms), summary_id=None if data.browse else summary.summary_id,
            summary_version=None if data.browse else summary.summary_version,
            current_summary_version=None if data.browse else summary.summary_version,
            summary_confirmation_state=None if data.browse else ConfirmationState.CONFIRMED,
            expected_catalog_version=catalog), repository)
        if not evaluation.accepted:
            raise SearchFault("SEARCH_CONTEXT_INVALID")
        records = {r.knowledge_id: r for r in repository.list_active()}
        cards = [self.material(records[m.knowledge_id], self.business.id_factory("report-match")) for m in evaluation.matches]
        data.search = MaterialSearch(query_id=self.business.id_factory("report-query"),
            catalog_version=evaluation.catalog_version, conditions=conditions.model_copy(deep=True),
            summary_id=None if data.browse else summary.summary_id,
            summary_version=None if data.browse else summary.summary_version, cards=cards)
        data.selections = []
        data.assistance = None
        self.invalidate_draft(data)

    def select(self, session, request):
        data = session.report_workflow
        card = next((c for c in data.search.cards if c.match_id == request.match_id), None) if data.search else None
        if data.browse or card is None or data.summary is None or not data.summary.confirmed or (
            data.search.summary_id != data.summary.summary_id or data.search.summary_version != data.summary.summary_version):
            raise SearchFault("STALE_MATERIAL")
        if not request.limitation_acknowledged:
            raise SearchFault("LIMITATION_CONFIRMATION_REQUIRED", 422)
        if not any(s.match_id == card.match_id for s in data.selections):
            data.selections.append(MaterialSelection(selection_id=self.business.id_factory("report-selection"),
                match_id=card.match_id, knowledge_version=card.knowledge_version,
                summary_id=data.summary.summary_id, summary_version=data.summary.summary_version,
                limitation_acknowledged=True))
        self.invalidate_draft(data)

    def reserve(self, data, request):
        now = self.business.clock()
        source = request.assistance_input.question
        if not source.strip():
            raise SearchFault("EMPTY_QUESTION", 422)
        try:
            segments(source)
        except OutputFault:
            raise SearchFault("SOURCE_LIMIT", 422) from None
        if data.assistance_call_count >= 10:
            raise SearchFault("SESSION_CALL_LIMIT", 429)
        if data.assistance_last_started_at and (now - data.assistance_last_started_at).total_seconds() < 5:
            raise SearchFault("CALL_INTERVAL", 429)
        data.assistance = SearchAssistance(assistance_id=self.business.id_factory("search-assistance"), status="pending", question=source)
        data.assistance_call_count += 1
        data.assistance_last_started_at = now

    def infer(self, draft, cancelled):
        try:
            schema = schema_for_question(draft.question)
            source = {"target": "search_conditions", "segments": [{"id": s.id, "text": s.text} for s in segments(draft.question)], "output_schema": schema}
            raw = self.adapter.generate(messages=[{"role": "system", "content": PROMPT},
                {"role": "user", "content": json.dumps(source, ensure_ascii=False)}], schema=schema, cancelled=cancelled)
            candidates = validate_candidates(raw, draft.question, self.emoji)
            return draft.model_copy(update={"status": "review_ready", "candidates": candidates})
        except RuntimeFault as exc:
            code = str(exc) if str(exc) in RUNTIME_CODES else "RUNTIME_FAILURE"
        except OutputFault:
            code = "INVALID_OUTPUT"
        except Exception:
            code = "RUNTIME_FAILURE"
        return SearchAssistance(assistance_id=draft.assistance_id, status="unavailable", error_code=code)

    def apply(self, session, request):
        data, draft = session.report_workflow, session.report_workflow.assistance
        if draft is None or draft.assistance_id != request.assistance_id or draft.status != "review_ready":
            raise SearchFault("STALE_ASSISTANCE")
        if request.search.question != draft.question:
            raise SearchFault("QUESTION_CHANGED", 422)
        reviews = {r.candidate_id: r for r in request.reviews}
        if len(reviews) != len(request.reviews) or set(reviews) != {c.candidate_id for c in draft.candidates}:
            raise SearchFault("ALL_CANDIDATES_REQUIRE_REVIEW", 422)
        for candidate in draft.candidates:
            review = reviews[candidate.candidate_id]
            if review.decision == "omit":
                continue
            value = candidate.value if review.decision == "accept" else review.value
            if candidate.field == "category" and request.search.category != value or (
                candidate.field == "search_term" and value not in request.search.terms):
                raise SearchFault("REVIEW_VALUE_MISMATCH", 422)
        self.search(session, request.search)
