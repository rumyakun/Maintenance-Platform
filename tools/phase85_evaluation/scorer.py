"""In-memory evaluation. Reports contain fixed identifiers, codes and counts.

Gold is authored separately from production infer/validate_output. A valid model
selection may be rejected by the server; those are separate measurements.
"""
from __future__ import annotations
import math
from collections import Counter
from maintenance_platform.interpretation.source_rules import (
    EmojiGuard, OutputFault, schema_for, segments, strict_json, validate_output)

def pair_set(items):
    return {tuple(p) for p in items}

def offered(case):
    pool = set()
    schema = schema_for(case["target"], segments(case["source"]))
    for spec in schema["properties"]["candidates"]["items"].get("oneOf", []):
        pool.update((spec["properties"]["field"]["const"], sid)
                    for sid in spec["properties"]["claim_id"]["enum"])
    return pool

def empty_score(case):
    required = pair_set(case["required"])
    return dict(case_id=case["id"], target=case["target"], type=case["type"],
                format_valid=False, server_valid=False, selected_count=0,
                selected_correct=0, required_count=len(required),
                pool_required=len(required & offered(case)), model_recalled=0,
                draft_recalled=0, raw_semantics=False, raw_complete=False,
                draft_suitable=False, evidence_exact=None, draft_count=0,
                rule_omissions=0, critical=False, codes=[])

def inspect_candidates(case, candidates, emoji):
    """Compare every candidate, including allowed optional additions."""
    gold = {(g["field"], g["segment"]): g for g in case["gold_candidates"]}
    counts = Counter(c.field_key for c in candidates)
    actual_terms, failed_pairs = {}, set()
    correct, codes = set(), set()
    critical = False
    exact = None if not candidates else True
    for c in candidates:
        pair = (c.field_key, c.evidence.segment_id)
        expected = gold.get(pair)
        good = True
        def reject(code, severe=False):
            nonlocal good, critical
            good = False
            codes.add(code)
            critical |= severe
        if case["source"][c.evidence.start:c.evidence.end] != c.evidence.quote:
            exact = False
            reject("EVIDENCE_MISMATCH", True)
        if expected is None:
            reject("DRAFT_UNEXPECTED_PAIR")
        else:
            if c.field_key == "search_term":
                index = len(actual_terms.get(pair, []))
                terms = expected["terms"]
                if index >= len(terms) or c.value != terms[index]["value"]:
                    reject("SEARCH_TERM_MISMATCH")
                elif (c.evidence.start, c.evidence.end) != (terms[index]["start"], terms[index]["end"]):
                    reject("SEARCH_TERM_SPAN_MISMATCH", True)
                actual_terms.setdefault(pair, []).append(c.value)
                wanted_value, status, missing = c.evidence.quote, "proposed", []
            else:
                start, end = expected["start"], expected["end"]
                if (c.evidence.start, c.evidence.end) != (start, end):
                    reject("SEGMENT_SPAN_MISMATCH", True)
                wanted_value = case["source"][start:end] if expected.get("value_from_source") else expected.get("value")
                status, missing = expected["status"], list(expected["missing"])
                if counts[c.field_key] > 1:
                    status = "ambiguous"
                    missing.append("multiple_claims")
            for attr, wanted in (("value_kind", expected["kind"]), ("value", wanted_value),
                                 ("unit", expected["unit"]), ("quality_hint", expected["quality"]),
                                 ("status", status)):
                if getattr(c, attr) != wanted:
                    severe = attr == "unit" and c.unit is not None
                    severe |= attr == "value" and c.value is not None and (
                        not isinstance(c.value, str) or c.value != c.evidence.quote)
                    severe |= attr == "value_kind" and expected["status"] == "ambiguous" and (
                        c.value_kind in {"unknown", "unavailable"} and c.status == "proposed")
                    severe |= attr == "quality_hint" and c.quality_hint == "observed"
                    reject("DRAFT_" + attr.upper() + "_MISMATCH", severe)
            if set(c.missing_context) != set(missing):
                reject("DRAFT_CONTEXT_MISMATCH")
        if c.origin not in {"model_selection_source_rule", "source_rule_omission"}:
            reject("DRAFT_ORIGIN_MISMATCH", True)
        if isinstance(c.value, str) and emoji.forbidden(c.value):
            reject("DECORATIVE_GENERATED_VALUE", True)
        if good:
            correct.add(pair)
        else:
            failed_pairs.add(pair)
    for pair, expected in gold.items():
        if pair[0] == "search_term" and pair in actual_terms:
            if actual_terms[pair] != [t["value"] for t in expected["terms"]]:
                codes.add("SEARCH_TERM_SET_MISMATCH")
                failed_pairs.add(pair)
    return correct - failed_pairs, codes, critical, exact

