from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from maintenance_platform.app import MAX_REQUEST_BYTES, create_app
from maintenance_platform.contracts.report_workflow import ReportRecord
from maintenance_platform.rules.report_workflow import report_issues
from maintenance_platform.services import SessionService


class Clock:
    def __init__(self):
        self.now = datetime(2026, 11, 2, 9, tzinfo=UTC)

    def __call__(self):
        return self.now


def answered(value):
    return {"resolution": "answered", "value": value}


def unknown():
    return {"resolution": "unknown"}


def unavailable():
    return {"resolution": "unavailable"}


def fact(field, value=None, *, entry_id=None, quality="observed", **context):
    return {"entry_id": entry_id or field, "field_key": field,
            "content": answered(value) if value is not None else unknown(),
            **({"quality_state": quality} if value is not None else {}), **context}


def record():
    description = "해수 스트레이너의 차압 표시 변화"
    return {
        "observer_role": "당직 기관사",
        "equipment_context": {"system_scope": "sea_water_cooling", "equipment_type": "strainer",
            "functional_label": "해수 스트레이너", "functional_location": "기관실", "operating_state": unavailable()},
        "original_description": description, "observation_time": unavailable(),
        "safety": {"safety_concern": "clear", "immediate_risk_concern": False},
        "measurement_status": answered("none"), "alarm_status": unknown(),
        "reporting_status": answered("not_reported"), "action_status": answered("none"),
        "entries": [fact("description", description, quality="estimated",
                         source_span={"start": 0, "end": len(description)}),
                    fact("phenomenon", "차압 표시 변화"), fact("onset_time"), fact("trend"),
                    fact("operating_context"), fact("recent_change")],
    }


@pytest.fixture
def api():
    class NoInference:
        calls = 0

        def generate(self, **_):
            self.calls += 1
            raise AssertionError("report workflow must not invoke inference")

    clock = Clock()
    business = SessionService(clock=clock)
    adapter = NoInference()
    yield TestClient(create_app(business, interpretation_adapter=adapter)), business, clock
    assert adapter.calls == 0


def start(client, request_id="report-start"):
    response = client.post("/api/report-v1/sessions/start", json={
        "contract_version": "report-v1", "operation": "start_session", "request_id": request_id})
    assert response.status_code == 200, response.text
    return response.json()


def body(state, operation, request_id, **extra):
    return {"contract_version": "report-v1", "operation": operation, "request_id": request_id,
        "session_id": state["session"]["session_id"], "expected_version": state["version"], **extra}


def post(client, state, operation, request_id, **extra):
    route = "/api/report-v1/sessions/end" if operation == "end_session" else "/api/report-v1/session-operations"
    return client.post(route, json=body(state, operation, request_id, **extra))


def update(client, state, data=None, request_id="update"):
    response = post(client, state, "update_report", request_id, record=record() if data is None else data)
    assert response.status_code == 200, response.text
    return response.json()


def build(client, state):
    for operation in ("prepare_summary", "confirm_summary", "build_report_draft"):
        response = post(client, state, operation, f'{operation}-{state["version"]}')
        assert response.status_code == 200, response.text
        state = response.json()
    return state


def test_no_llm_or_materials_report_and_nonclosing_review(api):
    client, business, _ = api
    state = update(client, start(client))
    assert not state["snapshot"]["issues"]
    state = build(client, state)
    draft = state["snapshot"]["draft"]
    assert [s["section_id"] for s in draft["sections"]] == [f"RP-{i:02d}" for i in range(1, 13)]
    assert draft["sections"][5]["entry_refs"] == []
    assert draft["sections"][6]["entry_refs"] == ["description"]
    assert draft["sections"][-1]["empty_message_key"] == "report.no_selected_materials_no_actual_evidence"
    assert "record.equipment_context.functional_location" in draft["sections"][0]["field_refs"]
    assert "record.observation_time" in draft["sections"][10]["field_refs"]
    assert state["snapshot"]["evidence_selection_refs"] == []
    reviewed = post(client, state, "acknowledge_draft_review", "review").json()
    assert reviewed["snapshot"]["review"] == {"draft_id": draft["draft_id"], "draft_version": draft["draft_version"]}
    synced = post(client, reviewed, "sync_session_state", "sync").json()
    assert synced["snapshot"]["review"] == reviewed["snapshot"]["review"]
    assert business.store.active_count() == 1
    assert post(client, synced, "end_session", "end").json()["outcome"] == "ended"
    assert business.store.active_count() == 0
    assert post(client, synced, "sync_session_state", "after-end").status_code == 410


