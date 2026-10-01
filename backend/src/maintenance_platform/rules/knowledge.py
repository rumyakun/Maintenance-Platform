"""Pure K-01 search and evidence-access rules.

Inputs contain generalized search codes rather than the user's narrative.  The
rules return immutable plans; IDs, timestamps, and session writes belong to the
phase 5-5 application boundary.
"""

from __future__ import annotations

from dataclasses import dataclass

from maintenance_platform.contracts.enums import (
    AccessStatus,
    AllowedAction,
    ApplicabilityDisplay,
    ConfirmationState,
    EntryMode,
    ErrorCode,
    InputDisposition,
    KnowledgeCategory,
    MaterialKind,
    Outcome,
    RelevanceLevel,
    StateCode,
)
from maintenance_platform.knowledge import KnowledgeRepository


_SEARCH_SUCCESS_ACTIONS = (
    AllowedAction.REVIEW_EVIDENCE,
    AllowedAction.SELECT_EVIDENCE,
    AllowedAction.GO_BACK,
    AllowedAction.END_SESSION,
)
_SEARCH_NO_RESULT_ACTIONS = (
    AllowedAction.REVISE_QUESTION,
    AllowedAction.GO_BACK,
    AllowedAction.END_SESSION,
)
_SEARCH_INPUT_ACTIONS = (
    AllowedAction.REVISE_QUESTION,
    AllowedAction.GO_BACK,
    AllowedAction.END_SESSION,
)
_ACCESS_UNAVAILABLE_ACTIONS = (
    AllowedAction.RETRY_NEW_REQUEST,
    AllowedAction.GO_BACK,
    AllowedAction.REVIEW_EVIDENCE,
    AllowedAction.END_SESSION,
)
_ACCESS_FAILURE_ACTIONS = (
    AllowedAction.RETRY_SAME_REQUEST,
    AllowedAction.SYNC_STATE,
    AllowedAction.END_SESSION,
)


@dataclass(frozen=True, slots=True)
class KnowledgeSearchRequest:
    query_id: str
    entry_mode: EntryMode
    knowledge_category: KnowledgeCategory
    equipment_scope: str
    phenomenon_codes: tuple[str, ...] = ()
    context_codes: tuple[str, ...] = ()
    query_terms: tuple[str, ...] = ()
    summary_id: str | None = None
    summary_version: int | None = None
    current_summary_version: int | None = None
    summary_confirmation_state: ConfirmationState | None = None
    expected_catalog_version: str | None = None

    def __post_init__(self) -> None:
        text_values = (
            self.query_id,
            self.equipment_scope,
            *self.phenomenon_codes,
            *self.context_codes,
            *self.query_terms,
        )
        if any(not value.strip() for value in text_values):
            raise ValueError("search identifiers and codes must not be blank")
        versions = (self.summary_version, self.current_summary_version)
        if any(version is not None and version < 1 for version in versions):
            raise ValueError("summary versions must be positive")
        if self.expected_catalog_version is not None and not self.expected_catalog_version.strip():
            raise ValueError("expected_catalog_version must not be blank")
        if self.entry_mode == EntryMode.DIRECT:
            if any(
                value is not None
                for value in (
                    self.summary_id,
                    self.summary_version,
                    self.current_summary_version,
                    self.summary_confirmation_state,
                )
            ):
                raise ValueError("direct search cannot carry summary context")
        elif self.summary_id is None or self.summary_version is None:
            raise ValueError("summary-based search requires summary_id and version")


@dataclass(frozen=True, slots=True)
class EvidenceMatchPlan:
    knowledge_id: str
    knowledge_version: int
    relevance_level: RelevanceLevel
    match_reason_codes: tuple[str, ...]
    applicability_display: ApplicabilityDisplay
    limitation_refs: tuple[str, ...]
    display_order: int


@dataclass(frozen=True, slots=True)
class KnowledgeSearchEvaluation:
    accepted: bool
    outcome: Outcome
    state_code: StateCode
    catalog_version: str
    matches: tuple[EvidenceMatchPlan, ...]
    allowed_actions: tuple[AllowedAction, ...]
    input_disposition: InputDisposition
    error_code: ErrorCode | None = None
    conflict_field_key: str | None = None


