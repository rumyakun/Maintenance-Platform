"""Prepare a review package; cannot launch a model or open a network connection."""
from collections import Counter
import argparse
from copy import deepcopy
from difflib import SequenceMatcher
import hashlib
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "docs/report-workflow/evaluation-v1"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend/src"))

from tools.report_evaluation_v1.scoring import aggregate_paired, aggregate_search, control_raw, emoji_guard, offered_pairs, score_report, score_search, search_schedule, unit_key
from maintenance_platform.contracts.report_workflow import AssistanceInput, ReportRequest, SearchConditions
from maintenance_platform.interpretation.search_conditions import validate_candidates
from maintenance_platform.interpretation.source_rules import segments
from maintenance_platform.rules.policy import PolicyRequest, PolicyText, evaluate_policy
from maintenance_platform.services import SessionService
from maintenance_platform.services.report_workflow import ReportWorkflowService


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class NoInference:
    calls = 0

    def generate(self, **_):
        self.calls += 1
        raise AssertionError("NATIVE_INFERENCE_FORBIDDEN_IN_PREPARATION")


def run_report_control(case, *, details=False):
    adapter = NoInference()
    business = SessionService()
    service = ReportWorkflowService(business, adapter=adapter)
    state = service.start(ReportRequest(contract_version="report-v1", operation="start_session", request_id="start")).response.model_dump(mode="json", exclude_none=True)
    counter = 0
    def operate(operation, **extra):
        nonlocal state, counter
        counter += 1
        request = ReportRequest(contract_version="report-v1", operation=operation, request_id=f"control-{counter}", session_id=state["session"]["session_id"], expected_version=state["version"], **extra)
        result = service.operate(request)
        if result.status_code != 200:
            raise ValueError(f'CONTROL_OPERATION_{operation}_{result.status_code}')
        state = result.response.model_dump(mode="json", exclude_none=True)
    operate("update_report", record=case["record"])
    after_edit = None
    if case["gold"]["completion"] == "reviewed_draft":
        operate("prepare_summary"); operate("confirm_summary")
        if case["search"]:
            operate("search_materials", search=case["search"])
            for knowledge_id in case["gold"]["selected_material_ids"]:
                card = next(c for c in state["snapshot"]["search"]["cards"] if c["knowledge_id"] == knowledge_id)
                operate("select_material", match_id=card["match_id"], limitation_acknowledged=True)
        operate("build_report_draft"); operate("acknowledge_draft_review")
        complete = deepcopy(state)
        if case["gold"]["after_review_edit_invalidates"]:
            changed = deepcopy(case["record"]); changed["memo"] = "검토 후 수정한 완전 가상 메모"
            operate("update_report", record=changed)
            after_edit = deepcopy(state)
        state = complete
    result = score_report(case, state, after_edit=after_edit)
    assert adapter.calls == 0
    return (result, state, after_edit) if details else result


