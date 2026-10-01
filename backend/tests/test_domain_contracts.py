from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from pydantic import ValidationError

from maintenance_platform.contracts import (
    EquipmentContext,
    EvidenceMatch,
    EvidenceSelection,
    FollowupExchange,
    KnowledgeQuery,
    KnowledgeRecord,
    ObservationItem,
    PolicyDecision,
    ReportDraft,
    ReviewRecord,
    SessionContext,
    SituationIntake,
    SituationSummary,
    SourceRecord,
    TimeExpression,
)


NOW = datetime(2026, 9, 21, 9, 0, tzinfo=UTC)


def valid_models() -> list[object]:
    equipment = EquipmentContext(
        system_scope="sea_water_cooling",
        equipment_type="strainer",
        functional_label="사용 중인 스트레이너",
        functional_location="출구 측 현장 계기",
        operating_state="running",
    )
    observation_time = TimeExpression(
        time_kind="relative",
        display_text="약 10분 전",
        reference_time=NOW,
    )
    observation = ObservationItem(
        observation_id="obs-1",
        field_key="differential_pressure",
        value_kind="number",
        value=1.2,
        unit="사용자 표현 단위",
        measurement_point="입구·출구 현장 계기",
        observed_time=observation_time,
        trend="rising",
        quality_state="observed",
        origin_type="narrative",
        origin_ref="intake-1",
    )
    session = SessionContext(
        session_id="session-opaque-1",
        created_at=NOW,
        last_activity_at=NOW,
        idle_expires_at=NOW + timedelta(minutes=60),
        absolute_expires_at=NOW + timedelta(hours=24),
        current_flow="situation",
        current_screen="SC-02",
        state_code="N-02",
        policy_version="policy-v1",
        copy_version="copy-v1",
    )
    decision = PolicyDecision(
        decision_id="decision-1",
        decision_code="allow",
        allowed_actions=["enter_situation"],
        policy_version="policy-v1",
        evaluated_at=NOW,
    )
    intake = SituationIntake(
        intake_id="intake-1",
        original_narrative="스트레이너 주변에서 차압 상승을 관찰했습니다.",
        observer_role="초급 기관사",
        equipment_context=equipment,
        observation_time=observation_time,
        safety_responses=["personnel_risk_not_observed"],
        created_at=NOW,
        updated_at=NOW,
    )
    followup = FollowupExchange(
        question_id="question-1",
        target_field_key="alarm_state",
        template_key="followup.alarm_state",
        copy_version="copy-v1",
        purpose_code="complete_observation",
        priority=1,
        response_state="answered",
        answer_value=False,
        observation_refs=["obs-2"],
        answered_at=NOW,
    )
    summary = SituationSummary(
        summary_id="summary-1",
        summary_version=1,
        intake_id="intake-1",
        observed_refs=["obs-1"],
        received_refs=[],
        estimated_refs=[],
        unknown_refs=["sea_state"],
        conflict_groups=[],
        reporting_status_ref="obs-reporting-1",
        performed_action_refs=[],
        confirmation_state="confirmed",
        confirmed_at=NOW,
    )
    query = KnowledgeQuery(
        query_id="query-1",
        entry_mode="from_summary",
        knowledge_category="fault_knowledge",
        summary_id="summary-1",
        summary_version=1,
        context_observation_refs=["obs-1"],
        excluded_context_codes=["equipment_unique_identifier"],
        catalog_version="catalog-v1",
        created_at=NOW,
    )
    source = SourceRecord(
        source_id="source-1",
        source_type="official_investigation",
        title="가상 공개 사고자료",
        issuing_body="가상 조사기관",
        document_identifier="SYNTHETIC-METADATA-001",
        published_on=date(2026, 1, 1),
        relevant_locations=["3절"],
        public_url="https://example.invalid/source-1",
        rights_status="public_metadata_only",
        access_status="unchecked",
        record_status="active",
    )
    knowledge = KnowledgeRecord(
        knowledge_id="knowledge-1",
        record_version=1,
        material_kind="reviewed_source",
        evidence_type="official",
        summary_text="스트레이너 관련 관찰 항목을 정리한 검토용 요약입니다.",
        equipment_scope="sea_water_cooling_strainer",
        phenomenon_scope=["differential_pressure_change"],
        applicability_conditions=["equipment_scope_match"],
        limitations=["normal_range_not_defined"],
        source_refs=["source-1"],
        review_state="internally_prepared",
        review_refs=["review-1"],
        record_status="active",
    )
    review = ReviewRecord(
        review_id="review-1",
        knowledge_id="knowledge-1",
        reviewer_role_code="internal_reviewer",
        review_result="approved",
        reviewed_at=NOW,
        resulting_version=1,
    )
    match = EvidenceMatch(
        match_id="match-1",
        query_id="query-1",
        knowledge_id="knowledge-1",
        knowledge_version=1,
        relevance_level="direct",
        match_reason_codes=["equipment_scope_match"],
        applicability_display="equipment_match",
        limitation_refs=["normal_range_not_defined"],
        display_order=1,
        created_at=NOW,
    )
    selection = EvidenceSelection(
        selection_id="selection-1",
        match_id="match-1",
        summary_id="summary-1",
        summary_version=1,
        selected_at=NOW,
        limitation_acknowledged=True,
    )
    draft = ReportDraft(
        draft_id="draft-1",
        draft_version=1,
        summary_id="summary-1",
        summary_version=1,
        observation_refs=["obs-1"],
        unknown_refs=["sea_state"],
        evidence_selection_refs=["selection-1"],
        performed_action_refs=[],
        rendered_sections={"observations": "확인된 관찰을 검토용으로 정리했습니다."},
        draft_state="review_only",
        generated_at=NOW,
    )
    return [
        session,
        decision,
        intake,
        equipment,
        observation,
        observation_time,
        followup,
        summary,
        query,
        source,
        knowledge,
        review,
        match,
        selection,
        draft,
    ]


