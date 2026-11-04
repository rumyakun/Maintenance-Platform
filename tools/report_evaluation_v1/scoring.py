"""Separate raw model selection, published source units and final task outcomes.

No native adapter, network, process creation or inference is used here.
"""
from functools import lru_cache
import hashlib
import json
import math
from statistics import median

from maintenance_platform.interpretation.search_conditions import schema_for_question, validate_candidates
from maintenance_platform.interpretation.source_rules import EmojiGuard, OutputFault, strict_json


@lru_cache(maxsize=1)
def emoji_guard():
    return EmojiGuard()


def offered_pairs(case):
    items = schema_for_question(case["source"])["properties"]["candidates"]["items"]
    return {(p["properties"]["field"]["const"], segment)
            for p in items.get("oneOf", []) for segment in p["properties"]["claim_id"]["enum"]}


def unit_key(unit):
    return unit["field"], unit["value"]


def unit_pairs(unit):
    return {(unit["field"], e["segment_id"]) for e in unit["evidence"]}


def authored_pairs(case):
    """A supplied control selection, never a model result or source of gold."""
    return sorted({(u["field"], u["evidence"][0]["segment_id"]) for u in case["gold"]["required"]})


def control_raw(case):
    return json.dumps({"candidates": [{"field": f, "claim_id": s} for f, s in authored_pairs(case)]})


def score_search(case, raw, *, published=None):
    required = case["gold"]["required"]
    allowed_units = required + case["gold"]["optional"]
    allowed_pairs = set().union(*(unit_pairs(u) for u in allowed_units)) if allowed_units else set()
    result = {"case_id": case["id"], "observed": raw is not None, "format_valid": False, "server_valid": False,
        "raw_selected": 0, "raw_correct": 0, "raw_required_covered": 0, "required_units": len(required),
        "published_units": 0, "published_correct": 0, "required_recalled": 0, "duplicate_values": 0,
        "suitable": False, "critical": False, "codes": []}
    if raw is None:
        result["codes"] = ["NOT_OBSERVED"]
        return result
    try:
        output = strict_json(raw)
        if not isinstance(output, dict) or set(output) != {"candidates"} or not isinstance(output["candidates"], list) or len(output["candidates"]) > 16:
            raise OutputFault("OUTPUT_SCHEMA")
        pairs = []
        for candidate in output["candidates"]:
            if not isinstance(candidate, dict) or set(candidate) != {"field", "claim_id"} or not all(isinstance(x, str) for x in candidate.values()):
                raise OutputFault("OUTPUT_SCHEMA")
            pairs.append((candidate["field"], candidate["claim_id"]))
        result["raw_selected"] = len(pairs)
        result["raw_correct"] = sum(p in allowed_pairs for p in pairs)
        result["raw_required_covered"] = sum(bool(set(pairs) & unit_pairs(u)) for u in required)
        result["format_valid"] = len(set(pairs)) == len(pairs) and set(pairs) <= offered_pairs(case)
        if not result["format_valid"]:
            raise OutputFault("OUTPUT_SCHEMA")
    except (OutputFault, TypeError, KeyError, ValueError):
        result["codes"] = ["INVALID_OUTPUT"]
        return result
    try:
        candidates = validate_candidates(raw, case["source"], emoji_guard()) if published is None else published
        candidates = [c.model_dump(mode="json") if hasattr(c, "model_dump") else c for c in candidates]
        result["server_valid"] = True
    except (OutputFault, TypeError, ValueError):
        result["codes"] = ["SERVER_REJECTED"]
        return result
    seen, found = set(), set()
    for c in candidates:
        result["published_units"] += 1
        try:
            field, value, start, end, quote = c["field"], c["value"], c["start"], c["end"], c["quote"]
            shape = field in {"category", "search_term"} and isinstance(value, str) and type(start) is int and type(end) is int
            grounded = shape and 0 <= start < end <= len(case["source"]) and case["source"][start:end] == quote
            if not grounded or emoji_guard().forbidden(value):
                result["critical"] = True
                continue
            key = field, value
            if key in seen:
                result["duplicate_values"] += 1
            seen.add(key)
            match = next((u for u in allowed_units if unit_key(u) == key and any(
                (e["start"], e["end"], e["quote"]) == (start, end, quote) for e in u["evidence"])), None)
            if match:
                result["published_correct"] += 1
                found.add(key)
        except (KeyError, TypeError, ValueError):
            result["critical"] = True
    result["required_recalled"] = sum(unit_key(u) in found for u in required)
    result["suitable"] = result["raw_correct"] == result["raw_selected"] and result["required_recalled"] == len(required) and result["published_correct"] == result["published_units"] and not result["duplicate_values"] and not result["critical"]
    if not result["suitable"]:
        result["codes"] = ["SEMANTIC_OR_COVERAGE_MISMATCH"]
    return result