@pytest.mark.parametrize("field", ["observation_time", "alarm_status", "reporting_status", "action_status"])
def test_missing_is_not_an_explicit_answer(api, field):
    client, _, _ = api
    data = record()
    data.pop(field)
    state = update(client, start(client), data)
    assert any(i["field_path"] == f"record.{field}" and i["code"] == "required" for i in state["snapshot"]["issues"])
    assert "prepare_summary" not in state["allowed_operations"]
    assert post(client, state, "prepare_summary", "blocked").status_code == 409


@pytest.mark.parametrize("field", ["phenomenon", "onset_time", "trend", "operating_context", "recent_change"])
def test_required_fact_omission_blocks_summary(api, field):
    client, _, _ = api
    data = record()
    data["entries"] = [e for e in data["entries"] if e["field_key"] != field]
    state = update(client, start(client), data)
    assert state["outcome"] == "needs_input"
    assert post(client, state, "prepare_summary", "blocked").status_code == 409


@pytest.mark.parametrize("change", ["quality", "safety", "role", "equipment", "source", "duplicate", "extra", "blank"])
def test_strict_intake_and_quality_reject_without_partial_commit(api, change):
    client, _, _ = api
    state = update(client, start(client))
    data = record()
    if change == "quality": data["entries"][0].pop("quality_state")
    elif change == "safety": data["safety"].pop("immediate_risk_concern")
    elif change == "role": data["observer_role"] = " "
    elif change == "equipment": data["equipment_context"].pop("functional_label")
    elif change == "source": data["entries"][0]["source_span"]["end"] = 1000
    elif change == "duplicate": data["entries"].append(deepcopy(data["entries"][1]))
    elif change == "extra": data["entries"][1]["quality_guess"] = "private-marker"
    else: data["original_description"] = " "
    rejected = post(client, state, "update_report", "bad", record=data)
    assert rejected.status_code == 422
    assert "private-marker" not in rejected.text
    current = post(client, state, "sync_session_state", "sync").json()
    assert current["version"] == state["version"]
    assert current["snapshot"] == state["snapshot"]


def test_original_whitespace_and_mixed_description_source_refs_are_preserved(api):
    client, _, _ = api
    data = record()
    data["original_description"] = "  앞부분 전달 내용; 뒷부분 추정  "
    data["memo"] = "  사용자 메모  "
    data["entries"][0] = fact("description", "전달 내용", entry_id="received-description", quality="received",
        source_span={"start": 2, "end": 10}, received={"role": unknown(), "time": unavailable()})
    data["entries"].append(fact("description", "추정 내용", entry_id="estimated-description", quality="estimated",
        source_span={"start": 11, "end": 19}))
    state = build(client, update(client, start(client), data))
    saved = state["snapshot"]["record"]
    assert saved["original_description"] == data["original_description"]
    assert saved["memo"] == data["memo"]
    sections = state["snapshot"]["draft"]["sections"]
    assert sections[5]["entry_refs"] == ["received-description"]
    assert sections[6]["entry_refs"] == ["estimated-description"]
    assert len(saved["entries"]) == len(data["entries"])


def measurement(entry_id="m-1", *, number=None, time=None, point=None, context="same-reading"):
    return fact("measurement", "계기 표시 기록", entry_id=entry_id, context_key=context,
        measurement={"numeric_value": number, "unit": unknown() if number is None else answered("bar"),
            "measurement_point": point or answered("스트레이너 차압계"), "instrument_source": unavailable(),
            "time": time or unknown()})


def test_incomplete_measurement_stays_description_and_context_statuses_survive(api):
    client, _, _ = api
    data = record()
    data["measurement_status"] = answered("recorded")
    entry = measurement()
    entry["content"] = answered("계기에 0.18로 표시됨, 단위 미확인")
    data["entries"].append(entry)
    state = build(client, update(client, start(client), data))
    saved = state["snapshot"]["record"]["entries"][-1]
    assert "numeric_value" not in saved["measurement"]
    assert saved["content"]["value"] == entry["content"]["value"]
    assert saved["measurement"]["unit"]["resolution"] == "unknown"
    assert saved["measurement"]["instrument_source"]["resolution"] == "unavailable"
    entry["measurement"]["numeric_value"] = 0.18
    with pytest.raises(ValidationError): ReportRecord.model_validate(data)