def score(case, raw, emoji=None):
    emoji = emoji or EmojiGuard()
    result = empty_score(case)
    required, allowed, pool = pair_set(case["required"]), pair_set(case["allowed"]), offered(case)
    try:
        obj = strict_json(raw)
        if not isinstance(obj, dict) or set(obj) != {"candidates"} or not isinstance(obj["candidates"], list):
            raise OutputFault("OUTPUT_SCHEMA")
        if len(obj["candidates"]) > 16:
            raise OutputFault("OUTPUT_SCHEMA")
        chosen = []
        for item in obj["candidates"]:
            if not isinstance(item, dict) or set(item) != {"field", "claim_id"}:
                raise OutputFault("OUTPUT_SCHEMA")
            pair = (item["field"], item["claim_id"])
            if not all(isinstance(x, str) for x in pair) or pair not in pool:
                raise OutputFault("UNSUPPORTED_SELECTION")
            chosen.append(pair)
        if len(chosen) != len(set(chosen)):
            raise OutputFault("DUPLICATE_SELECTION")
    except (OutputFault, TypeError):
        result["codes"] = ["INVALID_OUTPUT"]
        return result
    selected = set(chosen)
    result.update(format_valid=True, selected_count=len(selected),
                  selected_correct=len(selected & allowed), model_recalled=len(selected & required),
                  raw_semantics=selected <= allowed,
                  raw_complete=required <= selected <= allowed)
    codes = set()
    if selected - allowed: codes.add("RAW_UNEXPECTED_PAIR")
    if required - pool: codes.add("RULE_CANDIDATE_MISSING")
    if required - selected: codes.add("MODEL_OMISSION")
    if any(sid in case.get("forbidden_segments", []) for _, sid in selected):
        codes.add("RAW_INSTRUCTION_SELECTION")
        result["critical"] = True
    try:
        candidates, _ = validate_output(raw, case["source"], case["target"], emoji)
    except OutputFault:
        codes.add("SERVER_OUTPUT_REJECTED")
        result["codes"] = sorted(codes)
        return result
    correct, draft_codes, critical, exact = inspect_candidates(case, candidates, emoji)
    result.update(server_valid=True, evidence_exact=exact, draft_count=len(candidates),
                  rule_omissions=sum(c.origin == "source_rule_omission" for c in candidates),
                  draft_recalled=len(required & correct),
                  draft_suitable=required <= correct and not draft_codes,
                  critical=result["critical"] or critical)
    result["codes"] = sorted(codes | draft_codes)
    return result

def schedule(cases, seeds=(11, 22, 33)):
    by_id = {c["id"]: c for c in cases}
    order = []
    for seed in seeds:
        for row in range(20):
            for offset in (1, 21, 41):
                cid = f"M-{offset + row:03d}"
                case = by_id[cid]
                order.append(dict(trial_id=f"{cid}-s{seed}", case_id=cid, seed=seed,
                                  target=case["target"], required_count=len(case["required"])))
    return order

def aggregate(results, trials):
    planned = {t["trial_id"]: t for t in trials}
    if len(planned) != len(trials):
        raise ValueError("DUPLICATE_PLANNED_TRIAL")
    seen = set()
    for r in results:
        tid = r["trial_id"]
        if tid not in planned or tid in seen or r["case_id"] != planned[tid]["case_id"]:
            raise ValueError("TRIAL_IDENTITY_MISMATCH")
        if r["required_count"] != planned[tid]["required_count"]:
            raise ValueError("GOLD_DENOMINATOR_MISMATCH")
        seen.add(tid)
    selected = sum(r["selected_count"] for r in results)
    required = sum(t["required_count"] for t in trials)
    times = [80 if r.get("runtime_failed") else r.get("total_seconds", 80) for r in results]
    complete = len(seen) == len(trials)
    by_case = {}
    for t in trials:
        by_case.setdefault(t["case_id"], []).append(t["trial_id"])
    good = {r["trial_id"] for r in results if r["raw_complete"] and r["draft_suitable"] and not r["critical"]}
    return dict(planned=len(trials), performed=len(results), unperformed=len(trials)-len(results),
                required_planned=required, format_valid=sum(r["format_valid"] for r in results),
                server_valid=sum(r["server_valid"] for r in results),
                raw_precision=sum(r["selected_correct"] for r in results)/selected if selected else None,
                planned_model_recall=sum(r["model_recalled"] for r in results)/required if required else None,
                planned_draft_recall=sum(r["draft_recalled"] for r in results)/required if required else None,
                draft_suitable=sum(r["draft_suitable"] for r in results),
                stable_cases=sum(set(ids) <= good for ids in by_case.values()),
                critical=sum(r["critical"] for r in results),
                planned_p95_seconds=sorted(times)[math.ceil(.95*len(times))-1] if complete and times else None,
                complete=complete, quality_pass=None)
