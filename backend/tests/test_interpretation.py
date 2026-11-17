"""8-3 synthetic contract, concurrency, policy and manual-flow regression tests."""
from __future__ import annotations
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from maintenance_platform.app import create_app
from maintenance_platform.contracts.interpretation import InterpretationRequest
from maintenance_platform.interpretation.service import InterpretationService, RuntimeFault
from maintenance_platform.interpretation.source_rules import EmojiGuard, OutputFault, segments, validate_output
from maintenance_platform.interpretation.runtime import CallBudget, ExaoneAdapter, argv_for
from maintenance_platform.services import SessionService
from maintenance_platform.contracts.transport import RequestEnvelope
from test_api import FakeClock, SequenceIds, start, post_operation, intake_payload, situation_payload, prepare_confirmed_summary

ENDPOINT = "/api/interpretation-v1/session-operations"
SOURCE = "해수 스트레이너 차압은 모릅니다. 경보는 확인할 수 없습니다."

class FakeAdapter:
    def __init__(self, raw='{"candidates":[]}'):
        self.raw = raw
        self.calls = 0
    def generate(self, **kwargs):
        self.calls += 1
        if isinstance(self.raw, Exception): raise self.raw
        return self.raw

def setup(adapter=None):
    clock = FakeClock()
    business = SessionService(clock=clock, id_factory=SequenceIds())
    app = create_app(business, interpretation_adapter=adapter or FakeAdapter())
    client = TestClient(app)
    session = start(client)["session"]["session_id"]
    return client, clock, business, session

def body(session, operation="request_interpretation", request_id="interpret-1", **kwargs):
    value = dict(contract_version="interpretation-v1", session_id=session, operation=operation,
        request_id=request_id, expected_generation=0, expected_state_code="N-01", client_screen="SC-02")
    if operation == "request_interpretation": value.update(target="situation_intake", raw_text=SOURCE)
    return value | kwargs

def request(client, session, **kwargs):
    return client.post(ENDPOINT, json=body(session, **kwargs))

def apply_body(session, draft, payload=None, **kwargs):
    intake = intake_payload() | {"original_narrative": draft["raw_text"]}
    if payload is None:
        payload = {"intake": intake, "field_states": [
            {"field_key": "measurement_context", "resolution": "unknown"},
            {"field_key": "alarm_state", "resolution": "unavailable"}]}
    return body(session, "apply_interpretation", "apply-1", draft_id=draft["draft_id"],
        source_revision=draft["source_revision"], reviews=[{"candidate_id": c["candidate_id"], "decision": "accept"} for c in draft["candidates"]],
        confirmed_payload=payload, safety_concern="clear", immediate_risk_concern=False, **kwargs)

def test_pending_and_rule_omissions_never_commit_business_and_apply_once():
    adapter = FakeAdapter()
    client, clock, business, session = setup(adapter)
    response = request(client, session)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    draft = response.json()["draft"]
    assert draft["status"] == "review_ready"
    assert {c["field_key"]: c["value_kind"] for c in draft["candidates"]} == {"measurement_context": "unknown", "alarm_state": "unavailable"}
    assert all(c["origin"] == "source_rule_omission" for c in draft["candidates"])
    snapshot = post_operation(client, session, "sync_session_state", "sync").json()["data"]["snapshot"]
    assert snapshot["intake"] is None and snapshot["observations"] == []
    assert "interpretation" not in snapshot
    assert request(client, session).json()["replayed"] is True and adapter.calls == 1
    confirmed = apply_body(session, draft)
    applied = client.post(ENDPOINT, json=confirmed)
    assert applied.status_code == 200 and applied.json()["status"] == "applied"
    replay = client.post(ENDPOINT, json=confirmed)
    assert replay.json()["replayed"] is True
    assert replay.json()["business_result"]["data"]["intake"]["intake_id"] == applied.json()["business_result"]["data"]["intake"]["intake_id"]
    assert adapter.calls == 1
    assert request(client, session).status_code == 409

@pytest.mark.parametrize("raw", ['not json', '{"candidates":[],"candidates":[]}', '{"candidates":[{"field":"diagnosis","claim_id":"SEG_0"}]}',
    '{"candidates":[{"field":"measurement_context","claim_id":"FAKE"}]}', '{"candidates":[{"field":"alarm_state","claim_id":"SEG_0"}]}',
    '{"candidates":[{"field":"alarm_state","claim_id":"SEG_1","value":"0.9"}]}', '{"candidates":NaN}',
    '{"candidates":[{"field":"alarm_state","claim_id":"SEG_1"},{"field":"alarm_state","claim_id":"SEG_1"}]}'])