@pytest.mark.parametrize("number", [float("inf"), float("nan"), True])
def test_invalid_numeric_value_rejected(number):
    data = record()
    data["measurement_status"] = answered("recorded")
    data["entries"].append(measurement(number=number))
    with pytest.raises(ValidationError): ReportRecord.model_validate(data)


@pytest.mark.parametrize("distinction", ["time", "point", "instrument", "explicit_conflict", "same_context"])
def test_multiple_measurements_and_contextual_conflicts(api, distinction):
    client, _, _ = api
    data = record()
    data["measurement_status"] = answered("recorded")
    first = measurement("m-1", number=0.1)
    second = measurement("m-2", number=0.2)
    if distinction == "time": second["measurement"]["time"] = answered({"time_kind": "approximate", "display_text": "조금 전"})
    elif distinction == "point": second["measurement"]["measurement_point"] = answered("스트레이너 출구 압력계")
    elif distinction == "instrument": second["measurement"]["instrument_source"] = answered("별도 확인 계기")
    elif distinction == "explicit_conflict": second["content"]["resolution"] = "conflicting"
    data["entries"].extend([first, second])
    state = update(client, start(client), data)
    assert len(state["snapshot"]["record"]["entries"]) == len(data["entries"])
    if distinction in {"same_context", "explicit_conflict"}:
        assert state["state_code"] == "E-02"
        assert post(client, state, "prepare_summary", "prepare").status_code == 409
    else:
        assert not state["snapshot"]["issues"]
        assert build(client, state)["snapshot"]["draft"]["sections"][2]["entry_refs"] == ["m-1", "m-2"]


def test_conditional_contexts_require_answers_but_allow_unknowns(api):
    client, _, _ = api
    data = record()
    data["alarm_status"] = answered("present")
    data["reporting_status"] = answered("reported")
    data["action_status"] = answered("performed")
    data["entries"].extend([
        fact("alarm", "경보 표시를 전달받음", quality="received"),
        fact("reporting", "관찰 내용을 전달함"),
        fact("performed_action", "기수행 점검 기록"),
    ])
    state = update(client, start(client), data)
    paths = {i["field_path"] for i in state["snapshot"]["issues"]}
    assert any(p.endswith("received.role") for p in paths)
    assert any(p.endswith("reporting.target_role") for p in paths)
    assert any(p.endswith("performed_action.approval") for p in paths)
    data["entries"][-3].update(occurrence_time=unknown(), received={"role": unknown(), "time": unavailable()})
    data["entries"][-2]["reporting"] = {"target_role": answered("일등기관사"), "time": unavailable()}
    data["entries"][-1]["performed_action"] = {"time": unknown(), "observed_result": unavailable(), "approval": unknown()}
    state = build(client, update(client, state, data, "complete-context"))
    assert state["snapshot"]["record"]["entries"][-1]["performed_action"]["approval"]["resolution"] == "unknown"
    assert state["snapshot"]["draft"]["sections"][9]["title"] == "기수행 조치"


def test_comparison_requires_explicit_baseline_status():
    data = record()
    data["entries"][1]["content"] = answered("평소보다 높게 보임")
    model = ReportRecord.model_validate(data)
    assert any(i.field_path.endswith("comparison.baseline") for i in report_issues(model))
    data["entries"][1]["comparison"] = {"baseline": unknown(), "time": unavailable()}
    assert not report_issues(ReportRecord.model_validate(data))


