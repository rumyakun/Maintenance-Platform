from __future__ import annotations

import pytest

from maintenance_platform.contracts.enums import (
    ConfirmationState,
    ErrorCode,
    InputDisposition,
    OperationCode,
    Outcome,
    StateCode,
)
from maintenance_platform.rules import (
    REQUIRED_SITUATION_FIELDS,
    DerivedObjectKind,
    DerivedReference,
    FieldResolution,
    IdempotencyAction,
    IdempotencyRecord,
    InvalidationDisposition,
    RequestSignature,
    SessionVersions,
    SituationFieldState,
    TransitionRequest,
    check_request_preconditions,
    check_version_preconditions,
    confirm_summary,
    evaluate_idempotency,
    evaluate_situation_progress,
    evaluate_transition,
    plan_situation_revision,
)


def complete_fields(
    **overrides: FieldResolution,
) -> tuple[SituationFieldState, ...]:
    return tuple(
        SituationFieldState(
            field_key=field_key,
            resolution=overrides.get(field_key, FieldResolution.ANSWERED),
        )
        for field_key in REQUIRED_SITUATION_FIELDS
    )


def signature(
    *,
    request_id: str = "request-1",
    operation: OperationCode = OperationCode.CONFIRM_SUMMARY,
    fingerprint: str = "sha256:synthetic-1",
    version_basis: SessionVersions = SessionVersions(summary_version=1),
) -> RequestSignature:
    return RequestSignature(
        request_id=request_id,
        operation=operation,
        payload_fingerprint=fingerprint,
        version_basis=version_basis,
    )


def test_complete_situation_is_ready_for_review() -> None:
    result = evaluate_situation_progress(complete_fields())

    assert result.state_code == StateCode.N_03
    assert result.outcome == Outcome.COMPLETED
    assert result.missing_field_keys == ()
    assert result.input_disposition == InputDisposition.HELD_IN_SESSION


def test_unknown_and_unavailable_are_explicit_resolutions_not_missing_values() -> None:
    result = evaluate_situation_progress(
        complete_fields(
            measurement_context=FieldResolution.UNKNOWN,
            impact_scope=FieldResolution.UNAVAILABLE,
        )
    )

    assert result.state_code == StateCode.N_03
    assert result.unknown_field_keys == ("measurement_context", "impact_scope")
    assert result.missing_field_keys == ()


def test_missing_field_remains_in_progress_when_user_can_continue() -> None:
    fields = tuple(
        item for item in complete_fields() if item.field_key != "measurement_context"
    )

    result = evaluate_situation_progress(fields, can_continue=True)

    assert result.state_code == StateCode.N_02
    assert result.missing_field_keys == ("measurement_context",)


def test_unresolved_core_context_becomes_e01_when_user_cannot_continue() -> None:
    fields = tuple(item for item in complete_fields() if item.field_key != "phenomenon")

    result = evaluate_situation_progress(fields, can_continue=False)

    assert result.state_code == StateCode.E_01
    assert result.outcome == Outcome.NEEDS_INPUT
    assert result.missing_field_keys == ("phenomenon",)


def test_conflict_has_priority_over_missing_information() -> None:
    fields = tuple(
        item
        for item in complete_fields(operating_state=FieldResolution.CONFLICTING)
        if item.field_key != "alarm_state"
    )

    result = evaluate_situation_progress(fields, can_continue=False)

    assert result.state_code == StateCode.E_02
    assert result.conflicting_field_keys == ("operating_state",)
    assert result.missing_field_keys == ("alarm_state",)


def test_preserved_conflict_can_move_to_limited_summary_review() -> None:
    result = evaluate_situation_progress(
        complete_fields(alarm_state=FieldResolution.CONFLICTING),
        preserve_conflicts=True,
    )

    assert result.state_code == StateCode.N_03
    assert result.conflicting_field_keys == ("alarm_state",)


