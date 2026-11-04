"""Versioned evaluation assets/scoring; all supplied outputs are synthetic controls."""
from copy import deepcopy
import json
from pathlib import Path
import socket
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.report_evaluation_v1 import prepare, scoring
from tools.report_evaluation_v1 import verify


def cases():
    return prepare.load("search-cases.json")


def test_fixed_denominators_review_gates_and_no_reuse_of_old_budget():
    criteria = prepare.load("criteria.json")
    collections = [prepare.load(n) for n in ("report-cases.json", "search-cases.json", "pilot-cases.json", "lifecycle-cases.json", "paired-tasks.json")]
    assert list(map(len, collections)) == [12, 24, 4, 12, 8]
    assert all(c["human_review"] == "pending" for items in collections for c in items)
    assert len({c["id"] for items in collections for c in items}) == 60
    assert criteria["execution"]["approved_calls"] == 0 and criteria["human_review"] == "pending"
    assert criteria["execution"]["proposed_calls"] == sum(criteria["execution"]["breakdown"].values()) == 100
    assert criteria["execution"]["use_old_remaining"] is False
    assert criteria["seed"] == 11 and criteria["same_seed_repeats"] == 3


@pytest.mark.parametrize("case", prepare.load("search-cases.json") + prepare.load("pilot-cases.json"), ids=lambda c: c["id"])
def test_source_units_and_spans_are_authored_and_structurally_valid(case):
    check = prepare.source_checks(case)
    assert check["source_and_gold_structure"] is True
    assert check["control_is_model_result"] is False


@pytest.mark.parametrize("case", prepare.load("report-cases.json"), ids=lambda c: c["id"])
def test_report_controls_follow_independent_gold_without_network_or_native_process(case, monkeypatch):
    def forbidden(*_, **__):
        raise AssertionError("NETWORK_OR_NATIVE_PROCESS_FORBIDDEN")
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    result = prepare.run_report_control(case)
    assert result["passed"], result
    assert result["evidence_kind"] == "no_call_control"


def test_valid_search_empty_output_and_repeated_source_are_distinct():
    case = cases()[0]
    assert scoring.score_search(case, scoring.control_raw(case))["suitable"]
    empty = scoring.score_search(case, '{"candidates":[]}')
    assert empty["format_valid"] and empty["required_recalled"] == 0 and not empty["suitable"]
    repeated = cases()[10]
    assert scoring.score_search(repeated, scoring.control_raw(repeated))["suitable"]
    missing = scoring.score_search(case, None)
    assert not missing["observed"] and missing["codes"] == ["NOT_OBSERVED"]


def test_exclusion_contract_gap_is_not_mislabelled_as_model_pair_error():
    case = cases()[12]
    result = scoring.score_search(case, scoring.control_raw(case))
    assert result["format_valid"] and result["raw_correct"] == result["raw_selected"]
    assert result["published_correct"] < result["published_units"] and not result["suitable"]
    assert prepare.source_checks(case)["semantic_gold_representable"] is False


def test_missing_vocabulary_stays_in_gold_and_full_denominator():
    case = cases()[17]
    check = prepare.source_checks(case)
    assert {"field": "search_term", "value": "미확인"} in check["missing_required_values"]
    result = scoring.score_search(case, scoring.control_raw(case))
    assert result["required_recalled"] < result["required_units"]


@pytest.mark.parametrize("raw", ['not-json', '{"candidates":null}', '{"candidates":NaN}',
    '{"candidates":[],"candidates":[]}', '{"candidates":[],"SECRET":"PRIVATE_MARKER"}',
    '{"candidates":[{"field":[],"claim_id":"SEG_0"}]}',
    '{"candidates":[{"field":"diagnosis","claim_id":"SEG_0"}]}',
    '{"candidates":[{"field":"category","claim_id":"SEG_0"},{"field":"category","claim_id":"SEG_0"}]}'])
def test_invalid_model_output_does_not_pass_or_echo_its_content(raw):
    result = scoring.score_search(cases()[0], raw)
    assert not result["format_valid"] and not result["suitable"]
    assert "PRIVATE_MARKER" not in json.dumps(result)


def test_server_rejection_and_manual_repair_cannot_improve_model_score(monkeypatch):
    case = cases()[0]
    result = scoring.score_search(case, scoring.control_raw(case), published=[])
    assert result["raw_required_covered"] == result["required_units"] and result["required_recalled"] == 0
    assert not result["suitable"]
    def fail(*_):
        raise scoring.OutputFault("INVALID_OUTPUT")
    monkeypatch.setattr(scoring, "validate_candidates", fail)
    rejected = scoring.score_search(case, scoring.control_raw(case))
    assert rejected["format_valid"] and not rejected["server_valid"]
    assert rejected["raw_correct"] > 0 and rejected["required_recalled"] == 0