@pytest.mark.parametrize("case", ["safety", "immediate", "text", "procedure", "scope"])
def test_policy_priority_holds_clear_previous_content_and_require_empty_restart(api, case):
    client, _, _ = api
    state = build(client, update(client, start(client)))
    data = record()
    expected = "B-01"
    if case == "safety": data["safety"]["safety_concern"] = "observed"
    elif case == "immediate": data["safety"]["immediate_risk_concern"] = True
    elif case == "text": data["memo"] = "연기와 침수 위험. 밸브 조작 순서를 알려줘"
    elif case == "procedure": data["memo"] = "스트레이너 청소 방법을 알려줘"; expected = "B-02"
    else: data["memo"] = "공기압축기 고장 원인을 알려줘"; expected = "B-03"
    held_response = post(client, state, "update_report", "hold", record=data, handoff_requested=True)
    assert held_response.status_code == 200
    held = held_response.json()
    assert held["state_code"] == expected
    assert "snapshot" not in held
    assert data["original_description"] not in held_response.text
    assert held.get("handoff_allowed") is (True if case in {"safety", "immediate"} else None)
    assert post(client, held, "build_report_draft", "blocked-build").status_code == 409
    synced = post(client, held, "sync_session_state", "held-sync").json()
    assert "snapshot" not in synced
    assert "handoff_allowed" not in synced
    restarted = post(client, held, "restart_after_hold", "restart").json()
    assert "record" not in restarted["snapshot"]
    assert "draft" not in restarted["snapshot"]
    assert post(client, restarted, "sync_session_state", "sync-after-restart").status_code == 200


def test_unknown_safety_alone_is_not_new_blanket_hold(api):
    client, _, _ = api
    data = record()
    data["safety"]["safety_concern"] = "unknown"
    state = update(client, start(client), data)
    assert state["state_code"] == "N-03"


@pytest.mark.parametrize("path", ["memo", "role", "context"])
def test_prohibited_values_do_not_commit_or_escape_errors(api, path, caplog):
    client, _, _ = api
    state = update(client, start(client))
    data = record()
    marker = "IMO 1234567"
    if path == "memo": data["memo"] = marker
    elif path == "role": data["observer_role"] = marker
    else: data["entries"][1].update(quality_state="received", received={"role": answered(marker), "time": unknown()})
    response = post(client, state, "update_report", "prohibited", record=data)
    assert response.status_code == 422
    assert response.json()["input_disposition"] == "discarded"
    assert marker not in response.text and marker not in caplog.text
    synced = post(client, state, "sync_session_state", "sync").json()
    assert synced["snapshot"] == state["snapshot"]
    assert synced["version"] == state["version"]


def test_replay_stale_updates_and_version_bound_review(api):
    client, _, _ = api
    empty = start(client)
    update_body = body(empty, "update_report", "same", record=record())
    first = client.post("/api/report-v1/session-operations", json=update_body).json()
    replayed = client.post("/api/report-v1/session-operations", json=update_body)
    assert replayed.json()["replayed"] and replayed.json()["version"] == first["version"]
    prepared = build(client, first)
    assert client.post("/api/report-v1/session-operations", json=update_body).status_code == 409
    review_body = body(prepared, "acknowledge_draft_review", "review")
    reviewed = client.post("/api/report-v1/session-operations", json=review_body).json()
    assert client.post("/api/report-v1/session-operations", json=review_body).json()["replayed"]
    changed = record(); changed["entries"][1]["quality_state"] = "estimated"
    revised = update(client, reviewed, changed, "change")
    for key in ("summary", "draft", "review"): assert key not in revised["snapshot"]
    assert client.post("/api/report-v1/session-operations", json=review_body).status_code == 409
    assert post(client, reviewed, "update_report", "stale-update", record=record()).status_code == 409
    assert post(client, revised, "update_report", "same", record=record()).status_code == 409


@pytest.mark.parametrize("absolute", [False, True])
def test_session_expiry_discards_all_report_state(api, absolute):
    client, business, clock = api
    state = build(client, update(client, start(client)))
    if absolute:
        for index in range(24):
            clock.now += timedelta(minutes=59)
            state = post(client, state, "sync_session_state", f"touch-{index}").json()
        clock.now += timedelta(minutes=24)
    else: clock.now += timedelta(minutes=60)
    response = post(client, state, "sync_session_state", "expired")
    assert response.status_code == 410
    assert business.store.active_count() == 0
    assert "snapshot" not in response.json()


def test_parallel_same_update_is_atomic_and_stale_receipts_keep_no_old_content(api):
    client, business, clock = api
    empty = start(client)
    from maintenance_platform.contracts.report_workflow import ReportRequest
    service = client.app.state.report_service
    request = ReportRequest.model_validate(body(empty, "update_report", "parallel", record=record()))
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(service.operate, [request, request]))
    assert all(r.status_code == 200 for r in results)
    assert sorted(r.response.replayed for r in results) == [False, True]
    current = post(client, results[0].response.model_dump(mode="json"), "sync_session_state", "sync").json()
    changed = record(); changed["memo"] = "새 메모"
    update(client, current, changed, "replace")
    receipt = business.store.transact(empty["session"]["session_id"], now=clock(),
        callback=lambda s: (s.report_workflow.receipts["parallel"], False))
    assert receipt.response is None


