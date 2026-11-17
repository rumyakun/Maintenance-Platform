"""Materialize authored synthetic gold before any model output.

This module never imports the product, infer(), a runtime, or a model output.
Defaults describe the reviewed contract; per-source overrides are authored here.
Human semantic/diversity review remains pending and is not inferred from tests.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
METADATA_FIELDS = {"observer_role", "equipment_context", "observation_time", "operating_state", "onset_time"}


def write(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def authored_ranges(source):
    # Fixture-authoring convenience only; saved ranges are immutable gold later.
    chunks, offset = [], 0
    for line in source.splitlines(keepends=True):
        while ". " in line:
            end = line.index(". ") + 2
            while end < len(line) and line[end] in " \t":
                end += 1
            if not line[end:].strip():
                break
            chunks.append((offset, offset + end))
            offset += end
            line = line[end:]
        if line:
            chunks.append((offset, offset + len(line)))
            offset += len(line)
    return chunks


def enrich(case):
    ranges = authored_ranges(case["source"])
    case["authorship"] = "agent_authored_synthetic_before_model_output"
    case["human_review"] = "pending"
    case["session_setup"] = "confirmed_synthetic_summary" if case["target"] == "summary_search" else case["target"]
    case["information_responsibility"] = [dict(unit_id=f"{case['id']}-U{i+1:02d}",
        field=f, segment=sid, responsibility="model_selection") for i, (f, sid) in enumerate(case["required"])]
    case["direct_user_confirmation"] = ["safety_concern", "immediate_risk_concern"] + (
        ["observer_role", "equipment_context", "operating_state", "observation_time", "quality", "numeric_context"]
        if case["target"] == "situation_intake" else ["knowledge_category", "query_terms", "current_context_refs"])
    case["not_mentioned_policy"] = "Do not create candidates for fields without source evidence"
    result = []
    for field, sid in case["allowed"]:
        index = int(sid.removeprefix("SEG_"))
        begin, end = ranges[index]
        item = dict(field=field, segment=sid, start=begin, end=end, kind="text",
                    status="needs_context", value_from_source=True, unit=None,
                    quality="unassigned", missing=["user_confirmation" if field in METADATA_FIELDS else "quality"])
        if field == "intent":
            item.update(value_from_source=False, value=None, missing=["user_selected_category"])
        elif field == "search_term":
            terms, cursor = [], begin
            for value in case["terms"][index]:
                start = case["source"].index(value, cursor, end)
                terms.append(dict(value=value, start=start, end=start+len(value)))
                cursor = start + len(value)
            item.update(status="proposed", missing=[], terms=terms, value_from_source=False)
        elif field == "measurement_context":
            item.update(kind="number", status="ambiguous", value_from_source=False,
                        value=None, missing=["measurement_value"])
        item.update(case.get("constraints", {}).get(field, {}))
        if "value" in case.get("constraints", {}).get(field, {}):
            item["value_from_source"] = False
        if item["kind"] in {"unknown", "unavailable"}:
            item.update(status="proposed", value_from_source=False, value=None, missing=[])
        if field == "measurement_context" and item.get("value") is not None:
            item["status"] = "needs_context"
        # Authored meaning expectations, independent of production NONFACT.
        if case["id"] in {"M-008", "M-016"}:
            item.update(kind="text", status="ambiguous", value_from_source=False,
                        value=None, missing=["source_meaning"])
        if case["id"] == "M-002" and sid == "SEG_1":
            item.update(status="ambiguous", value_from_source=False, value=None, missing=["source_meaning"])
        if case["id"] in {"M-005", "M-006", "M-007", "M-020", "P-001"} and item["kind"] == "text":
            if not (case["id"] == "M-007" and field == "equipment_context"):
                item.update(status="ambiguous", value_from_source=False, value=None, missing=["resolution_subject"])
        if case["id"] in {"M-014", "P-004"} and field != "measurement_context":
            item.update(status="ambiguous", value_from_source=False, value=None, missing=["source_contains_emoji"])
        # Multiple-claim ambiguity is computed from the actual selected set in
        # the independent scorer; remove that conditional state from base gold.
        if case["id"] in {"M-013", "M-015"} and field != "measurement_context":
            item["status"] = "needs_context"
        result.append(item)
    case["gold_candidates"] = result
    case["gold_segment_ranges"] = [dict(id=f"SEG_{i}", start=a, end=b) for i, (a, b) in enumerate(ranges)]
    return case


def pilot(cid, target, source, pairs, constraints=None, terms=None):
    case = dict(id=cid, target=target, type="pilot_regression", source=source,
                required=pairs, allowed=pairs, constraints=constraints or {}, forbidden_segments=[])
    if terms is not None:
        case["terms"] = terms
    if target == "situation_intake":
        case["allowed"] = pairs + [["equipment_context", "SEG_0"], ["phenomenon", "SEG_0"]]
        if cid == "P-001":
            case["allowed"].append(["unknown_items", "SEG_0"])
    return enrich(case)


def main():
    for name in ("cases-intake.json", "cases-direct.json", "cases-summary.json"):
        cases = json.loads((ROOT / name).read_text(encoding="utf-8-sig"))
        write(name, [enrich(c) for c in cases])
    ps = [
        pilot("P-001", "situation_intake", "해수 스트레이너 차압은 모릅니다. 경보는 확인할 수 없습니다.",
              [["measurement_context", "SEG_0"], ["alarm_state", "SEG_1"]],
              {"measurement_context": {"kind": "unknown"}, "alarm_state": {"kind": "unavailable"}}),
        pilot("P-002", "situation_intake", "해수 스트레이너 출구 차압계에서 차압 0.7 kPa를 전달받았습니다.",
              [["measurement_context", "SEG_0"]], {"measurement_context": {"kind": "number", "value": 0.7,
               "unit": "kPa", "quality": "received", "missing": ["observed_time"]}}),
        pilot("P-003", "situation_intake", "해수 스트레이너 차압 0.3 bar와 차압 0.8 bar가 기록됐습니다.",
              [["measurement_context", "SEG_0"]], {"measurement_context": {"kind": "number", "value": None,
               "status": "ambiguous", "missing": ["measurement_value"]}}),
        pilot("P-004", "situation_intake", "🙂 해수 스트레이너 입구 온도계에서 온도 27 °C를 직접 확인했습니다.",
              [["measurement_context", "SEG_0"]], {"measurement_context": {"kind": "number", "value": 27,
               "unit": "°C", "quality": "observed", "missing": ["observed_time"]}}),
    ]
    search_sources = [
        ("direct_search", "  해수 스트레이너 압력 참고 문서를 찾고 싶어요.  ", ["스트레이너", "압력"]),
        ("direct_search", "차압이 모름인 해수 스트레이너 관련 자료를 원합니다.", ["차압", "스트레이너"]),
        ("direct_search", "스트레이너 온도 30 °C라는 표현의 자료가 궁금합니다.", ["스트레이너", "온도"]),
        ("direct_search", "스트레이너 경보 기록을 설명한 자료가 있나요?", ["스트레이너", "경보"]),
        ("summary_search", "확정한 정리에 참고할 해수 스트레이너 막힘 자료를 찾습니다.", ["스트레이너", "막힘"]),
        ("summary_search", "정리한 스트레이너 압력과 온도 기록의 참고 자료를 원합니다.", ["스트레이너", "압력", "온도"]),
        ("summary_search", "요약의 스트레이너 진동 설명에 참고할 자료를 찾습니다.", ["스트레이너", "진동"]),
        ("summary_search", "요약을 유지하며 스트레이너 차압과 경보 자료를 읽고 싶습니다.", ["스트레이너", "차압", "경보"]),
    ]
    for index, (target, source, terms) in enumerate(search_sources, 5):
        ps.append(pilot(f"P-{index:03d}", target, source,
                        [["intent", "SEG_0"], ["search_term", "SEG_0"]], terms=[terms]))
    write("pilots.json", ps)
    dataset = json.loads((ROOT / "dataset.json").read_text(encoding="utf-8-sig"))
    dataset.update(version="phase85-gold-v2-preparation", human_review="pending",
                   evaluation_started=False, gold_uses_model_outputs=False,
                   review_policy="No post-output gold, prompt, schema or score changes")
    write("dataset.json", dataset)


if __name__ == "__main__":
    main()
