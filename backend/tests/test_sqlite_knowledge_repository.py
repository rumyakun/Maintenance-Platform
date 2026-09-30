from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from maintenance_platform.app import create_app
from maintenance_platform.contracts.enums import EntryMode, KnowledgeCategory, Outcome, StateCode
from maintenance_platform.knowledge import (
    SYNTHETIC_CATALOG_VERSION,
    SqliteSyntheticKnowledgeRepository,
    create_synthetic_catalog,
    synthetic_knowledge_repository,
)
from maintenance_platform.rules import KnowledgeSearchRequest, search_knowledge


def _query(**changes: object) -> KnowledgeSearchRequest:
    values: dict[str, object] = {
        "query_id": "query-1",
        "entry_mode": EntryMode.DIRECT,
        "knowledge_category": KnowledgeCategory.FAULT_KNOWLEDGE,
        "equipment_scope": "sea_water_cooling_strainer",
        "phenomenon_codes": ("differential_pressure_rising",),
        "expected_catalog_version": SYNTHETIC_CATALOG_VERSION,
    }
    values.update(changes)
    return KnowledgeSearchRequest(**values)  # type: ignore[arg-type]


def test_persistent_synthetic_catalog_keeps_search_contract(tmp_path) -> None:
    path = tmp_path / "catalog.sqlite3"
    create_synthetic_catalog(path)
    repository = SqliteSyntheticKnowledgeRepository(path)

    assert repository.catalog_version == SYNTHETIC_CATALOG_VERSION
    assert repository.list_active() == tuple(
        sorted(synthetic_knowledge_repository().list_active(), key=lambda item: item.knowledge_id)
    )
    assert search_knowledge(_query(), repository) == search_knowledge(
        _query(), synthetic_knowledge_repository()
    )
    assert search_knowledge(_query(phenomenon_codes=("unsupported",)), repository).state_code == StateCode.E_03
    assert search_knowledge(_query(expected_catalog_version="old"), repository).outcome == Outcome.CONFLICT

    with sqlite3.connect(path) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert tables == {"catalog_meta", "synthetic_knowledge"}
        assert connection.execute("SELECT COUNT(*) FROM synthetic_knowledge").fetchone()[0] == 2


def test_catalog_is_never_overwritten_and_runtime_is_read_only(tmp_path) -> None:
    path = tmp_path / "catalog.sqlite3"
    create_synthetic_catalog(path)
    with pytest.raises(FileExistsError):
        create_synthetic_catalog(path)
    repository = SqliteSyntheticKnowledgeRepository(path)
    assert not hasattr(repository, "add")
    with closing(repository._connect()) as connection:
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM synthetic_knowledge")
    assert len(repository.list_active()) == 2


def test_invalid_catalog_fails_closed(tmp_path) -> None:
    missing = tmp_path / "missing.sqlite3"
    with pytest.raises(FileNotFoundError):
        SqliteSyntheticKnowledgeRepository(missing)
    assert not missing.exists()

    wrong = tmp_path / "wrong.sqlite3"
    with sqlite3.connect(wrong) as connection:
        connection.execute("CREATE TABLE catalog_meta (singleton INTEGER, catalog_version TEXT, material_kind TEXT)")
        connection.execute("INSERT INTO catalog_meta VALUES (1, 'old', 'reviewed_source')")
    with pytest.raises(ValueError, match="unsupported"):
        SqliteSyntheticKnowledgeRepository(wrong)

    modified = tmp_path / "modified.sqlite3"
    create_synthetic_catalog(modified)
    with sqlite3.connect(modified) as connection:
        connection.execute(
            "UPDATE synthetic_knowledge SET summary_text = 'unapproved' WHERE knowledge_id = ?",
            ("fixture-strainer-observation-001",),
        )
    with pytest.raises(ValueError, match="differs"):
        SqliteSyntheticKnowledgeRepository(modified)


@pytest.mark.parametrize(
    "mutation",
    [
        "UPDATE synthetic_knowledge SET summary_text = 'unapproved' WHERE knowledge_id = 'fixture-strainer-observation-001'",
        "UPDATE synthetic_knowledge SET record_status = 'withdrawn' WHERE knowledge_id = 'fixture-strainer-observation-001'",
        "DELETE FROM synthetic_knowledge WHERE knowledge_id = 'fixture-strainer-observation-001'",
        "UPDATE catalog_meta SET catalog_version = 'unapproved' WHERE singleton = 1",
    ],
)
def test_catalog_changed_after_startup_fails_closed(tmp_path, mutation: str) -> None:
    path = tmp_path / "catalog.sqlite3"
    create_synthetic_catalog(path)
    repository = SqliteSyntheticKnowledgeRepository(path)
    assert search_knowledge(_query(), repository).outcome == Outcome.COMPLETED

    with sqlite3.connect(path) as connection:
        connection.execute(mutation)

    with pytest.raises(ValueError, match="synthetic catalog"):
        search_knowledge(_query(), repository)


def test_api_can_opt_in_to_persistent_catalog(tmp_path, monkeypatch) -> None:
    path = tmp_path / "catalog.sqlite3"
    create_synthetic_catalog(path)
    monkeypatch.setenv("MAINTENANCE_SYNTHETIC_CATALOG_DB", str(path))
    app = create_app()
    assert isinstance(app.state.session_service.repository, SqliteSyntheticKnowledgeRepository)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/sessions/start",
            json={
                "contract_version": "v1",
                "operation": "start_session",
                "request_id": "start-sqlite",
                "client_screen": "SC-01",
                "payload": {"initial_flow": "knowledge"},
            },
        )
        assert response.status_code == 200
        session_id = response.json()["session"]["session_id"]
        searched = client.post(
            "/api/v1/session-operations",
            json={
                "contract_version": "v1",
                "operation": "search_knowledge",
                "request_id": "search-sqlite",
                "session_id": session_id,
                "client_screen": "SC-05",
                "expected_state_code": "N-01",
                "payload": {
                    "entry_mode": "direct",
                    "knowledge_category": "fault_knowledge",
                    "equipment_scope": "sea_water_cooling_strainer",
                    "question_text": "차압 변화 관찰 자료",
                    "phenomenon_codes": ["differential_pressure_rising"],
                },
            },
        )
    assert response.status_code == 200
    assert response.json()["session"]["knowledge_catalog_version"] == SYNTHETIC_CATALOG_VERSION
    assert searched.status_code == 200
    assert searched.json()["outcome"] == "completed"
    assert [item["knowledge_id"] for item in searched.json()["data"]["matches"]] == [
        "fixture-strainer-observation-001"
    ]