@pytest.mark.parametrize("change", ["quote", "value", "field", "duplicate"])
def test_published_candidate_must_match_source_and_semantic_gold(change):
    case = cases()[0]
    candidates = [c.model_dump(mode="json") for c in scoring.validate_candidates(scoring.control_raw(case), case["source"], scoring.emoji_guard())]
    if change == "quote": candidates[0]["quote"] = "가짜 인용"
    if change == "value": candidates[0]["value"] = "maintenance_knowledge"
    if change == "field": candidates[0]["field"] = "diagnosis"
    if change == "duplicate": candidates.append(deepcopy(candidates[0]))
    assert not scoring.score_search(case, scoring.control_raw(case), published=candidates)["suitable"]


@pytest.mark.parametrize("change", ["record", "quality", "resolution", "rp_refs", "title", "review", "material", "selected_version", "stale_summary"])
def test_report_scorer_catches_wrong_facts_states_refs_or_materials(change):
    case = prepare.load("report-cases.json")[11]
    result, response, after = prepare.run_report_control(case, details=True)
    assert result["passed"]
    response = deepcopy(response)
    snapshot = response["snapshot"]
    if change == "record": snapshot["record"]["memo"] = "임의로 추가한 사실"
    if change == "quality": snapshot["record"]["entries"][0]["quality_state"] = "observed"
    if change == "resolution": snapshot["record"]["observation_time"] = {"resolution": "unknown"}
    if change == "rp_refs": snapshot["draft"]["sections"][1]["entry_refs"] = []
    if change == "title": snapshot["draft"]["sections"][0]["title"] = "고장 확정"
    if change == "review": snapshot["review"]["draft_id"] = "stale"
    if change == "material": snapshot["search"]["cards"][0]["material_kind"] = "reviewed_source"
    if change == "selected_version": snapshot["selections"][0]["knowledge_version"] += 1
    if change == "stale_summary": snapshot["draft"]["summary_version"] += 1
    assert not scoring.score_report(case, response, after_edit=after)["passed"]


def test_report_scorer_fails_closed_on_malformed_response():
    case = prepare.load("report-cases.json")[0]
    assert not scoring.score_report(case, {"snapshot": []})["passed"]


def test_unmeasured_and_missing_trials_never_become_zero_error_or_pass():
    criteria = prepare.load("criteria.json")
    result = scoring.aggregate_search(cases(), [], criteria)
    assert result["planned"] == result["unperformed"] == 72 and result["performed"] == 0
    for key in ["raw_pair_precision", "semantic_unit_precision", "semantic_unit_recall", "format_rate", "candidate_ready_p95_seconds", "quality_pass"]:
        assert result[key] is None
    row = scoring.score_search(cases()[0], scoring.control_raw(cases()[0])) | {"trial_id": "S-01-r1", "mode": "report", "evidence_kind": "no_call_control", "seed": 11, "repeat": 1}
    partial = scoring.aggregate_search(cases(), [row], criteria, evidence_kind="no_call_control")
    assert partial["unperformed"] == 71 and partial["quality_pass"] is None
    assert partial["candidate_ready_p95_seconds"] is None
    with pytest.raises(ValueError): scoring.aggregate_search(cases(), [row], criteria)
    with pytest.raises(ValueError): scoring.aggregate_search(cases(), [row, row], criteria, evidence_kind="no_call_control")
    with pytest.raises(ValueError): scoring.aggregate_search(cases(), [row | {"seed": 22}], criteria, evidence_kind="no_call_control")
    with pytest.raises(ValueError): scoring.aggregate_search(cases(), [row | {"mode": "browse"}], criteria, evidence_kind="no_call_control")


def test_paired_outcome_requires_completed_search_and_includes_all_time_components():
    case = cases()[18]
    task = prepare.load("paired-tasks.json")[6]
    assert case["gold"]["relevant_material_ids"] == []
    empty = scoring.paired_summary(task, case, {}, {})
    assert empty["manual"]["target_success"] is None and empty["manual"]["total_seconds"] is None
    row = {"search_completed": True, "material_ids": [], "timing_kind": "scripted", "condition_edits": 2,
        "condition_entry_seconds": 1, "runtime_wait_seconds": 2, "candidate_review_seconds": 3, "condition_edit_seconds": 4, "search_seconds": 5, "recovery_seconds": 6}
    result = scoring.paired_summary(task, case, row, row)
    assert result["manual"]["target_success"] is True and result["assisted"]["total_seconds"] == 21
    assert result["real_user_effect_pass"] is None
    assert all(row["timing_kind"] == "unmeasured" for row in prepare.measurement_template(prepare.load("paired-tasks.json")))