def test_invalid_model_output_is_content_free_and_never_applied(raw):
    client, _, _, session = setup(FakeAdapter(raw))
    response = request(client, session)
    assert response.json()["draft"]["status"] == "unavailable"
    assert "raw_text" not in response.json()["draft"]
    assert response.json()["draft"]["warnings"][0] == "INVALID_OUTPUT"
    assert response.json()["draft"]["candidates"] == []

@pytest.mark.parametrize("code", ["RUNTIME_TIMEOUT", "RUNTIME_CONNECTION", "RUNTIME_CLEANUP", "RUNTIME_CANCELLED", "CALL_BUDGET_EXHAUSTED", "RAW_SECRET_DO_NOT_REFLECT"])
def test_runtime_failure_has_no_automatic_retry_or_exception_reflection(code):
    adapter = FakeAdapter(RuntimeFault(code))
    client, _, _, session = setup(adapter)
    response = request(client, session)
    warning = response.json()["draft"]["warnings"][0]
    assert warning == (code if code != "RAW_SECRET_DO_NOT_REFLECT" else "RUNTIME_FAILURE")
    assert request(client, session).json()["replayed"] is True and adapter.calls == 1

@pytest.mark.parametrize("source", ["스트레이너를 분해하는 절차를 알려줘", "기관실에 연기가 발생하고 누설이 커지고 있습니다", "발전기 고장 자료"])
def test_source_policy_prevents_model_call(source):
    adapter = FakeAdapter()
    client, _, _, session = setup(adapter)
    response = request(client, session, raw_text=source)
    assert response.json()["status"] == "blocked"
    assert adapter.calls == 0

def test_explicit_immediate_risk_prevents_call():
    adapter = FakeAdapter()
    client, _, _, session = setup(adapter)
    assert request(client, session, immediate_risk_concern=True).json()["status"] == "blocked"
    assert adapter.calls == 0

def test_apply_requires_all_reviews_explicit_safety_and_exact_source():
    client, _, _, session = setup()
    draft = request(client, session).json()["draft"]
    value = apply_body(session, draft)
    for field in ("safety_concern", "immediate_risk_concern"):
        broken = dict(value); broken.pop(field)
        assert client.post(ENDPOINT, json=broken).status_code == 422
    broken = dict(value, reviews=[])
    assert client.post(ENDPOINT, json=broken).status_code == 422
    value["confirmed_payload"]["intake"]["original_narrative"] = "changed"
    assert client.post(ENDPOINT, json=value).status_code == 422
    assert post_operation(client, session, "sync_session_state", "read").json()["data"]["snapshot"]["intake"] is None

def test_user_edit_must_use_existing_numeric_context_and_explicit_quality():
    selected = '{"candidates":[{"field":"measurement_context","claim_id":"SEG_0"}]}'
    client, _, _, session = setup(FakeAdapter(selected))
    draft = request(client, session, raw_text="해수 스트레이너 차압 0.4 bar가 표시됐습니다.").json()["draft"]
    assert draft["candidates"][0]["quality_hint"] == "unassigned"
    payload = {"intake": intake_payload() | {"original_narrative": draft["raw_text"]}, "field_states": [
        {"field_key": "measurement_context", "resolution": "answered", "value_kind": "number", "value": .4, "unit": "bar"}]}
    value = apply_body(session, draft, payload)
    value["reviews"][0]["decision"] = "edit"
    assert client.post(ENDPOINT, json=value).status_code == 422
    payload["field_states"][0].update(measurement_point="차압계", observed_time={"time_kind": "unknown"})
    assert client.post(ENDPOINT, json=value).status_code == 422
    payload["field_states"][0]["quality_state"] = "received"
    assert client.post(ENDPOINT, json=value).json()["status"] == "applied"

def test_apply_checks_modified_fields_for_policy_and_keeps_hold():
    client, _, business, session = setup()
    draft = request(client, session).json()["draft"]
    value = apply_body(session, draft)
    value["confirmed_payload"]["field_states"].append({"field_key": "performed_actions", "resolution": "answered", "value": "스트레이너를 분해하는 절차를 알려줘", "quality_state": "observed"})
    result = client.post(ENDPOINT, json=value).json()
    assert result["status"] == "blocked"
    assert business.store.transact(session, now=business.clock(), callback=lambda s: (s.intake, False)) is None
    assert client.post(ENDPOINT, json=value).json()["status"] == "blocked"

def test_discard_removes_content_and_replay_cannot_restore_source():
    adapter = FakeAdapter()
    client, _, _, session = setup(adapter)
    draft = request(client, session).json()["draft"]
    value = body(session, "discard_interpretation", "discard", draft_id=draft["draft_id"], source_revision=draft["source_revision"])
    assert client.post(ENDPOINT, json=value).json()["status"] == "discarded"
    replay = request(client, session).json()
    assert replay["draft"]["candidates"] == [] and "raw_text" not in replay["draft"]
    assert adapter.calls == 1
    assert client.post(ENDPOINT, json=apply_body(session, draft)).status_code == 409

