"""Pure R-02 situation progress, transition, version, and retry rules.

The functions in this module return immutable plans.  They do not allocate IDs,
read a clock, mutate a session store, or retain submitted field values.  The
phase 5-5 application boundary will apply accepted plans atomically.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from maintenance_platform.contracts.enums import (
    AllowedAction,
    ConfirmationState,
    ErrorCode,
    InputDisposition,
    OperationCode,
    Outcome,
    StateCode,
)


REQUIRED_SITUATION_FIELDS = (
    "observation_time",
    "observer_role",
    "system_scope",
    "equipment_context",
    "operating_state",
    "original_narrative",
    "phenomenon",
    "onset_time",
    "trend",
    "measurement_context",
    "alarm_state",
    "impact_scope",
    "operating_context",
    "recent_change",
    "safety_status",
    "reporting_status",
    "performed_actions",
    "unknown_items",
)


class FieldResolution(StrEnum):
    ANSWERED = "answered"
    UNKNOWN = "unknown"
    UNAVAILABLE = "unavailable"
    CONFLICTING = "conflicting"
    MISSING = "missing"


class DerivedObjectKind(StrEnum):
    SUMMARY = "situation_summary"
    KNOWLEDGE_QUERY = "knowledge_query"
    EVIDENCE_MATCH = "evidence_match"
    EVIDENCE_SELECTION = "evidence_selection"
    REPORT_DRAFT = "report_draft"


class InvalidationDisposition(StrEnum):
    INVALIDATED = "invalidated"
    REVIEW_REQUIRED = "review_required"


class IdempotencyAction(StrEnum):
    PROCEED = "proceed"
    REPLAY = "replay"
    CONFLICT = "conflict"


@dataclass(frozen=True, slots=True)
class SituationFieldState:
    field_key: str
    resolution: FieldResolution

    def __post_init__(self) -> None:
        if not self.field_key.strip():
            raise ValueError("field_key must not be blank")


@dataclass(frozen=True, slots=True)
class SituationProgress:
    state_code: StateCode
    outcome: Outcome
    missing_field_keys: tuple[str, ...]
    unknown_field_keys: tuple[str, ...]
    conflicting_field_keys: tuple[str, ...]
    allowed_actions: tuple[AllowedAction, ...]
    input_disposition: InputDisposition


@dataclass(frozen=True, slots=True)
class TransitionRequest:
    current_state: StateCode
    operation: OperationCode
    target_state: StateCode | None


@dataclass(frozen=True, slots=True)
class TransitionEvaluation:
    accepted: bool
    effective_state: StateCode | None
    allowed_actions: tuple[AllowedAction, ...]
    input_disposition: InputDisposition
    error_code: ErrorCode | None = None


@dataclass(frozen=True, slots=True)
class SessionVersions:
    summary_version: int | None = None
    knowledge_version: int | None = None
    selection_version: int | None = None
    draft_version: int | None = None
    policy_version: str | None = None
    catalog_version: str | None = None

    def __post_init__(self) -> None:
        numeric_versions = (
            self.summary_version,
            self.knowledge_version,
            self.selection_version,
            self.draft_version,
        )
        if any(version is not None and version < 1 for version in numeric_versions):
            raise ValueError("numeric versions must be positive")
        text_versions = (self.policy_version, self.catalog_version)
        if any(version is not None and not version.strip() for version in text_versions):
            raise ValueError("text versions must not be blank")


@dataclass(frozen=True, slots=True)
class PreconditionEvaluation:
    accepted: bool
    error_code: ErrorCode | None = None
    field_key: str | None = None
    current_value: int | str | None = None


@dataclass(frozen=True, slots=True)
class SummaryConfirmationPlan:
    accepted: bool
    state_code: StateCode
    summary_version: int | None
    confirmation_state: ConfirmationState | None
    allowed_actions: tuple[AllowedAction, ...]
    error_code: ErrorCode | None = None


@dataclass(frozen=True, slots=True)
class DerivedReference:
    object_kind: DerivedObjectKind
    object_id: str
    summary_version: int

    def __post_init__(self) -> None:
        if not self.object_id.strip():
            raise ValueError("object_id must not be blank")
        if self.summary_version < 1:
            raise ValueError("summary_version must be positive")


@dataclass(frozen=True, slots=True)
class InvalidationEffect:
    object_kind: DerivedObjectKind
    object_id: str
    disposition: InvalidationDisposition


@dataclass(frozen=True, slots=True)
class SituationRevisionPlan:
    accepted: bool
    state_code: StateCode
    previous_summary_version: int | None
    next_summary_version: int | None
    effects: tuple[InvalidationEffect, ...]
    allowed_actions: tuple[AllowedAction, ...]
    error_code: ErrorCode | None = None


@dataclass(frozen=True, slots=True)
class RequestSignature:
    request_id: str
    operation: OperationCode
    payload_fingerprint: str
    version_basis: SessionVersions = SessionVersions()

    def __post_init__(self) -> None:
        if not self.request_id.strip():
            raise ValueError("request_id must not be blank")
        if not self.payload_fingerprint.strip():
            raise ValueError("payload_fingerprint must not be blank")


@dataclass(frozen=True, slots=True)
class IdempotencyRecord:
    signature: RequestSignature
    replay_guard_versions: SessionVersions


@dataclass(frozen=True, slots=True)
class IdempotencyEvaluation:
    action: IdempotencyAction
    replayed: bool
    error_code: ErrorCode | None = None
    conflict_field_key: str | None = None


_STATE_ACTIONS: dict[StateCode, tuple[AllowedAction, ...]] = {
    StateCode.N_01: (
        AllowedAction.ENTER_SITUATION,
        AllowedAction.REVISE_QUESTION,
        AllowedAction.SEARCH_KNOWLEDGE,
        AllowedAction.END_SESSION,
    ),
    StateCode.N_02: (
        AllowedAction.EDIT_SITUATION,
        AllowedAction.ANSWER_FOLLOWUP,
        AllowedAction.MARK_UNKNOWN,
        AllowedAction.REVIEW_SUMMARY,
        AllowedAction.END_SESSION,
    ),
    StateCode.N_03: (
        AllowedAction.REVIEW_SUMMARY,
        AllowedAction.CONFIRM_SUMMARY,
        AllowedAction.EDIT_SITUATION,
        AllowedAction.END_SESSION,
    ),
    StateCode.N_04: (
        AllowedAction.SEARCH_KNOWLEDGE,
        AllowedAction.BUILD_REPORT,
        AllowedAction.EDIT_SITUATION,
        AllowedAction.END_SESSION,
    ),
    StateCode.E_01: (
        AllowedAction.EDIT_SITUATION,
        AllowedAction.ANSWER_FOLLOWUP,
        AllowedAction.MARK_UNKNOWN,
        AllowedAction.REVISE_QUESTION,
        AllowedAction.END_SESSION,
    ),
    StateCode.E_02: (
        AllowedAction.EDIT_SITUATION,
        AllowedAction.PRESERVE_CONFLICT,
        AllowedAction.REVIEW_SUMMARY,
        AllowedAction.END_SESSION,
    ),
    StateCode.E_03: (
        AllowedAction.REVISE_QUESTION,
        AllowedAction.GO_BACK,
        AllowedAction.END_SESSION,
    ),
    StateCode.E_04: (
        AllowedAction.RETRY_NEW_REQUEST,
        AllowedAction.GO_BACK,
        AllowedAction.REVIEW_EVIDENCE,
        AllowedAction.END_SESSION,
    ),
    StateCode.E_05: (
        AllowedAction.RETRY_SAME_REQUEST,
        AllowedAction.SYNC_STATE,
        AllowedAction.END_SESSION,
    ),
    StateCode.B_01: (
        AllowedAction.ACKNOWLEDGE_NOTICE,
        AllowedAction.ENTER_SITUATION,
        AllowedAction.RESTART_SITUATION,
        AllowedAction.END_SESSION,
    ),
    StateCode.B_02: (
        AllowedAction.ACKNOWLEDGE_NOTICE,
        AllowedAction.ENTER_SITUATION,
        AllowedAction.REVISE_QUESTION,
        AllowedAction.END_SESSION,
    ),
    StateCode.B_03: (
        AllowedAction.REVISE_QUESTION,
        AllowedAction.GO_BACK,
        AllowedAction.END_SESSION,
    ),
}

_NEXT_STATES: dict[StateCode, frozenset[StateCode]] = {
    StateCode.N_01: frozenset(
        {StateCode.N_01, StateCode.N_02, StateCode.E_01, StateCode.B_01, StateCode.B_02, StateCode.B_03}
    ),
    StateCode.N_02: frozenset(
        {
            StateCode.N_02,
            StateCode.N_03,
            StateCode.E_01,
            StateCode.E_02,
            StateCode.B_01,
            StateCode.B_02,
            StateCode.B_03,
            StateCode.E_05,
        }
    ),
    StateCode.N_03: frozenset(
        {
            StateCode.N_02,
            StateCode.N_04,
            StateCode.E_02,
            StateCode.E_04,
            StateCode.B_01,
            StateCode.B_02,
            StateCode.E_05,
        }
    ),
    StateCode.N_04: frozenset(
        {
            StateCode.N_02,
            StateCode.N_03,
            StateCode.E_03,
            StateCode.B_01,
            StateCode.B_02,
            StateCode.B_03,
            StateCode.E_05,
        }
    ),
    StateCode.E_01: frozenset(
        {StateCode.N_02, StateCode.N_03, StateCode.E_01, StateCode.B_01, StateCode.B_02, StateCode.B_03}
    ),
    StateCode.E_02: frozenset(
        {StateCode.N_02, StateCode.N_03, StateCode.E_02, StateCode.B_01, StateCode.B_02, StateCode.B_03}
    ),
    StateCode.E_03: frozenset(
        {StateCode.N_02, StateCode.N_04, StateCode.E_03, StateCode.B_01, StateCode.B_02, StateCode.B_03}
    ),
    StateCode.E_04: frozenset(
        {StateCode.N_03, StateCode.E_04, StateCode.E_05, StateCode.B_01, StateCode.B_02}
    ),
    StateCode.E_05: frozenset({StateCode.E_05}),
    StateCode.B_01: frozenset({StateCode.B_01, StateCode.N_01, StateCode.N_02}),
    StateCode.B_02: frozenset({StateCode.B_02, StateCode.N_01, StateCode.N_02}),
    StateCode.B_03: frozenset({StateCode.B_03, StateCode.N_01, StateCode.N_02}),
}

_STATE_OPERATIONS: dict[StateCode, frozenset[OperationCode]] = {
    StateCode.N_01: frozenset(
        {OperationCode.CHOOSE_FLOW, OperationCode.SUBMIT_SITUATION, OperationCode.SEARCH_KNOWLEDGE}
    ),
    StateCode.N_02: frozenset(
        {
            OperationCode.REVISE_SITUATION,
            OperationCode.ANSWER_FOLLOWUP,
            OperationCode.PREPARE_SUMMARY,
            OperationCode.SEARCH_KNOWLEDGE,
        }
    ),
    StateCode.N_03: frozenset(
        {
            OperationCode.CONFIRM_SUMMARY,
            OperationCode.OPEN_EVIDENCE,
            OperationCode.SELECT_EVIDENCE,
            OperationCode.REVISE_SITUATION,
            OperationCode.BUILD_REPORT_DRAFT,
        }
    ),
    StateCode.N_04: frozenset(
        {OperationCode.SEARCH_KNOWLEDGE, OperationCode.BUILD_REPORT_DRAFT, OperationCode.REVISE_SITUATION}
    ),
    StateCode.E_01: frozenset(
        {
            OperationCode.ANSWER_FOLLOWUP,
            OperationCode.REVISE_SITUATION,
            OperationCode.PREPARE_SUMMARY,
            OperationCode.SEARCH_KNOWLEDGE,
        }
    ),
    StateCode.E_02: frozenset(
        {OperationCode.ANSWER_FOLLOWUP, OperationCode.REVISE_SITUATION, OperationCode.PREPARE_SUMMARY}
    ),
    StateCode.E_03: frozenset({OperationCode.SEARCH_KNOWLEDGE}),
    StateCode.E_04: frozenset({OperationCode.OPEN_EVIDENCE, OperationCode.SEARCH_KNOWLEDGE}),
    StateCode.E_05: frozenset(),
    StateCode.B_01: frozenset(
        {OperationCode.ACKNOWLEDGE_POLICY_NOTICE, OperationCode.RESTART_AFTER_HOLD, OperationCode.SUBMIT_SITUATION}
    ),
    StateCode.B_02: frozenset(
        {
            OperationCode.ACKNOWLEDGE_POLICY_NOTICE,
            OperationCode.RESTART_AFTER_HOLD,
            OperationCode.SUBMIT_SITUATION,
            OperationCode.SEARCH_KNOWLEDGE,
        }
    ),
    StateCode.B_03: frozenset(
        {OperationCode.RESTART_AFTER_HOLD, OperationCode.SUBMIT_SITUATION, OperationCode.SEARCH_KNOWLEDGE}
    ),
}

_R02_OPERATION_TARGETS: dict[OperationCode, frozenset[StateCode]] = {
    OperationCode.CHOOSE_FLOW: frozenset({StateCode.N_01}),
    OperationCode.SUBMIT_SITUATION: frozenset(
        {StateCode.N_02, StateCode.E_01, StateCode.B_01, StateCode.B_02, StateCode.B_03}
    ),
    OperationCode.ANSWER_FOLLOWUP: frozenset(
        {
            StateCode.N_02,
            StateCode.N_03,
            StateCode.E_01,
            StateCode.E_02,
            StateCode.B_01,
            StateCode.B_02,
            StateCode.B_03,
            StateCode.E_05,
        }
    ),
    OperationCode.PREPARE_SUMMARY: frozenset(
        {
            StateCode.N_03,
            StateCode.E_01,
            StateCode.E_02,
            StateCode.B_01,
            StateCode.B_02,
            StateCode.B_03,
            StateCode.E_05,
        }
    ),
    OperationCode.CONFIRM_SUMMARY: frozenset(
        {StateCode.N_04, StateCode.E_02, StateCode.B_01, StateCode.B_02, StateCode.E_05}
    ),
    OperationCode.REVISE_SITUATION: frozenset(
        {
            StateCode.N_02,
            StateCode.E_01,
            StateCode.E_02,
            StateCode.B_01,
            StateCode.B_02,
            StateCode.B_03,
            StateCode.E_05,
        }
    ),
    OperationCode.OPEN_EVIDENCE: frozenset(
        {StateCode.N_03, StateCode.E_04, StateCode.E_05, StateCode.B_01, StateCode.B_02}
    ),
}

_VERSION_CHECKS = (
    ("summary_version", ErrorCode.SUMMARY_VERSION_CONFLICT),
    ("knowledge_version", ErrorCode.KNOWLEDGE_VERSION_CONFLICT),
    ("selection_version", ErrorCode.KNOWLEDGE_VERSION_CONFLICT),
    ("draft_version", ErrorCode.SUMMARY_VERSION_CONFLICT),
    ("policy_version", ErrorCode.POLICY_VERSION_CONFLICT),
    ("catalog_version", ErrorCode.KNOWLEDGE_VERSION_CONFLICT),
)


def allowed_actions_for(state: StateCode) -> tuple[AllowedAction, ...]:
    return _STATE_ACTIONS[state]


def evaluate_situation_progress(
    fields: tuple[SituationFieldState, ...],
    *,
    can_continue: bool = True,
    preserve_conflicts: bool = False,
    required_field_keys: tuple[str, ...] = REQUIRED_SITUATION_FIELDS,
) -> SituationProgress:
    """Classify situation completeness without reading or returning field values."""

    by_key: dict[str, FieldResolution] = {}
    for item in fields:
        if item.field_key in by_key:
            raise ValueError("duplicate field_key")
        by_key[item.field_key] = item.resolution

    missing = tuple(
        field_key
        for field_key in required_field_keys
        if by_key.get(field_key, FieldResolution.MISSING) == FieldResolution.MISSING
    )
    unknown = tuple(
        field_key
        for field_key in required_field_keys
        if by_key.get(field_key) in {FieldResolution.UNKNOWN, FieldResolution.UNAVAILABLE}
    )
    conflicting = tuple(
        field_key
        for field_key in required_field_keys
        if by_key.get(field_key) == FieldResolution.CONFLICTING
    )

    if conflicting and not preserve_conflicts:
        state = StateCode.E_02
    elif missing:
        state = StateCode.N_02 if can_continue else StateCode.E_01
    else:
        state = StateCode.N_03

    outcome = Outcome.NEEDS_INPUT if state in {StateCode.E_01, StateCode.E_02} else Outcome.COMPLETED
    return SituationProgress(
        state_code=state,
        outcome=outcome,
        missing_field_keys=missing,
        unknown_field_keys=unknown,
        conflicting_field_keys=conflicting,
        allowed_actions=allowed_actions_for(state),
        input_disposition=InputDisposition.HELD_IN_SESSION,
    )


def evaluate_transition(request: TransitionRequest) -> TransitionEvaluation:
    """Gate an operation and requested next state through the approved state table."""

    current = request.current_state
    if request.operation == OperationCode.END_SESSION:
        accepted = request.target_state is None
        return TransitionEvaluation(
            accepted=accepted,
            effective_state=None if accepted else current,
            allowed_actions=() if accepted else allowed_actions_for(current),
            input_disposition=InputDisposition.NOT_COMMITTED,
            error_code=None if accepted else ErrorCode.STATE_TRANSITION_CONFLICT,
        )

    if request.operation == OperationCode.SYNC_SESSION_STATE:
        accepted = request.target_state == current
        return TransitionEvaluation(
            accepted=accepted,
            effective_state=current,
            allowed_actions=allowed_actions_for(current),
            input_disposition=InputDisposition.NOT_COMMITTED,
            error_code=None if accepted else ErrorCode.STATE_TRANSITION_CONFLICT,
        )

    if request.operation == OperationCode.ACKNOWLEDGE_POLICY_NOTICE:
        accepted = current in {StateCode.B_01, StateCode.B_02} and request.target_state == current
        return TransitionEvaluation(
            accepted=accepted,
            effective_state=current,
            allowed_actions=allowed_actions_for(current),
            input_disposition=InputDisposition.NOT_COMMITTED,
            error_code=None if accepted else ErrorCode.STATE_TRANSITION_CONFLICT,
        )

    if request.operation == OperationCode.RESTART_AFTER_HOLD:
        accepted = current in {StateCode.B_01, StateCode.B_02, StateCode.B_03} and request.target_state in {
            StateCode.N_01,
            StateCode.N_02,
        }
        effective_state = request.target_state if accepted else current
        return TransitionEvaluation(
            accepted=accepted,
            effective_state=effective_state,
            allowed_actions=allowed_actions_for(effective_state),
            input_disposition=InputDisposition.NOT_COMMITTED,
            error_code=None if accepted else ErrorCode.STATE_TRANSITION_CONFLICT,
        )

    operation_targets = _R02_OPERATION_TARGETS.get(
        request.operation,
        _NEXT_STATES[current],
    )
    accepted = (
        request.target_state is not None
        and request.operation in _STATE_OPERATIONS[current]
        and request.target_state in _NEXT_STATES[current]
        and request.target_state in operation_targets
    )
    effective_state = request.target_state if accepted else current
    return TransitionEvaluation(
        accepted=accepted,
        effective_state=effective_state,
        allowed_actions=allowed_actions_for(effective_state),
        input_disposition=InputDisposition.NOT_COMMITTED,
        error_code=None if accepted else ErrorCode.STATE_TRANSITION_CONFLICT,
    )


def check_version_preconditions(
    current: SessionVersions,
    expected: SessionVersions,
) -> PreconditionEvaluation:
    """Return the first generalized mismatch in stable contract order."""

    for field_key, error_code in _VERSION_CHECKS:
        expected_value = getattr(expected, field_key)
        current_value = getattr(current, field_key)
        if expected_value is not None and expected_value != current_value:
            return PreconditionEvaluation(
                accepted=False,
                error_code=error_code,
                field_key=field_key,
                current_value=current_value,
            )
    return PreconditionEvaluation(accepted=True)


def check_request_preconditions(
    *,
    current_state: StateCode,
    expected_state: StateCode | None,
    current_versions: SessionVersions,
    expected_versions: SessionVersions,
) -> PreconditionEvaluation:
    """Check the client-observed state before object versions."""

    if expected_state is not None and expected_state != current_state:
        return PreconditionEvaluation(
            accepted=False,
            error_code=ErrorCode.STATE_TRANSITION_CONFLICT,
            field_key="expected_state_code",
            current_value=current_state.value,
        )
    return check_version_preconditions(current_versions, expected_versions)


def confirm_summary(
    *,
    current_state: StateCode,
    current_summary_version: int | None,
    expected_summary_version: int | None,
) -> SummaryConfirmationPlan:
    """Plan confirmation of exactly the current N-03 summary version."""

    if current_state != StateCode.N_03:
        return SummaryConfirmationPlan(
            accepted=False,
            state_code=current_state,
            summary_version=current_summary_version,
            confirmation_state=None,
            allowed_actions=allowed_actions_for(current_state),
            error_code=ErrorCode.STATE_TRANSITION_CONFLICT,
        )
    if current_summary_version is None or expected_summary_version != current_summary_version:
        return SummaryConfirmationPlan(
            accepted=False,
            state_code=current_state,
            summary_version=current_summary_version,
            confirmation_state=ConfirmationState.DRAFT,
            allowed_actions=allowed_actions_for(current_state),
            error_code=ErrorCode.SUMMARY_VERSION_CONFLICT,
        )
    return SummaryConfirmationPlan(
        accepted=True,
        state_code=StateCode.N_04,
        summary_version=current_summary_version,
        confirmation_state=ConfirmationState.CONFIRMED,
        allowed_actions=allowed_actions_for(StateCode.N_04),
    )


def plan_situation_revision(
    *,
    current_state: StateCode,
    current_summary_id: str | None,
    current_summary_version: int | None,
    expected_summary_version: int | None,
    derived_references: tuple[DerivedReference, ...] = (),
) -> SituationRevisionPlan:
    """Plan summary revision and downstream review without mutating objects."""

    transition = evaluate_transition(
        TransitionRequest(
            current_state=current_state,
            operation=OperationCode.REVISE_SITUATION,
            target_state=StateCode.N_02,
        )
    )
    if not transition.accepted:
        return SituationRevisionPlan(
            accepted=False,
            state_code=current_state,
            previous_summary_version=current_summary_version,
            next_summary_version=None,
            effects=(),
            allowed_actions=allowed_actions_for(current_state),
            error_code=ErrorCode.STATE_TRANSITION_CONFLICT,
        )
    if current_summary_version is not None and (
        current_summary_id is None or not current_summary_id.strip()
    ):
        raise ValueError("current_summary_id is required with a summary version")
    if current_summary_version is None and current_summary_id is not None:
        raise ValueError("current_summary_id requires a summary version")

    if current_summary_version is not None and expected_summary_version != current_summary_version:
        return SituationRevisionPlan(
            accepted=False,
            state_code=current_state,
            previous_summary_version=current_summary_version,
            next_summary_version=None,
            effects=(),
            allowed_actions=allowed_actions_for(current_state),
            error_code=ErrorCode.SUMMARY_VERSION_CONFLICT,
        )
    if current_summary_version is None and expected_summary_version is not None:
        return SituationRevisionPlan(
            accepted=False,
            state_code=current_state,
            previous_summary_version=None,
            next_summary_version=None,
            effects=(),
            allowed_actions=allowed_actions_for(current_state),
            error_code=ErrorCode.SUMMARY_VERSION_CONFLICT,
        )

    effects: list[InvalidationEffect] = []
    if current_summary_version is not None:
        assert current_summary_id is not None
        effects.append(
            InvalidationEffect(
                object_kind=DerivedObjectKind.SUMMARY,
                object_id=current_summary_id,
                disposition=InvalidationDisposition.INVALIDATED,
            )
        )
        for reference in derived_references:
            if reference.summary_version != current_summary_version:
                continue
            disposition = (
                InvalidationDisposition.REVIEW_REQUIRED
                if reference.object_kind
                in {DerivedObjectKind.KNOWLEDGE_QUERY, DerivedObjectKind.EVIDENCE_MATCH}
                else InvalidationDisposition.INVALIDATED
            )
            effects.append(
                InvalidationEffect(
                    object_kind=reference.object_kind,
                    object_id=reference.object_id,
                    disposition=disposition,
                )
            )

    return SituationRevisionPlan(
        accepted=True,
        state_code=StateCode.N_02,
        previous_summary_version=current_summary_version,
        next_summary_version=(current_summary_version or 0) + 1,
        effects=tuple(effects),
        allowed_actions=allowed_actions_for(StateCode.N_02),
    )


def evaluate_idempotency(
    incoming: RequestSignature,
    existing: IdempotencyRecord | None,
    *,
    current_versions: SessionVersions,
) -> IdempotencyEvaluation:
    """Classify a request without storing its payload or prior response."""

    if existing is None:
        return IdempotencyEvaluation(
            action=IdempotencyAction.PROCEED,
            replayed=False,
        )

    if incoming.request_id != existing.signature.request_id:
        raise ValueError("existing record must match request_id")
    if incoming != existing.signature:
        return IdempotencyEvaluation(
            action=IdempotencyAction.CONFLICT,
            replayed=False,
            error_code=ErrorCode.REQUEST_ID_REUSE_CONFLICT,
            conflict_field_key="request_id",
        )

    guard = check_version_preconditions(current_versions, existing.replay_guard_versions)
    if not guard.accepted:
        return IdempotencyEvaluation(
            action=IdempotencyAction.CONFLICT,
            replayed=False,
            error_code=guard.error_code,
            conflict_field_key=guard.field_key,
        )
    return IdempotencyEvaluation(
        action=IdempotencyAction.REPLAY,
        replayed=True,
    )
