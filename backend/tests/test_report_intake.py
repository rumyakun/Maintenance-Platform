"""AI-led report flow with a synthetic adapter and real workflow transactions."""

import json

import pytest
from fastapi.testclient import TestClient

from maintenance_platform.app import create_app
from maintenance_platform.services import SessionService
from test_report_search import SyntheticAdapter
from test_report_workflow import Clock, body, post, record, start, update


def client_with(output):
    adapter = SyntheticAdapter(output=json.dumps(output))
    return TestClient(create_app(SessionService(clock=Clock()), interpretation_adapter=adapter)), adapter


def test_one_analysis_and_explicit_material_review_before_draft():
    source = record()["original_description"]
    client, adapter = client_with({"excerpts": [{"field": "phenomenon", "quote": "차압 표시 변화"}],
        "catalog_ids": ["fixture-strainer-observation-001", "fixture-strainer-reporting-002"]})
    state = start(client)
    request = body(state, "analyze_report_intake", "analyze", narrative=source)
    analyzed = client.post("/api/report-v1/session-operations", json=request)
    assert analyzed.status_code == 200, analyzed.text
    state = analyzed.json()
    assert state["snapshot"]["intake"]["excerpts"] == [{"field": "phenomenon", "quote": "차압 표시 변화"}]
    assert "record" not in state["snapshot"]
    assert client.post("/api/report-v1/session-operations", json=request).json()["replayed"]
    assert post(client, state, "analyze_report_intake", "second", narrative=source).status_code == 409
    assert len(adapter.calls) == 1
    state = update(client, state)
    state = post(client, state, "prepare_summary", "prepare").json()
    state = post(client, state, "confirm_summary", "confirm").json()
    assert state["snapshot"]["material_review_pending"]
    chosen, omitted = state["snapshot"]["search"]["cards"]
    assert post(client, state, "build_report_draft", "too-early").status_code == 409
    accept = {"match_id": chosen["match_id"], "decision": "accept", "limitation_acknowledged": True}
    assert post(client, state, "review_report_materials", "missing", material_decisions=[accept]).status_code == 422
    omit = {"match_id": omitted["match_id"], "decision": "omit"}
    state = post(client, state, "review_report_materials", "review", material_decisions=[accept, omit]).json()
    assert "material_review_pending" not in state["snapshot"]
    assert [card["match_id"] for card in state["snapshot"]["search"]["cards"]] == [chosen["match_id"]]
    state = post(client, state, "build_report_draft", "build").json()
    assert state["snapshot"]["draft"]["sections"][-1]["selection_refs"] == state["snapshot"]["evidence_selection_refs"]
    assert len(adapter.calls) == 1


@pytest.mark.parametrize("output", [
    {"excerpts": [{"field": "phenomenon", "quote": "새로 만든 관찰"}], "catalog_ids": []},
    {"excerpts": [], "catalog_ids": ["invented-id"]},
])
def test_invalid_model_output_preserves_screened_source_for_manual_entry(output):
    client, adapter = client_with(output)
    source = record()["original_description"]
    state = post(client, start(client), "analyze_report_intake", "invalid", narrative=source).json()
    assert state["snapshot"]["intake"] == {"status": "unavailable", "source": source, "excerpts": []}
    assert "update_report" in state["allowed_operations"]
    assert "analyze_report_intake" not in state["allowed_operations"]
    assert len(adapter.calls) == 1


def test_safety_is_screened_before_the_model():
    client, adapter = client_with({"excerpts": [], "catalog_ids": []})
    response = post(client, start(client), "analyze_report_intake", "danger", narrative="스트레이너 근처 화재")
    assert response.json()["state_code"] == "B-01"
    assert "snapshot" not in response.json()
    assert not adapter.calls


def test_source_revision_discards_recommendations_before_confirmation():
    client, _ = client_with({"excerpts": [], "catalog_ids": ["fixture-strainer-reporting-002"]})
    state = post(client, start(client), "analyze_report_intake", "old", narrative="보고 항목 확인").json()
    state = update(client, state)
    state = post(client, state, "prepare_summary", "prepare").json()
    state = post(client, state, "confirm_summary", "confirm").json()
    assert "material_review_pending" not in state["snapshot"]
    assert "search" not in state["snapshot"]
    assert "build_report_draft" in state["allowed_operations"]
