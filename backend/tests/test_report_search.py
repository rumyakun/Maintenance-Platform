"""Transition 5: synthetic repository/runtime, real policy/API/session transactions."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from threading import Event
import json

import pytest
from fastapi.testclient import TestClient

from maintenance_platform.app import create_app
from maintenance_platform.interpretation.service import RuntimeFault, UnavailableAdapter
from maintenance_platform.services import SessionService
from test_report_workflow import Clock, body, build, post, record, start, update


class SyntheticAdapter:
    def __init__(self, output=None, fault=None):
        self.calls = []
        self.output, self.fault = output, fault

    def generate(self, *, messages, schema, cancelled):
        self.calls.append(messages)
        if self.fault:
            raise RuntimeFault(self.fault)
        if self.output is not None:
            return self.output
        return json.dumps({"candidates": [{"field": p["properties"]["field"]["const"],
            "claim_id": p["properties"]["claim_id"]["enum"][0]}
            for p in schema["properties"]["candidates"]["items"].get("oneOf", [])]})


@pytest.fixture
def api():
    clock, adapter = Clock(), SyntheticAdapter()
    business = SessionService(clock=clock)
    return TestClient(create_app(business, interpretation_adapter=adapter)), business, clock, adapter


def conditions(question="가상 질문: 관찰·고장 관련 차압 자료", category="fault_knowledge", terms=None):
    return {"question": question, "category": category, "terms": terms or ["차압"],
            "safety": {"safety_concern": "clear", "immediate_risk_concern": False}}


def prepared(client):
    return build(client, update(client, start(client)))


def search(client, state, **kwargs):
    response = post(client, state, "search_materials", f'search-{state["version"]}', search=conditions(**kwargs))
    assert response.status_code == 200, response.text
    return response.json()


def assist(client, state, question=None):
    source = conditions(question=question or conditions()["question"])
    response = post(client, state, "request_search_assistance", f'assist-{state["version"]}',
                    assistance_input={"question": source["question"], "safety": source["safety"]})
    assert response.status_code == 200, response.text
    return response.json()


def apply_body(state, decision="accept"):
    draft = state["snapshot"]["assistance"]
    return body(state, "apply_search_assistance", "apply", assistance_id=draft["assistance_id"],
        reviews=[{"candidate_id": c["candidate_id"], "decision": decision} for c in draft["candidates"]],
        search=conditions(question=draft["question"]))


def test_manual_search_selection_rp12_review_invalidation_and_no_inference(api):
    client, _, _, adapter = api
    initial = prepared(client)
    state = search(client, initial)
    assert state["snapshot"]["record"] == initial["snapshot"]["record"]
    assert state["snapshot"]["summary"] == initial["snapshot"]["summary"]
    assert "draft" not in state["snapshot"]
    query = state["snapshot"]["search"]
    assert query["summary_id"] == initial["snapshot"]["summary"]["summary_id"]
    card = query["cards"][0]
    assert card["material_kind"] == "synthetic_validation" and card["source_status"] == "not_applicable"
    rejected = post(client, state, "select_material", "no-ack", match_id=card["match_id"], limitation_acknowledged=False)
    assert rejected.status_code == 422
    state = post(client, state, "select_material", "select", match_id=card["match_id"], limitation_acknowledged=True).json()
    selected = state["snapshot"]["selections"][0]
    assert selected["knowledge_version"] == card["knowledge_version"]
    state = post(client, state, "build_report_draft", "build-selected").json()
    assert state["snapshot"]["draft"]["sections"][11]["selection_refs"] == [selected["selection_id"]]
    assert "empty_message_key" not in state["snapshot"]["draft"]["sections"][11]
    state = post(client, state, "acknowledge_draft_review", "review-selected").json()
    state = post(client, state, "remove_material", "remove", selection_id=selected["selection_id"]).json()
    assert not state["snapshot"]["evidence_selection_refs"]
    assert "draft" not in state["snapshot"] and "review" not in state["snapshot"]
    state = search(client, state, terms=["일치하지않는가상검색어"])
    assert state["snapshot"]["search"]["cards"] == []
    assert post(client, state, "select_material", "old-card", match_id=card["match_id"], limitation_acknowledged=True).status_code == 409
    assert not adapter.calls
    assert post(client, state, "build_report_draft", "without-evidence").status_code == 200


def test_independent_browse_cannot_create_report_or_selection(api):
    client, _, _, _ = api
    response = client.post("/api/report-v1/sessions/start", json={
        "contract_version": "report-v1", "operation": "start_session", "request_id": "browse", "mode": "browse",
    })
    assert response.status_code == 200
    state = response.json()
    assert (state["session"]["current_flow"], state["session"]["current_screen"]) == ("knowledge", "SC-05")
    assert state["snapshot"]["browse"] is True
    assert "search_materials" in state["allowed_operations"]
    state = search(client, state)
    assert "summary_id" not in state["snapshot"]["search"]
    for op in ("update_report", "build_report_draft", "select_material"):
        extra = {"record": record()} if op == "update_report" else {"match_id": state["snapshot"]["search"]["cards"][0]["match_id"], "limitation_acknowledged": True} if op == "select_material" else {}
        assert post(client, state, op, f"denied-{op}", **extra).status_code == 409

    held = search(client, state, question="공기압축기 고장 원인")
    assert held["outcome"] == "blocked" and "snapshot" not in held
    assert held["session"]["current_flow"] == "knowledge"
    resumed = post(client, held, "restart_after_hold", "restart-browse").json()
    assert (resumed["session"]["current_flow"], resumed["session"]["current_screen"]) == ("knowledge", "SC-05")
    assert resumed["snapshot"]["browse"] is True
    assert "update_report" not in resumed["allowed_operations"]


def test_assistance_only_question_source_and_exact_explicit_review(api):
    client, _, _, adapter = api
    initial = prepared(client)
    state = assist(client, initial)
    assert state["snapshot"]["record"] == initial["snapshot"]["record"]
    assert state["snapshot"]["draft"] == initial["snapshot"]["draft"]
    assert "search" not in state["snapshot"]
    sent = json.loads(adapter.calls[0][-1]["content"])
    assert set(sent) == {"target", "segments", "output_schema"}
    assert "original_description" not in str(adapter.calls) and "관찰 기록" not in str(adapter.calls)
    draft = state["snapshot"]["assistance"]
    assert [c["field"] for c in draft["candidates"]] == ["category", "search_term"]
    request = apply_body(state)
    request["reviews"] = []
    assert client.post("/api/report-v1/session-operations", json=request).status_code == 422
    request = apply_body(state)
    request["search"]["category"] = "maintenance_knowledge"
    assert client.post("/api/report-v1/session-operations", json=request).status_code == 422
    request = apply_body(state)
    request["search"]["terms"] = ["압력"]
    request["reviews"][1] = {"candidate_id": draft["candidates"][1]["candidate_id"], "decision": "edit", "value": "압력"}
    response = client.post("/api/report-v1/session-operations", json=request)
    assert response.status_code == 200, response.text
    assert response.json()["snapshot"]["search"]["conditions"]["terms"] == ["압력"]
    assert "assistance" not in response.json()["snapshot"]
    assert len(adapter.calls) == 1


def test_omit_candidates_can_use_confirmed_manual_conditions(api):
    client, _, _, _ = api
    state = assist(client, prepared(client))
    request = apply_body(state, "omit")
    request["search"].update(category="maintenance_knowledge", terms=["보고"])
    response = client.post("/api/report-v1/session-operations", json=request)
    assert response.status_code == 200
    assert response.json()["snapshot"]["search"]["cards"][0]["knowledge_id"] == "fixture-strainer-reporting-002"


@pytest.mark.parametrize("raw", ['{}', 'bad-json', '{"candidates":[{"field":"intent","claim_id":"SEG_0"}]}',
    '{"candidates":[{"field":"category","claim_id":"unknown"}]}',
    '{"candidates":[{"field":"category","claim_id":"SEG_0","value":"invented"}]}',
    '{"candidates":[{"field":"search_term","claim_id":"SEG_0"},{"field":"search_term","claim_id":"SEG_0"}]}'])
def test_invalid_output_never_becomes_search_zero_or_facts(api, raw):
    client, _, _, adapter = api
    adapter.output = raw
    initial = prepared(client)
    state = assist(client, initial)
    assert state["snapshot"]["assistance"]["status"] == "unavailable"
    assert state["snapshot"]["assistance"]["error_code"] == "INVALID_OUTPUT"
    assert "question" not in state["snapshot"]["assistance"]
    assert "search" not in state["snapshot"]
    assert state["snapshot"]["draft"] == initial["snapshot"]["draft"]
    assert search(client, state)["snapshot"]["search"]["cards"]


@pytest.mark.parametrize("fault,expected", [("MODEL_NOT_CONFIGURED", "MODEL_NOT_CONFIGURED"), ("RUNTIME_TIMEOUT", "RUNTIME_TIMEOUT"), ("private-runtime-text", "RUNTIME_FAILURE")])
def test_runtime_failure_is_sanitized_and_optional(api, fault, expected):
    client, _, _, adapter = api
    adapter.fault = fault
    state = assist(client, prepared(client))
    assert state["snapshot"]["assistance"]["error_code"] == expected
    assert "private-runtime-text" not in str(state)
    assert "build_report_draft" in state["allowed_operations"]
    assert search(client, state)["snapshot"]["search"]["cards"]


def test_actual_unconfigured_adapter_uses_no_runtime(api):
    client, _, _, _ = api
    client.app.state.report_service.search.adapter = UnavailableAdapter()
    state = assist(client, prepared(client))
    assert state["snapshot"]["assistance"]["error_code"] == "MODEL_NOT_CONFIGURED"


@pytest.mark.parametrize("operation", ["search_materials", "request_search_assistance", "apply_search_assistance"])
@pytest.mark.parametrize("question,expected", [("가상 연기 발생. 스트레이너 청소 방법 알려줘", "B-01"), ("스트레이너 청소 방법을 알려줘", "B-02"), ("공기압축기 고장 원인", "B-03"), ("가상 표식 IMO1234567", "discarded")])
def test_policy_before_inference_or_search_and_no_bypass(api, operation, question, expected):
    client, _, _, adapter = api
    state = prepared(client)
    if operation == "apply_search_assistance":
        state = assist(client, state)
        adapter.calls.clear()
        request = apply_body(state)
        request["search"]["question"] = question
    elif operation == "search_materials":
        request = body(state, operation, "policy", search=conditions(question=question))
    else:
        data = conditions(question=question)
        request = body(state, operation, "policy", assistance_input={"question": question, "safety": data["safety"]})
    response = client.post("/api/report-v1/session-operations", json=request)
    assert not adapter.calls
    if expected == "discarded":
        assert response.status_code == 422 and response.json()["input_disposition"] == "discarded"
        assert "IMO1234567" not in response.text
    else:
        held = response.json()
        assert held["state_code"] == expected and "snapshot" not in held
        assert post(client, held, "search_materials", "bypass", search=conditions()).status_code == 409


def test_replay_retrieves_candidates_without_second_inference_and_edit_discards_source(api):
    client, _, _, adapter = api
    initial = prepared(client)
    source = conditions()
    request = body(initial, "request_search_assistance", "same-assist", assistance_input={"question": source["question"], "safety": source["safety"]})
    state = client.post("/api/report-v1/session-operations", json=request).json()
    replay = client.post("/api/report-v1/session-operations", json=request).json()
    assert replay["replayed"] and replay["snapshot"]["assistance"] == state["snapshot"]["assistance"]
    assert len(adapter.calls) == 1
    state = update(client, state, record(), "replace")
    assert "assistance" not in state["snapshot"] and "search" not in state["snapshot"]
    assert client.post("/api/report-v1/session-operations", json=request).status_code == 409


@pytest.mark.parametrize("change", ["discard", "update", "end", "expiry"])
def test_late_inference_after_cancel_change_end_or_expiry_never_publishes(api, change):
    client, _, clock, adapter = api
    entered, release = Event(), Event()
    original = adapter.generate
    def delayed(**kwargs):
        entered.set()
        assert release.wait(5)
        assert kwargs["cancelled"]()
        return original(**kwargs)
    adapter.generate = delayed
    state = prepared(client)
    source = conditions()
    request = body(state, "request_search_assistance", "delayed", assistance_input={"question": source["question"], "safety": source["safety"]})
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(client.post, "/api/report-v1/session-operations", json=request)
        try:
            assert entered.wait(5)
            current = post(client, state, "sync_session_state", "current").json()
            if change == "discard":
                current = post(client, current, "discard_search_assistance", "discard").json()
            elif change == "update":
                current = update(client, current, record(), "replace")
            elif change == "end":
                assert post(client, current, "end_session", "end").status_code == 200
            else:
                clock.now += timedelta(minutes=61)
        finally:
            release.set()
        assert future.result().status_code == (410 if change in {"end", "expiry"} else 409)
    if change in {"discard", "update"}:
        assert "assistance" not in post(client, current, "sync_session_state", "verify").json()["snapshot"]


def test_catalog_change_invalidates_selection_and_review_before_sync(api):
    client, business, _, _ = api
    state = search(client, prepared(client))
    card = state["snapshot"]["search"]["cards"][0]
    state = post(client, state, "select_material", "selected", match_id=card["match_id"], limitation_acknowledged=True).json()
    state = post(client, state, "build_report_draft", "build").json()
    state = post(client, state, "acknowledge_draft_review", "review").json()
    repo = business.repository
    business.repository = replace(repo, _records=tuple(replace(r, record_version=2) for r in repo.list_active()))
    synced = post(client, state, "sync_session_state", "changed-catalog").json()
    assert synced["version"] == state["version"] + 1
    assert not synced["snapshot"]["evidence_selection_refs"]
    assert all(k not in synced["snapshot"] for k in ("search", "draft", "review"))
    assert post(client, synced, "select_material", "old", match_id=card["match_id"], limitation_acknowledged=True).status_code == 409


def test_rate_and_call_limits_do_not_silently_reinfer(api):
    client, business, clock, adapter = api
    state = assist(client, prepared(client))
    source = conditions()
    response = post(client, state, "request_search_assistance", "too-soon", assistance_input={"question": source["question"], "safety": source["safety"]})
    assert response.status_code == 429 and len(adapter.calls) == 1
    def cap(session):
        session.report_workflow.assistance_call_count = 10
        return None, True
    business.store.transact(state["session"]["session_id"], now=clock(), callback=cap)
    clock.now += timedelta(seconds=6)
    assert post(client, state, "request_search_assistance", "over-limit", assistance_input={"question": source["question"], "safety": source["safety"]}).status_code == 429
    assert len(adapter.calls) == 1


def test_cancel_before_reservation_is_a_version_barrier_and_never_infers(api):
    client, _, _, adapter = api
    state = prepared(client)
    source = conditions()
    queued = body(state, "request_search_assistance", "not-yet-received", assistance_input={"question": source["question"], "safety": source["safety"]})
    cancelled = post(client, state, "discard_search_assistance", "cancel-before-receipt")
    assert cancelled.status_code == 200
    assert client.post("/api/report-v1/session-operations", json=queued).status_code == 409
    assert not adapter.calls


def test_blank_assistance_question_is_422_before_policy_or_runtime_and_does_not_commit(api):
    client, _, _, adapter = api
    state = prepared(client)
    for index, question in enumerate(["", " \n\t "]):
        response = post(client, state, "request_search_assistance", f"blank-{index}", assistance_input={"question": question, "safety": conditions()["safety"]})
        assert response.status_code == 422
    current = post(client, state, "sync_session_state", "unchanged").json()
    assert current["version"] == state["version"] and current["snapshot"] == state["snapshot"]
    assert not adapter.calls