def test_changed_body_reuses_no_request_id_across_manual_and_interpretation():
    client, _, _, session = setup()
    request(client, session)
    assert request(client, session, raw_text="다른 원문").status_code == 409
    assert post_operation(client, session, "choose_flow", "interpret-1", payload={"flow": "knowledge"}, expected_state="N-01").status_code == 409

def test_manual_submission_invalidates_ready_draft_even_with_same_state():
    client, _, _, session = setup()
    draft = request(client, session).json()["draft"]
    result = post_operation(client, session, "submit_situation", "manual", payload=situation_payload(), expected_state="N-01")
    assert result.status_code == 200
    assert client.post(ENDPOINT, json=apply_body(session, draft)).status_code == 409
    assert client.post(ENDPOINT, json=body(session, "get_interpretation", "get")).json()["status"] == "empty"

@pytest.mark.parametrize("action", ["discard", "end", "expire", "manual", "hold"])
def test_pending_replay_cancel_and_late_response_never_publish(action):
    entered, release = threading.Event(), threading.Event()
    class Blocking(FakeAdapter):
        def generate(self, **kwargs):
            self.calls += 1
            entered.set()
            assert release.wait(5)
            assert kwargs["cancelled"]()
            return self.raw
    adapter = Blocking()
    client, clock, business, session = setup(adapter)
    service = client.app.state.interpretation_service
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(service.operate, InterpretationRequest.model_validate(body(session)))
        assert entered.wait(3)
        pending = request(client, session).json()
        assert pending["status"] == "pending" and adapter.calls == 1
        draft = pending["draft"]
        if action == "discard":
            client.post(ENDPOINT, json=body(session, "discard_interpretation", "discard", draft_id=draft["draft_id"], source_revision=draft["source_revision"]))
        elif action == "end":
            client.post("/api/v1/sessions/end", json=dict(contract_version="v1", operation="end_session", session_id=session, request_id="end", client_screen="SC-02", expected_state_code="N-01"))
        elif action == "expire": clock.advance(minutes=61)
        elif action == "manual": post_operation(client, session, "choose_flow", "manual", payload={"flow": "knowledge"}, expected_state="N-01")
        else: post_operation(client, session, "submit_situation", "hold", payload={"intake": intake_payload(), "policy": {"immediate_risk_concern": True}}, expected_state="N-01")
        release.set()
        result = future.result(timeout=3)
        assert result.status_code in {409, 410}
        assert result.response.draft is None

def test_whitespace_codepoints_emoji_and_repeated_exact_evidence():
    emoji = EmojiGuard()
    source = "  해수 스트레이너 차압은 모릅니다.\n경보는 확인할 수 없습니다.  "
    candidates, _ = validate_output('{"candidates":[]}', source, "situation_intake", emoji)
    assert all(source[c.evidence.start:c.evidence.end] == c.evidence.quote for c in candidates)
    client, _, _, session = setup()
    draft = request(client, session, raw_text=source).json()["draft"]
    assert client.post(ENDPOINT, json=apply_body(session, draft)).json()["business_result"]["data"]["intake"]["original_narrative"] == source
    raw = "해수 스트레이너 소음 🙂 관찰."
    items, _ = validate_output('{"candidates":[{"field":"phenomenon","claim_id":"SEG_0"}]}', raw, "situation_intake", emoji)
    assert items[0].evidence.quote == raw and items[0].value is None
    assert items[0].status == "ambiguous"

@pytest.mark.parametrize("text,forbidden", [("🙂", True), ("👩‍🔧", True), ("🇰🇷", True), ("👍🏽", True), ("1️⃣", True), ("©️", True), ("ΔP = 0.4 bar, 38 °C", False), ("x = ∞", False)])
def test_unicode_guard_fixed_property_and_sequences(text, forbidden):
    assert EmojiGuard().forbidden(text) is forbidden

@pytest.mark.parametrize("source", ["해수 스트레이너 차압은 모르는 것이 아닙니다.", "해수 스트레이너 차압이 높아진다면?", "해수 스트레이너 차압 0.4 bar와 차압 0.9 bar가 표시됐습니다."])
def test_negation_conditional_and_multiple_values_require_review(source):
    values, _ = validate_output('{"candidates":[{"field":"measurement_context","claim_id":"SEG_0"}]}', source, "situation_intake", EmojiGuard())
    assert values[0].status == "ambiguous" and values[0].value is None