@dataclass(frozen=True, slots=True)
class EvidenceAccessRequest:
    material_kind: MaterialKind
    source_metadata_ref: str | None = None
    access_status: AccessStatus | None = None

    def __post_init__(self) -> None:
        if self.source_metadata_ref is not None and not self.source_metadata_ref.strip():
            raise ValueError("source_metadata_ref must not be blank")
        if self.material_kind == MaterialKind.SYNTHETIC_VALIDATION:
            if self.source_metadata_ref is not None or self.access_status is not None:
                raise ValueError("synthetic material cannot carry source access metadata")
        elif self.source_metadata_ref is None or self.access_status is None:
            raise ValueError("reviewed material requires source metadata and access status")


@dataclass(frozen=True, slots=True)
class EvidenceAccessEvaluation:
    accessible: bool
    source_access_applicable: bool
    outcome: Outcome
    state_code: StateCode
    allowed_actions: tuple[AllowedAction, ...]
    input_disposition: InputDisposition
    source_metadata_ref: str | None = None
    error_code: ErrorCode | None = None


def search_knowledge(
    request: KnowledgeSearchRequest,
    repository: KnowledgeRepository,
) -> KnowledgeSearchEvaluation:
    """Filter the approved catalog and return a stable, non-causal order."""

    catalog_version = repository.catalog_version
    if (
        request.expected_catalog_version is not None
        and request.expected_catalog_version != catalog_version
    ):
        return KnowledgeSearchEvaluation(
            accepted=False,
            outcome=Outcome.CONFLICT,
            state_code=StateCode.E_05,
            catalog_version=catalog_version,
            matches=(),
            allowed_actions=_ACCESS_FAILURE_ACTIONS,
            input_disposition=InputDisposition.NOT_COMMITTED,
            error_code=ErrorCode.KNOWLEDGE_VERSION_CONFLICT,
            conflict_field_key="catalog_version",
        )

    if request.entry_mode == EntryMode.FROM_SUMMARY:
        if (
            request.summary_confirmation_state != ConfirmationState.CONFIRMED
            or request.summary_version != request.current_summary_version
        ):
            return KnowledgeSearchEvaluation(
                accepted=False,
                outcome=Outcome.CONFLICT,
                state_code=StateCode.E_05,
                catalog_version=catalog_version,
                matches=(),
                allowed_actions=_ACCESS_FAILURE_ACTIONS,
                input_disposition=InputDisposition.NOT_COMMITTED,
                error_code=ErrorCode.SUMMARY_VERSION_CONFLICT,
                conflict_field_key="summary_version",
            )

    if not (request.phenomenon_codes or request.context_codes or request.query_terms):
        return KnowledgeSearchEvaluation(
            accepted=False,
            outcome=Outcome.NEEDS_INPUT,
            state_code=StateCode.E_01,
            catalog_version=catalog_version,
            matches=(),
            allowed_actions=_SEARCH_INPUT_ACTIONS,
            input_disposition=InputDisposition.HELD_IN_SESSION,
            error_code=ErrorCode.REQUIRED_FIELD_MISSING,
            conflict_field_key="search_context",
        )

    phenomenon_codes = frozenset(request.phenomenon_codes)
    context_codes = frozenset(request.context_codes)
    query_terms = frozenset(term.casefold() for term in request.query_terms)
    candidates: list[tuple[int, str, EvidenceMatchPlan]] = []

    for record in repository.list_active():
        if record.knowledge_category != request.knowledge_category:
            continue
        if record.equipment_scope != request.equipment_scope:
            continue

        phenomenon_match = phenomenon_codes.intersection(record.phenomenon_scope)
        context_match = context_codes.intersection(record.context_codes)
        keyword_match = query_terms.intersection(
            keyword.casefold() for keyword in record.keywords
        )

        if phenomenon_match:
            relevance = RelevanceLevel.DIRECT
            reason_codes = ("equipment_scope_match", "phenomenon_scope_match")
            order_group = 0
        elif context_match:
            relevance = RelevanceLevel.SIMILAR
            reason_codes = ("equipment_scope_match", "context_code_match")
            order_group = 1
        elif keyword_match:
            relevance = RelevanceLevel.REFERENCE
            reason_codes = ("equipment_scope_match", "normalized_term_match")
            order_group = 2
        else:
            continue

        plan = EvidenceMatchPlan(
            knowledge_id=record.knowledge_id,
            knowledge_version=record.record_version,
            relevance_level=relevance,
            match_reason_codes=reason_codes,
            applicability_display=(
                ApplicabilityDisplay.EQUIPMENT_MATCH
                if relevance == RelevanceLevel.DIRECT
                else ApplicabilityDisplay.PARTIAL_MATCH
            ),
            limitation_refs=record.limitations,
            display_order=0,
        )
        candidates.append((order_group, record.knowledge_id, plan))

    candidates.sort(key=lambda item: (item[0], item[1]))
    matches = tuple(
        EvidenceMatchPlan(
            knowledge_id=plan.knowledge_id,
            knowledge_version=plan.knowledge_version,
            relevance_level=plan.relevance_level,
            match_reason_codes=plan.match_reason_codes,
            applicability_display=plan.applicability_display,
            limitation_refs=plan.limitation_refs,
            display_order=index,
        )
        for index, (_, _, plan) in enumerate(candidates, start=1)
    )

    if not matches:
        return KnowledgeSearchEvaluation(
            accepted=True,
            outcome=Outcome.NO_RESULT,
            state_code=StateCode.E_03,
            catalog_version=catalog_version,
            matches=(),
            allowed_actions=_SEARCH_NO_RESULT_ACTIONS,
            input_disposition=InputDisposition.HELD_IN_SESSION,
        )

    return KnowledgeSearchEvaluation(
        accepted=True,
        outcome=Outcome.COMPLETED,
        state_code=StateCode.N_03,
        catalog_version=catalog_version,
        matches=matches,
        allowed_actions=_SEARCH_SUCCESS_ACTIONS,
        input_disposition=InputDisposition.HELD_IN_SESSION,
    )


