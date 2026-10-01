"""Pure R-03 report-draft planning rules.

The planner only arranges references from a confirmed summary and current
evidence selections.  It never produces a diagnosis, operating judgement,
recommended action, work sequence, file, or external transmission.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from maintenance_platform.contracts.domain import SituationSummary
from maintenance_platform.contracts.enums import (
    AllowedAction,
    ConfirmationState,
    ErrorCode,
    InputDisposition,
    MaterialKind,
    Outcome,
    RecordStatus,
    StateCode,
)


class ReportSectionKind(StrEnum):
    OBSERVED = "observed"
    RECEIVED = "received"
    ESTIMATED = "estimated"
    UNKNOWN = "unknown"
    CONFLICT = "conflict"
    REPORTING_STATUS = "reporting_status"
    PERFORMED_ACTION = "performed_action"
    REVIEWED_EVIDENCE = "reviewed_evidence"
    SYNTHETIC_VALIDATION = "synthetic_validation"


@dataclass(frozen=True, slots=True)
class SelectedEvidenceContext:
    selection_id: str
    summary_id: str
    summary_version: int
    knowledge_id: str
    selected_knowledge_version: int
    current_knowledge_version: int
    material_kind: MaterialKind
    record_status: RecordStatus
    limitation_acknowledged: bool

    def __post_init__(self) -> None:
        text_values = (self.selection_id, self.summary_id, self.knowledge_id)
        if any(not value.strip() for value in text_values):
            raise ValueError("selection identifiers must not be blank")
        versions = (
            self.summary_version,
            self.selected_knowledge_version,
            self.current_knowledge_version,
        )
        if any(version < 1 for version in versions):
            raise ValueError("selection versions must be positive")


@dataclass(frozen=True, slots=True)
class ReportDraftRequest:
    summary: SituationSummary
    expected_summary_version: int
    selected_evidence: tuple[SelectedEvidenceContext, ...] = ()
    current_draft_version: int | None = None
    expected_draft_version: int | None = None

    def __post_init__(self) -> None:
        if self.expected_summary_version < 1:
            raise ValueError("expected_summary_version must be positive")
        versions = (self.current_draft_version, self.expected_draft_version)
        if any(version is not None and version < 1 for version in versions):
            raise ValueError("draft versions must be positive")


@dataclass(frozen=True, slots=True)
class ReportSectionPlan:
    section_kind: ReportSectionKind
    reference_ids: tuple[str, ...]
    copy_template_key: str


@dataclass(frozen=True, slots=True)
class ReportDraftPlan:
    accepted: bool
    outcome: Outcome
    state_code: StateCode
    summary_id: str
    summary_version: int
    next_draft_version: int | None
    observation_refs: tuple[str, ...]
    unknown_refs: tuple[str, ...]
    evidence_selection_refs: tuple[str, ...]
    performed_action_refs: tuple[str, ...]
    sections: tuple[ReportSectionPlan, ...]
    allowed_actions: tuple[AllowedAction, ...]
    input_disposition: InputDisposition
    error_code: ErrorCode | None = None
    conflict_field_key: str | None = None


_REPORT_SUCCESS_ACTIONS = (
    AllowedAction.REVIEW_DRAFT,
    AllowedAction.EDIT_SITUATION,
    AllowedAction.REMOVE_EVIDENCE,
    AllowedAction.END_SESSION,
)
_REPORT_REVIEW_ACTIONS = (
    AllowedAction.REVIEW_EVIDENCE,
    AllowedAction.REMOVE_EVIDENCE,
    AllowedAction.GO_BACK,
    AllowedAction.END_SESSION,
)
_REPORT_CONFLICT_ACTIONS = (
    AllowedAction.SYNC_STATE,
    AllowedAction.EDIT_SITUATION,
    AllowedAction.END_SESSION,
)


def _rejected_plan(
    request: ReportDraftRequest,
    *,
    outcome: Outcome,
    error_code: ErrorCode,
    field_key: str,
    actions: tuple[AllowedAction, ...] = _REPORT_CONFLICT_ACTIONS,
) -> ReportDraftPlan:
    return ReportDraftPlan(
        accepted=False,
        outcome=outcome,
        state_code=StateCode.N_03 if outcome == Outcome.NEEDS_INPUT else StateCode.E_05,
        summary_id=request.summary.summary_id,
        summary_version=request.summary.summary_version,
        next_draft_version=None,
        observation_refs=(),
        unknown_refs=(),
        evidence_selection_refs=(),
        performed_action_refs=(),
        sections=(),
        allowed_actions=actions,
        input_disposition=InputDisposition.NOT_COMMITTED,
        error_code=error_code,
        conflict_field_key=field_key,
    )


def plan_report_draft(request: ReportDraftRequest) -> ReportDraftPlan:
    """Arrange current references into safe, deterministic report sections."""

    summary = request.summary
    if (
        summary.confirmation_state != ConfirmationState.CONFIRMED
        or summary.summary_version != request.expected_summary_version
    ):
        return _rejected_plan(
            request,
            outcome=Outcome.CONFLICT,
            error_code=ErrorCode.SUMMARY_VERSION_CONFLICT,
            field_key="summary_version",
        )

    if request.current_draft_version != request.expected_draft_version:
        return _rejected_plan(
            request,
            outcome=Outcome.CONFLICT,
            error_code=ErrorCode.SUMMARY_VERSION_CONFLICT,
            field_key="draft_version",
        )

    seen_selection_ids: set[str] = set()
    for selection in request.selected_evidence:
        if selection.selection_id in seen_selection_ids:
            raise ValueError("duplicate selection_id")
        seen_selection_ids.add(selection.selection_id)

        if (
            selection.summary_id != summary.summary_id
            or selection.summary_version != summary.summary_version
        ):
            return _rejected_plan(
                request,
                outcome=Outcome.CONFLICT,
                error_code=ErrorCode.SUMMARY_VERSION_CONFLICT,
                field_key="evidence_selection.summary_version",
            )
        if (
            selection.selected_knowledge_version
            != selection.current_knowledge_version
            or selection.record_status != RecordStatus.ACTIVE
        ):
            return _rejected_plan(
                request,
                outcome=Outcome.CONFLICT,
                error_code=ErrorCode.KNOWLEDGE_VERSION_CONFLICT,
                field_key="evidence_selection.knowledge_version",
            )
        if not selection.limitation_acknowledged:
            return _rejected_plan(
                request,
                outcome=Outcome.NEEDS_INPUT,
                error_code=ErrorCode.REQUIRED_FIELD_MISSING,
                field_key="evidence_selection.limitation_acknowledged",
                actions=_REPORT_REVIEW_ACTIONS,
            )

    reviewed_refs = tuple(
        selection.selection_id
        for selection in request.selected_evidence
        if selection.material_kind == MaterialKind.REVIEWED_SOURCE
    )
    synthetic_refs = tuple(
        selection.selection_id
        for selection in request.selected_evidence
        if selection.material_kind == MaterialKind.SYNTHETIC_VALIDATION
    )
    evidence_refs = tuple(
        selection.selection_id for selection in request.selected_evidence
    )
    observation_refs = tuple(
        (*summary.observed_refs, *summary.received_refs, *summary.estimated_refs)
    )
    unknown_refs = tuple((*summary.unknown_refs, *summary.conflict_groups))

    section_inputs = (
        (ReportSectionKind.OBSERVED, tuple(summary.observed_refs), "report.observed_refs"),
        (ReportSectionKind.RECEIVED, tuple(summary.received_refs), "report.received_refs"),
        (ReportSectionKind.ESTIMATED, tuple(summary.estimated_refs), "report.estimated_refs"),
        (ReportSectionKind.UNKNOWN, tuple(summary.unknown_refs), "report.unknown_refs"),
        (ReportSectionKind.CONFLICT, tuple(summary.conflict_groups), "report.conflict_refs"),
        (
            ReportSectionKind.REPORTING_STATUS,
            (summary.reporting_status_ref,),
            "report.reporting_status_ref",
        ),
        (
            ReportSectionKind.PERFORMED_ACTION,
            tuple(summary.performed_action_refs),
            "report.performed_action_refs",
        ),
        (
            ReportSectionKind.REVIEWED_EVIDENCE,
            reviewed_refs,
            "report.reviewed_evidence_refs",
        ),
        (
            ReportSectionKind.SYNTHETIC_VALIDATION,
            synthetic_refs,
            "report.synthetic_validation_refs",
        ),
    )
    sections = tuple(
        ReportSectionPlan(
            section_kind=section_kind,
            reference_ids=reference_ids,
            copy_template_key=template_key,
        )
        for section_kind, reference_ids, template_key in section_inputs
        if reference_ids
    )

    return ReportDraftPlan(
        accepted=True,
        outcome=Outcome.COMPLETED,
        state_code=StateCode.N_03,
        summary_id=summary.summary_id,
        summary_version=summary.summary_version,
        next_draft_version=(request.current_draft_version or 0) + 1,
        observation_refs=observation_refs,
        unknown_refs=unknown_refs,
        evidence_selection_refs=evidence_refs,
        performed_action_refs=tuple(summary.performed_action_refs),
        sections=sections,
        allowed_actions=_REPORT_SUCCESS_ACTIONS,
        input_disposition=InputDisposition.NOT_COMMITTED,
    )
