"""Strict operation payloads kept separate from the common wire envelope."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from maintenance_platform.contracts.base import ContractModel, NonEmptyStr, OpaqueId
from maintenance_platform.contracts.enums import (
    EntryMode,
    FlowCode,
    KnowledgeCategory,
    OperationCode,
    StateCode,
)
from maintenance_platform.rules.policy import SafetyConcern
from maintenance_platform.rules.session import FieldResolution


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
    safety_concern: SafetyConcern = SafetyConcern.CLEAR
    immediate_risk_concern: bool = False
    attachment_field_keys: list[NonEmptyStr] = Field(default_factory=list)


class FieldStatePayload(ContractModel):
    field_key: NonEmptyStr
    resolution: FieldResolution


class SituationUpdatePayload(ContractModel):
    field_states: list[FieldStatePayload] = Field(min_length=1)
    policy: PolicyInputPayload = Field(default_factory=PolicyInputPayload)

    @model_validator(mode="after")
    def reject_duplicate_fields(self) -> SituationUpdatePayload:
        keys = [item.field_key for item in self.field_states]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate field_key")
        return self


class SummaryPayload(ContractModel):
    intake_id: OpaqueId
    observed_refs: list[OpaqueId] = Field(default_factory=list)
    received_refs: list[OpaqueId] = Field(default_factory=list)
    estimated_refs: list[OpaqueId] = Field(default_factory=list)
    unknown_refs: list[NonEmptyStr] = Field(default_factory=list)
    conflict_groups: list[OpaqueId] = Field(default_factory=list)
    reporting_status_ref: OpaqueId
    performed_action_refs: list[OpaqueId] = Field(default_factory=list)


class KnowledgeSearchPayload(ContractModel):
    entry_mode: EntryMode
    knowledge_category: KnowledgeCategory
    equipment_scope: Literal["sea_water_cooling_strainer"]
    phenomenon_codes: list[NonEmptyStr] = Field(default_factory=list)
    context_codes: list[NonEmptyStr] = Field(default_factory=list)
    query_terms: list[NonEmptyStr] = Field(default_factory=list)
    question_text: NonEmptyStr | None = None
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
    limitation_acknowledged: bool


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
