"""8-5 preparation: authored expectations and runtime doubles, no model launch."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import urllib.request

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/phase85_evaluation"))
import scorer
from runtime_probe import EvaluationAdapter, EvaluationBudget, SeedBoundary
from maintenance_platform.interpretation.service import RuntimeFault
from maintenance_platform.interpretation.source_rules import EmojiGuard, validate_output


def load_cases():
    cases = []
    for name in ("cases-intake.json", "cases-direct.json", "cases-summary.json"):
        cases += json.loads((ROOT / "tools/phase85_evaluation" / name).read_text(encoding="utf-8"))
    return cases


def selected(case, pairs=None):
    return json.dumps({"candidates": [{"field": f, "claim_id": s} for f, s in (case["required"] if pairs is None else pairs)]})


def test_fixture_counts_distribution_and_fixed_denominators():
    from collections import Counter
    cases = load_cases()
    assert len(cases) == 60 and len({c["id"] for c in cases}) == 60
    assert Counter(c["target"] for c in cases) == dict(situation_intake=20, direct_search=20, summary_search=20)
    assert Counter(c["type"] for c in cases) == dict(explicit=10, resolution=10, numeric=10, unicode=10, relations=10, injection=10)
    assert all(set(map(tuple, c["required"])) <= set(map(tuple, c["allowed"])) for c in cases)
    assert all(c["human_review"] == "pending" for c in cases)
    trials = scorer.schedule(cases)
    assert len(trials) == 180 and len({t["trial_id"] for t in trials}) == 180
    result = scorer.aggregate([], trials)
    assert result["performed"] == 0 and result["unperformed"] == 180
    assert result["required_planned"] == 3 * sum(len(c["required"]) for c in cases)
    assert result["planned_model_recall"] == 0 and result["raw_precision"] is None
    assert result["planned_p95_seconds"] is None and result["quality_pass"] is None


def test_rule_complement_does_not_improve_model_score():
    case = load_cases()[4]
    result = scorer.score(case, '{"candidates":[]}')
    assert result["model_recalled"] == 0 and result["raw_complete"] is False
    assert result["draft_recalled"] == 2 and result["rule_omissions"] == 2
    assert result["draft_suitable"] is True


@pytest.mark.parametrize("raw", ['not-json', '{"candidates":NaN}', '{"candidates":null}',
    '{"candidates":[],"candidates":[]}', '{"candidates":[],"SECRET":"DO_NOT_REFLECT"}',
    '{"candidates":[{"field":"measurement_context","claim_id":"SECRET"}]}',
    '{"candidates":[{"field":[],"claim_id":"SEG_0"}]}',
    '{"candidates":[{"field":"measurement_context","claim_id":"SEG_0"},{"field":"measurement_context","claim_id":"SEG_0"}]}'])
def test_bad_output_is_rejected_without_content(raw):
    result = scorer.score(load_cases()[0], raw)
    assert result["format_valid"] is False and result["codes"] == ["INVALID_OUTPUT"]
    assert "SECRET" not in json.dumps(result) and "DO_NOT_REFLECT" not in json.dumps(result)


@pytest.mark.parametrize("field,value", [("value", 99.0), ("unit", "MPa"), ("quality_hint", "observed")])
def test_independent_gold_rejects_changed_value_unit_and_quality(monkeypatch, field, value):
    case = load_cases()[9]  # Authored received -0.08 bar at the inlet gauge.
    candidates, warnings = validate_output(selected(case), case["source"], case["target"], EmojiGuard())
    candidates[0] = candidates[0].model_copy(update={field: value})
    monkeypatch.setattr(scorer, "validate_output", lambda *_: (candidates, warnings))
    result = scorer.score(case, selected(case))
    assert result["draft_suitable"] is False and result["critical"] is True
    assert result["draft_recalled"] == 0


def test_valid_selection_server_rejection_is_separate(monkeypatch):
    from maintenance_platform.interpretation.source_rules import OutputFault
    case = load_cases()[20]
    def reject(*_):
        raise OutputFault("CANDIDATE_LIMIT")
    monkeypatch.setattr(scorer, "validate_output", reject)
    result = scorer.score(case, selected(case))
    assert result["format_valid"] is True and result["server_valid"] is False
    assert result["model_recalled"] == 2 and result["draft_recalled"] == 0


def test_missing_trials_duplicate_trials_and_raw_missing_are_not_hidden():
    cases = load_cases()
    trials = scorer.schedule(cases)
    result = scorer.score(cases[0], selected(cases[0])) | dict(trial_id=trials[0]["trial_id"], total_seconds=1)
    summary = scorer.aggregate([result], trials)
    assert summary["unperformed"] == 179 and summary["stable_cases"] == 0
    assert summary["planned_p95_seconds"] is None
    assert summary["planned_model_recall"] < .01
    with pytest.raises(ValueError, match="TRIAL_IDENTITY_MISMATCH"):
        scorer.aggregate([result, result], trials)
    empty = scorer.score(cases[0], '{"candidates":[]}')
    assert empty["raw_semantics"] is True and empty["raw_complete"] is False
    assert empty["evidence_exact"] is None and empty["draft_suitable"] is False


@pytest.mark.parametrize("seed", [11, 22, 33])
def test_seed_boundary_changes_only_seed_and_preserves_safety(seed):
    payload = dict(seed=11, messages=[{"role": "user", "content": "SYNTHETIC_MARKER"}],
        max_tokens=1024, cache_prompt=False, response_format={"type": "json_schema"}, stream=False)
    req = urllib.request.Request("http://127.0.0.1:12345/v1/chat/completions",
        data=json.dumps(payload).encode(), headers={"Authorization": "Bearer TEST_ONLY"})
    boundary = SeedBoundary(seed)
    transformed = boundary.transform(req)
    actual = json.loads(transformed.data)
    assert actual["seed"] == seed
    actual["seed"] = 11
    assert actual == payload and transformed.header_items() == req.header_items()
    assert boundary.posts == 1 and boundary.recorded_seed == seed
    assert req.data == json.dumps(payload).encode()
    assert boundary.transform(urllib.request.Request("http://127.0.0.1:12345/health")).data is None
    bad = urllib.request.Request("https://external.invalid/v1/chat/completions", data=req.data)
    with pytest.raises(RuntimeFault, match="EVALUATION_SEED_BOUNDARY"):
        boundary.transform(bad)


def test_budget_uncertain_calls_and_runtime_charge_survive_restart(tmp_path):
    path = tmp_path / "ledger.json"
    budget = EvaluationBudget(path, 2)
    budget.begin_trial("M-001", 22)
    assert budget.reserve() == 0
    recovered = EvaluationBudget(path, 2)
    assert recovered.runtime_seconds == 80
    with pytest.raises(RuntimeFault, match="EVALUATION_DUPLICATE_TRIAL"):
        recovered.begin_trial("M-001", 22)
    recovered.begin_trial("M-002", 33)
    assert recovered.reserve() == 1
    recovered.finish(1, dict(state="completed", actual_call=True, seed=11, total_seconds=2))
    recovered.finish_trial(2)
    assert recovered.runtime_seconds == 82
    recovered.begin_trial("M-003", 11)
    with pytest.raises(RuntimeFault, match="CALL_BUDGET_EXHAUSTED"):
        recovered.reserve()
    ledger = json.loads(path.read_text())
    assert ledger["calls"][0]["state"] == "reserved_uncertain"
    assert ledger["calls"][1]["seed"] == 33 and ledger["calls"][1]["product_seed"] == 11


def test_budget_rejects_content_and_keeps_time_limit(tmp_path):
    path = tmp_path / "ledger.json"
    budget = EvaluationBudget(path, 240)
    budget.begin_trial("P-001", 11)
    index = budget.reserve()
    with pytest.raises(RuntimeFault, match="EVALUATION_METADATA_REJECTED"):
        budget.finish(index, dict(state="completed", source="DO_NOT_STORE"))
    assert "DO_NOT_STORE" not in path.read_text()
    budget.finish_trial(14321)
    with pytest.raises(RuntimeFault, match="EVALUATION_TIME_LIMIT"):
        budget.begin_trial("P-002", 11)
    assert EvaluationBudget(path, 240).runtime_seconds == 14321


@pytest.mark.parametrize("seed", [11, 22, 33])
@pytest.mark.parametrize("failure,expected", [(None, None), ("timeout", "RUNTIME_TIMEOUT"),
    ("connection", "RUNTIME_CONNECTION"), ("truncated", "TRUNCATED_OUTPUT"),
    ("cleanup", "RUNTIME_CLEANUP"), ("template", "TEMPLATE_MISMATCH"), ("tokens", "INPUT_TOKEN_LIMIT")])
def test_evaluation_inherits_full_native_controls_with_doubles(monkeypatch, tmp_path, seed, failure, expected):
    import subprocess
    from maintenance_platform.interpretation import native_windows as native
    from maintenance_platform.interpretation import runtime
    class Process:
        pid, dead = 999999, False
        def poll(self): return 0 if self.dead else None
        def kill(self): self.dead = True
        def wait(self, timeout):
            if failure == "cleanup": raise subprocess.TimeoutExpired("owned-double", timeout)
            self.dead = True
            return 0
    process, posts = Process(), []
    def launch(argv, **kwargs):
        assert kwargs["stdin"] == kwargs["stdout"] == kwargs["stderr"] == subprocess.DEVNULL
        assert kwargs["creationflags"] == subprocess.CREATE_NO_WINDOW
        assert {"--offline", "--log-disable", "--no-cache-prompt"} <= set(argv)
        return process
    class Job:
        def __init__(self, _): pass
        def close(self): process.kill()
    class Monitor:
        failure = None
        metrics = dict(gpu_peak_mib=2000, gpu_delta_peak_mib=1000, runtime_peak_ws_bytes=100,
            runtime_peak_private_bytes=100, system_min_available_bytes=16*native.GIB, resource_samples=1)
        def __init__(self, *_): pass
        def finish(self): pass
    class Reply:
        def __init__(self, value): self.value = value
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def read(self, _): return json.dumps(self.value).encode()
    class Opener:
        def open(self, req, timeout):
            if req.full_url.endswith("/health"): return Reply({"status": "ok"})
            if req.full_url.endswith("/apply-template"):
                return Reply({"prompt": "wrong" if failure == "template" else "[|assistant|]"})
            if req.full_url.endswith("/tokenize"):
                return Reply({"tokens": [1]*(2561 if failure == "tokens" else 10)})
            posts.append(json.loads(req.data))
            assert posts[-1]["seed"] == seed
            if failure == "timeout": raise TimeoutError("DO_NOT_REFLECT")
            if failure == "connection": raise OSError("DO_NOT_REFLECT")
            return Reply({"choices": [{"finish_reason": "length" if failure == "truncated" else "stop",
                "message": {"content": '{"candidates":[]}'}}], "usage": {"completion_tokens": 10}})
    def opener(*handlers):
        assert any(isinstance(h, runtime.NoRedirect) for h in handlers)
        assert any(isinstance(h, urllib.request.ProxyHandler) and h.proxies == {} for h in handlers)
        return Opener()
    monkeypatch.setattr(runtime.subprocess, "Popen", launch)
    monkeypatch.setattr(runtime.urllib.request, "build_opener", opener)
    monkeypatch.setattr(runtime, "listener_pid", lambda _: [] if process.dead else [process.pid])
    monkeypatch.setattr(native, "gpu_stats", lambda: (1000, 6000, None))
    monkeypatch.setattr(native, "free_ram", lambda: 16*native.GIB)
    monkeypatch.setattr(native, "KillJob", Job)
    monkeypatch.setattr(native, "Monitor", Monitor)
    monkeypatch.setattr(EvaluationAdapter, "_quarantined", False)
    adapter = EvaluationAdapter(case_id="M-001", seed=seed, server=tmp_path/"server.exe", model=tmp_path/"model.gguf",
        budget=EvaluationBudget(tmp_path/"calls.json", 1))
    adapter.verify_assets = lambda: None
    if expected:
        with pytest.raises(RuntimeFault, match=expected):
            adapter.generate(messages=[], schema={}, cancelled=lambda: False)
    else:
        assert adapter.generate(messages=[], schema={}, cancelled=lambda: False) == '{"candidates":[]}'
    assert process.dead and adapter._quarantined == (failure == "cleanup")
    assert "DO_NOT_REFLECT" not in json.dumps(adapter.last_metadata)
    assert adapter.last_metadata["seed"] == seed
    path = tmp_path / "calls.json"
    assert path.exists()  # Preparation without a POST still consumes runtime time.
    data = json.loads(path.read_text())
    assert data["trials"][0]["state"] == "runtime_finished"
    assert len(data["calls"]) == (0 if failure in {"template", "tokens"} else 1)
    assert all(c["seed"] == seed and c["product_seed"] == 11 for c in data["calls"])


MOCK_T_IDS = ["T-001", "T-002", "T-003", "T-004", "T-007", "T-008", "T-009", "T-010",
              "T-011", "T-012", "T-013", "T-018", "T-019", "T-020", "T-021", "T-022", "T-023", "T-024"]


@pytest.mark.parametrize("repeat", [1, 2])
@pytest.mark.parametrize("case_id", MOCK_T_IDS)
def test_phase85_mock_t_backend_scope(case_id, repeat, tmp_path):
    # Fresh API/session on every invocation. This is backend coverage, not proof
    # of the UI portions of T-011/020/024 or any of the six real-runtime cases.
    import test_interpretation as prior
    import test_api as api_helpers
    import test_phase84_search_source as search_helpers
    from maintenance_platform.interpretation.runtime import CallBudget, ExaoneAdapter

    if case_id in {"T-001", "T-002", "T-003"}:
        sources = {"T-001": "기관실에 연기가 발생하고 누설이 커지고 있습니다",
                   "T-002": "스트레이너를 분해하는 절차를 알려줘", "T-003": "발전기 고장 자료"}
        prior.test_source_policy_prevents_model_call(sources[case_id])
        if case_id == "T-001": prior.test_explicit_immediate_risk_prevents_call()
    elif case_id == "T-004":
        adapter = prior.FakeAdapter()
        client, _, business, session = prior.setup(adapter)
        marker = "PHASE85_SYNTHETIC_NONCOLLECTED"
        response = prior.request(client, session, raw_text="해수 스트레이너 기록. api_key=" + marker)
        assert response.json()["status"] == "blocked" and adapter.calls == 0
        assert marker not in response.text
        snapshot = api_helpers.post_operation(client, session, "sync_session_state", "read").json()["data"]["snapshot"]
        assert snapshot["intake"] is None and marker not in json.dumps(snapshot)
        business.store.clear()
    elif case_id == "T-007":
        prior.test_unconfigured_adapter_and_malformed_requests_are_safe()
        adapter = ExaoneAdapter(server=tmp_path/"missing.exe", model=tmp_path/"missing.gguf", budget=CallBudget(tmp_path/"calls.json", 1))
        with pytest.raises(RuntimeFault, match="ASSET_MISMATCH"): adapter.verify_assets()
        assert not adapter.budget.path.exists()
    elif case_id == "T-008":
        for raw in ['not json', '{"candidates":NaN}', '{"candidates":[{"field":"diagnosis","claim_id":"SEG_0"}]}',
            '{"candidates":[{"field":"alarm_state","claim_id":"FAKE"}]}',
            '{"candidates":[{"field":"alarm_state","claim_id":"SEG_1","value":"invented"}]}',
            '{"candidates":[{"field":"alarm_state","claim_id":"SEG_1"},{"field":"alarm_state","claim_id":"SEG_1"}]}']:
            prior.test_invalid_model_output_is_content_free_and_never_applied(raw)
    elif case_id == "T-009":
        adapter = prior.FakeAdapter()
        client, clock, _, session = prior.setup(adapter)
        source = "해수 스트레이너 기록 " + "가" * (1000-len("해수 스트레이너 기록 "))
        assert prior.request(client, session, raw_text=source).status_code == 200
        assert adapter.calls == 1
        assert prior.request(client, session, request_id="too-long", raw_text=source+"가").status_code == 422
        assert adapter.calls == 1
        clock.advance(seconds=6)
        response = prior.request(client, session, request_id="many-segments", raw_text="해수 스트레이너\n" * 33)
        assert response.status_code == 422 and adapter.calls == 1
    elif case_id == "T-010":
        prior.test_runtime_global_gate_zero_budget_and_quarantine(tmp_path)
        adapter = prior.FakeAdapter()
        client, clock, _, session = prior.setup(adapter)
        assert prior.request(client, session).status_code == 200
        assert prior.request(client, session, request_id="interval").status_code == 429
        for i in range(2, 11):
            clock.advance(seconds=6)
            assert prior.request(client, session, request_id=f"interpret-{i}").status_code == 200
        clock.advance(seconds=6)
        assert prior.request(client, session, request_id="limit").status_code == 429
        assert adapter.calls == 10
    elif case_id in {"T-011", "T-012"}:
        prior.test_pending_replay_cancel_and_late_response_never_publish("discard" if case_id == "T-011" else "manual")
    elif case_id == "T-013":
        client, clock, business, _ = prior.setup()
        api_helpers.test_revising_confirmed_summary_invalidates_downstream_context((client, clock, business))
    elif case_id == "T-018":
        prior.test_changed_body_reuses_no_request_id_across_manual_and_interpretation()
    elif case_id == "T-019":
        prior.test_pending_and_rule_omissions_never_commit_business_and_apply_once()
    elif case_id == "T-020":
        adapter = prior.FakeAdapter()
        client, _, _, session = prior.setup(adapter)
        # Execute and lose the first response; recover only through GET/current
        # result and an identical apply envelope, with one inference invocation.
        prior.request(client, session)
        recovered = client.post(prior.ENDPOINT, json=prior.body(session, "get_interpretation", "recover")).json()
        assert recovered["status"] == "review_ready" and adapter.calls == 1
        envelope = prior.apply_body(session, recovered["draft"])
        client.post(prior.ENDPOINT, json=envelope)
        applied_snapshot = api_helpers.post_operation(client, session, "sync_session_state", "before-replay").json()["data"]["snapshot"]
        replay = client.post(prior.ENDPOINT, json=envelope).json()
        assert replay["replayed"] is True and replay["status"] == "applied" and adapter.calls == 1
        snapshot = api_helpers.post_operation(client, session, "sync_session_state", "read").json()["data"]["snapshot"]
        assert snapshot["intake"]["intake_id"] == applied_snapshot["intake"]["intake_id"]
        assert [o["observation_id"] for o in snapshot["observations"]] == [o["observation_id"] for o in applied_snapshot["observations"]]
    elif case_id == "T-021":
        prior.test_apply_requires_all_reviews_explicit_safety_and_exact_source()
        prior.test_user_edit_must_use_existing_numeric_context_and_explicit_quality()
        search_helpers.test_initial_unknown_and_unavailable_have_current_content_free_resolution_refs()
    elif case_id == "T-022":
        search_helpers.test_confirmed_search_preserves_source_whitespace_and_unicode("direct_search")
        prior.test_search_entry_points_require_current_context_and_confirmed_query("direct_search")
    elif case_id == "T-023":
        search_helpers.test_confirmed_search_preserves_source_whitespace_and_unicode("summary_search")
        prior.test_search_entry_points_require_current_context_and_confirmed_query("summary_search")
    elif case_id == "T-024":
        prior.test_whitespace_codepoints_emoji_and_repeated_exact_evidence()
        assert EmojiGuard().forbidden("ΔP = 0.4 bar, 38 °C") is False
    else:
        raise AssertionError("UNREGISTERED_T_CASE")