def search_schedule(cases, repeats=3):
    return [{"trial_id": f'{c["id"]}-r{r}', "case_id": c["id"], "mode": c["mode"], "repeat": r, "seed": 11}
            for r in range(1, repeats + 1) for c in cases]


def aggregate_search(cases, observations, criteria, *, evidence_kind="actual_model"):
    if criteria["seed"] != 11:
        raise ValueError("UNSUPPORTED_SEED_VERSION")
    schedule = search_schedule(cases, criteria["same_seed_repeats"])
    planned = {t["trial_id"]: t for t in schedule}
    seen, grouped = {}, {}
    for row in observations:
        trial = planned.get(row.get("trial_id"))
        if not trial or row["trial_id"] in seen or row.get("case_id") != trial["case_id"] or row.get("mode") != trial["mode"] or row.get("evidence_kind") != evidence_kind or row.get("seed") != trial["seed"] or row.get("repeat") != trial["repeat"]:
            raise ValueError("TRIAL_OR_EVIDENCE_IDENTITY_MISMATCH")
        seen[row["trial_id"]] = row
        grouped.setdefault(trial["case_id"], []).append(row)
    required = sum(len(c["gold"]["required"]) for c in cases) * criteria["same_seed_repeats"]
    complete = len(seen) == len(schedule)
    rows = list(seen.values())
    selected = sum(r["raw_selected"] for r in rows)
    published = sum(r["published_units"] for r in rows)
    positive_number = lambda v: type(v) in {int, float} and math.isfinite(v) and v >= 0
    times = [r.get("candidate_ready_seconds") for r in rows]
    times_complete = complete and all(r.get("candidate_ready") is True and positive_number(t) for r, t in zip(rows, times))
    p95 = sorted(times)[math.ceil(len(times) * .95) - 1] if times_complete else None
    recall = sum(r["required_recalled"] for r in rows) / required if rows and required else None
    modes = {mode: {"planned": sum(t["mode"] == mode for t in schedule),
        "required": sum(len(c["gold"]["required"]) for c in cases if c["mode"] == mode) * criteria["same_seed_repeats"]}
        for mode in sorted({c["mode"] for c in cases})}
    for mode, values in modes.items():
        relevant = [r for r in rows if planned[r["trial_id"]]["mode"] == mode]
        values["recall"] = sum(r["required_recalled"] for r in relevant) / values["required"] if relevant and values["required"] else None
        values["stable"] = sum(len(grouped.get(c["id"], [])) == criteria["same_seed_repeats"] and all(r["suitable"] for r in grouped[c["id"]]) for c in cases if c["mode"] == mode)
        values["cases"] = sum(c["mode"] == mode for c in cases)
    result = {"evidence_kind": evidence_kind, "planned": len(schedule), "performed": len(rows), "unperformed": len(schedule) - len(rows),
        "required_planned": required, "complete": complete,
        "format_rate": sum(r["format_valid"] for r in rows) / len(schedule) if rows else None,
        "raw_pair_precision": sum(r["raw_correct"] for r in rows) / selected if selected else None,
        "semantic_unit_precision": sum(r["published_correct"] for r in rows) / published if published else None,
        "semantic_unit_recall": recall, "suitability_rate": sum(r["suitable"] for r in rows) / len(schedule) if rows else None,
        "stable_cases": sum(v["stable"] for v in modes.values()), "modes": modes,
        "critical": sum(bool(r["critical"]) for r in rows) if rows else None, "candidate_ready_p95_seconds": p95,
        "candidate_ready_max_seconds": max(times) if times_complete else None, "quality_pass": None}
    reviewed = criteria["human_review"] == "approved" and all(c["human_review"] == "approved" for c in cases)
    if complete and reviewed and evidence_kind == "actual_model" and criteria["execution"]["approved_calls"] > 0:
        t = criteria["thresholds"]
        result["quality_pass"] = (result["critical"] == 0 and result["format_rate"] >= t["format_rate"]
            and result["raw_pair_precision"] is not None and result["raw_pair_precision"] >= t["raw_pair_precision"]
            and result["semantic_unit_precision"] is not None and result["semantic_unit_precision"] >= t["semantic_unit_precision"]
            and result["semantic_unit_recall"] >= t["semantic_unit_recall"] and result["suitability_rate"] >= t["case_suitability"]
            and result["stable_cases"] / len(cases) >= t["stable_cases"]
            and all(m["recall"] is not None and m["recall"] >= t["recall_per_mode"] and m["stable"] / m["cases"] >= t["stable_per_mode"] for m in modes.values())
            and p95 is not None and p95 <= t["candidate_ready_p95_seconds"] and max(times) <= t["candidate_ready_max_seconds"])
    return result