def evaluate_evidence_access(
    request: EvidenceAccessRequest,
) -> EvidenceAccessEvaluation:
    """Distinguish source access failure from search absence and system failure."""

    if request.material_kind == MaterialKind.SYNTHETIC_VALIDATION:
        return EvidenceAccessEvaluation(
            accessible=True,
            source_access_applicable=False,
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_03,
            allowed_actions=_SEARCH_SUCCESS_ACTIONS,
            input_disposition=InputDisposition.NOT_COMMITTED,
        )

    assert request.access_status is not None
    assert request.source_metadata_ref is not None
    if request.access_status == AccessStatus.AVAILABLE:
        return EvidenceAccessEvaluation(
            accessible=True,
            source_access_applicable=True,
            outcome=Outcome.COMPLETED,
            state_code=StateCode.N_03,
            allowed_actions=_SEARCH_SUCCESS_ACTIONS,
            input_disposition=InputDisposition.NOT_COMMITTED,
            source_metadata_ref=request.source_metadata_ref,
        )
    if request.access_status in {AccessStatus.UNAVAILABLE, AccessStatus.RESTRICTED}:
        return EvidenceAccessEvaluation(
            accessible=False,
            source_access_applicable=True,
            outcome=Outcome.UNAVAILABLE,
            state_code=StateCode.E_04,
            allowed_actions=_ACCESS_UNAVAILABLE_ACTIONS,
            input_disposition=InputDisposition.NOT_COMMITTED,
            source_metadata_ref=request.source_metadata_ref,
        )
    return EvidenceAccessEvaluation(
        accessible=False,
        source_access_applicable=True,
        outcome=Outcome.FAILED,
        state_code=StateCode.E_05,
        allowed_actions=_ACCESS_FAILURE_ACTIONS,
        input_disposition=InputDisposition.NOT_COMMITTED,
        source_metadata_ref=request.source_metadata_ref,
        error_code=ErrorCode.SOURCE_ACCESS_CHECK_FAILED,
    )
