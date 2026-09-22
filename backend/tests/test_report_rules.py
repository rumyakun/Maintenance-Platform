from __future__ import annotations

from datetime import UTC, datetime

import pytest

from maintenance_platform.contracts.domain import SituationSummary
from maintenance_platform.contracts.enums import (
    ConfirmationState,
    ErrorCode,
    MaterialKind,
    Outcome,
    RecordStatus,
    StateCode,
)
from maintenance_platform.rules import (
    ReportDraftRequest,
    ReportSectionKind,
    SelectedEvidenceContext,
    plan_report_draft,
)


def summary(
    *,
    version: int = 2,
    confirmation_state: ConfirmationState = ConfirmationState.CONFIRMED,
) -> SituationSummary:
    return SituationSummary(
        summary_id="summary-1",
        summary_version=version,
        intake_id="intake-1",
        observed_refs=["observation-observed-1"],
        received_refs=["observation-received-1"],
        estimated_refs=["observation-estimated-1"],
        unknown_refs=["measurement_context"],
        conflict_groups=["conflict-group-1"],
        reporting_status_ref="reporting-status-1",
        performed_action_refs=["performed-action-1"],
        confirmation_state=confirmation_state,
        confirmed_at=(
            datetime(2026, 9, 22, tzinfo=UTC)
            if confirmation_state == ConfirmationState.CONFIRMED
            else None
        ),
    )


def selection(**overrides: object) -> SelectedEvidenceContext:
    values: dict[str, object] = {
        "selection_id": "selection-1",
        "summary_id": "summary-1",
        "summary_version": 2,
        "knowledge_id": "fixture-strainer-observation-001",
        "selected_knowledge_version": 1,
        "current_knowledge_version": 1,
        "material_kind": MaterialKind.SYNTHETIC_VALIDATION,
        "record_status": RecordStatus.ACTIVE,
        "limitation_acknowledged": True,
    }
    values.update(overrides)
    return SelectedEvidenceContext(**values)  # type: ignore[arg-type]


def test_report_plan_arranges_refs_without_creating_new_facts() -> None:
    result = plan_report_draft(
        ReportDraftRequest(
            summary=summary(),
            expected_summary_version=2,
            selected_evidence=(selection(),),
        )
    )

    assert result.accepted is True
    assert result.outcome == Outcome.COMPLETED
    assert result.state_code == StateCode.N_03
    assert result.next_draft_version == 1
    assert result.observation_refs == (
        "observation-observed-1",
        "observation-received-1",
        "observation-estimated-1",
    )
    assert result.unknown_refs == ("measurement_context", "conflict-group-1")
    assert result.performed_action_refs == ("performed-action-1",)
    assert result.evidence_selection_refs == ("selection-1",)

    by_kind = {section.section_kind: section for section in result.sections}
    assert by_kind[ReportSectionKind.OBSERVED].reference_ids == (
        "observation-observed-1",
    )
    assert by_kind[ReportSectionKind.SYNTHETIC_VALIDATION].reference_ids == (
        "selection-1",
    )
    assert ReportSectionKind.REVIEWED_EVIDENCE not in by_kind


def test_reviewed_and_synthetic_evidence_remain_separate_sections() -> None:
    result = plan_report_draft(
        ReportDraftRequest(
            summary=summary(),
            expected_summary_version=2,
            selected_evidence=(
                selection(
                    selection_id="selection-reviewed",
                    knowledge_id="knowledge-reviewed",
                    material_kind=MaterialKind.REVIEWED_SOURCE,
                ),
                selection(selection_id="selection-synthetic"),
            ),
        )
    )

    by_kind = {section.section_kind: section for section in result.sections}
    assert by_kind[ReportSectionKind.REVIEWED_EVIDENCE].reference_ids == (
        "selection-reviewed",
    )
    assert by_kind[ReportSectionKind.SYNTHETIC_VALIDATION].reference_ids == (
        "selection-synthetic",
    )