@pytest.mark.parametrize("target", ["direct_search", "summary_search"])
def test_search_entry_points_require_current_context_and_confirmed_query(target):
    adapter = FakeAdapter('{"candidates":[{"field":"search_term","claim_id":"SEG_0"},{"field":"intent","claim_id":"SEG_0"}]}')
    client, _, _, session = setup(adapter)
    versions = None
    if target == "direct_search":
        post_operation(client, session, "choose_flow", "flow", payload={"flow": "knowledge"}, expected_state="N-01")
        generation, state = 1, "N-01"
    else:
        v, _ = prepare_confirmed_summary(client, session)
        versions = {"summary_version": v}
        generation, state = 3, "N-04"
    source = "해수 스트레이너 차압 원인 자료"
    response = request(client, session, target=target, raw_text=source, expected_generation=generation, expected_state_code=state, expected_versions=versions)
    assert response.status_code == 200
    draft = response.json()["draft"]
    payload = dict(entry_mode="direct" if target == "direct_search" else "from_summary", knowledge_category="fault_knowledge", equipment_scope="sea_water_cooling_strainer", question_text=source, query_terms=["차압"])
    value = body(session, "apply_interpretation", "search-apply", expected_generation=generation, expected_state_code=state, expected_versions=versions,
        draft_id=draft["draft_id"], source_revision=draft["source_revision"], confirmed_payload=payload,
        reviews=[{"candidate_id": c["candidate_id"], "decision": "edit" if c["field_key"] == "intent" else "accept" if c["value"] == "차압" else "omit"} for c in draft["candidates"]], safety_concern="clear", immediate_risk_concern=False)
    result = client.post(ENDPOINT, json=value)
    assert result.status_code == 200 and result.json()["status"] == "applied"
    snapshot = post_operation(client, session, "sync_session_state", "query-read").json()["data"]["snapshot"]
    assert snapshot["knowledge_query"]["query_terms"] == ["차압"]

def test_unconfigured_adapter_and_malformed_requests_are_safe():
    business = SessionService()
    client = TestClient(create_app(business))
    session = start(client)["session"]["session_id"]
    assert request(client, session).json()["draft"]["warnings"] == ["MODEL_NOT_CONFIGURED"]
    value = body(session) | {"unexpected_SECRET": "DO_NOT_REFLECT"}
    response = client.post(ENDPOINT, json=value)
    assert response.status_code == 422 and "DO_NOT_REFLECT" not in response.text and "unexpected_SECRET" not in response.text

def test_call_budget_is_durable_counts_uncertain_and_rejects_limit_change(tmp_path):
    ledger = tmp_path / "calls.json"
    budget = CallBudget(ledger, 2)
    assert budget.reserve() == 0
    budget.finish(0, {"state": "completed", "actual_call": True})
    assert CallBudget(ledger, 2).reserve() == 1
    with pytest.raises(RuntimeFault): CallBudget(ledger, 2).reserve()
    with pytest.raises(RuntimeFault): CallBudget(ledger, 3).reserve()
    assert "reserved_uncertain" in ledger.read_text()

def test_runtime_global_gate_zero_budget_and_quarantine(tmp_path):
    adapter = ExaoneAdapter(server=tmp_path / "server.exe", model=tmp_path / "model.gguf", budget=CallBudget(tmp_path / "ledger", 1))
    adapter.verify_assets = lambda: None
    entered, release = threading.Event(), threading.Event()
    def fake_run(*_):
        entered.set(); assert release.wait(3); return '{"candidates":[]}'
    adapter._run = fake_run
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(adapter.generate, messages=[], schema={}, cancelled=lambda: False)
        assert entered.wait(2)
        with pytest.raises(RuntimeFault, match="RUNTIME_BUSY"): adapter.generate(messages=[], schema={}, cancelled=lambda: False)
        release.set(); future.result()
    adapter.budget.limit = 0
    with pytest.raises(RuntimeFault, match="CALL_BUDGET_EXHAUSTED"): adapter.generate(messages=[], schema={}, cancelled=lambda: False)
    adapter.close()
    with pytest.raises(RuntimeFault, match="RUNTIME_QUARANTINED"): adapter.generate(messages=[], schema={}, cancelled=lambda: False)

def test_runtime_arguments_never_include_prompt_or_remote_address():
    argv = argv_for(Path("server.exe"), Path("model.gguf"), 41234)
    assert argv[argv.index("--host") + 1] == "127.0.0.1"
    assert {"--offline", "--log-disable", "--no-cache-prompt", "--no-context-shift"}.issubset(argv)
    assert SOURCE not in argv

@pytest.mark.parametrize("case_index", [0, 1, 2, 3])
def test_research_harness_workflow_is_valid_before_real_calls(case_index):
    from phase83_model_check import CASES, run_case
    adapter = FakeAdapter()
    adapter.last_metadata = {"mock": True}
    result = run_case(adapter, CASES[case_index])
    assert result["pass"] and adapter.calls == 1