def test_all_15_core_contracts_validate_and_serialize() -> None:
    models = valid_models()

    assert len(models) == 15
    assert all(model.model_dump(mode="json") for model in models)


def test_contracts_reject_unknown_fields() -> None:
    with pytest.raises(ValidationError) as error:
        EquipmentContext(
            system_scope="sea_water_cooling",
            equipment_type="strainer",
            operating_state="unknown",
            diagnostic_result="blocked field",
        )

    assert error.value.errors()[0]["type"] == "extra_forbidden"


def test_system_timestamps_require_timezone() -> None:
    with pytest.raises(ValidationError, match="timezone"):
        PolicyDecision(
            decision_id="decision-1",
            decision_code="allow",
            allowed_actions=[],
            policy_version="policy-v1",
            evaluated_at=datetime(2026, 9, 21, 9, 0),
        )


def test_json_timestamps_require_timezone() -> None:
    payload = """{
        "decision_id": "decision-1",
        "decision_code": "allow",
        "allowed_actions": [],
        "policy_version": "policy-v1",
        "evaluated_at": "2026-09-21T09:00:00"
    }"""

    with pytest.raises(ValidationError, match="timezone"):
        PolicyDecision.model_validate_json(payload)


@pytest.mark.parametrize(
    ("idle_minutes", "absolute_hours"),
    [(61, 24), (60, 25)],
)
def test_session_expiry_limits(idle_minutes: int, absolute_hours: int) -> None:
    with pytest.raises(ValidationError, match="expiry"):
        SessionContext(
            session_id="session-opaque-1",
            created_at=NOW,
            last_activity_at=NOW,
            idle_expires_at=NOW + timedelta(minutes=idle_minutes),
            absolute_expires_at=NOW + timedelta(hours=absolute_hours),
            current_flow="situation",
            current_screen="SC-01",
            state_code="N-01",
            policy_version="policy-v1",
            copy_version="copy-v1",
        )


@pytest.mark.parametrize(
    ("time_kind", "values"),
    [
        ("exact", {}),
        ("relative", {"display_text": "약 10분 전"}),
        ("unknown", {"display_text": "추정값"}),
    ],
)
def test_time_expression_enforces_conditional_fields(
    time_kind: str, values: dict[str, object]
) -> None:
    with pytest.raises(ValidationError):
        TimeExpression(time_kind=time_kind, **values)


def test_unknown_observation_cannot_hide_a_value() -> None:
    with pytest.raises(ValidationError, match="unknown observations"):
        ObservationItem(
            observation_id="obs-unknown",
            field_key="alarm_state",
            value_kind="text",
            value="임의 값",
            quality_state="unknown",
            origin_type="narrative",
            origin_ref="intake-1",
        )


def test_numeric_observation_requires_unit_and_measurement_point() -> None:
    with pytest.raises(ValidationError, match="unit and measurement_point"):
        ObservationItem(
            observation_id="obs-number",
            field_key="pressure",
            value_kind="number",
            value=1.0,
            quality_state="observed",
            origin_type="narrative",
            origin_ref="intake-1",
        )


def test_synthetic_knowledge_cannot_reference_a_real_source() -> None:
    with pytest.raises(ValidationError, match="cannot reference real sources"):
        KnowledgeRecord(
            knowledge_id="knowledge-synthetic",
            record_version=1,
            material_kind="synthetic_validation",
            evidence_type="synthetic",
            summary_text="완전 가상 검증자료",
            equipment_scope="sea_water_cooling_strainer",
            phenomenon_scope=[],
            applicability_conditions=[],
            limitations=["synthetic_only"],
            source_refs=["source-real"],
            review_state="synthetic_only",
            review_refs=["review-synthetic"],
            record_status="active",
        )


def test_report_draft_has_no_diagnostic_or_instruction_fields() -> None:
    fields = set(ReportDraft.model_fields)

    assert "diagnosis" not in fields
    assert "fault_probability" not in fields
    assert "recommended_action" not in fields
    assert "maintenance_procedure" not in fields
