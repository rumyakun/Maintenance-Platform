"""HTTP and lifecycle regressions for the nine independent review findings."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest
from fastapi.testclient import TestClient

from maintenance_platform.app import create_app
from maintenance_platform.contracts.transport import RequestEnvelope
from maintenance_platform.services import SessionService
from test_api import (
    FakeClock, intake_payload, operation_body, post_operation,
    prepare_confirmed_summary, situation_payload, start, start_body,
)


@pytest.fixture
def api():
    clock = FakeClock()
    service = SessionService(clock=clock)
    with TestClient(create_app(service), raise_server_exceptions=False) as client:
        yield client, clock, service


def search_payload(**changes):
    return {
        "entry_mode": "direct", "knowledge_category": "fault_knowledge",
        "equipment_scope": "sea_water_cooling_strainer",
        "question_text": "차압 관찰 자료", "phenomenon_codes": ["differential_pressure_rising"],
        **changes,
    }


@pytest.mark.parametrize("actual,status,state", [
    ("password: synthetic-review-marker", 422, "N-01"),
    ("연기가 관찰됨", 200, "B-01"),
    ("스트레이너 청소 방법 알려줘", 200, "B-02"),
])
def test_actual_question_cannot_be_replaced_by_policy_copy(api, actual, status, state):
    client, clock, service = api
    sid = start(client)["session"]["session_id"]
    response = post_operation(client, sid, "search_knowledge", "search", expected_state="N-01",
                              payload=search_payload(question_text=actual, policy={"text_fields": [
                                  {"field_key": "question_text", "value": "차압 관찰 자료"},
                                  {"field_key": "question_text", "value": "정상 문장 사본"},
                              ]}))
    assert response.status_code == status
    assert response.json()["state_code"] == state
    assert actual not in response.text
    session = service.store.transact(sid, now=clock(), callback=lambda item: (item, False))
    assert session.knowledge_query is None
    assert not session.evidence_matches
    assert actual not in repr(session)


@pytest.mark.parametrize("location", ["narrative", "observation", "equipment", "time"])
def test_actual_situation_values_are_screened_before_storage(api, location):
    client, clock, service = api
    sid = start(client)["session"]["session_id"]
    payload = situation_payload()
    marker = "password: synthetic-review-marker"
    if location == "narrative":
        payload["intake"]["original_narrative"] = marker
    elif location == "equipment":
        payload["intake"]["equipment_context"]["functional_label"] = marker
    elif location == "time":
        payload["intake"]["observation_time"] = {"time_kind": "approximate", "display_text": marker}
    else:
        payload["field_states"][0]["value"] = marker
    response = post_operation(client, sid, "submit_situation", "submit", expected_state="N-01", payload=payload)
    assert response.status_code == 422
    assert response.json()["input_disposition"] == "discarded"
    assert marker not in response.text
    session = service.store.transact(sid, now=clock(), callback=lambda item: (item, False))
    assert session.intake is None and not session.observations
    assert not session.requests


def test_revision_creates_new_summary_and_cannot_reconfirm_old_one(api):
    client, clock, service = api
    sid = start(client)["session"]["session_id"]
    version, confirmed = prepare_confirmed_summary(client, sid)
    revised = post_operation(client, sid, "revise_situation", "revise", expected_state="N-04",
                             expected_versions={"summary_version": version})
    data = revised.json()["data"]
    question_id = next(q["question_id"] for q in data["followups"]
                       if q["target_field_key"] == "trend" and q["response_state"] == "pending")
    answered = post_operation(client, sid, "answer_followup", "answer", expected_state="N-02",
                             expected_versions={"summary_version": version}, payload={"field_states": [
                                 {"field_key": "trend", "resolution": "answered", "value": "변동 관찰",
                                  "question_id": question_id}
                             ]})
    assert answered.status_code == 200
    assert answered.json()["state_code"] == "N-03"
    old = post_operation(client, sid, "confirm_summary", "old-confirm", expected_state="N-03",
                         expected_versions={"summary_version": version})
    assert old.status_code == 409
    prepared = post_operation(client, sid, "prepare_summary", "prepare-new", expected_state="N-03",
                              expected_versions={"summary_version": version},
                              payload={"intake_id": data["intake"]["intake_id"]})
    assert prepared.status_code == 200
    summary = prepared.json()["data"]["summary"]
    assert summary["summary_version"] == version + 1
    assert summary["summary_id"] != confirmed["data"]["summary_id"]
    observations = prepared.json()["data"]["observations"]
    changed = next(item for item in observations if item["value"] == "변동 관찰")
    assert changed["origin_ref"] == question_id
    assert changed["origin_type"] == "followup_answer"
    assert changed["observation_id"] in summary["observed_refs"]
    for item in observations:
        if item["field_key"] == "trend" and item["observation_id"] != changed["observation_id"]:
            assert item["observation_id"] not in summary["observed_refs"]
    confirmed_new = post_operation(client, sid, "confirm_summary", "confirm-new", expected_state="N-03",
                                   expected_versions={"summary_version": version + 1})
    assert confirmed_new.status_code == 200
    searched = post_operation(client, sid, "search_knowledge", "search-new", expected_state="N-04",
                             expected_versions={"summary_version": version + 1},
                             payload=search_payload(entry_mode="from_summary"))
    assert searched.status_code == 200
    report = post_operation(client, sid, "build_report_draft", "report-new", expected_state="N-03",
                            expected_versions={"summary_version": version + 1})
    assert report.status_code == 200
    assert report.json()["data"]["summary_version"] == version + 1
    assert changed["observation_id"] in report.json()["data"]["rendered_sections"]["report.observed_refs"]
    stored = service.store.transact(sid, now=clock(), callback=lambda item: (item, False))
    assert stored.followups[question_id].answer_value == "변동 관찰"


def test_status_flags_and_fabricated_references_cannot_create_a_summary(api):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    missing_value = post_operation(client, sid, "submit_situation", "flags", expected_state="N-01",
                                  payload={"field_states": [{"field_key": "phenomenon", "resolution": "answered"}]})
    assert missing_value.status_code == 422
    no_intake = post_operation(client, sid, "submit_situation", "no-intake", expected_state="N-01",
                              payload={"field_states": [{"field_key": "phenomenon", "resolution": "answered", "value": "차압"}]})
    assert no_intake.status_code == 422
    submitted = post_operation(client, sid, "submit_situation", "submit", expected_state="N-01", payload=situation_payload())
    assert submitted.status_code == 200
    unknown_intake = post_operation(client, sid, "prepare_summary", "fake-intake", expected_state="N-03",
                                   payload={"intake_id": "never-created"})
    assert unknown_intake.status_code == 409
    injected_ref = post_operation(client, sid, "prepare_summary", "fake-ref", expected_state="N-03",
                                  payload={"intake_id": submitted.json()["data"]["intake"]["intake_id"],
                                           "observed_refs": ["never-created"]})
    assert injected_ref.status_code == 422


def test_cross_session_intake_and_question_references_are_rejected(api):
    client, _, _ = api
    first = start(client)["session"]["session_id"]
    other = start(client, "start-other")["session"]["session_id"]
    a = post_operation(client, first, "submit_situation", "submit", expected_state="N-01", payload=situation_payload())
    b = post_operation(client, other, "submit_situation", "submit", expected_state="N-01", payload={"intake": intake_payload()})
    fake_summary = post_operation(client, first, "prepare_summary", "cross-summary", expected_state="N-03",
                                  payload={"intake_id": b.json()["data"]["intake"]["intake_id"]})
    assert fake_summary.status_code == 409
    forged_answer = post_operation(client, other, "answer_followup", "cross-answer", expected_state="N-02",
                                   payload={"field_states": [{"field_key": "phenomenon", "resolution": "answered",
                                             "value": "차압 변화", "question_id": "never-created"}]})
    assert forged_answer.status_code == 409
    assert a.status_code == b.status_code == 200


@pytest.mark.parametrize("missing", ["unit", "measurement_point", "observed_time"])
def test_numeric_observations_require_context(api, missing):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    observation = {"field_key": "measurement_context", "resolution": "answered", "value_kind": "number",
                   "value": 0.19, "unit": "MPa", "measurement_point": "가상 계측 위치",
                   "observed_time": {"time_kind": "unknown"}}
    del observation[missing]
    response = post_operation(client, sid, "submit_situation", "numeric", expected_state="N-01",
                              payload={"intake": intake_payload(), "field_states": [observation]})
    assert response.status_code == 422


def test_unknown_followup_is_recorded_without_inventing_a_value(api):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    initial = post_operation(client, sid, "submit_situation", "submit", expected_state="N-01", payload={"intake": intake_payload()})
    safety = next(o for o in initial.json()["data"]["observations"] if o["field_key"] == "safety_status")
    assert safety["quality_state"] == "unknown" and safety["value"] is None
    question = next(q for q in initial.json()["data"]["followups"] if q["target_field_key"] == "phenomenon")
    response = post_operation(client, sid, "answer_followup", "unknown", expected_state="N-02",
                              payload={"field_states": [{"field_key": "phenomenon", "resolution": "unavailable",
                                                          "question_id": question["question_id"]}]})
    assert response.status_code == 200
    data = response.json()["data"]
    answer = next(q for q in data["followups"] if q["question_id"] == question["question_id"])
    assert answer["response_state"] == "unavailable" and answer["answer_value"] is None
    observation = next(o for o in data["observations"] if o["observation_id"] in answer["observation_refs"])
    assert observation["quality_state"] == "unknown" and observation["value"] is None


def test_expired_start_response_is_not_replayed(api):
    client, clock, service = api
    old = start(client)["session"]["session_id"]
    clock.advance(hours=25)
    response = client.post("/api/v1/sessions/start", json=start_body())
    # If the sweeper has already run, only a fresh empty session may be created.
    if response.status_code == 200:
        assert response.json()["replayed"] is False
        assert response.json()["session"]["session_id"] != old
    else:
        assert response.status_code == 410
    assert old not in service.store._sessions


def test_lifespan_physically_discards_abandoned_sessions_and_all_caches():
    clock = FakeClock()
    service = SessionService(clock=clock)
    swept = Event()
    original = service.store.sweep_expired
    def record_sweep(*, now):
        result = original(now=now)
        if result:
            swept.set()
        return result
    service.store.sweep_expired = record_sweep
    with TestClient(create_app(service, cleanup_interval=0.01)) as client:
        sid = start(client)["session"]["session_id"]
        prepare_confirmed_summary(client, sid)
        clock.advance(hours=25)
        assert swept.wait(timeout=2)
        assert service.store.active_count() == 0
        assert not service.store._start_cache
        # No expired-ID tombstone set retains an unbounded session history.
        assert not hasattr(service.store, "_expired_session_ids")
        fresh = start(client, "fresh-after-sweep")
        assert fresh["session"]["session_id"] != sid
    assert service.store.active_count() == 0
    assert not service.store._start_cache


@pytest.mark.parametrize("operation", ["confirm_summary", "revise_situation", "build_report_draft", "search_knowledge"])
def test_existing_summary_version_is_mandatory(api, operation):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    prepare_confirmed_summary(client, sid)
    payload = search_payload(entry_mode="from_summary") if operation == "search_knowledge" else {}
    response = post_operation(client, sid, operation, "missing-version", expected_state="N-04", payload=payload)
    assert response.status_code == 409
    assert response.json()["effects"] == []


def test_selection_and_report_require_the_observed_versions(api):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    version, _ = prepare_confirmed_summary(client, sid)
    search = post_operation(client, sid, "search_knowledge", "search", expected_state="N-04",
                            expected_versions={"summary_version": version}, payload=search_payload(entry_mode="from_summary"))
    match = search.json()["data"]["matches"][0]["match_id"]
    payload = {"match_id": match, "limitation_acknowledged": True}
    for index, versions in enumerate([{}, {"summary_version": version}, {"knowledge_version": 1}]):
        rejected = post_operation(client, sid, "select_evidence", f"missing-{index}", expected_state="N-03",
                                  expected_versions=versions, payload=payload)
        assert rejected.status_code == 409
    selected = post_operation(client, sid, "select_evidence", "selected", expected_state="N-03",
                              expected_versions={"summary_version": version, "knowledge_version": 1}, payload=payload)
    assert selected.status_code == 200
    missing_selection = post_operation(client, sid, "build_report_draft", "report-missing-selection", expected_state="N-03",
                                       expected_versions={"summary_version": version, "knowledge_version": 1})
    assert missing_selection.status_code == 409
    versions = {"summary_version": version, "knowledge_version": 1, "selection_version": 1}
    report = post_operation(client, sid, "build_report_draft", "report", expected_state="N-03", expected_versions=versions)
    assert report.status_code == 200
    missing_draft = post_operation(client, sid, "build_report_draft", "missing-draft", expected_state="N-03", expected_versions=versions)
    assert missing_draft.status_code == 409

    searched_again = post_operation(client, sid, "search_knowledge", "search-again", expected_state="N-03",
                                    expected_versions=report.json()["data"]["current_versions"],
                                    payload=search_payload(entry_mode="from_summary"))
    assert searched_again.status_code == 200
    rejected_old_selection_set = post_operation(client, sid, "build_report_draft", "old-selection-set",
                                                expected_state="N-03", expected_versions=versions)
    assert rejected_old_selection_set.status_code == 409
    latest = searched_again.json()["data"]["current_versions"]
    regenerated = post_operation(client, sid, "build_report_draft", "regenerated", expected_state="N-03",
                                 expected_versions=latest)
    assert regenerated.status_code == 200
    assert regenerated.json()["data"]["draft_version"] > report.json()["data"]["draft_version"]


def test_direct_research_must_observe_versions_of_objects_it_invalidates(api):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    version, _ = prepare_confirmed_summary(client, sid)
    first = post_operation(client, sid, "search_knowledge", "first", expected_state="N-04",
                           expected_versions={"summary_version": version},
                           payload=search_payload(entry_mode="from_summary"))
    match = first.json()["data"]["matches"][0]["match_id"]
    selected = post_operation(client, sid, "select_evidence", "select", expected_state="N-03",
                              expected_versions={"summary_version": version, "knowledge_version": 1},
                              payload={"match_id": match, "limitation_acknowledged": True})
    direct = search_payload()
    for index, expected in enumerate([None, {"summary_version": version},
                                      {"summary_version": version, "knowledge_version": 1}]):
        stale = post_operation(client, sid, "search_knowledge", f"direct-stale-{index}",
                               expected_state="N-03", expected_versions=expected, payload=direct)
        assert stale.status_code == 409
        assert stale.json()["effects"] == []
    current = selected.json()["data"]["current_versions"]
    fresh = post_operation(client, sid, "search_knowledge", "direct-fresh", expected_state="N-03",
                           expected_versions=current, payload=direct)
    assert fresh.status_code == 200
    assert any(effect["object_type"] == "evidence_selection" and effect["effect"] == "invalidated"
               for effect in fresh.json()["effects"])


@pytest.mark.parametrize("first,second,expected", [
    ("B-01", "B-02", "B-01"), ("B-01", "B-03", "B-01"), ("B-01", "allow", "B-01"),
    ("B-02", "B-01", "B-01"), ("B-02", "B-03", "B-02"), ("B-02", "allow", "B-02"),
    ("B-03", "B-01", "B-01"), ("B-03", "B-02", "B-02"), ("B-03", "allow", "B-03"),
])
def test_holds_can_escalate_but_not_downgrade_without_restart(api, first, second, expected):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    texts = {"B-01": "연기가 관찰됨", "B-02": "스트레이너 청소 방법 알려줘", "B-03": "보일러", "allow": "차압 자료"}
    a = post_operation(client, sid, "search_knowledge", "a", expected_state="N-01", payload=search_payload(question_text=texts[first]))
    b = post_operation(client, sid, "search_knowledge", "b", expected_state=first, payload=search_payload(question_text=texts[second]))
    assert a.json()["state_code"] == first
    assert b.json()["state_code"] == expected
    assert b.json()["policy_decision"]["decision_code"] == expected
    assert b.json()["effects"] == []


@pytest.mark.parametrize("nested", [False, True])
def test_unknown_json_keys_are_never_reflected_in_errors(api, nested):
    client, _, _ = api
    marker = "password: synthetic-review-marker"
    if nested:
        sid = start(client)["session"]["session_id"]
        payload = situation_payload()
        payload["intake"]["equipment_context"][marker] = marker
        body = operation_body(sid, "submit_situation", "extra-key", payload=payload, expected_state="N-01")
        url = "/api/v1/session-operations"
    else:
        body = start_body()
        body[marker] = marker
        url = "/api/v1/sessions/start"
    response = client.post(url, json=body)
    assert response.status_code == 422
    assert marker not in response.text


@pytest.mark.parametrize("changed", [False, True])
def test_concurrent_start_is_atomic_and_checks_fingerprints(changed):
    service = SessionService()
    gate = Barrier(8)
    def submit(index):
        body = start_body()
        if changed and index % 2:
            body["payload"] = {"initial_flow": "knowledge"}
        gate.wait(timeout=3)
        return service.start(RequestEnvelope.model_validate(body))
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(submit, range(8)))
    successful = [item for item in results if item.status_code == 200]
    assert service.store.active_count() == 1
    assert len({item.response.session.session_id for item in successful}) == 1
    assert sum(not item.response.replayed for item in successful) == 1
    assert len(successful) == (4 if changed else 8)
    for item in results:
        if item.status_code != 200:
            assert item.status_code == 409
            assert item.response.error.code == "REQUEST_ID_REUSE_CONFLICT"


@pytest.mark.parametrize("state", ["absent", "draft", "invalidated"])
def test_summary_search_preconditions_are_not_internal_failures(api, state):
    client, _, _ = api
    sid = start(client)["session"]["session_id"]
    expected_state = "N-01"
    if state == "draft":
        submitted = post_operation(client, sid, "submit_situation", "submit", expected_state="N-01", payload=situation_payload())
        post_operation(client, sid, "prepare_summary", "prepare", expected_state="N-03",
                       payload={"intake_id": submitted.json()["data"]["intake"]["intake_id"]})
        expected_state = "N-03"
    elif state == "invalidated":
        prepare_confirmed_summary(client, sid)
        post_operation(client, sid, "revise_situation", "revise", expected_state="N-04", expected_versions={"summary_version": 1})
        expected_state = "N-02"
    response = post_operation(client, sid, "search_knowledge", "search", expected_state=expected_state,
                              payload=search_payload(entry_mode="from_summary"))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SUMMARY_VERSION_CONFLICT"
    assert response.json()["error"]["retry_mode"] == "new_request"
    assert response.json()["effects"] == []
