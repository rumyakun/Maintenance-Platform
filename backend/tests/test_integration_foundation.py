"""Phase 7-2 current-object recovery and contextual action regressions."""

import pytest
from fastapi.testclient import TestClient

from maintenance_platform.app import create_app
from maintenance_platform.services import SessionService
from test_api import FakeClock, post_operation, prepare_confirmed_summary, situation_payload, start


@pytest.fixture
def api():
    clock = FakeClock()
    service = SessionService(clock=clock)
    with TestClient(create_app(service), raise_server_exceptions=False) as client:
        yield client, clock, service


def sync(client, sid, rid="sync"):
    return post_operation(client, sid, "sync_session_state", rid)


def search(client, sid, state="N-01", versions=None, mode="direct"):
    return post_operation(client, sid, "search_knowledge", "search", expected_state=state,
                          expected_versions=versions, payload={
                              "entry_mode": mode, "knowledge_category": "fault_knowledge",
                              "equipment_scope": "sea_water_cooling_strainer",
                              "question_text": "차압 기록", "query_terms": ["차압"],
                          })


def test_empty_snapshot_has_explicit_nulls_and_no_request_history(api):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    response = sync(client, sid)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    snapshot = response.json()["data"]["snapshot"]
    assert snapshot == {"intake": None, "observations": [], "current_observation_ids": {},
                        "followups": [], "summary": None, "knowledge_query": None,
                        "matches": [], "selections": [], "report_draft": None}
    assert "requests" not in response.text
    assert "current_versions" in response.json()["data"]


def test_revision_snapshot_excludes_old_observation_and_answer(api):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    version, _ = prepare_confirmed_summary(client, sid)
    revised = post_operation(client, sid, "revise_situation", "revise", expected_state="N-04",
                             expected_versions={"summary_version": version}).json()
    old_id = revised["data"]["current_observation_ids"]["trend"]
    question = next(q for q in revised["data"]["followups"] if q["target_field_key"] == "trend")
    answered = post_operation(client, sid, "answer_followup", "answer", expected_state="N-02",
                              expected_versions={"summary_version": version}, payload={"field_states": [
                                  {"field_key": "trend", "resolution": "answered", "value": "새 가상 관찰",
                                   "question_id": question["question_id"]}]})
    assert answered.status_code == 200
    snapshot = sync(client, sid).json()["data"]["snapshot"]
    assert old_id not in {o["observation_id"] for o in snapshot["observations"]}
    assert snapshot["summary"]["confirmation_state"] == "invalidated"
    assert snapshot["current_observation_ids"]["trend"] != old_id
    assert len(snapshot["observations"]) == len(snapshot["current_observation_ids"])


@pytest.mark.parametrize("mode", ["direct", "from_summary"])
def test_search_snapshot_and_actions_reflect_summary_context(api, mode):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    version = prepare_confirmed_summary(client, sid)[0] if mode == "from_summary" else None
    result = search(client, sid, "N-04" if version else "N-01",
                    {"summary_version": version} if version else None, mode).json()
    response = sync(client, sid).json()
    assert response["allowed_actions"] == result["allowed_actions"]
    assert "search_knowledge" in response["allowed_actions"]
    assert "confirm_summary" not in response["allowed_actions"]
    assert ("select_evidence" in response["allowed_actions"]) == bool(version)
    assert ("build_report" in response["allowed_actions"]) == bool(version)
    snapshot = response["data"]["snapshot"]
    assert snapshot["knowledge_query"]["query_id"] == result["data"]["query_id"]
    assert len(snapshot["matches"]) == 1
    # Phase 7-4 projects same-version display data from the server repository.
    assert snapshot["matches"][0]["title"] == result["data"]["matches"][0]["title"]