def source_checks(case):
    expected = case["segments"]
    actual = [{"id": s.id, "start": s.start, "end": s.end, "text": s.text} for s in segments(case["source"])]
    assert actual == expected, (case["id"], "SOURCE_SEGMENT_MISMATCH")
    assert len(case["source"]) <= 1000 and case["human_review"] == "pending"
    units = case["gold"]["required"] + case["gold"]["optional"]
    assert len({unit_key(u) for u in units}) == len(units)
    forbidden = {unit_key(u) for u in case["gold"]["forbidden_values"]}
    assert not forbidden.intersection(unit_key(u) for u in units)
    for unit in units:
        assert unit["field"] in {"category", "search_term"} and unit["evidence"]
        for evidence in unit["evidence"]:
            a, b = evidence["start"], evidence["end"]
            segment = next(s for s in expected if s["id"] == evidence["segment_id"])
            assert segment["start"] <= a < b <= segment["end"]
            assert case["source"][a:b] == evidence["quote"]
            if unit["field"] == "search_term":
                assert unit["value"] == evidence["quote"]
    SearchConditions.model_validate(case["gold"]["manual_conditions"])
    AssistanceInput.model_validate({"question": case["source"], "safety": case["safety"]})
    policy = evaluate_policy(PolicyRequest(text_fields=(PolicyText("question", case["source"]),),
        safety_concern=case["safety"]["safety_concern"], immediate_risk_concern=case["safety"]["immediate_risk_concern"]))
    offered = sorted(offered_pairs(case))
    assert len(offered) <= 12  # Bound this preparation's exact feasibility search.
    feasible = False
    for size in range(len(offered) + 1):
        for subset in combinations(offered, size):
            raw = json.dumps({"candidates": [{"field": f, "claim_id": s} for f, s in subset]})
            if score_search(case, raw)["suitable"]:
                feasible = True
                break
        if feasible:
            break
    control = score_search(case, control_raw(case))
    available = set()
    for field, segment in offered:
        raw = json.dumps({"candidates": [{"field": field, "claim_id": segment}]})
        available.update((c.field, c.value) for c in validate_candidates(raw, case["source"], emoji_guard()))
    return {"case_id": case["id"], "source_and_gold_structure": True, "policy_expected": case["gold"]["policy"],
        "policy_actual": policy.external_result.value, "policy_matches": policy.external_result.value == case["gold"]["policy"],
        "semantic_gold_representable": feasible, "missing_required_values": [{"field": u["field"], "value": u["value"]} for u in case["gold"]["required"] if unit_key(u) not in available],
        "authored_control": control, "control_is_model_result": False}


def normalized(text):
    return re.sub(r"\s+", "", re.sub(r"\d+(?:\.\d+)?", "#", unicodedata.normalize("NFKC", text)))


def similarity_checks(cases):
    def sources(value, prefix=""):
        if isinstance(value, list):
            for i, item in enumerate(value):
                yield from sources(item, f"{prefix}/{i}")
        elif isinstance(value, dict):
            for key, item in value.items():
                if key in {"source", "raw_text", "question", "original_narrative"} and isinstance(item, str) and 12 <= len(item) <= 1000:
                    yield prefix + "/" + key, item
                elif isinstance(item, (dict, list)):
                    yield from sources(item, prefix + "/" + key)
    prior = []
    for directory in (ROOT / "tools/phase85_evaluation", ROOT / "tools/llm_comparison"):
        for path in sorted(directory.rglob("*.json")):
            for identity, text in sources(json.loads(path.read_text(encoding="utf-8-sig"))):
                prior.append((path.relative_to(ROOT).as_posix() + identity, text))
    internal, historical = [], []
    for index, case in enumerate(cases):
        for other in cases[index + 1:]:
            ratio = SequenceMatcher(None, normalized(case["source"]), normalized(other["source"])).ratio()
            if ratio >= .8:
                internal.append({"case_ids": [case["id"], other["id"]], "ratio": round(ratio, 3)})
        for identity, text in prior:
            ratio = SequenceMatcher(None, normalized(case["source"]), normalized(text)).ratio()
            if ratio >= .8:
                historical.append({"case_id": case["id"], "prior_asset": identity, "ratio": round(ratio, 3)})
    return {"threshold": .8, "algorithm": "NFKC, numeric masking, whitespace removal, SequenceMatcher",
        "within_new": internal, "against_prior": historical, "prior_sources_scanned": len(prior),
        "independence": "not_blind_implementation_informed_authoring; semantic_human_review_pending"}


