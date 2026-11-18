"""Report-v1 contracts, independent of the legacy v1 wire representation."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, StrictBool, StrictFloat, StrictInt, model_validator

from .base import ContractModel, NonEmptyStr, OpaqueId, PositiveVersion
from .domain import SessionContext, TimeExpression
from .enums import StateCode


Resolution = Literal["missing", "answered", "unknown", "unavailable", "conflicting"]
InformationQuality = Literal["observed", "received", "estimated"]
FactField = Literal[
    "description", "phenomenon", "onset_time", "trend", "operating_context",
    "recent_change", "environment", "measurement", "alarm", "reporting",
    "performed_action", "related_observation", "impact_scope", "unknown_items",
]
ReportOperation = Literal[
    "start_session", "update_report", "prepare_summary", "confirm_summary",
    "build_report_draft", "acknowledge_draft_review", "sync_session_state",
    "restart_after_hold", "end_session",
    "search_materials", "select_material", "remove_material",
    "request_search_assistance", "discard_search_assistance", "apply_search_assistance",
    "analyze_report_intake", "review_report_materials",
    "begin_guided_report", "answer_guided_report", "compose_guided_draft", "update_guided_author", "lookup_materials",
]


class TextAnswer(ContractModel):
    resolution: Resolution = "missing"
    value: NonEmptyStr | None = None

    @model_validator(mode="after")
    def check_value(self) -> TextAnswer:
        if (self.resolution in {"answered", "conflicting"}) != (self.value is not None):
            raise ValueError("answer state and value must agree")
        return self


class TimeAnswer(ContractModel):
    resolution: Resolution = "missing"
    value: TimeExpression | None = None

    @model_validator(mode="after")
    def check_value(self) -> TimeAnswer:
        if (self.resolution in {"answered", "conflicting"}) != (self.value is not None):
            raise ValueError("answer state and time must agree")
        if self.value is not None and self.value.time_kind == "unknown":
            raise ValueError("use an explicit unknown answer instead of a time value")
        return self


class AlarmAnswer(TextAnswer):
    value: Literal["present", "none"] | None = None


class ReportingAnswer(TextAnswer):
    value: Literal["reported", "not_reported"] | None = None


class ActionAnswer(TextAnswer):
    value: Literal["performed", "none"] | None = None


class MeasurementAnswer(TextAnswer):
    value: Literal["recorded", "none"] | None = None


class ApprovalAnswer(TextAnswer):
    value: Literal["approved", "not_approved"] | None = None


class OperatingAnswer(TextAnswer):
    value: Literal["running", "stopped", "standby"] | None = None


class ReportEquipmentContext(ContractModel):
    system_scope: Literal["sea_water_cooling"]
    equipment_type: Literal["strainer"]
    functional_label: NonEmptyStr
    functional_location: NonEmptyStr | None = None
    operating_state: OperatingAnswer = Field(default_factory=OperatingAnswer)


class SourceSpan(ContractModel):
    start: int = Field(strict=True, ge=0)
    end: int = Field(strict=True, gt=0)

    @model_validator(mode="after")
    def check_order(self) -> SourceSpan:
        if self.end <= self.start:
            raise ValueError("source span must be nonempty")
        return self


class ReceivedContext(ContractModel):
    role: TextAnswer = Field(default_factory=TextAnswer)
    time: TimeAnswer = Field(default_factory=TimeAnswer)


class MeasurementContext(ContractModel):
    numeric_value: StrictInt | StrictFloat | None = None
    unit: TextAnswer = Field(default_factory=TextAnswer)
    measurement_point: TextAnswer = Field(default_factory=TextAnswer)
    instrument_source: TextAnswer = Field(default_factory=TextAnswer)
    time: TimeAnswer = Field(default_factory=TimeAnswer)

    @model_validator(mode="after")
    def check_numeric_context(self) -> MeasurementContext:
        if self.numeric_value is not None and (
            self.unit.resolution != "answered"
            or self.measurement_point.resolution != "answered"
            or self.time.resolution not in {"answered", "unknown", "unavailable"}
        ):
            raise ValueError("incomplete measurements must remain descriptions")
        return self


class ReportingContext(ContractModel):
    target_role: TextAnswer = Field(default_factory=TextAnswer)
    time: TimeAnswer = Field(default_factory=TimeAnswer)


class ActionContext(ContractModel):
    time: TimeAnswer = Field(default_factory=TimeAnswer)
    observed_result: TextAnswer = Field(default_factory=TextAnswer)
    approval: ApprovalAnswer = Field(default_factory=ApprovalAnswer)


class ComparisonContext(ContractModel):
    baseline: TextAnswer = Field(default_factory=TextAnswer)
    time: TimeAnswer = Field(default_factory=TimeAnswer)


class FactEntry(ContractModel):
    entry_id: OpaqueId
    field_key: FactField
    content: TextAnswer = Field(default_factory=TextAnswer)
    quality_state: InformationQuality | None = None
    # A user-confirmed context identity; no semantic conflict inference from prose.
    context_key: NonEmptyStr | None = None
    source_span: SourceSpan | None = None
    occurrence_time: TimeAnswer = Field(default_factory=TimeAnswer)
    received: ReceivedContext | None = None
    measurement: MeasurementContext | None = None
    reporting: ReportingContext | None = None
    performed_action: ActionContext | None = None
    comparison: ComparisonContext | None = None

    @model_validator(mode="after")
    def check_context(self) -> FactEntry:
        has_content = self.content.resolution in {"answered", "conflicting"}
        if has_content != (self.quality_state is not None):
            raise ValueError("known facts require explicit information quality")
        contexts = (self.received, self.measurement, self.reporting, self.performed_action, self.comparison)
        event_context = self.field_key in {"alarm", "reporting", "performed_action"}
        if not has_content and not event_context and (any(c is not None for c in contexts) or self.occurrence_time.resolution != "missing"):
            raise ValueError("an unknown fact cannot carry known context")
        if self.received is not None and self.quality_state != "received":
            raise ValueError("received context belongs to received facts")
        for field, context in (("measurement", self.measurement), ("reporting", self.reporting),
                               ("performed_action", self.performed_action)):
            if context is not None and self.field_key != field:
                raise ValueError("context must match the fact field")
        return self


class SafetyAnswers(ContractModel):
    # Required direct answers: neither has a default.
    safety_concern: Literal["clear", "observed", "unknown"]
    immediate_risk_concern: StrictBool


SearchCategory = Literal["fault_knowledge", "maintenance_knowledge"]


class SearchConditions(ContractModel):
    question: str = Field(strict=True, min_length=1, max_length=1000)
    category: SearchCategory
    terms: list[NonEmptyStr] = Field(min_length=1, max_length=6)
    safety: SafetyAnswers

    @model_validator(mode="after")
    def check_terms(self):
        if not self.question.strip() or len(set(self.terms)) != len(self.terms):
            raise ValueError("explicit question and unique terms required")
        return self


class AssistanceInput(ContractModel):
    question: str = Field(strict=True, min_length=1, max_length=1000)
    safety: SafetyAnswers

    @model_validator(mode="after")
    def check_question(self):
        if not self.question.strip():
            raise ValueError("question cannot be blank")
        return self


class SearchCandidate(ContractModel):
    candidate_id: OpaqueId
    field: Literal["category", "search_term"]
    value: NonEmptyStr
    start: int = Field(strict=True, ge=0)
    end: int = Field(strict=True, gt=0)
    quote: str = Field(strict=True, min_length=1)


class CandidateReview(ContractModel):
    candidate_id: OpaqueId
    decision: Literal["accept", "edit", "omit"]
    value: NonEmptyStr | None = None

    @model_validator(mode="after")
    def check_edit(self):
        if (self.decision == "edit") != (self.value is not None):
            raise ValueError("only edited candidates carry an explicit value")
        return self


class SearchAssistance(ContractModel):
    assistance_id: OpaqueId
    status: Literal["pending", "review_ready", "unavailable"]
    question: str | None = None
    candidates: list[SearchCandidate] = Field(default_factory=list)
    error_code: NonEmptyStr | None = None


class ReportMaterial(ContractModel):
    match_id: OpaqueId
    knowledge_id: OpaqueId
    knowledge_version: PositiveVersion
    title: NonEmptyStr
    summary_text: NonEmptyStr
    material_kind: Literal["synthetic_validation"] = "synthetic_validation"
    review_state: Literal["synthetic_only"] = "synthetic_only"
    source_status: Literal["not_applicable"] = "not_applicable"
    applicability_conditions: list[NonEmptyStr]
    limitations: list[NonEmptyStr] = Field(min_length=1)


class PublicReferenceSource(ContractModel):
    reference_id: OpaqueId
    reference_version: PositiveVersion = 1
    title: NonEmptyStr
    publisher_document: NonEmptyStr
    source_kind: Literal["safety_digest", "accident_report", "manufacturer_description"]
    locator: NonEmptyStr
    summary: NonEmptyStr
    limitation: NonEmptyStr
    url: NonEmptyStr
    link_label: NonEmptyStr = "공식 원문 열기"
    link_hint: NonEmptyStr | None = None
    attribution: NonEmptyStr | None = None


class PublicReferenceCard(ContractModel):
    match_id: OpaqueId
    source: PublicReferenceSource
    review_state: Literal["expert_review_pending"] = "expert_review_pending"
    matches_query: StrictBool


GuidedQuestion = Literal["operating_state", "observation_time", "observed_change", "persistence", "temperature_values"]


class GuidedReport(ContractModel):
    stage: Literal["intake", "analyzing", "question", "finding", "candidates", "draft"] = "intake"
    observation: NonEmptyStr | None = None
    question: GuidedQuestion | None = None
    questions: list[GuidedQuestion] = Field(default_factory=list, max_length=5)
    excerpts: list[NonEmptyStr] = Field(default_factory=list, max_length=8)
    analysis_status: Literal["pending", "complete", "unavailable"] = "pending"
    answer: NonEmptyStr | None = None
    catalog_version: NonEmptyStr | None = None
    cards: list[ReportMaterial] = Field(default_factory=list)
    public_references: list[PublicReferenceCard] | None = None
    model_used: StrictBool = False
    author_role: NonEmptyStr | None = None


class MaterialLookup(ContractModel):
    query: NonEmptyStr | None = None
    catalog_version: NonEmptyStr
    cards: list[ReportMaterial]
    public_references: list[PublicReferenceCard] | None = None


class MaterialSearch(ContractModel):
    query_id: OpaqueId
    catalog_version: NonEmptyStr
    conditions: SearchConditions | None = None
    summary_id: OpaqueId | None = None
    summary_version: PositiveVersion | None = None
    cards: list[ReportMaterial] = Field(default_factory=list)


class IntakeExcerpt(ContractModel):
    field: Literal["observer_role", "observation_time", "phenomenon", "onset_time", "trend",
                   "operating_context", "recent_change", "operating_state", "alarm_status",
                   "reporting_status", "action_status"]
    quote: NonEmptyStr


class ReportIntakeAnalysis(ContractModel):
    status: Literal["pending", "review_ready", "unavailable"]
    source: str | None = None
    excerpts: list[IntakeExcerpt] = Field(default_factory=list)
    reference_time: datetime | None = None


class MaterialDecision(ContractModel):
    match_id: OpaqueId
    decision: Literal["accept", "omit"]
    limitation_acknowledged: Literal[True] | None = None

    @model_validator(mode="after")
    def check_acknowledgement(self):
        if (self.decision == "accept") != (self.limitation_acknowledged is True):
            raise ValueError("acceptance requires acknowledging the material limitations")
        return self


class MaterialSelection(ContractModel):
    selection_id: OpaqueId
    match_id: OpaqueId
    knowledge_version: PositiveVersion
    summary_id: OpaqueId
    summary_version: PositiveVersion
    limitation_acknowledged: Literal[True]


class ReportRecord(ContractModel):
    observer_role: NonEmptyStr
    equipment_context: ReportEquipmentContext
    original_description: str = Field(strict=True, min_length=1)
    observation_time: TimeAnswer = Field(default_factory=TimeAnswer)
    safety: SafetyAnswers
    memo: str | None = Field(default=None, strict=True, min_length=1)
    measurement_status: MeasurementAnswer = Field(default_factory=MeasurementAnswer)
    alarm_status: AlarmAnswer = Field(default_factory=AlarmAnswer)
    reporting_status: ReportingAnswer = Field(default_factory=ReportingAnswer)
    action_status: ActionAnswer = Field(default_factory=ActionAnswer)
    entries: list[FactEntry] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def check_references(self) -> ReportRecord:
        if not self.original_description.strip() or (self.memo is not None and not self.memo.strip()):
            raise ValueError("description and optional memo cannot be blank")
        if not self.equipment_context.functional_label:
            raise ValueError("generalized equipment label is required")
        if len({e.entry_id for e in self.entries}) != len(self.entries):
            raise ValueError("duplicate entry identity")
        descriptions = [e for e in self.entries if e.field_key == "description"]
        if not descriptions or any(e.content.resolution not in {"answered", "conflicting"} or e.source_span is None for e in descriptions):
            raise ValueError("description facts require explicit quality and source spans")
        for entry in self.entries:
            if entry.source_span is not None and entry.source_span.end > len(self.original_description):
                raise ValueError("source span is outside the original description")
        for field, status, present_value in (
            ("measurement", self.measurement_status, "recorded"),
            ("alarm", self.alarm_status, "present"),
            ("reporting", self.reporting_status, "reported"),
            ("performed_action", self.action_status, "performed"),
        ):
            known = any(e.field_key == field and e.content.resolution in {"answered", "conflicting"} for e in self.entries)
            present = any(e.field_key == field for e in self.entries)
            if present and status.resolution == "answered" and status.value != present_value:
                raise ValueError("occurrence status contradicts recorded content")
            if known and status.resolution in {"unknown", "unavailable"}:
                raise ValueError("unknown occurrence cannot carry a known event")
            if present and status.resolution in {"unknown", "unavailable"} and any(
                e.field_key == field and (
                    e.reporting is not None or e.performed_action is not None
                    or e.occurrence_time.resolution != "missing"
                ) for e in self.entries
            ):
                raise ValueError("unknown occurrence cannot carry event details")
        return self


class ReportIssue(ContractModel):
    field_path: NonEmptyStr
    code: Literal["required", "conflicting", "format_invalid", "prohibited"]


class ReportSummary(ContractModel):
    summary_id: OpaqueId
    summary_version: PositiveVersion
    record_version: PositiveVersion
    entry_refs: list[OpaqueId]
    confirmed: StrictBool = False


class ReportSection(ContractModel):
    section_id: Literal["RP-01", "RP-02", "RP-03", "RP-04", "RP-05", "RP-06",
                        "RP-07", "RP-08", "RP-09", "RP-10", "RP-11", "RP-12"]
    title: NonEmptyStr
    field_refs: list[NonEmptyStr] = Field(default_factory=list)
    entry_refs: list[OpaqueId] = Field(default_factory=list)
    empty_message_key: NonEmptyStr | None = None
    selection_refs: list[OpaqueId] | None = None


class ReportDocument(ContractModel):
    draft_id: OpaqueId
    draft_version: PositiveVersion
    record_version: PositiveVersion
    summary_id: OpaqueId
    summary_version: PositiveVersion
    sections: list[ReportSection]


class DraftReview(ContractModel):
    draft_id: OpaqueId
    draft_version: PositiveVersion


class ReportSnapshot(ContractModel):
    record: ReportRecord | None = None
    record_version: int = Field(default=0, strict=True, ge=0)
    issues: list[ReportIssue] = Field(default_factory=list)
    summary: ReportSummary | None = None
    draft: ReportDocument | None = None
    review: DraftReview | None = None
    evidence_selection_refs: list[OpaqueId] = Field(default_factory=list)
    search: MaterialSearch | None = None
    selections: list[MaterialSelection] | None = None
    assistance: SearchAssistance | None = None
    browse: Literal[True] | None = None
    intake: ReportIntakeAnalysis | None = None
    material_review_pending: Literal[True] | None = None
    guided: GuidedReport | None = None
    lookup: MaterialLookup | None = None


class ReportRequest(ContractModel):
    contract_version: Literal["report-v1"]
    operation: ReportOperation
    request_id: OpaqueId
    session_id: OpaqueId | None = None
    expected_version: int | None = Field(default=None, strict=True, ge=0)
    record: ReportRecord | None = None
    handoff_requested: Literal[True] | None = None
    mode: Literal["browse", "guided"] | None = None
    search: SearchConditions | None = None
    assistance_input: AssistanceInput | None = None
    assistance_id: OpaqueId | None = None
    reviews: list[CandidateReview] | None = Field(default=None, max_length=16)
    match_id: OpaqueId | None = None
    limitation_acknowledged: StrictBool | None = None
    selection_id: OpaqueId | None = None
    narrative: str | None = Field(default=None, strict=True, min_length=1, max_length=1000)
    intake_safety: SafetyAnswers | None = None
    material_decisions: list[MaterialDecision] | None = Field(default=None, max_length=16)
    lookup_query: str | None = Field(default=None, strict=True, min_length=1, max_length=1000)
    author_role: str | None = Field(default=None, strict=True, max_length=80)

    @model_validator(mode="after")
    def check_shape(self) -> ReportRequest:
        if self.operation == "start_session":
            if self.session_id is not None or self.expected_version is not None:
                raise ValueError("start must not reference an earlier session")
        elif self.session_id is None:
            raise ValueError("session identity required")
        elif self.operation != "sync_session_state" and self.expected_version is None:
            raise ValueError("current version required")
        if (self.operation == "update_report") != (self.record is not None):
            raise ValueError("record is only accepted for update_report")
        if self.handoff_requested is not None and self.operation not in {
            "update_report", "analyze_report_intake", "begin_guided_report", "answer_guided_report",
        }:
            raise ValueError("handoff is only accepted with a situation input")
        fields = {
            "search": {"search_materials", "apply_search_assistance"},
            "assistance_input": {"request_search_assistance"},
            "assistance_id": {"apply_search_assistance"}, "reviews": {"apply_search_assistance"},
            "match_id": {"select_material"}, "limitation_acknowledged": {"select_material"},
            "selection_id": {"remove_material"},
            "material_decisions": {"review_report_materials", "compose_guided_draft"},
            "lookup_query": {"lookup_materials"}, "author_role": {"update_guided_author"},
        }
        for name, operations in fields.items():
            if (self.operation in operations) != (getattr(self, name) is not None):
                raise ValueError("operation payload mismatch")
        if self.mode is not None and self.operation != "start_session":
            raise ValueError("mode is fixed at session start")
        required_narrative = {"analyze_report_intake", "begin_guided_report"}
        if self.operation != "answer_guided_report" and (self.operation in required_narrative) != (self.narrative is not None):
            raise ValueError("operation narrative mismatch")
        if any(value is not None and not value.strip() for value in (self.narrative, self.lookup_query)):
            raise ValueError("narrative cannot be blank")
        if self.intake_safety is not None and self.operation != "analyze_report_intake":
            raise ValueError("direct intake safety answers belong to intake analysis")
        return self


class ReportResponse(ContractModel):
    contract_version: Literal["report-v1"] = "report-v1"
    request_id: OpaqueId | None = None
    outcome: Literal["completed", "needs_input", "blocked", "conflict", "failed", "ended"]
    state_code: StateCode | None = None
    session: SessionContext | None = None
    version: int | None = Field(default=None, strict=True, ge=0)
    allowed_operations: list[ReportOperation] = Field(default_factory=list)
    snapshot: ReportSnapshot | None = None
    handoff_allowed: Literal[True] | None = None
    error_code: NonEmptyStr | None = None
    field_issues: list[ReportIssue] = Field(default_factory=list)
    input_disposition: Literal["accepted", "not_committed", "discarded", "not_received"] = "not_committed"
    replayed: StrictBool = False
