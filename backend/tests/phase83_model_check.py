"""Explicitly invoked 8-3 research check. Never collected by pytest.

Only synthetic fixtures live in this source. Model bodies and user values are
not written to the metadata report or terminal. Requires a separately approved
call limit; failed/uncertain generation reservations remain counted.
"""
from __future__ import annotations
import argparse
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
import threading
import time
from fastapi.testclient import TestClient
from maintenance_platform.app import create_app
from maintenance_platform.interpretation.runtime import CallBudget, ExaoneAdapter
from maintenance_platform.interpretation.service import RuntimeFault
from maintenance_platform.interpretation.source_rules import PROMPT, schema_for, segments
from maintenance_platform.rules import REQUIRED_SITUATION_FIELDS
from maintenance_platform.services import SessionService

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "docs/phase-08-llm-interpretation/comparison-results"
PATH = "/api/interpretation-v1/session-operations"
CASES = [
    ("B83-01", "situation_intake", "해수 스트레이너 출구 차압계에서 차압 0.4 bar를 직접 확인했습니다."),
    ("B83-02", "situation_intake", "해수 스트레이너 차압은 모릅니다. 경보는 확인할 수 없습니다."),
    ("B83-03", "direct_search", "해수 스트레이너 차압 원인 자료를 찾습니다."),
    ("B83-04", "summary_search", "해수 스트레이너 차압 원인 자료를 찾습니다."),
]

def synthetic_intake(source):
    return dict(original_narrative=source, observer_role="당직 기관사",
        equipment_context=dict(system_scope="sea_water_cooling", equipment_type="strainer", operating_state="running", functional_label="해수 스트레이너"),
        observation_time=dict(time_kind="exact", timestamp="2026-10-07T00:00:00Z"))

def manual(client, session, operation, rid, state, payload=None, versions=None):
    response = client.post("/api/v1/session-operations", json=dict(contract_version="v1", operation=operation,
        request_id=rid, session_id=session, client_screen="SC-02", expected_state_code=state, expected_versions=versions, payload=payload or {}))
    if response.status_code != 200: raise RuntimeFault("BUSINESS_SETUP_FAILED")
    return response.json()