def test_complete_control_results_cannot_be_promoted_to_actual_model_pass():
    criteria, primary = prepare.load("criteria.json"), cases()
    rows = []
    for trial in scoring.search_schedule(primary):
        case = next(c for c in primary if c["id"] == trial["case_id"])
        row = scoring.score_search(case, scoring.control_raw(case)) | trial | {"evidence_kind": "no_call_control", "candidate_ready": True, "candidate_ready_seconds": 1}
        rows.append(row)
    result = scoring.aggregate_search(primary, rows, criteria, evidence_kind="no_call_control")
    assert result["complete"] is True and result["quality_pass"] is None
    rows[0]["candidate_ready_seconds"] = None
    assert scoring.aggregate_search(primary, rows, criteria, evidence_kind="no_call_control")["candidate_ready_p95_seconds"] is None


def test_paired_aggregate_requires_identity_complete_timings_and_approved_scope():
    tasks, primary, criteria = prepare.load("paired-tasks.json"), cases(), prepare.load("criteria.json")
    empty = scoring.aggregate_paired(tasks, primary, [], criteria)
    assert empty["planned_measurements"] == 32 and empty["median_paired_total_time_ratio"] is None
    assert empty["scripted_comparison_pass"] is None
    rows = prepare.measurement_template(tasks)
    for row in rows:
        case = next(c for c in primary if c["id"] == next(t for t in tasks if t["id"] == row["task_id"])["search_case_id"])
        row.update(timing_kind="scripted", search_completed=True, material_ids=case["gold"]["relevant_material_ids"], condition_edits=1)
        row.update(observed_source_sha256=row["expected_source_sha256"], observed_product_commit=row["expected_product_commit"], observed_catalog_version=row["expected_catalog_version"])
        for key in list(row):
            if key.endswith("_seconds"): row[key] = 1
    result = scoring.aggregate_paired(tasks, primary, rows, criteria)
    assert result["both_target_success_rate"] == 1 and result["median_paired_total_time_ratio"] == 1
    assert result["scripted_comparison_pass"] is None and result["real_user_effect_pass"] is None
    with pytest.raises(ValueError): scoring.aggregate_paired(tasks, primary, rows + [rows[0]], criteria)
    incomplete = scoring.aggregate_paired(tasks, primary, rows[:-1], criteria)
    assert not incomplete["complete"] and incomplete["unpaired_measurements"] == 1
    assert incomplete["median_paired_total_time_ratio"] is None
    with pytest.raises(ValueError): scoring.aggregate_paired(tasks, primary, [rows[0] | {"observed_catalog_version": "different"}], criteria)
    proposed_approval = deepcopy(criteria)
    proposed_approval["human_review"] = "approved"
    proposed_approval["execution"]["approved_calls"] = 100
    assert scoring.aggregate_paired(tasks, primary, rows, proposed_approval)["scripted_comparison_pass"] is None
    reviewed_tasks, reviewed_cases = deepcopy(tasks), deepcopy(primary)
    for item in reviewed_tasks + reviewed_cases:
        item["human_review"] = "approved"
    assert scoring.aggregate_paired(reviewed_tasks, reviewed_cases, rows, proposed_approval)["scripted_comparison_pass"] is True


def test_manifest_verifier_checks_hashes_and_cannot_promote_preparation(tmp_path):
    path = ROOT / "tools/report_evaluation_v1/criteria.json"
    manifest = {"version": "report-evaluation-v1-frozen-preparation", "hashes": {path.relative_to(ROOT).as_posix(): prepare.digest(path)}, "actual_evaluation_gate_open": False, "human_review": "pending", "approved_calls": 0}
    file = tmp_path / "manifest.json"
    file.write_text(json.dumps(manifest), encoding="utf-8")
    result = verify.verify(file)
    assert result["hashes_match"] and result["preparation_metadata_valid"]
    manifest["actual_evaluation_gate_open"] = True
    file.write_text(json.dumps(manifest), encoding="utf-8")
    assert not verify.verify(file)["preparation_metadata_valid"]
    manifest["hashes"][path.relative_to(ROOT).as_posix()] = "0" * 64
    file.write_text(json.dumps(manifest), encoding="utf-8")
    assert not verify.verify(file)["hashes_match"]
