from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from maintenance_platform.contracts.enums import (
    AccessStatus,
    ConfirmationState,
    EntryMode,
    ErrorCode,
    EvidenceType,
    KnowledgeCategory,
    MaterialKind,
    Outcome,
    RelevanceLevel,
    ReviewState,
    StateCode,
)
from maintenance_platform.knowledge import (
    SYNTHETIC_CATALOG_VERSION,
    synthetic_knowledge_repository,
)
from maintenance_platform.rules import (
    EvidenceAccessRequest,
    KnowledgeSearchRequest,
    evaluate_evidence_access,
    search_knowledge,
)


def direct_request(**overrides: object) -> KnowledgeSearchRequest:
    values: dict[str, object] = {
        "query_id": "query-1",
        "entry_mode": EntryMode.DIRECT,
        "knowledge_category": KnowledgeCategory.FAULT_KNOWLEDGE,
        "equipment_scope": "sea_water_cooling_strainer",
        "phenomenon_codes": ("differential_pressure_rising",),
        "expected_catalog_version": SYNTHETIC_CATALOG_VERSION,
    }
    values.update(overrides)
    return KnowledgeSearchRequest(**values)  # type: ignore[arg-type]


def test_repository_is_read_only_and_all_fixtures_are_synthetic_contracts() -> None:
    repository = synthetic_knowledge_repository()
    records = repository.list_active()

    assert isinstance(records, tuple)
    assert len(records) == 2
    assert not hasattr(repository, "add")
    assert not hasattr(repository, "update")
    for record in records:
        contract = record.to_contract()
        assert contract.material_kind == MaterialKind.SYNTHETIC_VALIDATION
        assert contract.evidence_type == EvidenceType.SYNTHETIC
        assert contract.review_state == ReviewState.SYNTHETIC_ONLY
        assert contract.source_refs is None

    with pytest.raises(FrozenInstanceError):
        records[0].title = "changed"  # type: ignore[misc]


def test_same_query_returns_same_match_order() -> None:
    repository = synthetic_knowledge_repository()
    request = direct_request(
        phenomenon_codes=("differential_pressure_rising",),
        context_codes=("measurement_context",),
        query_terms=("차압",),
    )

    first = search_knowledge(request, repository)
    second = search_knowledge(request, repository)

    assert first == second
    assert first.outcome == Outcome.COMPLETED
    assert first.state_code == StateCode.N_03
    assert [match.display_order for match in first.matches] == [1]
    assert first.matches[0].knowledge_id == "fixture-strainer-observation-001"
    assert first.matches[0].relevance_level == RelevanceLevel.DIRECT


def test_category_and_equipment_scope_are_strict_filters() -> None:
    repository = synthetic_knowledge_repository()
    result = search_knowledge(
        direct_request(
            knowledge_category=KnowledgeCategory.MAINTENANCE_KNOWLEDGE,
            phenomenon_codes=("recent_approved_action",),
        ),
        repository,
    )

    assert tuple(match.knowledge_id for match in result.matches) == (
        "fixture-strainer-reporting-002",
    )

    out_of_scope = search_knowledge(
        direct_request(equipment_scope="another_equipment"), repository
    )
    assert out_of_scope.state_code == StateCode.E_03
    assert out_of_scope.matches == ()


def test_context_and_normalized_terms_have_stable_non_causal_relevance() -> None:
    repository = synthetic_knowledge_repository()

    context_result = search_knowledge(
        direct_request(phenomenon_codes=(), context_codes=("alarm_state",)),
        repository,
    )
    term_result = search_knowledge(
        direct_request(phenomenon_codes=(), query_terms=("경보",)),
        repository,
    )

    assert context_result.matches[0].relevance_level == RelevanceLevel.SIMILAR
    assert term_result.matches[0].relevance_level == RelevanceLevel.REFERENCE
    assert "cause" not in " ".join(context_result.matches[0].match_reason_codes)


def test_successful_empty_search_is_e03_without_generated_fallback() -> None:
    result = search_knowledge(
        direct_request(phenomenon_codes=("unsupported_observation",)),
        synthetic_knowledge_repository(),
    )

    assert result.accepted is True
    assert result.outcome == Outcome.NO_RESULT
    assert result.state_code == StateCode.E_03
    assert result.matches == ()
    assert result.error_code is None