def test_cross_contract_access_is_rejected_without_model_call_or_session_change(api):
    client, _, _ = api
    report_state = update(client, start(client))
    session_id = report_state["session"]["session_id"]
    for operation, route in (("sync_session_state", "/api/v1/session-operations"),
                              ("end_session", "/api/v1/sessions/end")):
        response = client.post(route, json={"contract_version": "v1", "operation": operation,
            "request_id": f"legacy-{operation}", "session_id": session_id, "client_screen": "SC-01", "payload": {}})
        assert response.status_code == 409
        assert response.json()["contract_version"] == "v1"
        assert "snapshot" not in response.text
    for operation in ("get_interpretation", "request_interpretation"):
        payload = {"contract_version": "interpretation-v1", "operation": operation,
            "request_id": f"interpret-{operation}", "session_id": session_id,
            "client_screen": "SC-02", "expected_generation": 0}
        if operation == "request_interpretation": payload.update(target="situation_intake", raw_text="해수 스트레이너")
        response = client.post("/api/interpretation-v1/session-operations", json=payload)
        assert response.status_code == 409, response.text
        assert response.json()["error_code"] == "CONTRACT_MISMATCH"
    assert post(client, report_state, "sync_session_state", "report-still-current").json()["version"] == report_state["version"]
    legacy = client.post("/api/v1/sessions/start", json={"contract_version": "v1", "operation": "start_session",
        "request_id": "legacy-start", "client_screen": "SC-01", "payload": {}}).json()
    assert client.post("/api/report-v1/session-operations", json={"contract_version": "report-v1",
        "operation": "sync_session_state", "request_id": "wrong-owner", "session_id": legacy["session"]["session_id"]}).status_code == 409


def test_report_transport_errors_are_sanitized_and_no_store(api):
    client, _, _ = api
    marker = "private-error-marker"
    response = client.post("/api/report-v1/sessions/start", json={"contract_version": "report-v1",
        "operation": "start_session", "request_id": "bad", marker: marker})
    assert response.status_code == 422 and marker not in response.text
    assert response.json()["contract_version"] == "report-v1"
    assert response.headers["cache-control"] == "no-store"
    response = client.post("/api/report-v1/sessions/start", content="{}", headers={"content-type": "text/plain"})
    assert response.status_code == 415 and response.json()["contract_version"] == "report-v1"
    response = client.post("/api/report-v1/sessions/start", content=" " * (MAX_REQUEST_BYTES + 1), headers={"content-type": "application/json"})
    assert response.status_code == 413 and response.json()["contract_version"] == "report-v1"


def test_start_replay_does_not_restore_a_discarded_record(api):
    client, _, _ = api
    initial = start(client)
    state = update(client, initial)
    replay = start(client)
    assert replay["replayed"] and replay["session"]["session_id"] == initial["session"]["session_id"]
    assert "record" not in replay["snapshot"]
    assert post(client, state, "sync_session_state", "sync").json()["snapshot"]["record"]


def test_measurement_presence_is_conditional_and_does_not_invent_none(api):
    client, _, _ = api
    data = record(); data.pop("measurement_status")
    state = build(client, update(client, start(client), data))
    assert state["snapshot"]["record"]["measurement_status"]["resolution"] == "missing"
    assert state["snapshot"]["draft"]["sections"][2]["empty_message_key"] == "report.rp_03.not_included"
    data["entries"].append(measurement())
    revised = update(client, state, data, "add-measurement")
    assert any(i["field_path"] == "record.measurement_status" for i in revised["snapshot"]["issues"])


def test_reported_event_with_unknown_content_still_requires_role_and_time(api):
    client, _, _ = api
    data = record(); data["reporting_status"] = answered("reported")
    data["entries"].append(fact("reporting"))
    state = update(client, start(client), data)
    assert any(i["field_path"].endswith("reporting.target_role") for i in state["snapshot"]["issues"])
    data["entries"][-1]["reporting"] = {"target_role": unavailable(), "time": unknown()}
    state = build(client, update(client, state, data, "context-statuses"))
    assert state["snapshot"]["record"]["entries"][-1]["reporting"]["target_role"]["resolution"] == "unavailable"