def test_duplicate_field_key_is_rejected_without_field_values() -> None:
    duplicate = (
        SituationFieldState("alarm_state", FieldResolution.ANSWERED),
        SituationFieldState("alarm_state", FieldResolution.UNKNOWN),
    )

    with pytest.raises(ValueError, match="duplicate field_key"):
        evaluate_situation_progress(duplicate)


@pytest.mark.parametrize(
    ("current", "operation", "target"),
    [
        (StateCode.N_01, OperationCode.SUBMIT_SITUATION, StateCode.N_02),
        (StateCode.N_02, OperationCode.PREPARE_SUMMARY, StateCode.N_03),
        (StateCode.N_03, OperationCode.CONFIRM_SUMMARY, StateCode.N_04),
        (StateCode.N_04, OperationCode.REVISE_SITUATION, StateCode.N_02),
        (StateCode.E_01, OperationCode.ANSWER_FOLLOWUP, StateCode.N_02),
        (StateCode.E_02, OperationCode.PREPARE_SUMMARY, StateCode.N_03),
        (StateCode.B_01, OperationCode.ACKNOWLEDGE_POLICY_NOTICE, StateCode.B_01),
        (StateCode.B_03, OperationCode.RESTART_AFTER_HOLD, StateCode.N_01),
        (StateCode.E_05, OperationCode.SYNC_SESSION_STATE, StateCode.E_05),
    ],
)
def test_approved_state_transitions_are_accepted(
    current: StateCode,
    operation: OperationCode,
    target: StateCode,
) -> None:
    result = evaluate_transition(TransitionRequest(current, operation, target))

    assert result.accepted is True
    assert result.effective_state == target
    assert result.error_code is None


@pytest.mark.parametrize(
    ("current", "operation", "target"),
    [
        (StateCode.N_01, OperationCode.BUILD_REPORT_DRAFT, StateCode.N_04),
        (StateCode.N_02, OperationCode.CONFIRM_SUMMARY, StateCode.N_04),
        (StateCode.N_03, OperationCode.OPEN_EVIDENCE, StateCode.N_04),
        (StateCode.N_03, OperationCode.CONFIRM_SUMMARY, StateCode.N_02),
        (StateCode.B_01, OperationCode.ACKNOWLEDGE_POLICY_NOTICE, StateCode.N_02),
        (StateCode.B_03, OperationCode.ACKNOWLEDGE_POLICY_NOTICE, StateCode.B_03),
        (StateCode.E_05, OperationCode.SYNC_SESSION_STATE, StateCode.N_02),
    ],
)
def test_unapproved_state_transitions_keep_the_current_state(
    current: StateCode,
    operation: OperationCode,
    target: StateCode,
) -> None:
    result = evaluate_transition(TransitionRequest(current, operation, target))

    assert result.accepted is False
    assert result.effective_state == current
    assert result.error_code == ErrorCode.STATE_TRANSITION_CONFLICT
    assert result.input_disposition == InputDisposition.NOT_COMMITTED


def test_end_session_has_no_following_state_and_is_only_a_plan() -> None:
    result = evaluate_transition(
        TransitionRequest(StateCode.N_04, OperationCode.END_SESSION, None)
    )

    assert result.accepted is True
    assert result.effective_state is None
    assert result.allowed_actions == ()
    assert result.input_disposition == InputDisposition.NOT_COMMITTED


def test_summary_confirmation_requires_n03_and_exact_version() -> None:
    result = confirm_summary(
        current_state=StateCode.N_03,
        current_summary_version=2,
        expected_summary_version=2,
    )

    assert result.accepted is True
    assert result.state_code == StateCode.N_04
    assert result.summary_version == 2
    assert result.confirmation_state == ConfirmationState.CONFIRMED


def test_summary_confirmation_rejects_stale_version_without_state_change() -> None:
    result = confirm_summary(
        current_state=StateCode.N_03,
        current_summary_version=2,
        expected_summary_version=1,
    )

    assert result.accepted is False
    assert result.state_code == StateCode.N_03
    assert result.confirmation_state == ConfirmationState.DRAFT
    assert result.error_code == ErrorCode.SUMMARY_VERSION_CONFLICT