def test_missing_search_context_is_e01_not_e03() -> None:
    result = search_knowledge(
        direct_request(phenomenon_codes=()), synthetic_knowledge_repository()
    )

    assert result.accepted is False
    assert result.outcome == Outcome.NEEDS_INPUT
    assert result.state_code == StateCode.E_01
    assert result.error_code == ErrorCode.REQUIRED_FIELD_MISSING


def test_summary_search_requires_confirmed_current_summary() -> None:
    repository = synthetic_knowledge_repository()
    request = KnowledgeSearchRequest(
        query_id="query-summary-1",
        entry_mode=EntryMode.FROM_SUMMARY,
        knowledge_category=KnowledgeCategory.FAULT_KNOWLEDGE,
        equipment_scope="sea_water_cooling_strainer",
        phenomenon_codes=("differential_pressure_rising",),
        summary_id="summary-1",
        summary_version=2,
        current_summary_version=2,
        summary_confirmation_state=ConfirmationState.CONFIRMED,
        expected_catalog_version=SYNTHETIC_CATALOG_VERSION,
    )

    assert search_knowledge(request, repository).accepted is True

    stale = KnowledgeSearchRequest(
        query_id="query-summary-2",
        entry_mode=EntryMode.FROM_SUMMARY,
        knowledge_category=KnowledgeCategory.FAULT_KNOWLEDGE,
        equipment_scope="sea_water_cooling_strainer",
        phenomenon_codes=("differential_pressure_rising",),
        summary_id="summary-1",
        summary_version=1,
        current_summary_version=2,
        summary_confirmation_state=ConfirmationState.CONFIRMED,
        expected_catalog_version=SYNTHETIC_CATALOG_VERSION,
    )
    result = search_knowledge(stale, repository)
    assert result.accepted is False
    assert result.error_code == ErrorCode.SUMMARY_VERSION_CONFLICT
    assert result.matches == ()


def test_catalog_version_conflict_returns_no_matches() -> None:
    result = search_knowledge(
        direct_request(expected_catalog_version="stale-catalog"),
        synthetic_knowledge_repository(),
    )

    assert result.accepted is False
    assert result.outcome == Outcome.CONFLICT
    assert result.error_code == ErrorCode.KNOWLEDGE_VERSION_CONFLICT
    assert result.conflict_field_key == "catalog_version"
    assert result.matches == ()


@pytest.mark.parametrize("status", [AccessStatus.UNAVAILABLE, AccessStatus.RESTRICTED])
def test_source_metadata_with_unavailable_access_is_e04(status: AccessStatus) -> None:
    result = evaluate_evidence_access(
        EvidenceAccessRequest(
            material_kind=MaterialKind.REVIEWED_SOURCE,
            source_metadata_ref="source-metadata-1",
            access_status=status,
        )
    )

    assert result.accessible is False
    assert result.outcome == Outcome.UNAVAILABLE
    assert result.state_code == StateCode.E_04
    assert result.source_metadata_ref == "source-metadata-1"
    assert result.error_code is None


def test_unchecked_source_is_e05_not_e03_or_e04() -> None:
    result = evaluate_evidence_access(
        EvidenceAccessRequest(
            material_kind=MaterialKind.REVIEWED_SOURCE,
            source_metadata_ref="source-metadata-1",
            access_status=AccessStatus.UNCHECKED,
        )
    )

    assert result.outcome == Outcome.FAILED
    assert result.state_code == StateCode.E_05
    assert result.error_code == ErrorCode.SOURCE_ACCESS_CHECK_FAILED


def test_synthetic_fixture_has_no_external_source_access_contract() -> None:
    result = evaluate_evidence_access(
        EvidenceAccessRequest(material_kind=MaterialKind.SYNTHETIC_VALIDATION)
    )

    assert result.accessible is True
    assert result.source_access_applicable is False
    assert result.state_code == StateCode.N_03
    assert result.source_metadata_ref is None


def test_direct_search_rejects_summary_context() -> None:
    with pytest.raises(ValueError, match="direct search"):
        direct_request(summary_id="summary-1", summary_version=1)
