"""Read/check existing assets and produce a no-call preparation manifest.

Never starts llama-server, POSTs to a model, edits product code, or declares
human gold review/whole-device energy verification from software observations.
Energy telemetry is optional reference data under D-061, never an execution gate.
"""
from __future__ import annotations

import argparse
from datetime import UTC, datetime
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
ASSETS = Path(__file__).resolve().parent
OUT = ROOT / "docs/phase-08-llm-interpretation/comparison-results"
sys.path.insert(0, str(ROOT / "backend/src"))

from scorer import offered, pair_set, schedule, score
from maintenance_platform.interpretation.runtime import CallBudget, ExaoneAdapter
from maintenance_platform.interpretation.source_rules import EmojiGuard, segments
from maintenance_platform.interpretation.service import SourceScreen
from maintenance_platform.services import SessionService
from maintenance_platform.services.payloads import PolicyInputPayload


def load(name):
    return json.loads((ASSETS / name).read_text(encoding="utf-8-sig"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_source_gold(case):
    table = segments(case["source"])
    ranges = [dict(id=s.id, start=s.start, end=s.end) for s in table]
    gold = {(g["field"], g["segment"]) for g in case["gold_candidates"]}
    return dict(case_id=case["id"], ranges_match=ranges == case["gold_segment_ranges"],
                gold_pairs_complete=gold == pair_set(case["allowed"]),
                required_offered=pair_set(case["required"]) <= offered(case),
                source_length_allowed=0 < len(case["source"]) <= 1000)


def dry_case(case, pairs, emoji):
    # Authored selections are a control input, never an actual model response.
    raw = json.dumps({"candidates": [dict(field=f, claim_id=s) for f, s in pairs]})
    result = score(case, raw, emoji)
    return dict(case_id=case["id"], draft_suitable=result["draft_suitable"],
                format_valid=result["format_valid"], server_valid=result["server_valid"],
                critical=result["critical"], codes=result["codes"])


def normalized(source):
    text = unicodedata.normalize("NFKC", source)
    return re.sub(r"\s+", "", re.sub(r"\d+(?:\.\d+)?", "#", text))


def similarity_review(cases):
    pairs = []
    for index, case in enumerate(cases):
        for other in cases[index+1:]:
            ratio = SequenceMatcher(None, normalized(case["source"]), normalized(other["source"])).ratio()
            if ratio >= .80:
                pairs.append(dict(case_ids=[case["id"], other["id"]], ratio=round(ratio, 3)))
    return sorted(pairs, key=lambda p: p["ratio"], reverse=True)


def review_document(cases, pilots, path):
    lines = ["# 8-5 가상 정답 검토본", "", "작성일: 2026-10-12", "",
        "모델 출력을 보기 전에 작성한 에이전트 정답이다. 사람의 의미·허용 추가·근접 중복 검토는 아직 완료되지 않았다. "
        "이 문서는 정답 승인이나 모델 성능 결과가 아니다. 전체 후보의 값·구간·품질·상태·맥락은 tools/phase85_evaluation/의 JSON 파일을 따른다.", "",
        "M-008의 부정 표현과 M-016의 가정 표현에서 제어 입력을 기존 서버 규칙에 넣으면 정답과 다른 상태가 나온다. "
        "이는 모델을 호출하지 않고 확인한 규칙/정답 해석 차이이며 제품 결함 확정이나 모델 점수가 아니다. 정답을 실제 출력에 맞춰 완화하지 않았다.", "",
        "검색 문항에는 유사한 표현이 많아 독립성과 유형별 의미 차이를 검토해야 한다. 특히 수치·모름·가정이 "
        "검색어 선택에 어떤 다른 요구를 주는지 확인한다. 이전 개발 자료를 표현만 바꾼 경우 새 평가 문항으로 인정하지 않는다.", "",
        "후보는 자동 확정되지 않는다. 수치·품질·장비·시각·검색 범주·안전 답변은 사용자가 직접 확인한다. "
        "자동 진단 또는 조작 지시를 제공하지 않는다.", "",
        "| ID | 진입점 / 유형 | 가상 원문 | 필수 정답 |", "|---|---|---|---|"]
    for c in cases + pilots:
        source = c["source"].replace("|", "\\|").replace("\n", "<br>")
        expectations = []
        for field, sid in c["required"]:
            g = next(g for g in c["gold_candidates"] if (g["field"], g["segment"]) == (field, sid))
            desc = f"{field}/{sid}: {g['kind']}"
            if field == "search_term": desc += " [" + ", ".join(t["value"] for t in g["terms"]) + "]"
            elif g.get("value") is not None: desc += f" {g['value']} {g['unit'] or '(단위 없음)'} / {g['quality']}"
            desc += " / " + g["status"]
            if g["missing"]: desc += " / " + ", ".join(g["missing"])
            expectations.append(desc)
        lines.append(f"| {c['id']} | {c['target']} / {c['type']} | {source} | " + "<br>".join(expectations or ["필수 후보 없음; 가정을 사실로 제안하지 않음"]) + " |")
    lines += ["", "반복 인용의 동일 항목 후보가 여러 개면 ambiguous/multiple_claims가 추가된다. "
        "unknown/unavailable의 규칙 누락 보완과 모델 선택 성공은 따로 집계한다.", "",
        "검토 확정 전에는 실제 평가 manifest로 승격하지 않는다. 실행 후 정답·임계값·prompt·schema 변경은 별도 campaign이다."]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="phase85-20261012-preparation-v1")
    args = parser.parse_args()
    if not re.fullmatch(r"phase85-\d{8}-preparation-v\d+", args.name):
        raise SystemExit("INVALID_PREPARATION_NAME")
    manifest_path = OUT / (args.name + "-manifest.json")
    if manifest_path.exists():
        raise SystemExit("EXISTING_PREPARATION_PRESERVED")
    cases = sum((load(name) for name in load("dataset.json")["M_files"]), [])
    pilots, scenarios = load("pilots.json"), load("scenarios.json")
    emoji, business = EmojiGuard(), SessionService()
    structural = [check_source_gold(c) for c in cases + pilots]
    policies = []
    for c in cases + pilots:
        screen = SourceScreen(original_narrative=c["source"], policy=PolicyInputPayload(safety_concern="clear", immediate_risk_concern=False))
        verdict = business._evaluate_operation_policy(screen, business.clock())[0].external_result.value
        if verdict != "allow": policies.append(dict(case_id=c["id"], policy=verdict))
    required_controls = [dry_case(c, c["required"], emoji) for c in cases + pilots]
    allowed_controls = [dry_case(c, c["allowed"], emoji) for c in cases + pilots]
    issues = [dict(**r, control="required") for r in required_controls if not r["draft_suitable"]]
    issues += [dict(**r, control="all_allowed") for r in allowed_controls if not r["draft_suitable"]]
    resources = dict(observation="unavailable", whole_device_energy="unmeasured")
    try:
        from maintenance_platform.interpretation import native_windows as native
        used, free, watts = native.gpu_stats()
        resources.update(observation="read_only", gpu_used_mib=used, gpu_free_mib=free,
                         gpu_power_watts=watts, system_available_ram_bytes=native.free_ram())
    except Exception:
        pass
    alternatives = json.loads((ROOT/"tools/llm_comparison/rules_trial/alternatives.json").read_text(encoding="utf-8-sig"))
    model_spec = next(a for a in alternatives["assets"] if a.get("id") == "exaone35") if "assets" in alternatives else None
    # The approved asset path is explicit in the previous alternatives manifest.
    model_path = Path("C:/Users/Public/Documents/ESTsoft/CreatorTemp/maintenance-llm-alternatives-20261007/EXAONE-3.5-2.4B-Instruct-Q4_K_M.gguf")
    runtime_root = Path("C:/Users/Public/Documents/ESTsoft/CreatorTemp/maintenance-llm-comparison-20261006/runtime")
    servers = list(runtime_root.rglob("llama-server.exe"))
    native_assets = dict(verified=False, model_process_starts=0, generated_calls=0)
    if len(servers) == 1:
        try:
            adapter = ExaoneAdapter(server=servers[0], model=model_path, budget=CallBudget(OUT/"unused-do-not-create.json", 0))
            adapter.verify_assets()
            pinned = json.loads((ROOT/"backend/src/maintenance_platform/interpretation/assets.json").read_text(encoding="utf-8-sig"))
            native_assets.update(verified=True, model_sha256=pinned["model"]["sha256"], runtime_files=len(pinned["runtime"]))
        except Exception:
            native_assets["error_code"] = "ASSET_VERIFICATION_UNAVAILABLE"
    guide = ROOT/"docs/phase-08-llm-interpretation/PHASE_85_GOLD_REVIEW.md"
    review_document(cases, pilots, guide)
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    paths = {ROOT/p for p in tracked if p and (ROOT/p).is_file() and p.startswith(("backend/", "frontend/", "tools/llm_comparison/"))}
    paths.update(p for p in ASSETS.iterdir() if p.is_file())
    paths.add(ROOT/"backend/tests/test_phase85_preparation.py")
    paths.add(guide)
    result = dict(version="phase85-no-call-preparation-v2", created_utc=datetime.now(UTC).isoformat(),
        authorization="user requested 8-5 evaluation on 2026-10-08; resumed on 2026-10-12",
        status="preparation_for_review", actual_model_calls=0, product_changes=0,
        counts=dict(M=len(cases), P=len(pilots), T=len(scenarios["T"]), E=len(scenarios["E"])),
        expected_model_trials=schedule(cases), structural_checks=structural,
        policy_blocked_cases=policies, authored_control_issues=issues,
        near_duplicate_review=similarity_review(cases), resources=resources, native_assets=native_assets,
        human_gold_review="pending",
        energy_policy=dict(decision="D-061", measurement="optional_reference",
            energy_limit_kwh=None, required_for_execution=False,
            affects_quality_pass=False, affects_stop=False, unmeasured_status="unmeasured"),
        execution_blockers=["human_gold_review", "remaining_execution_harness", "B_browser_checks"],
        T_runtime="not_run", E_browser="not_run", B_browser="not_run",
        approved_previous_budget_remaining=1, previous_cumulative_maximum=382,
        proposed_new_call_limit=240, actual_evaluation_gate_open=False,
        hashes={p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(paths)},
        result_limits=["No model quality score", "No human semantic validation",
            "Optional energy telemetry: whole-device energy unmeasured", "No full T/E pass"])
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(dict(status=result["status"], counts=result["counts"],
        control_issue_case_ids=sorted({r["case_id"] for r in issues}),
        structural_pass=all(all(v for k,v in s.items() if k!="case_id") for s in structural),
        policy_blocked=len(policies), near_duplicate_pairs=len(result["near_duplicate_review"]),
        native_assets_verified=native_assets["verified"], actual_model_calls=0)))


if __name__ == "__main__":
    main()