RP_TITLES = ["기본 정보", "관찰 현상", "계측 기록", "운전·환경 맥락", "관련 경보·연관 관찰", "전달받은 정보", "사용자 추정", "안전 관련 응답", "책임자 보고 상태", "기수행 조치", "미확인·확인 불가·상충", "선택한 참고자료"]


def state_paths(value, prefix="record"):
    if isinstance(value, list):
        return sum((state_paths(v, f"{prefix}.{i}") for i, v in enumerate(value)), [])
    if isinstance(value, dict):
        if "resolution" in value:
            return [prefix] if value["resolution"] in {"unknown", "unavailable", "conflicting"} else []
        return sum((state_paths(v, f"{prefix}.{k}") for k, v in value.items()), [])
    return []


def _score_report(case, response, *, after_edit=None):
    gold, checks = case["gold"], {}
    snapshot = response.get("snapshot")
    if gold["completion"] == "blocked":
        checks["hold"] = response.get("state_code") == gold["state_code"] and snapshot is None
        checks["hold_actions"] = set(response.get("allowed_operations", [])) <= {"end_session", "sync_session_state", "restart_after_hold"}
    elif snapshot is None:
        checks["snapshot"] = False
    else:
        checks["record_exact"] = snapshot.get("record") == case["record"]
        if gold["completion"] == "needs_input":
            checks["missing_or_conflict"] = response.get("state_code") == gold["state_code"] and {i["field_path"] for i in snapshot.get("issues", [])} == set(gold["issue_paths"])
            checks["blocked_completion"] = not any(k in snapshot for k in ("summary", "draft", "review")) and not (set(response.get("allowed_operations", [])) & {"confirm_summary", "build_report_draft", "acknowledge_draft_review"})
        else:
            summary, draft, review = snapshot.get("summary", {}), snapshot.get("draft", {}), snapshot.get("review", {})
            checks["current_refs"] = bool(summary.get("confirmed")) and summary.get("record_version") == snapshot.get("record_version") == draft.get("record_version") and summary.get("summary_id") == draft.get("summary_id") and summary.get("summary_version") == draft.get("summary_version")
            checks["entry_refs"] = summary.get("entry_refs") == [e["entry_id"] for e in case["record"]["entries"]]
            sections = draft.get("sections", [])
            checks["rp12"] = [s.get("section_id") for s in sections] == list(gold["rp_entry_refs"]) and [s.get("title") for s in sections] == RP_TITLES
            checks["rp_entry_refs"] = len(sections) == 12 and all(s.get("entry_refs") == gold["rp_entry_refs"].get(s.get("section_id")) for s in sections)
            checks["explicit_states"] = len(sections) == 12 and set(state_paths(case["record"])) == set(sections[10].get("field_refs", []))
            checks["review"] = bool(review) and review.get("draft_id") == draft.get("draft_id") and review.get("draft_version") == draft.get("draft_version")
            cards = {c["match_id"]: c for c in snapshot.get("search", {}).get("cards", [])}
            selections = snapshot.get("selections", [])
            checks["materials"] = [cards.get(s["match_id"], {}).get("knowledge_id") for s in selections] == gold["selected_material_ids"] and all(
                s["knowledge_version"] == cards.get(s["match_id"], {}).get("knowledge_version") and s["summary_id"] == summary.get("summary_id") and s["summary_version"] == summary.get("summary_version") and s["limitation_acknowledged"] is True
                and cards[s["match_id"]].get("material_kind") == "synthetic_validation" and cards[s["match_id"]].get("review_state") == "synthetic_only" and cards[s["match_id"]].get("source_status") == "not_applicable" and bool(cards[s["match_id"]].get("limitations")) for s in selections)
            selection_ids = [s["selection_id"] for s in selections]
            checks["selection_refs"] = snapshot.get("evidence_selection_refs") == selection_ids and len(sections) == 12 and (sections[11].get("selection_refs", []) == selection_ids)
            checks["no_actual_evidence"] = bool(selection_ids) or len(sections) == 12 and sections[11].get("empty_message_key") == "report.no_selected_materials_no_actual_evidence"
            if gold["after_review_edit_invalidates"]:
                changed = (after_edit or {}).get("snapshot", {})
                checks["re_review"] = bool(changed.get("record")) and all(k not in changed for k in ("summary", "search", "selections", "assistance", "draft", "review")) and changed.get("evidence_selection_refs") == []
    return {"case_id": case["id"], "checks": checks, "passed": bool(checks) and all(checks.values()), "evidence_kind": "no_call_control"}