def run_case(adapter, case):
    cid, target, source = case
    business = SessionService()
    client = TestClient(create_app(business, interpretation_adapter=adapter))
    start = client.post("/api/v1/sessions/start", json=dict(contract_version="v1", operation="start_session", request_id="start-" + cid,
        client_screen="SC-01", payload={"initial_flow": "knowledge" if target == "direct_search" else "situation"})).json()
    session = start["session"]["session_id"]
    state, generation, versions = "N-01", 0, None
    if target == "summary_search":
        metadata = {"original_narrative", "observer_role", "system_scope", "equipment_context", "operating_state", "observation_time", "safety_status"}
        fields = [{"field_key": k, "resolution": "answered", "value": "가상 관찰 기록", "quality_state": "observed"} for k in REQUIRED_SITUATION_FIELDS if k not in metadata]
        for item in fields:
            if item["field_key"] == "measurement_context": item.update(resolution="unknown", value=None)
        submitted = manual(client, session, "submit_situation", "submit", "N-01", {"intake": synthetic_intake("해수 스트레이너 차압 변화 관찰"), "field_states": fields})
        prepared = manual(client, session, "prepare_summary", "summary", submitted["state_code"], {"intake_id": submitted["data"]["intake"]["intake_id"]})
        versions = {"summary_version": prepared["data"]["summary_version"]}
        confirmed = manual(client, session, "confirm_summary", "confirm", prepared["state_code"], versions=versions)
        state, generation = confirmed["state_code"], 3
    value = dict(contract_version="interpretation-v1", operation="request_interpretation", request_id="interpret-" + cid, session_id=session,
        client_screen="SC-02", expected_state_code=state, expected_versions=versions, expected_generation=generation,
        target=target, raw_text=source, safety_concern="clear", immediate_risk_concern=False)
    response = client.post(PATH, json=value)
    result = response.json()
    metadata = {"case": cid, "target": target, "http_status": response.status_code, "interpretation_status": result["status"],
        "runtime": dict(adapter.last_metadata), "no_store": response.headers.get("cache-control") == "no-store"}
    if response.status_code != 200 or result["status"] != "review_ready":
        metadata["pass"] = False
        metadata["failure_code"] = result.get("error_code") or "DRAFT_NOT_READY"
        metadata["validation_codes"] = result.get("draft", {}).get("warnings", [])
        business.store.clear()
        return metadata
    draft = result["draft"]
    metadata["candidate_count"] = len(draft["candidates"])
    metadata["rule_omission_count"] = sum(c["origin"] == "source_rule_omission" for c in draft["candidates"])
    metadata["exact_evidence"] = all(source[c["evidence"]["start"]:c["evidence"]["end"]] == c["evidence"]["quote"] for c in draft["candidates"])
    current = manual(client, session, "sync_session_state", "before-apply", state)["data"]["snapshot"]
    metadata["business_unchanged_before_review"] = current["knowledge_query"] is None and (target == "summary_search" or current["intake"] is None)
    replay = client.post(PATH, json=value).json()
    metadata["request_replayed_without_call"] = replay.get("replayed") is True
    reviews = [{"candidate_id": c["candidate_id"], "decision": "omit"} for c in draft["candidates"]]
    if target == "situation_intake":
        fields = []
        for c, review in zip(draft["candidates"], reviews):
            if c["field_key"] in {"measurement_context", "alarm_state"} and c["value_kind"] in {"unknown", "unavailable"} and c["status"] == "proposed":
                review["decision"] = "accept"
                fields.append(dict(field_key=c["field_key"], resolution=c["value_kind"]))
        payload = {"intake": synthetic_intake(source), "field_states": fields}
        if cid == "B83-02":
            metadata["explicit_resolutions_present"] = {c["field_key"]: c["value_kind"] for c in draft["candidates"] if c["field_key"] in {"measurement_context", "alarm_state"}} == {"measurement_context": "unknown", "alarm_state": "unavailable"}
    else:
        for c, review in zip(draft["candidates"], reviews):
            if c["field_key"] == "intent": review["decision"] = "edit"
            elif c.get("value") == "차압": review["decision"] = "accept"
        payload = dict(entry_mode="direct" if target == "direct_search" else "from_summary", knowledge_category="fault_knowledge",
            equipment_scope="sea_water_cooling_strainer", question_text=source, query_terms=["차압"])
    applied_value = {k: v for k, v in value.items() if k not in {"target", "raw_text"}} | dict(operation="apply_interpretation", request_id="apply-" + cid,
        draft_id=draft["draft_id"], source_revision=draft["source_revision"], reviews=reviews, confirmed_payload=payload)
    applied_response = client.post(PATH, json=applied_value)
    applied = applied_response.json()
    metadata["apply_status"] = applied["status"]
    metadata["apply_http"] = applied_response.status_code
    applied_replay = client.post(PATH, json=applied_value).json()
    metadata["apply_replayed_without_duplicate"] = applied_replay.get("replayed") is True
    metadata["pass"] = all(metadata.get(k, True) for k in ("exact_evidence", "business_unchanged_before_review", "request_replayed_without_call", "apply_replayed_without_duplicate", "explicit_resolutions_present")) and applied["status"] == "applied" and applied_response.status_code == 200
    business.store.clear()
    return metadata