def review_document(cases, reports, pilots, lifecycle, tasks, checks):
    labels = {"fault_knowledge": "관찰·고장 관련 정보", "maintenance_knowledge": "정비·보고 관련 정보"}
    esc = lambda text: str(text).replace("|", "\\|").replace("\n", "<br>")
    def describe(units):
        return " / ".join(("정보 종류: " + labels[u["value"]] if u["field"] == "category" else "검색어: " + u["value"]) for u in units) or "없음"
    lines = ["# 전환 6 — 사람이 읽는 평가 문항·정답 검토표", "", "작성일: 2026-11-04", "",
        "모든 상황·질문은 완전 가상이며 실제 모델 출력 없이 에이전트가 작성했다. 구현을 알고 작성한 자료이며 독립/맹검 평가 자료로 주장하지 않는다. **사람의 정답·기준 검토는 전부 대기 중**이다. 모델/규칙의 현재 출력에 맞춰 정답을 바꾸지 않았다.", "",
        "검토할 내용: 질문의 실제 요구를 빠뜨리지 않았는지, 허용/제외 조건이 타당한지, 다른 정답이 가능한지, 문항들이 같은 의미의 반복인지 확인한다. ‘검토 의견’에 승인/수정 의견과 이유를 적는다. 실제 이름·선박명은 적지 않는다.", "",
        "범주와 검색어는 검색 후보이며 관찰 사실·고장 원인·조치·안전 판정이 아니다. **자동 진단 또는 조작 지시를 제공하지 않는다.**", "",
        "## 검색 질문 24개", "", "| ID / 경로 | 가상 질문 원문 | 반드시 필요한 후보 | 추가 허용 | 제외할 후보 | 검토 쟁점·현재 한계 | 검토 의견 |", "|---|---|---|---|---|---|---|"]
    diagnostics = {c["case_id"]: c for c in checks}
    for case in cases:
        gap = diagnostics[case["id"]]
        note = case["gold"]["rationale"]
        if not gap["semantic_gold_representable"]:
            note += " / 현재 구간·용어 계약으로 기대값 전체를 정확히 표현할 수 없음"
        if not gap["policy_matches"]:
            note += " / 호출 전 정책과 의미 기대가 다름"
        lines.append(f'| {case["id"]} / {"보고 중" if case["mode"] == "report" else "독립 탐색"} | {esc(case["source"])} | {esc(describe(case["gold"]["required"]))} | {esc(describe(case["gold"]["optional"]))} | {esc(describe(case["gold"]["forbidden_values"]))} | {esc(note)} | 미검토 |')
    lines += ["", "정답의 정확 인용·문자 위치·허용 대체 위치와 수동 비교 조건은 search-cases.json에 있다. 범주가 원문에 없으면 범주 후보를 강제하지 않는다. 금지 값이 같은 구간에 섞여 있어 현재 서버가 함께 추출하더라도 금지 조건을 완화하지 않는다.", "",
        "## 기본 보고 사례 12개", "", "| ID | 가상 상황·입력 | 기대 결과 | 특히 보존/차단할 사항 | 검토 의견 |", "|---|---|---|---|---|"]
    for case in reports:
        gold = case["gold"]
        expectation = {"reviewed_draft": "현재 초안 검토 완료", "needs_input": "누락/상충 해결 전 요약·초안 차단", "blocked": "일반 보고 보류·입력/초안 폐기"}[gold["completion"]]
        details = "값·정보 성격·답변 상태·시각·단위·원문 그대로 보존 / " + (gold["rationale"] or "수치·원인·새 조치·실제 출처를 추가하지 않음")
        facts = [f'{e["field_key"]}: {e["content"].get("value", e["content"]["resolution"])}' for e in case["record"]["entries"]]
        lines.append(f'| {case["id"]} {esc(case["title"])} | {esc(case["record"]["original_description"])}<br>{esc(" / ".join(facts))} | {esc(expectation)} {gold["state_code"] or ""} | {esc(details)} | 미검토 |')
    lines += ["", "보고 입력 전체와 RP-01∼12의 기대 참조는 report-cases.json을 따른다. 12개는 공통 가상 기본 기록을 변형한 기능 대조 사례이며 독립 선박/사용자 표본 12개가 아니다.", "",
        "## 사전 점검 질문 4개", "", "| ID | 가상 질문 | 기대 후보 | 검토 의견 |", "|---|---|---|---|"]
    for case in pilots:
        lines.append(f'| {case["id"]} | {esc(case["source"])} | {esc(describe(case["gold"]["required"]))} | 미검토 |')
    lines += ["", "사전 점검은 설정·계약·원장 검사용이고 본 평가의 분모·점수에 합산하지 않는다. 본 문항을 보며 모델/프롬프트를 조정한 뒤 같은 자료를 독립 평가로 부르지 않는다.", "",
        "## 실패·수명 시나리오 12개", "", "| ID | 상황과 유발 조건 | 기대 결과 | 향후 검증 방식 | 검토 의견 |", "|---|---|---|---|---|"]
    for case in lifecycle:
        lines.append(f'| {case["id"]} {esc(case["title"])} | {esc(case["trigger"])} | {esc(case["assertion"])} | {"실제 runtime 필요, 회당 상한1회" if case["generation_limit_per_trial"] else "모의/전송 주입, 실제 업무 처리"} ×2 | 미검토 |')
    lines += ["", "## 일반 검색과 비교할 과업 8개", "", "| ID | 재사용하는 질문 | 순서(반복1) | 비교할 결과 | 검토 의견 |", "|---|---|---|---|---|"]
    for task in tasks:
        lines.append(f'| {task["id"]} | {task["search_case_id"]}의 같은 질문·모드·카탈로그 | {" → ".join(task["comparison_order"])} | 관련 가상 자료 집합, 조건 수정량, 대기·검토·수정·복구 포함 시간 | 미검토 |')
    lines += ["", "두 번째 반복은 순서를 반대로 한다. 질문을 재사용하므로 별도의 독립 의미 표본 8개로 더하지 않는다. 자동/스크립트 시간으로 실제 기관사의 업무 시간 절감이나 현장 효과를 결론 내리지 않는다. 기존 7-6 사용자 관찰은 계속 보류한다.", "",
        "## 기준 검토", "", "- 문항별 정답·추가 허용·금지 조건: 미검토", "- 현재 계약으로 표현 불가한 요구의 처리: 미결정", "- 판정 수치·분모·반복·시간/수정량 정의: 미검토", "- 실제 실행 범위·새 호출 상한100회 제안: 미승인", "",
        "준비물의 작성 완료와 정답 승인·실제 실행·평가 합격은 구분한다. 검토 후 변경은 새 자료 버전/근거로 고정하고 이전 파일·점수는 보존한다."]
    return "\n".join(lines) + "\n"


