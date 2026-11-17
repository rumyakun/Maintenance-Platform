"""8-4 source identity regressions; no model/runtime is launched."""
import pytest
from pydantic import ValidationError
from maintenance_platform.services.payloads import KnowledgeSearchPayload
from test_interpretation import ENDPOINT, FakeAdapter, apply_body, body, request, setup
from test_api import intake_payload, post_operation, prepare_confirmed_summary

@pytest.mark.parametrize("target", ["direct_search", "summary_search"])
def test_confirmed_search_preserves_source_whitespace_and_unicode(target):
    client, _, _, session = setup(FakeAdapter())
    versions = None
    if target == "direct_search":
        post_operation(client, session, "choose_flow", "flow", payload={"flow": "knowledge"}, expected_state="N-01")
        generation, state = 1, "N-01"
    else:
        version, _ = prepare_confirmed_summary(client, session)
        versions = {"summary_version": version}
        generation, state = 3, "N-04"
    source = "  가상 질문: 해수 스트레이너 차압 자료\n ΔP  "
    draft = request(client, session, target=target, raw_text=source, expected_generation=generation, expected_state_code=state, expected_versions=versions).json()["draft"]
    payload = {"entry_mode": "direct" if target == "direct_search" else "from_summary", "knowledge_category": "fault_knowledge", "equipment_scope": "sea_water_cooling_strainer", "question_text": source, "query_terms": ["차압"]}
    applied = client.post(ENDPOINT, json=body(session, "apply_interpretation", "apply", expected_generation=generation, expected_state_code=state, expected_versions=versions,
        draft_id=draft["draft_id"], source_revision=draft["source_revision"], confirmed_payload=payload, reviews=[], safety_concern="clear", immediate_risk_concern=False))
    assert applied.status_code == 200 and applied.json()["status"] == "applied"
    snapshot = post_operation(client, session, "sync_session_state", "read").json()["data"]["snapshot"]
    assert snapshot["knowledge_query"]["question_text"] == source

@pytest.mark.parametrize("source", ["", "  \n", 123])
def test_search_still_rejects_blank_or_non_string_questions(source):
    with pytest.raises(ValidationError):
        KnowledgeSearchPayload(entry_mode="direct", knowledge_category="fault_knowledge", equipment_scope="sea_water_cooling_strainer", question_text=source)

def test_initial_unknown_and_unavailable_have_current_content_free_resolution_refs():
    client, _, _, session = setup(FakeAdapter())
    draft = request(client, session).json()["draft"]
    applied = client.post(ENDPOINT, json=apply_body(session, draft)).json()
    snapshot = post_operation(client, session, "sync_session_state", "read").json()["data"]["snapshot"]
    refs = applied["resolution_refs"]
    assert refs[snapshot["current_observation_ids"]["measurement_context"]] == "unknown"
    assert refs[snapshot["current_observation_ids"]["alarm_state"]] == "unavailable"
    assert set(refs) == set(snapshot["current_observation_ids"].values())
    assert "resolution_refs" not in snapshot  # Existing v1 snapshot is unchanged.
    queried = client.post(ENDPOINT, json=body(session, "get_interpretation", "get")).json()
    assert queried["resolution_refs"] == refs and queried.get("draft") is None
    assert client.post(ENDPOINT, json=apply_body(session, draft)).json()["resolution_refs"] == refs

def test_resolution_refs_do_not_expose_old_observations_or_held_data():
    client, _, _, session = setup(FakeAdapter())
    draft = request(client, session).json()["draft"]
    applied = client.post(ENDPOINT, json=apply_body(session, draft)).json()
    old = set(applied["resolution_refs"])
    post_operation(client, session, "submit_situation", "hold", payload={"intake": intake_payload(), "policy": {"immediate_risk_concern": True}}, expected_state="N-02")
    result = client.post(ENDPOINT, json=body(session, "get_interpretation", "read")).json()
    assert result["resolution_refs"] == {} and not old.intersection(result["resolution_refs"])
