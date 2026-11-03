"""Reserve, infer outside the store lock, then publish/apply atomically."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Callable, Protocol
from pydantic import ValidationError
from maintenance_platform.contracts.base import ContractModel
from maintenance_platform.contracts.interpretation import InterpretationDraft, InterpretationRequest, InterpretationResponse
from maintenance_platform.contracts.transport import RequestEnvelope
from maintenance_platform.contracts.enums import ConfirmationState, FlowCode, OperationCode, StateCode
from maintenance_platform.services.payloads import PolicyInputPayload, PolicyTextPayload, SituationUpdatePayload, KnowledgeSearchPayload
from maintenance_platform.services.session_service import SessionService, _expected_versions, _fingerprint
from maintenance_platform.rules import check_request_preconditions
from maintenance_platform.rules.policy import PolicyExternalResult
from maintenance_platform.store.memory import MemorySession, SessionExpired, SessionUnavailable
from .source_rules import EmojiGuard, OutputFault, PROMPT, schema_for, segments, validate_output

class RuntimeFault(ValueError):
    pass

class Adapter(Protocol):
    def generate(self, *, messages: list[dict[str, str]], schema: dict, cancelled: Callable[[], bool]) -> str: ...

class UnavailableAdapter:
    def generate(self, **_):
        raise RuntimeFault("MODEL_NOT_CONFIGURED")

class SourceScreen(ContractModel):
    original_narrative: str
    policy: PolicyInputPayload

@dataclass(frozen=True)
class Result:
    response: InterpretationResponse
    status_code: int = 200

def fingerprint(request: InterpretationRequest) -> str:
    value = json.dumps(request.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

class InterpretationService:
    def __init__(self, business: SessionService, adapter: Adapter | None = None):
        self.business = business
        self.adapter = adapter or UnavailableAdapter()
        self.emoji = EmojiGuard()

    def error(self, request, code, generation=None, status=409):
        return Result(InterpretationResponse(request_id=request.request_id, generation=generation,
            status="unavailable" if status != 409 else "stale", error_code=code), status)

    def operate(self, request: InterpretationRequest) -> Result:
        try:
            if request.operation == "request_interpretation":
                return self._request(request)
            return self.business.store.transact(request.session_id, now=self.business.clock(),
                callback=lambda s: self._review(s, request))
        except (SessionExpired, SessionUnavailable):
            return self.error(request, "SESSION_UNAVAILABLE", status=410)
        except (ValidationError, OutputFault):
            return self.error(request, "REVIEW_INVALID", status=422)

    def _response(self, session, request, replayed=False):
        draft = session.interpretation_draft
        return Result(InterpretationResponse(request_id=request.request_id,
            generation=session.interpretation_generation, status=draft.status if draft else "empty",
            draft=draft, resolution_refs=self._resolution_refs(session), replayed=replayed))

    @staticmethod
    def _resolution_refs(session):
        # Current observation IDs only, without source text or values. This opt-in
        # projection preserves unavailable versus unknown for initial answers.
        if session.context.state_code in {"B-01", "B-02", "B-03"}:
            return {}
        return {observation_id: session.field_resolutions[field]
                for field, observation_id in session.current_observation_ids.items()
                if field in session.field_resolutions and session.field_resolutions[field] != "missing"}

    def _preconditions(self, session, request):
        if request.expected_generation != session.interpretation_generation:
            return self.error(request, "STALE_CONTEXT", session.interpretation_generation)
        if request.expected_state_code is None:
            return self.error(request, "STATE_REQUIRED", session.interpretation_generation)
        checked = check_request_preconditions(current_state=StateCode(session.context.state_code),
            expected_state=request.expected_state_code, current_versions=session.versions(),
            expected_versions=_expected_versions(request.expected_versions))
        if not checked.accepted:
            return self.error(request, "STALE_CONTEXT", session.interpretation_generation)
        if session.context.state_code in {"B-01", "B-02", "B-03"}:
            return Result(InterpretationResponse(request_id=request.request_id, generation=session.interpretation_generation,
                status="blocked", error_code="POLICY_HOLD"))
        return None

    def _target_allowed(self, session, target):
        if target == "situation_intake":
            return session.intake is None and session.context.current_flow == FlowCode.SITUATION and session.context.state_code == "N-01"
        if target == "direct_search":
            return session.context.current_flow == FlowCode.KNOWLEDGE and session.summary is None and session.context.state_code in {"N-01", "E-03", "E-04", "E-05"}
        return session.summary is not None and session.summary.confirmation_state == ConfirmationState.CONFIRMED and session.context.state_code in {"N-03", "N-04", "E-03", "E-04", "E-05"}

    def _request(self, request):
        fp = fingerprint(request)
        def reserve(session):
            if session.workflow_contract != "v1":
                return (self.error(request, "CONTRACT_MISMATCH"), None), False
            old = session.interpretation_receipts.get(request.request_id)
            if request.request_id in session.requests:
                return (self.error(request, "REQUEST_ID_CONFLICT"), None), False
            if old:
                if old["fingerprint"] != fp:
                    return (self.error(request, "REQUEST_ID_CONFLICT"), None), False
                draft = session.interpretation_draft
                if draft is None or draft.draft_id != old["draft_id"] or draft.generation != session.interpretation_generation:
                    return (self.error(request, "STALE_CONTEXT", session.interpretation_generation), None), False
                return (self._response(session, request, True), None), False
            issue = self._preconditions(session, request)
            if issue: return (issue, None), False
            if not self._target_allowed(session, request.target):
                return (self.error(request, "TARGET_NOT_AVAILABLE"), None), False
            if request.target == "summary_search" and (request.expected_versions is None or request.expected_versions.summary_version is None):
                return (self.error(request, "SUMMARY_VERSION_REQUIRED"), None), False
            screening = SourceScreen(original_narrative=request.raw_text,
                policy=PolicyInputPayload(safety_concern=request.safety_concern or "unknown", immediate_risk_concern=request.immediate_risk_concern or False))
            policy = self.business._evaluate_operation_policy(screening, self.business.clock())
            if policy[0].external_result != PolicyExternalResult.ALLOW:
                # Reuse the authoritative blocked/re-entry transaction path; it never dispatches this screen.
                wire = self._wire(request, "submit_situation" if request.target == "situation_intake" else "search_knowledge", {})
                result, commit = self.business._operate_transaction(session, request=wire, payload=screening,
                    fingerprint=fp, now=self.business.clock())
                response = InterpretationResponse(request_id=request.request_id, generation=session.interpretation_generation,
                    status="blocked", business_result=result.response, error_code="POLICY_REENTRY" if not commit else "POLICY_HOLD")
                return (Result(response, result.status_code), None), commit
            now = self.business.clock()
            if session.interpretation_call_count >= 10:
                return (self.error(request, "SESSION_CALL_LIMIT", status=429), None), False
            if session.interpretation_last_started_at and (now - session.interpretation_last_started_at).total_seconds() < 5:
                return (self.error(request, "CALL_INTERVAL", status=429), None), False
            if len(session.interpretation_receipts) >= 128:
                return (self.error(request, "RECEIPT_LIMIT", status=429), None), False
            draft = InterpretationDraft(draft_id=self.business.id_factory("interpretation"),
                source_id=self.business.id_factory("source"), source_revision=self.business.id_factory("revision"),
                target=request.target, generation=session.interpretation_generation, status="pending", raw_text=request.raw_text)
            # Verify source size/segments before reserving a runtime attempt.
            segments(request.raw_text)
            session.interpretation_draft = draft
            session.interpretation_receipts[request.request_id] = {"fingerprint": fp, "draft_id": draft.draft_id, "operation": request.operation}
            session.interpretation_call_count += 1
            session.interpretation_last_started_at = now
            return (self._response(session, request), draft.model_copy(deep=True)), True
        result, draft = self.business.store.transact(request.session_id, now=self.business.clock(), callback=reserve)
        if draft is None: return result
        def cancelled():
            try:
                return self.business.store.transact(request.session_id, now=self.business.clock(), callback=lambda s:
                    (s.interpretation_draft is None or s.interpretation_draft.draft_id != draft.draft_id or
                     s.interpretation_draft.status != "pending" or s.interpretation_generation != draft.generation, False))
            except (SessionExpired, SessionUnavailable):
                return True
        error = None
        candidates, warnings = [], []
        try:
            table = segments(draft.raw_text)
            raw = self.adapter.generate(messages=[{"role": "system", "content": PROMPT},
                {"role": "user", "content": json.dumps({"target": draft.target,
                    "segments": [{"id": s.id, "text": s.text} for s in table], "output_schema": schema_for(draft.target, table)}, ensure_ascii=False)}],
                schema=schema_for(draft.target, table), cancelled=cancelled)
            candidates, warnings = validate_output(raw, draft.raw_text, draft.target, self.emoji)
        except RuntimeFault as exc:
            # Only known codes are publishable. Adapter exception text is never forwarded.
            code = str(exc)
            error = code if code in RUNTIME_CODES else "RUNTIME_FAILURE"
        except OutputFault as exc:
            error = "INVALID_OUTPUT"
            diagnostic = str(exc)
            if diagnostic in OUTPUT_CODES:
                warnings = [diagnostic]
        except Exception:
            error = "RUNTIME_FAILURE"
        def publish(session):
            current = session.interpretation_draft
            if current is None or current.draft_id != draft.draft_id or current.status != "pending" or session.interpretation_generation != draft.generation:
                return self.error(request, "STALE_CONTEXT", session.interpretation_generation), False
            if error:
                session.interpretation_draft = draft.model_copy(update={"status": "unavailable", "raw_text": None, "warnings": [error] + warnings})
            else:
                session.interpretation_draft = draft.model_copy(update={"status": "review_ready", "candidates": candidates, "warnings": warnings})
            return self._response(session, request), True
        return self.business.store.transact(request.session_id, now=self.business.clock(), callback=publish)

    def _wire(self, request, operation, payload):
        return RequestEnvelope(contract_version="v1", operation=operation, request_id=request.request_id,
            session_id=request.session_id, client_screen=request.client_screen, expected_state_code=request.expected_state_code,
            expected_versions=request.expected_versions, payload=payload)

    def _review(self, session, request):
        if session.workflow_contract != "v1":
            return self.error(request, "CONTRACT_MISMATCH"), False
        if request.operation == "get_interpretation":
            return self._response(session, request), False
        fp = fingerprint(request)
        receipt = session.interpretation_receipts.get(request.request_id)
        if receipt:
            if receipt["fingerprint"] != fp: return self.error(request, "REQUEST_ID_CONFLICT"), False
            if receipt.get("generation") != session.interpretation_generation:
                return self.error(request, "STALE_CONTEXT", session.interpretation_generation), False
            if receipt["operation"] == "apply_interpretation":
                cached = session.requests.get(request.request_id)
                if cached is None: return self.error(request, "STALE_CONTEXT"), False
                return Result(InterpretationResponse(request_id=request.request_id, generation=session.interpretation_generation,
                    status=receipt["status"], review_origins=receipt["review_origins"],
                    business_result=cached.response.model_copy(update={"replayed": True}, deep=True),
                    resolution_refs=self._resolution_refs(session), replayed=True)), False
            return self._response(session, request, True), False
        if request.request_id in session.requests: return self.error(request, "REQUEST_ID_CONFLICT"), False
        issue = self._preconditions(session, request)
        if issue: return issue, False
        draft = session.interpretation_draft
        if draft is None or draft.draft_id != request.draft_id or draft.source_revision != request.source_revision or draft.generation != session.interpretation_generation:
            return self.error(request, "STALE_SOURCE", session.interpretation_generation), False
        if len(session.interpretation_receipts) >= 128: return self.error(request, "RECEIPT_LIMIT", status=429), False
        if request.operation == "discard_interpretation":
            session.interpretation_draft = draft.model_copy(update={"status": "discarded", "raw_text": None, "candidates": [], "warnings": []})
            session.interpretation_receipts[request.request_id] = {"fingerprint": fp, "operation": request.operation, "generation": session.interpretation_generation}
            return self._response(session, request), True
        if draft.status != "review_ready": return self.error(request, "DRAFT_NOT_READY"), False
        if not self._target_allowed(session, draft.target): return self.error(request, "TARGET_NOT_AVAILABLE"), False
        reviews = {r.candidate_id: r.decision for r in request.reviews}
        if len(reviews) != len(request.reviews) or set(reviews) != {c.candidate_id for c in draft.candidates}:
            return self.error(request, "ALL_CANDIDATES_REQUIRE_REVIEW", status=422), False
        payload_data = dict(request.confirmed_payload)
        policy_data = dict(payload_data.get("policy") or {})
        policy_data.update(safety_concern=request.safety_concern, immediate_risk_concern=request.immediate_risk_concern)
        policy_data["text_fields"] = list(policy_data.get("text_fields") or []) + [{"field_key": "original_narrative", "value": draft.raw_text}]
        payload_data["policy"] = policy_data
        try:
            if draft.target == "situation_intake":
                payload = SituationUpdatePayload.model_validate(payload_data)
                if payload.intake is None or payload_data["intake"]["original_narrative"] != draft.raw_text:
                    raise OutputFault("SOURCE_MISMATCH")
                # Explicit quality is mandatory for ALL confirmed answered observations.
                for item in payload_data.get("field_states", []):
                    if item.get("resolution") == "answered" and "quality_state" not in item:
                        raise OutputFault("QUALITY_REQUIRED")
                field_states = {x.field_key: x for x in payload.field_states}
                for c in draft.candidates:
                    decision = reviews[c.candidate_id]
                    if decision == "omit": continue
                    if c.field_key in {"observer_role", "equipment_context", "observation_time", "operating_state"}:
                        if decision != "edit": raise OutputFault("INTAKE_REQUIRES_USER_EDIT")
                        continue
                    item = field_states.get(c.field_key)
                    if item is None: raise OutputFault("REVIEW_FIELD_MISSING")
                    if decision == "accept":
                        if c.status != "proposed" or c.value_kind not in {"unknown", "unavailable"} or item.resolution != c.value_kind or item.value is not None:
                            raise OutputFault("ACCEPT_NOT_EXACT")
                operation = "submit_situation"
            else:
                payload = KnowledgeSearchPayload.model_validate(payload_data)
                mode = "direct" if draft.target == "direct_search" else "from_summary"
                if payload.entry_mode != mode or payload.question_text != draft.raw_text:
                    raise OutputFault("SEARCH_SOURCE_MISMATCH")
                for c in draft.candidates:
                    if reviews[c.candidate_id] == "accept" and (c.field_key != "search_term" or c.value not in payload.query_terms):
                        raise OutputFault("ACCEPT_NOT_EXACT")
                operation = "search_knowledge"
        except (ValidationError, OutputFault, TypeError, KeyError, ValueError):
            return self.error(request, "REVIEW_INVALID", status=422), False
        wire = self._wire(request, operation, payload_data)
        result, commit = self.business._operate_transaction(session, request=wire, payload=payload,
            fingerprint=_fingerprint(wire), now=self.business.clock())
        if not commit:
            return Result(InterpretationResponse(request_id=request.request_id, generation=session.interpretation_generation,
                status="review_ready", error_code="BUSINESS_VALIDATION_FAILED", business_result=result.response), result.status_code), False
        origins = {key: f"user_{decision}" for key, decision in reviews.items()}
        status = "blocked" if result.response.outcome == "blocked" else "applied"
        session.interpretation_receipts[request.request_id] = {"fingerprint": fp, "operation": request.operation,
            "generation": session.interpretation_generation, "status": status, "review_origins": origins}
        response = InterpretationResponse(request_id=request.request_id, generation=session.interpretation_generation,
            status=status, review_origins=origins, resolution_refs=self._resolution_refs(session), business_result=result.response)
        return Result(response, result.status_code), True

RUNTIME_CODES = frozenset({"MODEL_NOT_CONFIGURED", "CALL_BUDGET_EXHAUSTED", "RUNTIME_BUSY", "RUNTIME_QUARANTINED",
    "ASSET_MISMATCH", "INPUT_TOKEN_LIMIT", "RUNTIME_TIMEOUT", "RUNTIME_CANCELLED", "RUNTIME_EXIT",
    "RUNTIME_CONNECTION", "RUNTIME_CLEANUP", "RESOURCE_LIMIT", "RESOURCE_MEASUREMENT", "TRUNCATED_OUTPUT", "TEMPLATE_MISMATCH"})
OUTPUT_CODES = frozenset({"OUTPUT_LIMIT", "INVALID_JSON", "OUTPUT_SCHEMA", "UNSUPPORTED_SELECTION", "DUPLICATE_SELECTION",
    "FIELD_NOT_GROUNDED", "UNSUPPORTED_SEARCH_TERM", "NONFINITE_SOURCE", "CANDIDATE_LIMIT", "SOURCE_SEGMENT_LIMIT"})