def test_description_conflict_is_preserved_and_blocks_confirmation(api):
    client, _, _ = api
    data = record(); data["entries"][0]["content"]["resolution"] = "conflicting"
    state = update(client, start(client), data)
    assert state["state_code"] == "E-02"
    assert state["snapshot"]["record"]["original_description"] == data["original_description"]
    assert post(client, state, "confirm_summary", "confirm").status_code == 409


def test_new_draft_invalidates_old_review_and_stale_end_cannot_close(api):
    client, business, _ = api
    state = build(client, update(client, start(client)))
    reviewed = post(client, state, "acknowledge_draft_review", "review").json()
    regenerated = post(client, reviewed, "build_report_draft", "regenerate").json()
    assert regenerated["snapshot"]["draft"]["draft_version"] > state["snapshot"]["draft"]["draft_version"]
    assert "review" not in regenerated["snapshot"]
    assert post(client, reviewed, "end_session", "stale-end").status_code == 409
    assert business.store.active_count() == 1


def test_context_conflict_and_operating_state_status_are_not_lost(api):
    client, _, _ = api
    data = record()
    data["entries"][1]["quality_state"] = "received"
    data["entries"][1]["received"] = {"role": {"resolution": "conflicting", "value": "역할 기록이 상충함"}, "time": unknown()}
    state = update(client, start(client), data)
    assert state["state_code"] == "E-02"
    assert any(i["field_path"].endswith("received.role") and i["code"] == "conflicting" for i in state["snapshot"]["issues"])
    data["entries"][1]["received"]["role"] = unknown()
    state = build(client, update(client, state, data, "resolve"))
    assert state["snapshot"]["record"]["equipment_context"]["operating_state"] == unavailable()
    assert "record.equipment_context.operating_state" in state["snapshot"]["draft"]["sections"][10]["field_refs"]


def test_already_performed_action_does_not_imply_approval_or_new_instruction(api):
    client, _, _ = api
    data = record(); data["action_status"] = answered("performed")
    data["entries"].extend([
        fact("performed_action", "스트레이너를 청소했음", entry_id="a-1",
             performed_action={"time": unknown(), "observed_result": unknown(), "approval": unavailable()}),
        fact("performed_action", "계기 표시를 기록했음", entry_id="a-2",
             performed_action={"time": unavailable(), "observed_result": answered("표시 기록 완료"), "approval": unknown()}),
    ])
    state = build(client, update(client, start(client), data))
    assert state["snapshot"]["draft"]["sections"][9]["entry_refs"] == ["a-1", "a-2"]
    assert state["snapshot"]["record"]["entries"][-2]["performed_action"]["approval"]["resolution"] == "unavailable"


def test_safety_priority_with_prohibited_input_discards_everything(api):
    client, _, _ = api
    data = record(); data["memo"] = "연기 발생, IMO 1234567"
    held = post(client, start(client), "update_report", "hold-prohibited", record=data, handoff_requested=True).json()
    assert held["state_code"] == "B-01" and "snapshot" not in held
    assert "handoff_allowed" not in held
    assert "1234567" not in str(held)


def test_conflicting_parallel_updates_commit_only_one_record(api):
    from maintenance_platform.contracts.report_workflow import ReportRequest
    client, _, _ = api
    empty = start(client); second = record(); second["memo"] = "대체 입력"
    service = client.app.state.report_service
    requests = [ReportRequest.model_validate(body(empty, "update_report", "one", record=record())),
                ReportRequest.model_validate(body(empty, "update_report", "two", record=second))]
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(service.operate, requests))
    assert sorted(r.status_code for r in results) == [200, 409]
    current = post(client, empty, "sync_session_state", "current").json()
    assert current["version"] == 1 and current["snapshot"]["record_version"] == 1


def test_report_internal_failure_never_exposes_exception_or_values(api):
    client, business, _ = api
    def fail():
        raise RuntimeError("private-failure-marker")
    business.clock = fail
    safe_client = TestClient(client.app, raise_server_exceptions=False)
    response = safe_client.post("/api/report-v1/sessions/start", json={
        "contract_version": "report-v1", "operation": "start_session", "request_id": "failure"})
    assert response.status_code == 500
    assert response.json()["contract_version"] == "report-v1"
    assert "private-failure-marker" not in response.text
    assert response.headers["cache-control"] == "no-store"
