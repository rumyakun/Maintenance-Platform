"""7-5 HTTP boundaries after a full situation/search/selection/report flow."""

from copy import deepcopy
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from maintenance_platform.app import create_app
from maintenance_platform.knowledge import SqliteSyntheticKnowledgeRepository, create_synthetic_catalog
from maintenance_platform.services import SessionService
from test_api import FakeClock, operation_body, post_operation, prepare_confirmed_summary, start, start_body


def current(client, sid):
    response = post_operation(client, sid, "sync_session_state", f"sync-{uuid4()}")
    assert response.status_code == 200
    return response.json()


def latest(client, sid, operation, payload=None):
    state = current(client, sid)
    response = post_operation(client, sid, operation, f"{operation}-{uuid4()}", payload=payload,
                              expected_state=state["state_code"], expected_versions=state["data"]["current_versions"])
    assert response.status_code == 200
    return response.json()


def full_report(client, sid):
    prepare_confirmed_summary(client, sid)
    result = latest(client, sid, "search_knowledge", {
        "entry_mode": "from_summary", "knowledge_category": "fault_knowledge",
        "equipment_scope": "sea_water_cooling_strainer", "query_terms": ["차압"],
    })
    latest(client, sid, "open_evidence", {"match_id": result["data"]["matches"][0]["match_id"]})
    latest(client, sid, "select_evidence", {"match_id": result["data"]["matches"][0]["match_id"], "limitation_acknowledged": True})
    latest(client, sid, "build_report_draft")
    state = current(client, sid)
    assert state["data"]["snapshot"]["selections"]
    assert state["data"]["snapshot"]["report_draft"]
    return state


@pytest.fixture(params=["memory", "sqlite"])
def api(request, tmp_path):
    clock = FakeClock()
    repository = None
    if request.param == "sqlite":
        path = tmp_path / "synthetic.sqlite3"
        create_synthetic_catalog(path)
        repository = SqliteSyntheticKnowledgeRepository(path)
    service = SessionService(clock=clock, repository=repository)
    with TestClient(create_app(service), raise_server_exceptions=False) as client:
        yield client, clock, service


@pytest.mark.parametrize("expiry", ["idle", "absolute"])
def test_expiry_discards_full_report_and_replay_caches(api, expiry):
    client, clock, service = api
    sid = start(client)["session"]["session_id"]
    state = full_report(client, sid)
    if expiry == "idle":
        clock.advance(minutes=60)
    else:
        # Keep the session active until the absolute lifetime; sync must not extend it.
        for _ in range(23):
            clock.advance(minutes=59)
            current(client, sid)
        clock.advance(minutes=59)
        current(client, sid)
        clock.advance(minutes=24)
    stale = operation_body(sid, "acknowledge_draft_review", "expired-review", expected_state=state["state_code"],
                           expected_versions=state["data"]["current_versions"])
    expired = client.post("/api/v1/session-operations", json=stale)
    assert expired.status_code == 410
    assert expired.headers["cache-control"] == "no-store"
    assert expired.json().get("data") is None
    assert service.store.active_count() == 0
    assert not service.store._start_cache
    for operation in ("sync_session_state", "build_report_draft", "acknowledge_draft_review"):
        response = post_operation(client, sid, operation, f"after-{operation}")
        assert response.status_code == 410
        assert response.json().get("data") is None
    fresh = start(client, "fresh-start")["session"]["session_id"]
    snapshot = current(client, fresh)["data"]["snapshot"]
    assert snapshot["intake"] is None and snapshot["report_draft"] is None
    assert snapshot["matches"] == snapshot["selections"] == []


def test_process_memory_reset_does_not_recover_report_or_start_cache(api):
    client, _, service = api
    sid = start(client)["session"]["session_id"]
    full_report(client, sid)
    service.store.clear()  # Same memory loss as app shutdown/process replacement.
    assert post_operation(client, sid, "sync_session_state", "after-reset").status_code == 410
    fresh = client.post("/api/v1/sessions/start", json=start_body()).json()
    assert fresh["replayed"] is False
    assert fresh["session"]["session_id"] != sid
    assert current(client, fresh["session"]["session_id"])["data"]["snapshot"]["intake"] is None


@pytest.mark.parametrize("question,state", [
    ("보일러 주변 연기 관찰, 스트레이너 청소 방법 알려줘", "B-01"),
    ("보일러 기록과 스트레이너 청소 방법 알려줘", "B-02"),
    ("보일러 기록", "B-03"),
])
def test_hold_priority_after_report_hides_content_and_requires_explicit_restart(api, question, state):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    full_report(client, sid)
    held = latest(client, sid, "search_knowledge", {
        "entry_mode": "from_summary", "knowledge_category": "fault_knowledge",
        "equipment_scope": "sea_water_cooling_strainer", "query_terms": ["차압"], "question_text": question,
    })
    assert held["state_code"] == state
    assert current(client, sid)["data"]["snapshot"] is None
    attempted = latest(client, sid, "build_report_draft")
    assert attempted["outcome"] == "blocked" and attempted["state_code"] == state
    restarted = latest(client, sid, "restart_after_hold", {"target_state": "N-01"})
    assert restarted["state_code"] == "N-01"
    snapshot = current(client, sid)["data"]["snapshot"]
    assert snapshot["intake"] is snapshot["summary"] is snapshot["knowledge_query"] is snapshot["report_draft"] is None
    assert snapshot["observations"] == snapshot["matches"] == snapshot["selections"] == []


def test_rejected_identifier_never_enters_report_or_request_cache(api, caplog):
    client, clock, service = api
    sid = start(client)["session"]["session_id"]
    before = full_report(client, sid)
    marker = "IMO1234567"  # Deliberately synthetic validation input.
    response = post_operation(client, sid, "search_knowledge", "discarded-search", expected_state=before["state_code"],
                              expected_versions=before["data"]["current_versions"], payload={
                                  "entry_mode": "from_summary", "knowledge_category": "fault_knowledge",
                                  "equipment_scope": "sea_water_cooling_strainer", "query_terms": ["차압"], "question_text": marker})
    assert response.status_code == 422 and response.json()["input_disposition"] == "discarded"
    assert marker not in response.text and marker not in caplog.text
    saved = service.store.transact(sid, now=clock(), callback=lambda session: (deepcopy(session), False))
    assert "discarded-search" not in saved.requests
    assert marker not in repr(saved)
    # Legitimate pre-existing objects remain server-owned; the rejected input was never committed.
    assert current(client, sid)["data"]["snapshot"] == before["data"]["snapshot"]
