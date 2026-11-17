"""Common request, response, and sanitized error envelopes."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, StrictBool, model_validator

from .base import ContractModel, NonEmptyStr, OpaqueId, PositiveVersion, VersionRef
from .domain import (
    PolicyDecision, SessionContext, SituationIntake, ObservationItem,
    FollowupExchange, SituationSummary, KnowledgeQuery, EvidenceMatch,
    EvidenceSelection, ReportDraft,
)
from .enums import (
    AllowedAction,
    ErrorCategory,
    ErrorCode,
    InputDisposition,
    OperationCode,
    Outcome,
    RetryMode,
    ScreenCode,
    StateCode,
)


class ExpectedVersions(ContractModel):
    summary_version: PositiveVersion | None = None
    knowledge_version: PositiveVersion | None = None
    selection_version: PositiveVersion | None = None
    draft_version: PositiveVersion | None = None
    policy_version: VersionRef | None = None
    catalog_version: VersionRef | None = None


class RequestEnvelope(ContractModel):
    contract_version: VersionRef
    operation: OperationCode
    request_id: OpaqueId
    session_id: OpaqueId | None = None
    expected_state_code: StateCode | None = None
    expected_versions: ExpectedVersions | None = None
    client_screen: ScreenCode
    payload: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_session_presence(self) -> RequestEnvelope:
        if self.operation == OperationCode.START_SESSION:
            if self.session_id is not None:
                raise ValueError("start_session cannot carry a session_id")
        elif self.session_id is None:
            raise ValueError("session_id is required after session start")
        return self


class FieldIssue(ContractModel):
    field_key: NonEmptyStr
    issue_code: NonEmptyStr


class CurrentVersions(ContractModel):
    summary_version: PositiveVersion | None = None
    knowledge_version: PositiveVersion | None = None
    selection_version: PositiveVersion | None = None
    draft_version: PositiveVersion | None = None
    policy_version: VersionRef | None = None
    catalog_version: VersionRef | None = None


class EvidenceCard(EvidenceMatch):
    """Read projection of a current match and its same-version synthetic record."""

    title: NonEmptyStr
    summary_text: NonEmptyStr
    material_kind: Literal['synthetic_validation']
    review_state: Literal['synthetic_only']
    limitations: list[NonEmptyStr] = Field(min_length=1)
    source_access_applicable: Literal[False]


class SessionSnapshot(ContractModel):
    """Only current active-session objects, without request cache/history."""

    intake: SituationIntake | None
    observations: list[ObservationItem]
    current_observation_ids: dict[str, OpaqueId]
    followups: list[FollowupExchange]
    summary: SituationSummary | None
    knowledge_query: KnowledgeQuery | None
    matches: list[EvidenceCard]
    selections: list[EvidenceSelection]
    report_draft: ReportDraft | None


class ErrorDetail(ContractModel):
    code: ErrorCode
    category: ErrorCategory
    message_key: NonEmptyStr
    retryable: StrictBool
    retry_mode: RetryMode
    field_issues: list[FieldIssue] | None = None
    current_versions: CurrentVersions | None = None
    recovery_actions: list[AllowedAction]


class ObjectEffect(ContractModel):
    effect: NonEmptyStr
    object_type: NonEmptyStr
    object_id: OpaqueId
    object_version: PositiveVersion | None = None


class ResponseEnvelope(ContractModel):
    contract_version: VersionRef
    request_id: OpaqueId | None = None
    outcome: Outcome
    state_code: StateCode | None = None
    current_screen: ScreenCode | None = None
    allowed_actions: list[AllowedAction]
    policy_decision: PolicyDecision | None = None
    session: SessionContext | None = None
    data: dict[str, Any] | None = None
    effects: list[ObjectEffect]
    input_disposition: InputDisposition
    error: ErrorDetail | None = None
    replayed: StrictBool

    @model_validator(mode="after")
    def validate_error_presence(self) -> ResponseEnvelope:
        if self.outcome in {Outcome.FAILED, Outcome.CONFLICT} and self.error is None:
            raise ValueError("failed or conflict outcomes require an error")
        return self