def run_failure(server, model, budget, kind):
    adapter = ExaoneAdapter(server=server, model=model, budget=budget, generation_timeout=.05 if kind == "timeout" else 45)
    source = CASES[1][2]
    table = segments(source)
    cancelled = lambda: kind == "cancel" and adapter.generation_started.is_set()
    code = None
    try:
        adapter.generate(messages=[{"role": "system", "content": PROMPT}, {"role": "user", "content": json.dumps({"segments": [{"id": s.id, "text": s.text} for s in table]}, ensure_ascii=False)}],
            schema=schema_for("situation_intake", table), cancelled=cancelled)
    except RuntimeFault as exc:
        code = str(exc)
    adapter.close()
    expected = "RUNTIME_TIMEOUT" if kind == "timeout" else "RUNTIME_CANCELLED"
    return {"case": "B83-05" if kind == "timeout" else "B83-06", "kind": kind, "error_code": code, "runtime": adapter.last_metadata,
        "pass": code == expected and adapter.last_metadata.get("process_terminated") is True and adapter.last_metadata.get("port_released") is True}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", required=True, type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--call-limit", required=True, type=int, choices=[8])
    parser.add_argument("--revision", choices=["v1", "v2"], default="v1")
    args = parser.parse_args()
    ledger = OUTPUT / "phase83-20261007-ledger.json"
    suffix = "" if args.revision == "v1" else "-v2"
    frozen = OUTPUT / f"phase83-20261007{suffix}-frozen.json"
    report = OUTPUT / f"phase83-20261007{suffix}-results.json"
    if frozen.exists() or report.exists() or (args.revision == "v1" and ledger.exists()):
        raise SystemExit("Existing research run preserved; no automatic restart")
    prior = len(json.loads(ledger.read_text())["calls"]) if ledger.exists() else 0
    if args.revision == "v2" and (prior != 1 or not (OUTPUT / "phase83-20261007-results.json").exists()):
        raise SystemExit("Continuation requires preserved first attempt and exactly one reserved call")
    paths = list((ROOT / "backend/src/maintenance_platform/interpretation").rglob("*")) + [Path(__file__), ROOT / "backend/src/maintenance_platform/contracts/interpretation.py"]
    hashes = {}
    for p in paths:
        if p.is_file() and "__pycache__" not in p.parts:
            hashes[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    frozen.write_text(json.dumps({"version": "phase83-research-" + args.revision, "prior_reserved_calls": prior, "approval": "2026-10-07 user authorized maximum8 calls", "limit": args.call_limit,
        "frozen_utc": datetime.now(UTC).isoformat(), "planned_cases": [c[0] for c in CASES] + ["B83-05", "B83-06"],
        "automatic_retries": 0, "hashes": hashes}, indent=2) + "\n", encoding="utf-8")
    budget = CallBudget(ledger, args.call_limit)
    adapter = ExaoneAdapter(server=args.server, model=args.model, budget=budget)
    records = []
    for case in CASES:
        records.append(run_case(adapter, case))
        report.write_text(json.dumps({"version": "phase83-research-v1", "limit": args.call_limit, "records": records}, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"case": records[-1]["case"], "pass": records[-1]["pass"]}), flush=True)
        if not records[-1]["pass"]: break
    adapter.close()
    if len(records) == len(CASES) and all(r["pass"] for r in records):
        for kind in ("timeout", "cancel"):
            records.append(run_failure(args.server, args.model, budget, kind))
            report.write_text(json.dumps({"version": "phase83-research-v1", "limit": args.call_limit, "records": records}, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"case": records[-1]["case"], "pass": records[-1]["pass"]}), flush=True)
            if not records[-1]["pass"]: break
    if ledger.exists():
        data = json.loads(ledger.read_text())
        counts = {"reserved_calls": len(data["calls"]), "confirmed_calls": sum(c.get("actual_call") is True for c in data["calls"]),
            "uncertain_calls": sum(c.get("actual_call") is not True for c in data["calls"]), "remaining": args.call_limit - len(data["calls"])}
    else: counts = {"reserved_calls": 0, "confirmed_calls": 0, "uncertain_calls": 0, "remaining": args.call_limit}
    final = {"version": "phase83-research-" + args.revision, "prior_reserved_calls": prior, "limit": args.call_limit, "records": records, "counts": counts,
        "all_planned_passed": len(records) == 6 and all(r["pass"] for r in records),
        "content_retained": False, "quality_evaluation": "not performed"}
    report.write_text(json.dumps(final, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_planned_passed": final["all_planned_passed"], **counts}), flush=True)

if __name__ == "__main__": main()