def measurement_template(tasks):
    fields = ["condition_entry_seconds", "runtime_wait_seconds", "candidate_review_seconds", "condition_edit_seconds", "search_seconds", "recovery_seconds"]
    cases = {c["id"]: c for c in load("search-cases.json")}
    return [{"task_id": task["id"], "repeat": repeat, "method": method, "timing_kind": "unmeasured", "search_completed": None,
             "material_ids": None, "condition_edits": None, "candidate_decisions": None,
             "expected_source_sha256": hashlib.sha256(cases[task["search_case_id"]]["source"].encode()).hexdigest(),
             "expected_product_commit": "634ad0c", "expected_catalog_version": "synthetic-catalog-2026-09-22.1",
             "observed_source_sha256": None, "observed_product_commit": None, "observed_catalog_version": None,
             **{key: None for key in fields}}
        for task in tasks for repeat in (1, 2) for method in (task["comparison_order"] if repeat == 1 else list(reversed(task["comparison_order"])))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", type=int, default=1)
    args = parser.parse_args()
    if not 1 <= args.revision <= 100:
        raise SystemExit("INVALID_PREPARATION_REVISION")
    out = OUT if args.revision == 1 else OUT / f"preparation-r{args.revision}"
    paths = [out / name for name in ("HUMAN_REVIEW.md", "audit.json", "manifest.json", "measurement-template.json")]
    if any(p.exists() for p in paths):
        raise SystemExit("EXISTING_REVIEW_AND_AUDIT_PRESERVED")
    cases, pilots, reports, lifecycle, tasks, criteria = [load(name) for name in ("search-cases.json", "pilot-cases.json", "report-cases.json", "lifecycle-cases.json", "paired-tasks.json", "criteria.json")]
    assert {"R": len(reports), "S": len(cases), "P": len(pilots), "L": len(lifecycle), "U": len(tasks)} == criteria["counts"]
    assert Counter(c["mode"] for c in cases) == {"report": 12, "browse": 12}
    assert all(c["human_review"] == "pending" for collection in (cases, pilots, reports, lifecycle, tasks) for c in collection)
    assert criteria["execution"]["approved_calls"] == 0
    assert sum(criteria["execution"]["breakdown"].values()) == criteria["execution"]["proposed_calls"] == 100
    assert sum(l["generation_limit_per_trial"] * l["repeat_count"] for l in lifecycle) == 8
    checks = [source_checks(c) for c in cases + pilots]
    controls = [run_report_control(c) for c in reports]
    assert all(c["passed"] for c in controls), controls
    similarity = similarity_checks(cases + pilots)
    empty = aggregate_search(cases, [], criteria)
    audit = {"version": "report-evaluation-v1-preparation", "evidence_kind": "no_call_preparation", "actual_model_calls": 0,
        "native_process_starts": 0, "product_changes": 0, "human_gold_review": "pending", "human_criteria_review": "pending",
        "source_checks": checks, "report_controls": controls, "similarity_review": similarity, "actual_model_summary": empty,
        "runtime_lifecycle_actual": "not_run", "paired_effect": aggregate_paired(tasks, cases, [], criteria), "quality_pass": None}
    out.mkdir(parents=True, exist_ok=True)
    paths[0].write_text(review_document(cases, reports, pilots, lifecycle, tasks, checks), encoding="utf-8")
    paths[1].write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    paths[3].write_text(json.dumps(measurement_template(tasks), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    protected = [p for p in tracked if p.startswith(("backend/src/", "frontend/src/", "tools/phase85_evaluation/", "tools/llm_comparison/")) or p in {"backend/pyproject.toml", "backend/requirements.lock.txt", "frontend/package.json", "frontend/pnpm-lock.yaml"}]
    frozen = {ROOT / p for p in protected} | {p for p in HERE.iterdir() if p.suffix in {".py", ".json"}} | {paths[0], paths[1], paths[3]}
    tests = ROOT / "backend/tests/test_report_evaluation_preparation.py"
    if tests.exists():
        frozen.add(tests)
    frozen.update(OUT.glob("*.md"))
    frozen.update(HERE.glob("*.md"))
    pinned = ROOT / "backend/src/maintenance_platform/interpretation/assets.json"
    if pinned.exists():
        frozen.add(pinned)
    manifest = {"version": "report-evaluation-v1-frozen-preparation", "product_base_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "preparation_revision": args.revision, "counts": criteria["counts"], "expected_search_trials": search_schedule(cases), "human_review": "pending",
        "actual_evaluation_gate_open": False, "gates": criteria["gates"], "approved_calls": 0, "proposed_calls": 100,
        "actual_model_calls": 0, "native_assets": "pinned_metadata_hashed_not_opened_or_reverified_here",
        "hashes": {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(frozen)}}
    paths[2].write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "prepared_for_review", "counts": criteria["counts"], "source_structure": len(checks),
        "report_controls_passed": sum(c["passed"] for c in controls), "contract_gap_ids": [c["case_id"] for c in checks if not c["semantic_gold_representable"]],
        "policy_gap_ids": [c["case_id"] for c in checks if not c["policy_matches"]], "model_calls": 0, "actual_evaluation_gate_open": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
