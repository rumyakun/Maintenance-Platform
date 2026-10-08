"""Opt-in interpretation wire contract; the existing v1 contract is unchanged."""
from __future__ import annotations

from typing import Literal
from pydantic import Field, StrictBool, model_validator
from .base import ContractModel, NonEmptyStr, OpaqueId
from .enums import ScreenCode, StateCode
from .transport import ExpectedVersions, ResponseEnvelope

Target = Literal["situation_intake", "direct_search", "summary_search"]
FieldKey = Literal[
    "observer_role", "equipment_context", "observation_time", "operating_state",
    "phenomenon", "onset_time", "trend", "measurement_context", "alarm_state",
    "impact_scope", "operating_context", "recent_change", "reporting_status",
    "performed_actions", "unknown_items", "intent", "search_term",
]

class SourceEvidence(ContractModel):
    segment_id: OpaqueId
    start: int = Field(strict=True, ge=0)
    end: int = Field(strict=True, gt=0)
    quote: str = Field(strict=True, min_length=1)

class InterpretationCandidate(ContractModel):
    candidate_id: OpaqueId
    field_key: FieldKey
    status: Literal["proposed", "needs_context", "ambiguous"]
    value_kind: Literal["text", "number", "unknown", "unavailable"]
    value: str | float | None = None
    unit: NonEmptyStr | None = None
    quality_hint: Literal["observed", "received", "estimated", "unassigned"] = "unassigned"
    missing_context: list[NonEmptyStr] = Field(default_factory=list)
    origin: Literal["model_selection_source_rule", "source_rule_omission"]
    evidence: SourceEvidence

class InterpretationDraft(ContractModel):
    draft_id: OpaqueId
    source_id: OpaqueId
    source_revision: OpaqueId
    target: Target
    generation: int = Field(strict=True, ge=0)
    status: Literal["pending", "review_ready", "unavailable", "discarded", "stale", "applied"]
    raw_text: str | None = Field(default=None, strict=True)
    candidates: list[InterpretationCandidate] = Field(default_factory=list)
    warnings: list[NonEmptyStr] = Field(default_factory=list)
    model_version: Literal["exaone-3.5-2.4b-q4_k_m-142acae"] = "exaone-3.5-2.4b-q4_k_m-142acae"
    prompt_version: Literal["selection-8-3-v2"] = "selection-8-3-v2"
    rules_version: Literal["source-rules-8-3-v2"] = "source-rules-8-3-v2"

class CandidateReview(ContractModel):
    candidate_id: OpaqueId
    decision: Literal["accept", "edit", "omit"]

class InterpretationRequest(ContractModel):
    contract_version: Literal["interpretation-v1"]
    operation: Literal["request_interpretation", "get_interpretation", "discard_interpretation", "apply_interpretation"]
    request_id: OpaqueId
    session_id: OpaqueId
    client_screen: ScreenCode
    expected_state_code: StateCode | None = None
    expected_versions: ExpectedVersions | None = None
    expected_generation: int = Field(strict=True, ge=0)
    target: Target | None = None
    raw_text: str | None = Field(default=None, strict=True, min_length=1, max_length=1000)
    draft_id: OpaqueId | None = None
    source_revision: OpaqueId | None = None
    reviews: list[CandidateReview] = Field(default_factory=list, max_length=32)
    confirmed_payload: dict[str, object] | None = None
    # These answers must be explicit on apply, rather than inherited payload defaults.
    safety_concern: Literal["clear", "observed", "unknown"] | None = None
    immediate_risk_concern: StrictBool | None = None

    @model_validator(mode="after")
    def operation_fields(self):
        if self.operation == "request_interpretation":
            if self.target is None or self.raw_text is None or not self.raw_text.strip():
                raise ValueError("source and target required")
        elif self.raw_text is not None or self.target is not None:
            raise ValueError("source belongs to request_interpretation")
        if self.operation in {"discard_interpretation", "apply_interpretation"}:
            if self.draft_id is None or self.source_revision is None:
                raise ValueError("current draft reference required")
        if self.operation == "apply_interpretation":
            if self.confirmed_payload is None or self.safety_concern is None or self.immediate_risk_concern is None:
                raise ValueError("explicit review, payload and safety required")
        elif self.confirmed_payload is not None or self.reviews or (self.operation != "request_interpretation" and (self.safety_concern is not None or self.immediate_risk_concern is not None)):
            raise ValueError("review belongs to apply_interpretation")
        return self

class InterpretationResponse(ContractModel):
    contract_version: Literal["interpretation-v1"] = "interpretation-v1"
    request_id: OpaqueId | None = None
    generation: int | None = None
    status: Literal["pending", "review_ready", "unavailable", "discarded", "stale", "applied", "blocked", "empty"]
    draft: InterpretationDraft | None = None
    error_code: NonEmptyStr | None = None
    business_result: ResponseEnvelope | None = None
    review_origins: dict[str, Literal["user_accept", "user_edit", "user_omit"]] | None = None
    resolution_refs: dict[str, Literal["answered", "unknown", "unavailable", "conflicting"]] | None = None
    replayed: StrictBool = False