def test_summary_confirmation_rejects_wrong_state_first() -> None:
    result = confirm_summary(
        current_state=StateCode.N_02,
        current_summary_version=2,
        expected_summary_version=2,
    )

    assert result.accepted is False
    assert result.state_code == StateCode.N_02
    assert result.error_code == ErrorCode.STATE_TRANSITION_CONFLICT


def test_expected_state_is_checked_before_versions() -> None:
    result = check_request_preconditions(
        current_state=StateCode.N_03,
        expected_state=StateCode.N_02,
        current_versions=SessionVersions(summary_version=2),
        expected_versions=SessionVersions(summary_version=1),
    )

    assert result.accepted is False
    assert result.error_code == ErrorCode.STATE_TRANSITION_CONFLICT
    assert result.field_key == "expected_state_code"
    assert result.current_value == "N-03"


@pytest.mark.parametrize(
    ("current", "expected", "error", "field_key"),
    [
        (
            SessionVersions(summary_version=2),
            SessionVersions(summary_version=1),
            ErrorCode.SUMMARY_VERSION_CONFLICT,
            "summary_version",
        ),
        (
            SessionVersions(knowledge_version=3),
            SessionVersions(knowledge_version=2),
            ErrorCode.KNOWLEDGE_VERSION_CONFLICT,
            "knowledge_version",
        ),
        (
            SessionVersions(policy_version="r01-v2"),
            SessionVersions(policy_version="r01-v1"),
            ErrorCode.POLICY_VERSION_CONFLICT,
            "policy_version",
        ),
    ],
)
def test_version_preconditions_return_controlled_conflicts(
    current: SessionVersions,
    expected: SessionVersions,
    error: ErrorCode,
    field_key: str,
) -> None:
    result = check_version_preconditions(current, expected)

    assert result.accepted is False
    assert result.error_code == error
    assert result.field_key == field_key


def test_omitted_version_preconditions_are_not_invented() -> None:
    result = check_version_preconditions(
        SessionVersions(summary_version=3, policy_version="r01-v2"),
        SessionVersions(),
    )

    assert result.accepted is True


def test_situation_revision_invalidates_or_marks_current_derivatives() -> None:
    references = (
        DerivedReference(DerivedObjectKind.KNOWLEDGE_QUERY, "query-1", 2),
        DerivedReference(DerivedObjectKind.EVIDENCE_MATCH, "match-1", 2),
        DerivedReference(DerivedObjectKind.EVIDENCE_SELECTION, "selection-1", 2),
        DerivedReference(DerivedObjectKind.REPORT_DRAFT, "draft-1", 2),
        DerivedReference(DerivedObjectKind.REPORT_DRAFT, "old-draft", 1),
    )

    result = plan_situation_revision(
        current_state=StateCode.N_04,
        current_summary_id="summary-2",
        current_summary_version=2,
        expected_summary_version=2,
        derived_references=references,
    )

    assert result.accepted is True
    assert result.state_code == StateCode.N_02
    assert result.previous_summary_version == 2
    assert result.next_summary_version == 3
    assert [(effect.object_kind, effect.object_id, effect.disposition) for effect in result.effects] == [
        (DerivedObjectKind.SUMMARY, "summary-2", InvalidationDisposition.INVALIDATED),
        (DerivedObjectKind.KNOWLEDGE_QUERY, "query-1", InvalidationDisposition.REVIEW_REQUIRED),
        (DerivedObjectKind.EVIDENCE_MATCH, "match-1", InvalidationDisposition.REVIEW_REQUIRED),
        (DerivedObjectKind.EVIDENCE_SELECTION, "selection-1", InvalidationDisposition.INVALIDATED),
        (DerivedObjectKind.REPORT_DRAFT, "draft-1", InvalidationDisposition.INVALIDATED),
    ]


