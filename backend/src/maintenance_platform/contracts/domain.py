"""The 15 approved phase-3 domain contracts."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from pydantic import Field, HttpUrl, StrictBool, StrictFloat, StrictInt, field_validator, model_validator

from .base import (
    ContractModel,
    NonEmptyStr,
    OpaqueId,
    PositiveOrder,
    PositiveVersion,
    VersionRef,
)
from .enums import (
    AccessStatus,
    AllowedAction,
    ApplicabilityDisplay,
    ConfirmationState,
    DecisionCode,
    DraftState,
    EntryMode,
    EvidenceType,
    FlowCode,
    KnowledgeCategory,
    MaterialKind,
    OperatingState,
    OriginType,
    QualityState,
    RecordStatus,
    RelevanceLevel,
    ResponseState,
    ReviewResult,
    ReviewState,
    RightsStatus,
    ScreenCode,
    SourceType,
    StateCode,
    TimeKind,
    Trend,
    ValueKind,
)


class TimeExpression(ContractModel):
    time_kind: TimeKind
    timestamp: datetime | None = None
    display_text: NonEmptyStr | None = None
    reference_time: datetime | None = None

    @model_validator(mode="after")
    def validate_time_shape(self) -> TimeExpression:
        if self.time_kind == TimeKind.EXACT and self.timestamp is None:
            raise ValueError("exact time requires timestamp")
        if self.time_kind in {TimeKind.APPROXIMATE, TimeKind.RELATIVE} and not self.display_text:
            raise ValueError("approximate or relative time requires display_text")
        if self.time_kind == TimeKind.RELATIVE and self.reference_time is None:
            raise ValueError("relative time requires reference_time")
        if self.time_kind == TimeKind.UNKNOWN and any(
            value is not None
            for value in (self.timestamp, self.display_text, self.reference_time)
        ):
            raise ValueError("unknown time cannot carry a derived time value")
        return self


class EquipmentContext(ContractModel):
    system_scope: Literal["sea_water_cooling"]
    equipment_type: Literal["strainer"]
    functional_label: NonEmptyStr | None = None
    functional_location: NonEmptyStr | None = None
    operating_state: OperatingState


ObservationValue = NonEmptyStr | StrictInt | StrictFloat | StrictBool | TimeExpression


class ObservationItem(ContractModel):
    observation_id: OpaqueId
    field_key: NonEmptyStr
    value_kind: ValueKind
    value: ObservationValue | None = None
    unit: NonEmptyStr | None = None
    measurement_point: NonEmptyStr | None = None
    observed_time: TimeExpression | None = None
    trend: Trend | None = None
    quality_state: QualityState
    origin_type: OriginType
    origin_ref: OpaqueId
    conflict_group_id: OpaqueId | None = None

    @model_validator(mode="after")
    def validate_observation_shape(self) -> ObservationItem:
        if self.quality_state == QualityState.UNKNOWN:
            if self.value is not None:
                raise ValueError("unknown observations cannot carry a value")
        elif self.value is None:
            raise ValueError("known observations require a value")

        if self.quality_state == QualityState.CONFLICTING and self.conflict_group_id is None:
            raise ValueError("conflicting observations require conflict_group_id")
        if self.quality_state != QualityState.CONFLICTING and self.conflict_group_id is not None:
            raise ValueError("conflict_group_id is only valid for conflicting observations")

        if self.value_kind == ValueKind.NUMBER and self.value is not None:
            if isinstance(self.value, bool) or not isinstance(self.value, (int, float)):
                raise ValueError("number observations require a numeric value")
            if self.unit is None or self.measurement_point is None:
                raise ValueError("numeric observations require unit and measurement_point")
        elif self.value_kind == ValueKind.BOOLEAN and self.value is not None:
            if not isinstance(self.value, bool):
                raise ValueError("boolean observations require a boolean value")
        elif self.value_kind == ValueKind.TIME and self.value is not None:
            if not isinstance(self.value, TimeExpression):
                raise ValueError("time observations require a TimeExpression value")
        elif self.value_kind in {ValueKind.TEXT, ValueKind.CHOICE} and self.value is not None:
            if not isinstance(self.value, str) or not self.value.strip():
                raise ValueError("text and choice observations require non-empty text")
        return self


class SessionContext(ContractModel):
    session_id: OpaqueId
    created_at: datetime
    last_activity_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime
    current_flow: FlowCode
    current_screen: ScreenCode
    state_code: StateCode
    policy_version: VersionRef
    copy_version: VersionRef
    knowledge_catalog_version: VersionRef | None = None

    @model_validator(mode="after")
    def validate_expiry_order(self) -> SessionContext:
        if not self.created_at <= self.last_activity_at <= self.idle_expires_at:
            raise ValueError("session activity and idle expiry timestamps are out of order")
        if self.absolute_expires_at <= self.created_at:
            raise ValueError("absolute expiry must be after session creation")
        if self.idle_expires_at > self.last_activity_at + timedelta(minutes=60):
            raise ValueError("idle expiry cannot exceed 60 minutes from last activity")
        if self.absolute_expires_at > self.created_at + timedelta(hours=24):
            raise ValueError("absolute expiry cannot exceed 24 hours from creation")
        if self.idle_expires_at > self.absolute_expires_at:
            raise ValueError("idle expiry cannot exceed absolute expiry")
        return self


class PolicyDecision(ContractModel):
    decision_id: OpaqueId
    decision_code: DecisionCode
    trigger_codes: list[NonEmptyStr] | None = None
    allowed_actions: list[AllowedAction]
    policy_version: VersionRef
    evaluated_at: datetime

    @model_validator(mode="after")
    def validate_trigger_codes(self) -> PolicyDecision:
        if self.decision_code != DecisionCode.ALLOW and not self.trigger_codes:
            raise ValueError("blocked decisions require generalized trigger codes")
        if self.decision_code == DecisionCode.ALLOW and self.trigger_codes:
            raise ValueError("allow decisions cannot carry trigger codes")
        return self


class SituationIntake(ContractModel):
    intake_id: OpaqueId
    original_narrative: str = Field(strict=True, min_length=1)
    observer_role: NonEmptyStr
    equipment_context: EquipmentContext
    observation_time: TimeExpression
    safety_responses: list[NonEmptyStr]
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def validate_update_time(self) -> SituationIntake:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot precede created_at")
        return self


class FollowupExchange(ContractModel):
    question_id: OpaqueId
    target_field_key: NonEmptyStr
    template_key: NonEmptyStr
    copy_version: VersionRef
    purpose_code: NonEmptyStr
    priority: PositiveOrder
    response_state: ResponseState
    answer_value: NonEmptyStr | StrictInt | StrictFloat | StrictBool | TimeExpression | None = None
    observation_refs: list[OpaqueId] | None = None
    answered_at: datetime | None = None

    @model_validator(mode="after")
    def validate_answer_shape(self) -> FollowupExchange:
        has_answer = self.answer_value is not None
        if self.response_state in {ResponseState.ANSWERED, ResponseState.CONFLICTING}:
            if not has_answer or self.answered_at is None:
                raise ValueError("answered or conflicting responses require answer and timestamp")
        elif has_answer:
            raise ValueError("answer_value is only valid for answered or conflicting responses")
        if self.response_state != ResponseState.PENDING and self.answered_at is None:
            raise ValueError("completed responses require answered_at")
        if self.response_state == ResponseState.PENDING and self.answered_at is not None:
            raise ValueError("pending responses cannot have answered_at")
        return self


class SituationSummary(ContractModel):
    summary_id: OpaqueId
    summary_version: PositiveVersion
    intake_id: OpaqueId
    observed_refs: list[OpaqueId]
    received_refs: list[OpaqueId]
    estimated_refs: list[OpaqueId]
    unknown_refs: list[NonEmptyStr]
    conflict_groups: list[OpaqueId]
    reporting_status_ref: OpaqueId
    performed_action_refs: list[OpaqueId]
    confirmation_state: ConfirmationState
    confirmed_at: datetime | None = None

    @model_validator(mode="after")
    def validate_confirmation(self) -> SituationSummary:
        if self.confirmation_state == ConfirmationState.CONFIRMED:
            if self.confirmed_at is None:
                raise ValueError("confirmed summaries require confirmed_at")
        elif self.confirmed_at is not None:
            raise ValueError("confirmed_at is only valid for confirmed summaries")
        return self


class KnowledgeQuery(ContractModel):
    query_id: OpaqueId
    entry_mode: EntryMode
    question_text: str | None = Field(default=None, strict=True, min_length=1)

    @field_validator("question_text")
    @classmethod
    def question_not_blank(cls, value):
        if value is not None and not value.strip():
            raise ValueError("question cannot be blank")
        return value
    knowledge_category: KnowledgeCategory
    query_terms: list[NonEmptyStr] = Field(default_factory=list)
    summary_id: OpaqueId | None = None
    summary_version: PositiveVersion | None = None
    context_observation_refs: list[OpaqueId] | None = None
    excluded_context_codes: list[NonEmptyStr]
    catalog_version: VersionRef
    created_at: datetime

    @model_validator(mode="after")
    def validate_entry_mode(self) -> KnowledgeQuery:
        if self.entry_mode == EntryMode.DIRECT and self.question_text is None:
            raise ValueError("direct queries require question_text")
        if self.entry_mode == EntryMode.DIRECT and (
            self.summary_id is not None or self.summary_version is not None
        ):
            raise ValueError("direct queries cannot carry summary references")
        if self.entry_mode == EntryMode.FROM_SUMMARY and (
            self.summary_id is None or self.summary_version is None
        ):
            raise ValueError("summary-based queries require summary_id and summary_version")
        return self


class SourceRecord(ContractModel):
    source_id: OpaqueId
    source_type: SourceType
    title: NonEmptyStr
    issuing_body: NonEmptyStr
    document_identifier: NonEmptyStr | None = None
    published_on: date | None = None
    document_version: NonEmptyStr | None = None
    relevant_locations: list[NonEmptyStr]
    public_url: HttpUrl | None = None
    rights_status: RightsStatus
    access_status: AccessStatus
    last_verified_at: datetime | None = None
    record_status: RecordStatus


class KnowledgeRecord(ContractModel):
    knowledge_id: OpaqueId
    record_version: PositiveVersion
    material_kind: MaterialKind
    evidence_type: EvidenceType
    summary_text: NonEmptyStr
    equipment_scope: NonEmptyStr
    phenomenon_scope: list[NonEmptyStr]
    applicability_conditions: list[NonEmptyStr]
    limitations: list[NonEmptyStr]
    source_refs: list[OpaqueId] | None = None
    review_state: ReviewState
    review_refs: list[OpaqueId]
    record_status: RecordStatus

    @model_validator(mode="after")
    def validate_material_kind(self) -> KnowledgeRecord:
        if self.material_kind == MaterialKind.SYNTHETIC_VALIDATION:
            if self.source_refs:
                raise ValueError("synthetic validation records cannot reference real sources")
            if self.review_state != ReviewState.SYNTHETIC_ONLY:
                raise ValueError("synthetic validation records must remain synthetic_only")
            if self.evidence_type != EvidenceType.SYNTHETIC:
                raise ValueError("synthetic validation records must use synthetic evidence type")
        elif not self.source_refs:
            raise ValueError("reviewed source records require at least one source reference")
        elif self.review_state == ReviewState.SYNTHETIC_ONLY or self.evidence_type == EvidenceType.SYNTHETIC:
            raise ValueError("reviewed source records cannot use synthetic-only classification")
        return self


class ReviewRecord(ContractModel):
    review_id: OpaqueId
    knowledge_id: OpaqueId
    reviewer_role_code: NonEmptyStr
    review_result: ReviewResult
    reviewed_at: datetime | None = None
    change_reason_codes: list[NonEmptyStr] | None = None
    resulting_version: PositiveVersion | None = None

    @model_validator(mode="after")
    def validate_review_result(self) -> ReviewRecord:
        if self.review_result == ReviewResult.PENDING:
            if self.reviewed_at is not None or self.resulting_version is not None:
                raise ValueError("pending reviews cannot have completion fields")
        elif self.reviewed_at is None:
            raise ValueError("completed reviews require reviewed_at")
        if self.review_result in {ReviewResult.APPROVED, ReviewResult.CHANGES_REQUIRED}:
            if self.resulting_version is None:
                raise ValueError("approval or changes require a resulting version")
        return self


class EvidenceMatch(ContractModel):
    match_id: OpaqueId
    query_id: OpaqueId
    knowledge_id: OpaqueId
    knowledge_version: PositiveVersion
    relevance_level: RelevanceLevel
    match_reason_codes: list[NonEmptyStr]
    applicability_display: ApplicabilityDisplay
    limitation_refs: list[NonEmptyStr]
    display_order: PositiveOrder
    created_at: datetime


class EvidenceSelection(ContractModel):
    selection_id: OpaqueId
    match_id: OpaqueId
    summary_id: OpaqueId
    summary_version: PositiveVersion
    selected_at: datetime
    limitation_acknowledged: StrictBool


RenderedSections = Annotated[dict[NonEmptyStr, NonEmptyStr], Field(min_length=1)]


class ReportDraft(ContractModel):
    draft_id: OpaqueId
    draft_version: PositiveVersion
    summary_id: OpaqueId
    summary_version: PositiveVersion
    observation_refs: list[OpaqueId]
    unknown_refs: list[NonEmptyStr]
    evidence_selection_refs: list[OpaqueId] | None = None
    performed_action_refs: list[OpaqueId]
    rendered_sections: RenderedSections
    draft_state: DraftState
    generated_at: datetime
