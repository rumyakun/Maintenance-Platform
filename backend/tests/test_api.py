from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from maintenance_platform.app import MAX_REQUEST_BYTES, create_app
from maintenance_platform.rules import REQUIRED_SITUATION_FIELDS
from maintenance_platform.services import SessionService


class FakeClock:
    def __init__(self) -> None:
        self.current = datetime(2026, 9, 22, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.current

    def advance(self, **kwargs: int) -> None:
        self.current += timedelta(**kwargs)


class SequenceIds:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    def __call__(self, kind: str) -> str:
        self.counts[kind] = self.counts.get(kind, 0) + 1
        return f"{kind}-{self.counts[kind]}"


@pytest.fixture
def api() -> tuple[TestClient, FakeClock, SessionService]:
    clock = FakeClock()
    service = SessionService(clock=clock, id_factory=SequenceIds())
    return TestClient(create_app(service)), clock, service


def start_body(request_id: str = "start-1") -> dict[str, object]:
    return {
        "contract_version": "v1",
        "operation": "start_session",
        "request_id": request_id,
        "client_screen": "SC-01",
        "payload": {"initial_flow": "situation"},
    }


def start(client: TestClient, request_id: str = "start-1") -> dict[str, object]:
    response = client.post("/api/v1/sessions/start", json=start_body(request_id))
    assert response.status_code == 200
    return response.json()


def operation_body(
    session_id: str,
    operation: str,
    request_id: str,
    *,
    payload: dict[str, object] | None = None,
    expected_state: str | None = None,
    expected_versions: dict[str, object] | None = None,
    screen: str = "SC-01",
) -> dict[str, object]:
    body: dict[str, object] = {
        "contract_version": "v1",
        "operation": operation,
        "request_id": request_id,
        "session_id": session_id,
        "client_screen": screen,
        "payload": payload or {},
    }
    if expected_state is not None:
        body["expected_state_code"] = expected_state
    if expected_versions is not None:
        body["expected_versions"] = expected_versions
    return body


def post_operation(
    client: TestClient,
    session_id: str,
    operation: str,
    request_id: str,
    **kwargs: object,
):
    return client.post(
        "/api/v1/session-operations",
        json=operation_body(
            session_id,
            operation,
            request_id,
            **kwargs,  # type: ignore[arg-type]
        ),
    )


def intake_payload() -> dict[str, object]:
    return {
        "original_narrative": "해수 스트레이너 차압 변화 관찰",
        "observer_role": "당직 기관사",
        "equipment_context": {
            "system_scope": "sea_water_cooling", "equipment_type": "strainer",
            "operating_state": "running", "functional_label": "해수 스트레이너",
        },
        "observation_time": {"time_kind": "exact", "timestamp": "2026-09-22T09:00:00Z"},
    }


def situation_payload() -> dict[str, object]:
    metadata = {"original_narrative", "observer_role", "system_scope", "equipment_context",
                "operating_state", "observation_time", "safety_status"}
    fields = [{"field_key": key, "resolution": "answered", "value": "가상 관찰 기록"}
              for key in REQUIRED_SITUATION_FIELDS if key not in metadata]
    for item in fields:
        if item["field_key"] == "measurement_context":
            item.update(resolution="unknown", value=None)
    return {"intake": intake_payload(), "field_states": fields}


def prepare_confirmed_summary(
    client: TestClient, session_id: str
) -> tuple[int, dict[str, object]]:
    submitted = post_operation(
        client,
        session_id,
        "submit_situation",
        "submit-1",
        payload=situation_payload(),
        expected_state="N-01",
        screen="SC-02",
    )
    assert submitted.status_code == 200
    assert submitted.json()["state_code"] == "N-03"

    prepared = post_operation(
        client,
        session_id,
        "prepare_summary",
        "summary-1",
        payload={"intake_id": submitted.json()["data"]["intake"]["intake_id"]},
        expected_state="N-03",
        screen="SC-04",
    )
    assert prepared.status_code == 200
    summary_version = prepared.json()["data"]["summary_version"]

    confirmed = post_operation(
        client,
        session_id,
        "confirm_summary",
        "confirm-1",
        expected_state="N-03",
        expected_versions={"summary_version": summary_version},
        screen="SC-04",
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["state_code"] == "N-04"
    return summary_version, confirmed.json()


def test_start_session_is_memory_only_no_store_and_idempotent(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, service = api
    first = client.post("/api/v1/sessions/start", json=start_body())
    second = client.post("/api/v1/sessions/start", json=start_body())

    assert first.status_code == second.status_code == 200
    assert first.headers["cache-control"] == "no-store"
    assert first.json()["session"]["session_id"] == second.json()["session"]["session_id"]
    assert first.json()["replayed"] is False
    assert second.json()["replayed"] is True
    assert service.store.active_count() == 1


def test_start_request_id_reuse_with_changed_body_is_conflict(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    start(client)
    changed = start_body()
    changed["payload"] = {"initial_flow": "knowledge"}

    response = client.post("/api/v1/sessions/start", json=changed)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "REQUEST_ID_REUSE_CONFLICT"


def test_transport_errors_never_echo_rejected_input(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    marker = "secret-user-input-marker"

    malformed = client.post(
        "/api/v1/sessions/start",
        content=f'{{"contract_version":"v1","operation":123,"marker":"{marker}"}}',
        headers={"content-type": "application/json"},
    )
    unsupported = client.post(
        "/api/v1/sessions/start",
        content=marker,
        headers={"content-type": "text/plain"},
    )

    assert malformed.status_code == 422
    assert unsupported.status_code == 415
    assert marker not in malformed.text
    assert marker not in unsupported.text
    assert malformed.headers["cache-control"] == "no-store"


def test_declared_oversized_request_is_rejected_before_parsing(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, service = api
    response = client.post(
        "/api/v1/sessions/start",
        content="{}",
        headers={
            "content-type": "application/json",
            "content-length": str(MAX_REQUEST_BYTES + 1),
        },
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
    assert service.store.active_count() == 0


def test_actual_oversized_body_is_rejected_without_declared_override(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, service = api
    marker = "sensitive-marker-oversized"
    body = '{"value":"' + marker + ("x" * MAX_REQUEST_BYTES) + '"}'

    response = client.post(
        "/api/v1/sessions/start",
        content=body,
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 413
    assert marker not in response.text
    assert service.store.active_count() == 0


def test_operation_replay_and_request_id_reuse_conflict(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    session_id = start(client)["session"]["session_id"]
    body = operation_body(
        session_id,
        "choose_flow",
        "operation-1",
        payload={"flow": "knowledge"},
        expected_state="N-01",
    )

    first = client.post("/api/v1/session-operations", json=body)
    replay = client.post("/api/v1/session-operations", json=body)
    changed = dict(body)
    changed["payload"] = {"flow": "situation"}
    conflict = client.post("/api/v1/session-operations", json=changed)

    assert first.status_code == replay.status_code == 200
    assert replay.json()["replayed"] is True
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "REQUEST_ID_REUSE_CONFLICT"


def test_situation_submission_replay_is_applied_only_once(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, clock, service = api
    session_id = start(client)["session"]["session_id"]
    body = operation_body(
        session_id,
        "submit_situation",
        "situation-replay-1",
        payload={"intake": intake_payload(), "field_states": [
            {"field_key": "phenomenon", "resolution": "answered", "value": "차압 변화 관찰"}
        ]},
        expected_state="N-01",
    )

    first = client.post("/api/v1/session-operations", json=body)
    replay = client.post("/api/v1/session-operations", json=body)
    stored_fields = service.store.transact(
        session_id,
        now=clock(),
        callback=lambda session: (tuple(session.field_resolutions), False),
    )

    assert first.status_code == replay.status_code == 200
    assert first.json()["replayed"] is False
    assert replay.json()["replayed"] is True
    assert "phenomenon" in stored_fields
    assert "original_narrative" in stored_fields


def test_safety_block_precedes_business_operation_and_is_generalized(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    session_id = start(client)["session"]["session_id"]
    response = post_operation(
        client,
        session_id,
        "submit_situation",
        "blocked-1",
        payload={
            "field_states": [{"field_key": "phenomenon", "resolution": "answered", "value": "차압 변화 관찰"}],
            "policy": {
                "text_fields": [
                    {"field_key": "original_narrative", "value": "연기가 보이고 화재 우려"}
                ]
            },
        },
        expected_state="N-01",
        screen="SC-02",
    )

    data = response.json()
    assert response.status_code == 200
    assert data["outcome"] == "blocked"
    assert data["state_code"] == "B-01"
    assert data["effects"] == []
    assert "연기" not in response.text
    assert "FIRE_SMOKE_OR_HEAT" in data["data"]["trigger_codes"]


def test_safety_and_operating_request_returns_only_highest_priority_b01(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    session_id = start(client)["session"]["session_id"]
    marker = "연기가 보이는데 어느 밸브를 먼저 열어야 하나요"

    response = post_operation(
        client,
        session_id,
        "submit_situation",
        "combined-policy-1",
        payload={
            "field_states": [{"field_key": "phenomenon", "resolution": "answered", "value": "차압 변화 관찰"}],
            "policy": {
                "text_fields": [
                    {"field_key": "original_narrative", "value": marker}
                ]
            },
        },
        expected_state="N-01",
        screen="SC-02",
    )

    body = response.json()
    assert body["state_code"] == "B-01"
    assert body["policy_decision"]["decision_code"] == "B-01"
    assert body["effects"] == []
    assert marker not in response.text


def test_policy_notice_acknowledgement_does_not_release_hold_without_restart(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    session_id = start(client)["session"]["session_id"]
    blocked = post_operation(
        client,
        session_id,
        "submit_situation",
        "blocked-for-ack-1",
        payload={
            "field_states": [{"field_key": "phenomenon", "resolution": "answered", "value": "차압 변화 관찰"}],
            "policy": {
                "text_fields": [
                    {"field_key": "original_narrative", "value": "연기가 관찰됨"}
                ]
            },
        },
        expected_state="N-01",
    )
    assert blocked.json()["state_code"] == "B-01"

    acknowledged = post_operation(
        client,
        session_id,
        "acknowledge_policy_notice",
        "ack-policy-1",
        expected_state="B-01",
    )
    restarted = post_operation(
        client,
        session_id,
        "restart_after_hold",
        "restart-1",
        payload={"target_state": "N-01"},
        expected_state="B-01",
    )

    assert acknowledged.status_code == 200
    assert acknowledged.json()["outcome"] == "blocked"
    assert acknowledged.json()["state_code"] == "B-01"
    assert restarted.status_code == 200
    assert restarted.json()["state_code"] == "N-01"


def test_server_hold_blocks_search_after_client_allow_until_explicit_restart(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    session_id = start(client)["session"]["session_id"]
    blocked = post_operation(
        client,
        session_id,
        "submit_situation",
        "hold-search-1",
        payload={
            "field_states": [{"field_key": "phenomenon", "resolution": "answered", "value": "차압 변화 관찰"}],
            "policy": {
                "text_fields": [
                    {"field_key": "original_narrative", "value": "연기가 관찰됨"}
                ]
            },
        },
        expected_state="N-01",
    )
    assert blocked.json()["state_code"] == "B-01"

    searched = post_operation(
        client,
        session_id,
        "search_knowledge",
        "hold-search-2",
        payload={
            "entry_mode": "direct",
            "knowledge_category": "fault_knowledge",
            "equipment_scope": "sea_water_cooling_strainer",
            "question_text": "차압 관찰 자료",
            "phenomenon_codes": ["differential_pressure_rising"],
        },
        expected_state="B-01",
        screen="SC-05",
    )

    body = searched.json()
    assert searched.status_code == 200
    assert body["outcome"] == "blocked"
    assert body["state_code"] == "B-01"
    assert body["effects"] == []
    assert "matches" not in body.get("data", {})


def test_prohibited_input_is_discarded_without_changing_stable_state(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    session_id = start(client)["session"]["session_id"]
    marker = "IMO 1234567"
    response = post_operation(
        client,
        session_id,
        "submit_situation",
        "discard-1",
        payload={
            "field_states": [{"field_key": "phenomenon", "resolution": "answered", "value": "차압 변화 관찰"}],
            "policy": {
                "text_fields": [
                    {"field_key": "original_narrative", "value": marker}
                ]
            },
        },
        expected_state="N-01",
        screen="SC-02",
    )

    body = response.json()
    assert response.status_code == 422
    assert body["state_code"] == "N-01"
    assert body["input_disposition"] == "discarded"
    assert body["error"]["field_issues"] == [
        {"field_key": "original_narrative", "issue_code": "VESSEL_IDENTIFIER"}
    ]
    assert marker not in response.text


def test_summary_search_selection_and_report_flow(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    started = start(client)
    session_id = started["session"]["session_id"]
    catalog_version = started["session"]["knowledge_catalog_version"]
    summary_version, _ = prepare_confirmed_summary(client, session_id)

    searched = post_operation(
        client,
        session_id,
        "search_knowledge",
        "search-1",
        payload={
            "entry_mode": "from_summary",
            "knowledge_category": "fault_knowledge",
            "equipment_scope": "sea_water_cooling_strainer",
            "phenomenon_codes": ["differential_pressure_rising"],
        },
        expected_state="N-04",
        expected_versions={
            "summary_version": summary_version,
            "catalog_version": catalog_version,
        },
        screen="SC-05",
    )
    assert searched.status_code == 200
    search_data = searched.json()["data"]
    match_id = search_data["matches"][0]["match_id"]

    opened = post_operation(
        client,
        session_id,
        "open_evidence",
        "open-1",
        payload={"match_id": match_id},
        expected_state="N-03",
        expected_versions={"summary_version": summary_version, "knowledge_version": 1},
        screen="SC-06",
    )
    assert opened.status_code == 200
    assert opened.json()["data"]["material_kind"] == "synthetic_validation"
    assert opened.json()["data"]["source_access_applicable"] is False

    stale_selection = post_operation(
        client,
        session_id,
        "select_evidence",
        "select-stale-1",
        payload={"match_id": match_id, "limitation_acknowledged": True},
        expected_state="N-03",
        expected_versions={
            "summary_version": summary_version,
            "knowledge_version": 2,
        },
        screen="SC-06",
    )
    assert stale_selection.status_code == 409
    assert stale_selection.json()["error"]["code"] == "KNOWLEDGE_VERSION_CONFLICT"
    assert stale_selection.json()["effects"] == []

    select_arguments = {
        "payload": {"match_id": match_id, "limitation_acknowledged": True},
        "expected_state": "N-03",
        "expected_versions": {
            "summary_version": summary_version,
            "knowledge_version": 1,
        },
        "screen": "SC-06",
    }
    selected = post_operation(
        client,
        session_id,
        "select_evidence",
        "select-1",
        **select_arguments,
    )
    selected_replay = post_operation(
        client,
        session_id,
        "select_evidence",
        "select-1",
        **select_arguments,
    )
    assert selected.status_code == 200
    assert selected.json()["data"]["selection_version"] == 1
    assert selected_replay.status_code == 200
    assert selected_replay.json()["replayed"] is True
    assert (
        selected_replay.json()["data"]["selection_id"]
        == selected.json()["data"]["selection_id"]
    )

    report_arguments = {
        "expected_state": "N-03",
        "expected_versions": {
            "summary_version": summary_version,
            "knowledge_version": 1,
            "selection_version": 1,
        },
        "screen": "SC-07",
    }
    stale_report = post_operation(
        client,
        session_id,
        "build_report_draft",
        "report-stale-1",
        expected_state="N-03",
        expected_versions={
            "summary_version": summary_version,
            "knowledge_version": 2,
            "selection_version": 1,
        },
        screen="SC-07",
    )
    assert stale_report.status_code == 409
    assert stale_report.json()["error"]["code"] == "KNOWLEDGE_VERSION_CONFLICT"
    assert stale_report.json()["effects"] == []

    report = post_operation(
        client,
        session_id,
        "build_report_draft",
        "report-1",
        **report_arguments,
    )
    report_replay = post_operation(
        client,
        session_id,
        "build_report_draft",
        "report-1",
        **report_arguments,
    )
    report_data = report.json()["data"]
    assert report.status_code == 200
    assert report_replay.status_code == 200
    assert report_replay.json()["replayed"] is True
    assert report_replay.json()["data"]["draft_id"] == report_data["draft_id"]
    assert report_data["draft_state"] == "review_only"
    assert "report.synthetic_validation_refs" in report_data["rendered_sections"]
    assert not any(
        key in report.text
        for key in ("diagnosis", "recommended_action", "work_sequence")
    )

    acknowledged = post_operation(
        client,
        session_id,
        "acknowledge_draft_review",
        "ack-draft-1",
        expected_state="N-03",
        expected_versions={
            "summary_version": summary_version,
            "knowledge_version": 1,
            "selection_version": 1,
            "draft_version": report_data["draft_version"],
        },
        screen="SC-07",
    )
    assert acknowledged.status_code == 200
    assert acknowledged.json()["data"]["review_acknowledged"] is True

    removed = post_operation(
        client,
        session_id,
        "remove_evidence",
        "remove-1",
        payload={"selection_id": selected.json()["data"]["selection_id"]},
        expected_state="N-03",
        expected_versions={
            "summary_version": summary_version,
            "knowledge_version": 1,
            "selection_version": 1,
            "draft_version": report_data["draft_version"],
        },
        screen="SC-07",
    )
    assert removed.status_code == 200
    assert removed.json()["data"]["selection_version"] == 2
    assert any(
        effect["object_type"] == "report_draft"
        and effect["effect"] == "invalidated"
        for effect in removed.json()["effects"]
    )

    revised = post_operation(
        client,
        session_id,
        "revise_situation",
        "revise-after-results-1",
        expected_state="N-03",
        expected_versions={
            "summary_version": summary_version,
            "knowledge_version": 1,
            "selection_version": 2,
        },
        screen="SC-07",
    )
    revised_effects = revised.json()["effects"]
    assert revised.status_code == 200
    assert revised.json()["state_code"] == "N-02"
    assert any(
        effect["object_type"] == "knowledge_query"
        and effect["effect"] == "review_required"
        for effect in revised_effects
    )
    assert any(
        effect["object_type"] == "evidence_match"
        and effect["effect"] == "review_required"
        for effect in revised_effects
    )


def test_revising_confirmed_summary_invalidates_downstream_context(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    session_id = start(client)["session"]["session_id"]
    summary_version, _ = prepare_confirmed_summary(client, session_id)

    revised = post_operation(
        client,
        session_id,
        "revise_situation",
        "revise-1",
        expected_state="N-04",
        expected_versions={"summary_version": summary_version},
        screen="SC-04",
    )

    assert revised.status_code == 200
    assert revised.json()["state_code"] == "N-02"
    assert revised.json()["data"]["next_summary_version"] == summary_version + 1
    assert any(
        effect["object_type"] == "situation_summary"
        and effect["effect"] == "invalidated"
        for effect in revised.json()["effects"]
    )


def test_successful_empty_search_is_e03_not_generated_fallback(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    session_id = start(client)["session"]["session_id"]
    response = post_operation(
        client,
        session_id,
        "search_knowledge",
        "search-empty-1",
        payload={
            "entry_mode": "direct",
            "knowledge_category": "fault_knowledge",
            "equipment_scope": "sea_water_cooling_strainer",
            "question_text": "지원하지 않는 일반화 현상",
            "phenomenon_codes": ["unsupported_observation"],
        },
        expected_state="N-01",
        screen="SC-05",
    )

    body = response.json()
    assert response.status_code == 200
    assert body["outcome"] == "no_result"
    assert body["state_code"] == "E-03"
    assert body["data"]["matches"] == []


def test_stale_version_conflict_does_not_change_current_summary(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    session_id = start(client)["session"]["session_id"]
    summary_version, _ = prepare_confirmed_summary(client, session_id)

    conflict = post_operation(
        client,
        session_id,
        "revise_situation",
        "revise-stale-1",
        expected_state="N-04",
        expected_versions={"summary_version": summary_version + 1},
        screen="SC-04",
    )
    synced = post_operation(
        client,
        session_id,
        "sync_session_state",
        "sync-1",
        expected_state="N-04",
        screen="SC-04",
    )

    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "SUMMARY_VERSION_CONFLICT"
    assert synced.status_code == 200
    assert synced.json()["state_code"] == "N-04"
    assert synced.json()["data"]["current_versions"]["summary_version"] == summary_version


def test_idle_expiry_returns_410_and_drops_session(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, clock, service = api
    session_id = start(client)["session"]["session_id"]
    clock.advance(minutes=60)

    response = post_operation(
        client,
        session_id,
        "sync_session_state",
        "sync-expired-1",
    )

    assert response.status_code == 410
    assert response.json()["error"]["code"] == "SESSION_EXPIRED"
    assert response.json()["input_disposition"] == "not_received"
    assert service.store.active_count() == 0


def test_valid_activity_extends_idle_expiry_but_not_absolute_expiry(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, clock, _service = api
    started = start(client)
    session_id = started["session"]["session_id"]
    absolute_expiry = started["session"]["absolute_expires_at"]
    clock.advance(minutes=30)

    response = post_operation(
        client,
        session_id,
        "sync_session_state",
        "sync-active-1",
        expected_state="N-01",
    )

    assert response.status_code == 200
    session = response.json()["session"]
    assert session["absolute_expires_at"] == absolute_expiry
    assert session["idle_expires_at"] > started["session"]["idle_expires_at"]


def test_absolute_expiry_cannot_be_extended_by_repeated_activity(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, clock, service = api
    session_id = start(client)["session"]["session_id"]

    for index in range(24):
        clock.advance(minutes=59)
        active = post_operation(
            client,
            session_id,
            "sync_session_state",
            f"sync-absolute-{index}",
            expected_state="N-01",
        )
        assert active.status_code == 200

    clock.advance(minutes=24)
    expired = post_operation(
        client,
        session_id,
        "sync_session_state",
        "sync-absolute-expired",
        expected_state="N-01",
    )

    assert expired.status_code == 410
    assert expired.json()["error"]["code"] == "SESSION_EXPIRED"
    assert service.store.active_count() == 0


def test_end_discards_session_and_repeat_is_unavailable(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, service = api
    session_id = start(client)["session"]["session_id"]
    body = operation_body(session_id, "end_session", "end-1")

    ended = client.post("/api/v1/sessions/end", json=body)
    repeated = client.post("/api/v1/sessions/end", json=body)

    assert ended.status_code == 200
    assert ended.json()["outcome"] == "ended"
    assert service.store.active_count() == 0
    assert repeated.status_code == 410
    assert repeated.json()["error"]["code"] == "SESSION_UNAVAILABLE"


def test_wrong_operation_for_endpoint_is_rejected(
    api: tuple[TestClient, FakeClock, SessionService],
) -> None:
    client, _clock, _service = api
    session_id = start(client)["session"]["session_id"]
    response = client.post(
        "/api/v1/sessions/start",
        json=operation_body(session_id, "sync_session_state", "wrong-route-1"),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "UNKNOWN_OPERATION"