def test_situation_revision_version_conflict_has_no_partial_effects() -> None:
    result = plan_situation_revision(
        current_state=StateCode.N_04,
        current_summary_id="summary-2",
        current_summary_version=2,
        expected_summary_version=1,
        derived_references=(
            DerivedReference(DerivedObjectKind.REPORT_DRAFT, "draft-1", 2),
        ),
    )

    assert result.accepted is False
    assert result.state_code == StateCode.N_04
    assert result.next_summary_version is None
    assert result.effects == ()
    assert result.error_code == ErrorCode.SUMMARY_VERSION_CONFLICT


def test_situation_revision_rejects_unapproved_source_state() -> None:
    result = plan_situation_revision(
        current_state=StateCode.B_01,
        current_summary_id="summary-1",
        current_summary_version=1,
        expected_summary_version=1,
    )

    assert result.accepted is False
    assert result.state_code == StateCode.B_01
    assert result.error_code == ErrorCode.STATE_TRANSITION_CONFLICT


def test_first_situation_revision_reserves_initial_summary_version() -> None:
    result = plan_situation_revision(
        current_state=StateCode.N_02,
        current_summary_id=None,
        current_summary_version=None,
        expected_summary_version=None,
    )

    assert result.accepted is True
    assert result.next_summary_version == 1
    assert result.effects == ()


def test_new_request_without_record_proceeds() -> None:
    result = evaluate_idempotency(
        signature(),
        None,
        current_versions=SessionVersions(summary_version=1),
    )

    assert result.action == IdempotencyAction.PROCEED
    assert result.replayed is False


def test_same_completed_request_is_replayed() -> None:
    request = signature()
    record = IdempotencyRecord(
        signature=request,
        replay_guard_versions=SessionVersions(summary_version=2, policy_version="r01-v1"),
    )

    result = evaluate_idempotency(
        request,
        record,
        current_versions=SessionVersions(summary_version=2, policy_version="r01-v1"),
    )

    assert result.action == IdempotencyAction.REPLAY
    assert result.replayed is True
    assert result.error_code is None


@pytest.mark.parametrize(
    "changed",
    [
        signature(fingerprint="sha256:synthetic-2"),
        signature(operation=OperationCode.REVISE_SITUATION),
        signature(version_basis=SessionVersions(summary_version=2)),
    ],
)
def test_same_request_id_with_changed_request_conflicts(changed: RequestSignature) -> None:
    original = signature()
    record = IdempotencyRecord(
        signature=original,
        replay_guard_versions=SessionVersions(summary_version=2),
    )

    result = evaluate_idempotency(
        changed,
        record,
        current_versions=SessionVersions(summary_version=2),
    )

    assert result.action == IdempotencyAction.CONFLICT
    assert result.error_code == ErrorCode.REQUEST_ID_REUSE_CONFLICT
    assert result.conflict_field_key == "request_id"


@pytest.mark.parametrize(
    ("current", "error", "field_key"),
    [
        (
            SessionVersions(summary_version=3, policy_version="r01-v1"),
            ErrorCode.SUMMARY_VERSION_CONFLICT,
            "summary_version",
        ),
        (
            SessionVersions(summary_version=2, policy_version="r01-v2"),
            ErrorCode.POLICY_VERSION_CONFLICT,
            "policy_version",
        ),
    ],
)
def test_replay_is_blocked_when_guard_version_changed(
    current: SessionVersions,
    error: ErrorCode,
    field_key: str,
) -> None:
    request = signature()
    record = IdempotencyRecord(
        signature=request,
        replay_guard_versions=SessionVersions(summary_version=2, policy_version="r01-v1"),
    )

    result = evaluate_idempotency(request, record, current_versions=current)

    assert result.action == IdempotencyAction.CONFLICT
    assert result.replayed is False
    assert result.error_code == error
    assert result.conflict_field_key == field_key


def test_r02_rules_are_deterministic() -> None:
    fields = complete_fields(alarm_state=FieldResolution.UNKNOWN)
    request = TransitionRequest(
        StateCode.N_02,
        OperationCode.PREPARE_SUMMARY,
        StateCode.N_03,
    )

    assert evaluate_situation_progress(fields) == evaluate_situation_progress(fields)
    assert evaluate_transition(request) == evaluate_transition(request)