def test_selection_report_and_removed_objects_recover_consistently(api):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    version, _ = prepare_confirmed_summary(client, sid)
    result = search(client, sid, "N-04", {"summary_version": version}, "from_summary").json()
    match = result["data"]["matches"][0]
    selected = post_operation(client, sid, "select_evidence", "select", expected_state="N-03",
                              expected_versions=result["data"]["current_versions"], payload={
                                  "match_id": match["match_id"], "limitation_acknowledged": True}).json()
    report = post_operation(client, sid, "build_report_draft", "report", expected_state="N-03",
                            expected_versions=selected["data"]["current_versions"]).json()
    recovered = sync(client, sid).json()
    assert recovered["data"]["snapshot"]["report_draft"]["draft_id"] == report["data"]["draft_id"]
    assert recovered["data"]["snapshot"]["selections"][0]["selection_id"] == selected["data"]["selection_id"]
    assert "review_draft" in recovered["allowed_actions"]
    removed = post_operation(client, sid, "remove_evidence", "remove", expected_state="N-03",
                             expected_versions=recovered["data"]["current_versions"],
                             payload={"selection_id": selected["data"]["selection_id"]})
    assert removed.status_code == 200
    current = sync(client, sid, "sync-removed").json()
    assert current["data"]["snapshot"]["selections"] == []
    assert current["data"]["snapshot"]["report_draft"] is None
    assert "review_draft" not in current["allowed_actions"]
    assert "remove_evidence" not in current["allowed_actions"]


@pytest.mark.parametrize("question,state", [("연기 발생", "B-01"), ("스트레이너 청소 방법 알려줘", "B-02"), ("보일러 원인", "B-03")])
def test_hold_sync_hides_business_content(api, question, state):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    version, _ = prepare_confirmed_summary(client, sid)
    blocked = post_operation(client, sid, "search_knowledge", "hold", expected_state="N-04",
                             expected_versions={"summary_version": version}, payload={
                                 "entry_mode": "direct", "knowledge_category": "fault_knowledge",
                                 "equipment_scope": "sea_water_cooling_strainer", "question_text": question,
                                 "query_terms": ["차압"]}).json()
    assert blocked["state_code"] == state
    response = sync(client, sid).json()
    assert response["data"]["snapshot"] is None
    assert "original_narrative" not in str(response)
    assert "search_knowledge" not in response["allowed_actions"]


def test_conflict_recovery_actions_match_current_snapshot(api):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    version, _ = prepare_confirmed_summary(client, sid)
    conflict = post_operation(client, sid, "confirm_summary", "stale", expected_state="N-03",
                              expected_versions={"summary_version": version}).json()
    current = sync(client, sid).json()
    assert conflict["error"]["recovery_actions"] == current["allowed_actions"]
    assert "confirm_summary" not in current["allowed_actions"]
    assert current["data"]["snapshot"]["summary"]["confirmation_state"] == "confirmed"


def test_conflicting_fields_offer_answer_not_unsupported_preserve(api):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    payload = situation_payload()
    next(f for f in payload["field_states"] if f["field_key"] == "trend")["resolution"] = "conflicting"
    response = post_operation(client, sid, "submit_situation", "conflicting", expected_state="N-01", payload=payload).json()
    assert response["state_code"] == "E-02"
    assert "answer_followup" in response["allowed_actions"]
    assert "preserve_conflict" not in response["allowed_actions"]
    assert "confirm_summary" not in response["allowed_actions"]


@pytest.mark.parametrize("end", [False, True])
def test_unavailable_session_never_returns_snapshot(api, end):
    client, clock, _ = api
    sid = start(client)["session"]["session_id"]
    if end:
        assert client.post("/api/v1/sessions/end", json={"contract_version": "v1", "operation": "end_session",
                          "request_id": "end", "session_id": sid, "client_screen": "SC-01", "payload": {}}).status_code == 200
    else:
        clock.advance(minutes=61)
    response = sync(client, sid)
    assert response.status_code == 410
    assert response.json().get("data") is None


def test_sync_fails_closed_when_repository_cannot_validate_references(api):
    client, _, service = api
    sid = start(client)["session"]["session_id"]
    assert search(client, sid).status_code == 200
    class BrokenRepository:
        catalog_version = service.repository.catalog_version
        def list_active(self):
            raise RuntimeError("private-repository-details")
    service.repository = BrokenRepository()
    response = sync(client, sid)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "TEMPORARY_PROCESSING_FAILURE"
    assert response.json().get("data") is None
    assert "private-repository-details" not in response.text
