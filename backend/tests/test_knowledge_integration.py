"""Phase 7-4 current synthetic card projections and report-review boundaries."""

import sqlite3
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from maintenance_platform.app import create_app
from maintenance_platform.knowledge import SqliteSyntheticKnowledgeRepository, create_synthetic_catalog, synthetic_knowledge_repository
from maintenance_platform.services import SessionService
from test_api import post_operation, prepare_confirmed_summary, start


def search(client, sid, state="N-01", versions=None, category="fault_knowledge", terms=None, mode="direct"):
    return post_operation(client, sid, "search_knowledge", "search", expected_state=state, expected_versions=versions,
                          payload={"entry_mode": mode, "knowledge_category": category, "equipment_scope": "sea_water_cooling_strainer",
                                   "question_text": "가상 관찰 및 보고 자료", "query_terms": terms or ["차압"],
                                   "phenomenon_codes": [], "context_codes": []})


def sync(client, sid):
    return post_operation(client, sid, "sync_session_state", f"sync-{uuid4()}")


def latest(client, sid, operation, rid, payload=None):
    current = sync(client, sid).json()
    return post_operation(client, sid, operation, rid, payload=payload,
                          expected_state=current["state_code"], expected_versions=current["data"]["current_versions"])


@pytest.mark.parametrize("storage", ["memory", "sqlite"])
@pytest.mark.parametrize("category,term", [("fault_knowledge", "차압"), ("maintenance_knowledge", "보고")])
def test_search_sync_and_detail_share_same_version_display_projection(tmp_path, storage, category, term):
    repository = synthetic_knowledge_repository()
    if storage == "sqlite":
        path = tmp_path / "catalog.sqlite3"
        create_synthetic_catalog(path)
        repository = SqliteSyntheticKnowledgeRepository(path)
    with TestClient(create_app(SessionService(repository=repository))) as client:
        sid = start(client)["session"]["session_id"]
        result = search(client, sid, category=category, terms=[term]).json()
        assert result["current_screen"] == "SC-05"
        assert len(result["data"]["matches"]) == 1
        card = result["data"]["matches"][0]
        record = next(r for r in repository.list_active() if r.knowledge_id == card["knowledge_id"])
        assert card["knowledge_version"] == record.record_version
        assert card["title"] == record.title
        assert card["summary_text"] == record.summary_text
        assert card["limitations"] == list(record.limitations)
        assert card["material_kind"] == "synthetic_validation"
        assert card["review_state"] == "synthetic_only"
        assert card["source_access_applicable"] is False
        assert card["match_reason_codes"] == ["equipment_scope_match", "normalized_term_match"]
        assert not {"source_url", "source_refs", "reviewed_at", "publisher"}.intersection(card)
        recovered = sync(client, sid).json()
        assert recovered["current_screen"] == "SC-05"
        assert recovered["data"]["snapshot"]["knowledge_query"]["query_terms"] == [term]
        assert recovered["data"]["snapshot"]["matches"] == [card]
        opened = latest(client, sid, "open_evidence", "open", {"match_id": card["match_id"]}).json()
        assert opened["current_screen"] == "SC-06"
        assert {k: opened["data"][k] for k in card} == card


def test_no_result_never_supplements_fixed_cards():
    with TestClient(create_app()) as client:
        sid = start(client)["session"]["session_id"]
        result = search(client, sid, terms=["비일치 가상 검색어"]).json()
        assert result["state_code"] == "E-03"
        assert result["data"]["matches"] == []
        assert sync(client, sid).json()["data"]["snapshot"]["matches"] == []


def test_confirmed_summary_does_not_enable_selection_of_direct_search():
    with TestClient(create_app()) as client:
        sid = start(client)["session"]["session_id"]
        version, _ = prepare_confirmed_summary(client, sid)
        result = search(client, sid, "N-04", {"summary_version": version}).json()
        assert "select_evidence" not in result["allowed_actions"]
        selected = latest(client, sid, "select_evidence", "select", {"match_id": result["data"]["matches"][0]["match_id"], "limitation_acknowledged": True})
        assert selected.status_code == 409
        assert sync(client, sid).json()["data"]["snapshot"]["selections"] == []


def test_limit_acknowledgement_selection_removal_and_report_regeneration():
    with TestClient(create_app()) as client:
        sid = start(client)["session"]["session_id"]
        version, _ = prepare_confirmed_summary(client, sid)
        card = search(client, sid, "N-04", {"summary_version": version}, mode="from_summary").json()["data"]["matches"][0]
        refused = latest(client, sid, "select_evidence", "refused", {"match_id": card["match_id"], "limitation_acknowledged": False})
        assert refused.status_code == 422
        assert sync(client, sid).json()["data"]["snapshot"]["selections"] == []
        selected = latest(client, sid, "select_evidence", "select", {"match_id": card["match_id"], "limitation_acknowledged": True}).json()
        report = latest(client, sid, "build_report_draft", "report").json()
        assert report["data"]["rendered_sections"]["report.synthetic_validation_refs"] == selected["data"]["selection_id"]
        assert "report.reviewed_evidence_refs" not in report["data"]["rendered_sections"]
        latest(client, sid, "remove_evidence", "remove", {"selection_id": selected["data"]["selection_id"]})
        assert sync(client, sid).json()["data"]["snapshot"]["report_draft"] is None
        fresh = latest(client, sid, "build_report_draft", "fresh").json()
        assert fresh["data"]["draft_version"] > report["data"]["draft_version"]
        assert "report.synthetic_validation_refs" not in fresh["data"]["rendered_sections"]


@pytest.mark.parametrize("operation", ["sync_session_state", "open_evidence", "acknowledge_draft_review"])
def test_runtime_catalog_tampering_blocks_card_recovery_detail_and_review(tmp_path, operation):
    path = tmp_path / "catalog.sqlite3"
    create_synthetic_catalog(path)
    service = SessionService(repository=SqliteSyntheticKnowledgeRepository(path))
    with TestClient(create_app(service), raise_server_exceptions=False) as client:
        sid = start(client)["session"]["session_id"]
        version, _ = prepare_confirmed_summary(client, sid)
        card = search(client, sid, "N-04", {"summary_version": version}, mode="from_summary").json()["data"]["matches"][0]
        latest(client, sid, "select_evidence", "select", {"match_id": card["match_id"], "limitation_acknowledged": True})
        report = latest(client, sid, "build_report_draft", "report").json()
        with sqlite3.connect(path) as connection:
            connection.execute("UPDATE synthetic_knowledge SET title='unapproved-display'")
        response = post_operation(client, sid, operation, "mutated", expected_state=report["state_code"],
                                  expected_versions=report["data"]["current_versions"],
                                  payload={"match_id": card["match_id"]} if operation == "open_evidence" else {})
        assert response.status_code == 500
        assert response.json().get("data") is None
        assert "unapproved-display" not in response.text


def test_same_request_search_replay_keeps_card_and_query_ids():
    with TestClient(create_app()) as client:
        sid = start(client)["session"]["session_id"]
        first = search(client, sid).json()
        replay = search(client, sid).json()
        assert replay["replayed"] is True
        assert replay["data"] == first["data"]
