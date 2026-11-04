"""Run the frozen synthetic R12 through the real ASGI API, without inference.

This is a software evaluation, not approval of the gold by a human or mariner.
Existing evidence is never overwritten. Only synthetic evaluation data is saved.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend/src"))

from fastapi.testclient import TestClient
from maintenance_platform.app import create_app
from maintenance_platform.services import SessionService
from tools.report_evaluation_v1.prepare import NoInference, load
from tools.report_evaluation_v1.scoring import score_report
from tools.report_evaluation_v1.verify import verify

OUT = ROOT / "docs/report-workflow/core-evaluation-v1"


def evaluate(case):
    adapter, traces = NoInference(), []
    with TestClient(create_app(SessionService(), interpretation_adapter=adapter)) as client:
        state = None

        def operation(name, **extra):
            nonlocal state
            request = {"contract_version": "report-v1", "operation": name,
                       "request_id": f"core-{case['id']}-{len(traces)}", **extra}
            if state is not None:
                request.update(session_id=state["session"]["session_id"], expected_version=state["version"])
            path = {"start_session": "/api/report-v1/sessions/start", "end_session": "/api/report-v1/sessions/end"}.get(name, "/api/report-v1/session-operations")
            response = client.post(path, json=request)
            assert response.status_code == 200, (case["id"], name, response.status_code)
            state = response.json()
            expected_outcome = "ended" if name == "end_session" else "completed"
            if name == "update_report" and case["gold"]["completion"] in {"needs_input", "blocked"}:
                expected_outcome = case["gold"]["completion"]
            assert state["outcome"] == expected_outcome, (case["id"], name, state["outcome"])
            traces.append({"operation": name, "http_status": response.status_code, "state_code": state.get("state_code"), "outcome": state["outcome"]})
            return state

        operation("start_session")
        operation("update_report", record=case["record"])
        after = None
        if case["gold"]["completion"] == "reviewed_draft":
            operation("prepare_summary")
            operation("confirm_summary")
            if case["search"]:
                operation("search_materials", search=case["search"])
                for knowledge_id in case["gold"]["selected_material_ids"]:
                    card = next(c for c in state["snapshot"]["search"]["cards"] if c["knowledge_id"] == knowledge_id)
                    operation("select_material", match_id=card["match_id"], limitation_acknowledged=True)
            operation("build_report_draft")
            operation("acknowledge_draft_review")
        reviewed = state
        if case["gold"]["after_review_edit_invalidates"]:
            changed = dict(case["record"], memo="검토 후 수정한 완전 가상 메모")
            after = operation("update_report", record=changed)
        scored = score_report(case, reviewed, after_edit=after)
        operation("end_session")
    assert adapter.calls == 0
    assert not any(t["operation"] == "request_search_assistance" for t in traces)
    return {**scored, "evidence_kind": "real_asgi_api_synthetic", "title": case["title"],
            "expected_completion": case["gold"]["completion"], "api_operations": traces,
            "inference_calls": adapter.calls, "synthetic_data_only": True}, reviewed


def main():
    files = [OUT / p for p in ("api-results.json", "API_REVIEW.md")]
    if any(p.exists() for p in files):
        raise SystemExit("EXISTING_EVIDENCE_PRESERVED")
    frozen = verify()
    assert frozen["hashes_match"] and frozen["preparation_metadata_valid"]
    cases = load("report-cases.json")
    results, lines = [], ["# 전환 7 — 실제 ASGI API의 가상 보고 12사례 대조", "",
        "R12 원문/정답은 전환 6 파일 그대로 사용했다. 의미 정답의 사람 검토는 여전히 대기다. 새 합격 정답을 제품 출력으로 만들지 않았다.", "",
        "여기서 통과는 고정된 기록·참조·차단·재검토 대조의 일치다. 실제 책임자의 이해도·내용 충분성·현장 적절성 승인이 아니다.", "",
        "제품은 변경하지 않았으며 실제 모델 호출은 0회다. TestClient가 실제 FastAPI 경로를 ASGI 내부 전송으로 실행한 결과이며 Chrome의 실제 HTTP 실행과는 별도다.", ""]
    for case in cases:
        result, response = evaluate(case)
        results.append(result)
        lines += [f"## {case['id']} — {case['title']}", "",
                  f"- 예정 결과: {case['gold']['completion']} / 고정 대조: {'통과' if result['passed'] else '불일치'} ({len(result['checks'])}개)",
                  f"- API 순서: {' → '.join(t['operation'] for t in result['api_operations'])}",
                  "- 실제 추론: 0회 / 사람의 정답·업무 적절성 승인: 대기", ""]
        snapshot = response.get("snapshot")
        if snapshot and "draft" in snapshot:
            lines += ["| 실제 초안 구역 | 기록 참조 | 명시 상태·기본 필드 참조 |", "|---|---|---|"]
            for section in snapshot["draft"]["sections"]:
                lines.append(f"| {section['section_id']} {section['title']} | {', '.join(section['entry_refs']) or '없음'} | {', '.join(section['field_refs']) or '없음'} |")
            lines += ["", "실제 값 전체는 보존된 R12 입력과 API의 record_exact 대조로 연결한다. 화면에서 실제 읽히는 값과 맥락은 Chrome 관찰 자료와 내용 검토 기록을 함께 본다.", ""]
        else:
            lines += [f"실제 업무 상태: `{response.get('state_code')}`. 초안 없이 누락/상충 해결 또는 보류를 유지한다.", ""]
    result = {"version": "report-core-evaluation-v1", "scope": "core_report_no_llm",
        "product_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "gold_source": "tools/report_evaluation_v1/report-cases.json",
        "gold_sha256": hashlib.sha256((ROOT / "tools/report_evaluation_v1/report-cases.json").read_bytes()).hexdigest(),
        "source_human_review": "pending", "expert_acceptance": "not_performed", "actual_user_observation": "not_performed",
        "frozen_preparation_verification": frozen,
        "case_count": len(results), "cases_passed": sum(r["passed"] for r in results),
        "check_count": sum(len(r["checks"]) for r in results), "actual_model_calls": 0,
        "results": results, "software_contract_pass": all(r["passed"] for r in results),
        "operational_acceptance": None, "llm_quality_pass": None}
    OUT.mkdir(parents=True, exist_ok=True)
    files[0].write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    files[1].write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("case_count", "cases_passed", "check_count", "actual_model_calls", "software_contract_pass", "operational_acceptance")}, ensure_ascii=True))
    if not result["software_contract_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
