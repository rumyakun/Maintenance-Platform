"""Strict operation payloads kept separate from the common wire envelope."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, StrictBool, field_validator, model_validator

from maintenance_platform.contracts.base import ContractModel, NonEmptyStr, OpaqueId
from maintenance_platform.contracts.domain import EquipmentContext, ObservationItem, ObservationValue, TimeExpression
from maintenance_platform.contracts.enums import (
    EntryMode,
    FlowCode,
    KnowledgeCategory,
    OperationCode,
    StateCode,
    ValueKind,
    QualityState,
    Trend,
)
from maintenance_platform.rules.policy import SafetyConcern
from maintenance_platform.rules.session import FieldResolution, REQUIRED_SITUATION_FIELDS


class EmptyPayload(ContractModel):
    pass


class StartPayload(ContractModel):
    initial_flow: FlowCode = FlowCode.SITUATION


class ChooseFlowPayload(ContractModel):
    flow: FlowCode


class PolicyTextPayload(ContractModel):
    field_key: NonEmptyStr
    value: str = Field(strict=True, min_length=1)


class PolicyInputPayload(ContractModel):
    text_fields: list[PolicyTextPayload] = Field(default_factory=list)
    safety_concern: SafetyConcern = SafetyConcern.UNKNOWN
    immediate_risk_concern: StrictBool = False
    attachment_field_keys: list[NonEmptyStr] = Field(default_factory=list)


class FieldStatePayload(ContractModel):
    field_key: NonEmptyStr
    resolution: FieldResolution
    value_kind: ValueKind = ValueKind.TEXT
    value: ObservationValue | None = None
    unit: NonEmptyStr | None = None
    measurement_point: NonEmptyStr | None = None
    observed_time: TimeExpression | None = None
    trend: Trend | None = None
    quality_state: Literal["observed", "received", "estimated"] = "observed"
    question_id: OpaqueId | None = None

    @field_validator("field_key")
    @classmethod
    def known_field(cls, value: str) -> str:
        if value not in REQUIRED_SITUATION_FIELDS:
            raise ValueError("unknown situation field")
        return value

    @model_validator(mode="after")
    def validate_value(self) -> FieldStatePayload:
        quality = self.observation_quality()
        ObservationItem(
            observation_id="validation", field_key=self.field_key,
            value_kind=self.value_kind, value=self.value, unit=self.unit,
            measurement_point=self.measurement_point, observed_time=self.observed_time,
            trend=self.trend, quality_state=quality, origin_type="narrative",
            origin_ref="validation",
            conflict_group_id="validation" if quality == QualityState.CONFLICTING else None,
        )
        if self.resolution == FieldResolution.MISSING:
            raise ValueError("omit missing fields instead of submitting an answer")
        if self.value_kind == ValueKind.NUMBER and self.value is not None and self.observed_time is None:
            raise ValueError("numeric observations require time context")
        return self

    def observation_quality(self) -> QualityState:
        if self.resolution in {FieldResolution.UNKNOWN, FieldResolution.UNAVAILABLE, FieldResolution.MISSING}:
            return QualityState.UNKNOWN
        if self.resolution == FieldResolution.CONFLICTING:
            return QualityState.CONFLICTING
        return QualityState(self.quality_state)


class IntakePayload(ContractModel):
    original_narrative: str = Field(strict=True, min_length=1)

    @field_validator("original_narrative")
    @classmethod
    def narrative_not_blank(cls, value):
        if not value.strip():
            raise ValueError("narrative cannot be blank")
        return value
    observer_role: NonEmptyStr
    equipment_context: EquipmentContext
    observation_time: TimeExpression


class SituationUpdatePayload(ContractModel):
    intake: IntakePayload | None = None
    field_states: list[FieldStatePayload] = Field(default_factory=list)
    policy: PolicyInputPayload = Field(default_factory=PolicyInputPayload)

    @model_validator(mode="after")
    def reject_duplicate_fields(self) -> SituationUpdatePayload:
        if self.intake is None and not self.field_states:
            raise ValueError("intake or observations required")
        keys = [item.field_key for item in self.field_states]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate field_key")
        return self


class SummaryPayload(ContractModel):
    intake_id: OpaqueId


class KnowledgeSearchPayload(ContractModel):
    entry_mode: EntryMode
    knowledge_category: KnowledgeCategory
    equipment_scope: Literal["sea_water_cooling_strainer"]
    phenomenon_codes: list[NonEmptyStr] = Field(default_factory=list)
    context_codes: list[NonEmptyStr] = Field(default_factory=list)
    query_terms: list[NonEmptyStr] = Field(default_factory=list)
    question_text: str | None = Field(default=None, strict=True, min_length=1)

    @field_validator("question_text")
    @classmethod
    def question_not_blank(cls, value):
        if value is not None and not value.strip():
            raise ValueError("question cannot be blank")
        return value
    context_observation_refs: list[OpaqueId] = Field(default_factory=list)
    excluded_context_codes: list[NonEmptyStr] = Field(default_factory=list)
    policy: PolicyInputPayload = Field(default_factory=PolicyInputPayload)

    @model_validator(mode="after")
    def validate_entry_mode(self) -> KnowledgeSearchPayload:
        if self.entry_mode == EntryMode.DIRECT and self.question_text is None:
            raise ValueError("direct search requires question_text")
        return self


class EvidenceOpenPayload(ContractModel):
    match_id: OpaqueId


class EvidenceSelectPayload(ContractModel):
    match_id: OpaqueId
    limitation_acknowledged: StrictBool


class EvidenceRemovePayload(ContractModel):
    selection_id: OpaqueId


class RestartPayload(ContractModel):
    target_state: Literal[StateCode.N_01, StateCode.N_02] = StateCode.N_01


_PAYLOAD_MODELS: dict[OperationCode, type[ContractModel]] = {
    OperationCode.START_SESSION: StartPayload,
    OperationCode.CHOOSE_FLOW: ChooseFlowPayload,
    OperationCode.SUBMIT_SITUATION: SituationUpdatePayload,
    OperationCode.ANSWER_FOLLOWUP: SituationUpdatePayload,
    OperationCode.PREPARE_SUMMARY: SummaryPayload,
    OperationCode.CONFIRM_SUMMARY: EmptyPayload,
    OperationCode.REVISE_SITUATION: EmptyPayload,
    OperationCode.SEARCH_KNOWLEDGE: KnowledgeSearchPayload,
    OperationCode.OPEN_EVIDENCE: EvidenceOpenPayload,
    OperationCode.SELECT_EVIDENCE: EvidenceSelectPayload,
    OperationCode.REMOVE_EVIDENCE: EvidenceRemovePayload,
    OperationCode.BUILD_REPORT_DRAFT: EmptyPayload,
    OperationCode.ACKNOWLEDGE_DRAFT_REVIEW: EmptyPayload,
    OperationCode.ACKNOWLEDGE_POLICY_NOTICE: EmptyPayload,
    OperationCode.RESTART_AFTER_HOLD: RestartPayload,
    OperationCode.SYNC_SESSION_STATE: EmptyPayload,
    OperationCode.END_SESSION: EmptyPayload,
}


def parse_operation_payload(
    operation: OperationCode,
    payload: dict[str, object] | None,
) -> ContractModel:
    return _PAYLOAD_MODELS[operation].model_validate(payload or {})


def operation_payload_model(operation: OperationCode) -> type[ContractModel]:
    return _PAYLOAD_MODELS[operation]