def test_report_plan_is_deterministic_and_only_returns_template_keys() -> None:
    request = ReportDraftRequest(
        summary=summary(),
        expected_summary_version=2,
        selected_evidence=(selection(),),
        current_draft_version=3,
        expected_draft_version=3,
    )

    first = plan_report_draft(request)
    second = plan_report_draft(request)

    assert first == second
    assert first.next_draft_version == 4
    assert all(
        section.copy_template_key.startswith("report.") for section in first.sections
    )
    prohibited = ("diagnosis", "recommended_action", "work_sequence")
    assert all(
        token not in section.copy_template_key
        for section in first.sections
        for token in prohibited
    )


@pytest.mark.parametrize(
    "draft_state",
    [
        {"current_draft_version": 2, "expected_draft_version": 1},
        {"current_draft_version": 2, "expected_draft_version": None},
    ],
)
def test_stale_draft_version_is_rejected(draft_state: dict[str, int | None]) -> None:
    result = plan_report_draft(
        ReportDraftRequest(
            summary=summary(),
            expected_summary_version=2,
            **draft_state,
        )
    )

    assert result.accepted is False
    assert result.outcome == Outcome.CONFLICT
    assert result.error_code == ErrorCode.SUMMARY_VERSION_CONFLICT
    assert result.sections == ()


def test_unconfirmed_or_stale_summary_cannot_build_report() -> None:
    unconfirmed = plan_report_draft(
        ReportDraftRequest(
            summary=summary(confirmation_state=ConfirmationState.DRAFT),
            expected_summary_version=2,
        )
    )
    stale = plan_report_draft(
        ReportDraftRequest(summary=summary(), expected_summary_version=1)
    )

    for result in (unconfirmed, stale):
        assert result.accepted is False
        assert result.error_code == ErrorCode.SUMMARY_VERSION_CONFLICT
        assert result.evidence_selection_refs == ()


def test_selection_must_reference_current_summary() -> None:
    result = plan_report_draft(
        ReportDraftRequest(
            summary=summary(),
            expected_summary_version=2,
            selected_evidence=(selection(summary_version=1),),
        )
    )

    assert result.accepted is False
    assert result.error_code == ErrorCode.SUMMARY_VERSION_CONFLICT
    assert result.conflict_field_key == "evidence_selection.summary_version"


@pytest.mark.parametrize(
    "overrides",
    [
        {"selected_knowledge_version": 1, "current_knowledge_version": 2},
        {"record_status": RecordStatus.WITHDRAWN},
        {"record_status": RecordStatus.SUPERSEDED},
    ],
)
def test_stale_or_inactive_knowledge_cannot_enter_report(
    overrides: dict[str, object],
) -> None:
    result = plan_report_draft(
        ReportDraftRequest(
            summary=summary(),
            expected_summary_version=2,
            selected_evidence=(selection(**overrides),),
        )
    )

    assert result.accepted is False
    assert result.error_code == ErrorCode.KNOWLEDGE_VERSION_CONFLICT
    assert result.sections == ()


def test_unacknowledged_limitations_require_evidence_review() -> None:
    result = plan_report_draft(
        ReportDraftRequest(
            summary=summary(),
            expected_summary_version=2,
            selected_evidence=(selection(limitation_acknowledged=False),),
        )
    )

    assert result.accepted is False
    assert result.outcome == Outcome.NEEDS_INPUT
    assert result.state_code == StateCode.N_03
    assert result.error_code == ErrorCode.REQUIRED_FIELD_MISSING


def test_duplicate_selection_is_rejected_before_draft_creation() -> None:
    duplicate = selection()
    with pytest.raises(ValueError, match="duplicate selection_id"):
        plan_report_draft(
            ReportDraftRequest(
                summary=summary(),
                expected_summary_version=2,
                selected_evidence=(duplicate, duplicate),
            )
        )