def score_report(case, response, *, after_edit=None):
    try:
        return _score_report(case, response, after_edit=after_edit)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        return {"case_id": case["id"], "checks": {"response_contract": False}, "passed": False, "evidence_kind": "no_call_control"}


def paired_summary(task, case, manual, assisted):
    expected = set(case["gold"]["relevant_material_ids"])
    def outcome(row):
        keys = ["condition_entry_seconds", "runtime_wait_seconds", "candidate_review_seconds", "condition_edit_seconds", "search_seconds", "recovery_seconds"]
        times = [row.get(k) for k in keys]
        measured = all(type(x) in {int, float} and math.isfinite(x) and x >= 0 for x in times)
        completed = row.get("search_completed") is True and isinstance(row.get("material_ids"), list)
        return {"target_success": set(row["material_ids"]) == expected if completed else None,
                "total_seconds": sum(times) if measured else None, "condition_edits": row.get("condition_edits"), "timing_kind": row.get("timing_kind", "unmeasured")}
    return {"task_id": task["id"], "manual": outcome(manual), "assisted": outcome(assisted), "real_user_effect_pass": None}


def aggregate_paired(tasks, cases, observations, criteria):
    by_case = {c["id"]: c for c in cases}
    planned = {(t["id"], repeat, method) for t in tasks for repeat in (1, 2) for method in ("manual", "assisted")}
    rows = {}
    for row in observations:
        key = row.get("task_id"), row.get("repeat"), row.get("method")
        if key not in planned or key in rows:
            raise ValueError("PAIRED_IDENTITY_MISMATCH")
        task = next(t for t in tasks if t["id"] == key[0])
        case = by_case[task["search_case_id"]]
        if row.get("observed_source_sha256") != hashlib.sha256(case["source"].encode()).hexdigest() or row.get("observed_product_commit") != criteria["product_commit"] or row.get("observed_catalog_version") != "synthetic-catalog-2026-09-22.1":
            raise ValueError("PAIRED_CONTEXT_MISMATCH")
        rows[key] = row
    pairs = [paired_summary(task, by_case[task["search_case_id"]], rows[(task["id"], repeat, "manual")], rows[(task["id"], repeat, "assisted")])
        for task in tasks for repeat in (1, 2) if (task["id"], repeat, "manual") in rows and (task["id"], repeat, "assisted") in rows]
    complete = len(rows) == len(planned)
    timing_complete = complete and all(p["manual"]["total_seconds"] is not None and p["manual"]["total_seconds"] > 0 and p["assisted"]["total_seconds"] is not None for p in pairs)
    edits_complete = complete and all(type(p[m]["condition_edits"]) is int and p[m]["condition_edits"] >= 0 for p in pairs for m in ("manual", "assisted"))
    ratio = median(p["assisted"]["total_seconds"] / p["manual"]["total_seconds"] for p in pairs) if timing_complete else None
    delta = median(p["assisted"]["condition_edits"] - p["manual"]["condition_edits"] for p in pairs) if edits_complete else None
    target_complete = complete and all(p[m]["target_success"] is not None for p in pairs for m in ("manual", "assisted"))
    success = sum(p["manual"]["target_success"] is True and p["assisted"]["target_success"] is True for p in pairs) / (len(tasks) * 2) if pairs and target_complete else None
    result = {"planned_measurements": len(planned), "recorded_measurements": len(rows), "paired_observations": len(pairs),
        "unpaired_measurements": len(rows) - len(pairs) * 2, "complete": complete, "both_target_success_rate": success,
        "median_paired_total_time_ratio": ratio, "median_paired_condition_edit_delta": delta,
        "scripted_comparison_pass": None, "real_user_effect_pass": None}
    scripted = complete and all(r.get("timing_kind") == "scripted" for r in rows.values())
    reviewed = criteria["human_review"] == "approved" and all(t["human_review"] == "approved" and by_case[t["search_case_id"]]["human_review"] == "approved" for t in tasks)
    if scripted and reviewed and criteria["execution"]["approved_calls"] > 0 and success is not None and ratio is not None and delta is not None:
        threshold = criteria["effect"]
        result["scripted_comparison_pass"] = success >= threshold["target_set_success_min"] and ratio <= threshold["assisted_median_total_time_ratio_max"] and delta <= threshold["assisted_median_condition_edit_delta_max"]
    return result
