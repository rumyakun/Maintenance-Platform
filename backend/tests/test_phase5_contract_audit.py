from __future__ import annotations

import ast
import logging
import tomllib
from pathlib import Path

from fastapi.testclient import TestClient

from maintenance_platform.app import create_app
from maintenance_platform.contracts.enums import (
    AccessStatus,
    EntryMode,
    KnowledgeCategory,
    MaterialKind,
    Outcome,
    StateCode,
)
from maintenance_platform.knowledge import synthetic_knowledge_repository
from maintenance_platform.rules import (
    EvidenceAccessRequest,
    KnowledgeSearchRequest,
    evaluate_evidence_access,
    search_knowledge,
)
from maintenance_platform.services import SessionService


BACKEND_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = BACKEND_ROOT / "src" / "maintenance_platform"


class FailingService:
    def start(self, _request):  # type: ignore[no-untyped-def]
        raise RuntimeError(
            "third-party-body=confidential-marker path=C:\\private\\store.db"
        )

    operate = start
    end = start


def _property_names(node: object) -> set[str]:
    names: set[str] = set()
    if isinstance(node, dict):
        properties = node.get("properties")
        if isinstance(properties, dict):
            names.update(str(key) for key in properties)
        for value in node.values():
            names.update(_property_names(value))
    elif isinstance(node, list):
        for value in node:
            names.update(_property_names(value))
    return names


def test_openapi_preserves_v1_and_body_based_interpretation_boundary() -> None:
    schema = create_app().openapi()

    assert set(schema["paths"]) == {
        "/api/v1/sessions/start",
        "/api/v1/session-operations",
        "/api/v1/sessions/end",
        "/api/interpretation-v1/session-operations",
        "/api/report-v1/sessions/start",
        "/api/report-v1/session-operations",
        "/api/report-v1/sessions/end",
    }
    for path, path_item in schema["paths"].items():
        assert "{" not in path
        assert set(path_item) == {"post"}
        operation = path_item["post"]
        assert "requestBody" in operation
        assert not any(
            parameter.get("in") in {"path", "query", "cookie"}
            for parameter in operation.get("parameters", [])
        )


def test_openapi_contract_has_no_diagnosis_or_instruction_output_fields() -> None:
    properties = _property_names(create_app().openapi())
    prohibited = {
        "diagnosis",
        "fault_probability",
        "operating_decision",
        "recommended_action",
        "work_instruction",
        "maintenance_procedure",
    }

    assert prohibited.isdisjoint(properties)


def test_e03_e04_and_e05_remain_distinct_contract_results() -> None:
    no_result = search_knowledge(
        KnowledgeSearchRequest(
            query_id="query-audit-1",
            entry_mode=EntryMode.DIRECT,
            knowledge_category=KnowledgeCategory.FAULT_KNOWLEDGE,
            equipment_scope="sea_water_cooling_strainer",
            phenomenon_codes=("unsupported_observation",),
        ),
        synthetic_knowledge_repository(),
    )
    unavailable = evaluate_evidence_access(
        EvidenceAccessRequest(
            material_kind=MaterialKind.REVIEWED_SOURCE,
            source_metadata_ref="source-metadata-audit-1",
            access_status=AccessStatus.RESTRICTED,
        )
    )
    client = TestClient(create_app(FailingService()), raise_server_exceptions=False)  # type: ignore[arg-type]
    failure = client.post(
        "/api/v1/sessions/start",
        json={
            "contract_version": "v1",
            "operation": "start_session",
            "request_id": "failure-audit-1",
            "client_screen": "SC-01",
            "payload": {},
        },
    )

    assert (no_result.outcome, no_result.state_code) == (
        Outcome.NO_RESULT,
        StateCode.E_03,
    )
    assert (unavailable.outcome, unavailable.state_code) == (
        Outcome.UNAVAILABLE,
        StateCode.E_04,
    )
    assert failure.status_code == 500
    assert failure.json()["state_code"] == "E-05"
    assert failure.json()["error"]["code"] == "TEMPORARY_PROCESSING_FAILURE"


def test_internal_failure_is_sanitized_and_never_exposes_stack_or_store_path() -> None:
    client = TestClient(create_app(FailingService()), raise_server_exceptions=False)  # type: ignore[arg-type]
    response = client.post(
        "/api/v1/sessions/start",
        json={
            "contract_version": "v1",
            "operation": "start_session",
            "request_id": "failure-audit-2",
            "client_screen": "SC-01",
            "payload": {},
        },
    )

    assert response.status_code == 500
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["state_code"] == "E-05"
    for prohibited in (
        "confidential-marker",
        "third-party-body",
        "C:\\private",
        "store.db",
        "Traceback",
        "RuntimeError",
    ):
        assert prohibited not in response.text


def test_session_and_user_content_never_enter_url_cookie_or_logs(caplog) -> None:  # type: ignore[no-untyped-def]
    caplog.set_level(logging.DEBUG)
    service = SessionService(id_factory=lambda kind: f"{kind}-opaque-audit")
    client = TestClient(create_app(service))
    request_marker = "request-sensitive-audit"

    with caplog.at_level(logging.DEBUG):
        response = client.post(
            "/api/v1/sessions/start",
            json={
                "contract_version": "v1",
                "operation": "start_session",
                "request_id": request_marker,
                "client_screen": "SC-01",
                "payload": {},
            },
        )

    session_id = response.json()["session"]["session_id"]
    assert request_marker not in str(response.request.url)
    assert session_id not in str(response.request.url)
    assert "set-cookie" not in response.headers
    assert response.headers["cache-control"] == "no-store"
    assert "http://" not in response.text and "https://" not in response.text
    assert request_marker not in caplog.text
    assert session_id not in caplog.text


def test_api_error_statuses_all_disable_caching() -> None:
    normal = TestClient(create_app())
    failing = TestClient(create_app(FailingService()), raise_server_exceptions=False)  # type: ignore[arg-type]
    responses = (
        normal.post(
            "/api/v1/sessions/start",
            content="not-json",
            headers={"content-type": "text/plain"},
        ),
        normal.post(
            "/api/v1/session-operations",
            json={
                "contract_version": "v1",
                "operation": "sync_session_state",
                "request_id": "missing-session-audit",
                "session_id": "unknown-session-audit",
                "client_screen": "SC-01",
                "payload": {},
            },
        ),
        failing.post(
            "/api/v1/sessions/start",
            json={
                "contract_version": "v1",
                "operation": "start_session",
                "request_id": "failure-audit-3",
                "client_screen": "SC-01",
                "payload": {},
            },
        ),
    )

    assert {response.status_code for response in responses} == {415, 410, 500}
    assert all(response.headers["cache-control"] == "no-store" for response in responses)


def test_phase5_has_no_persistent_or_external_write_dependency() -> None:
    project = tomllib.loads((BACKEND_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dependencies = " ".join(project["project"]["dependencies"]).casefold()
    assert not any(
        dependency in dependencies
        for dependency in ("sqlalchemy", "psycopg", "redis", "requests", "boto")
    )

    repository = synthetic_knowledge_repository()
    assert not any(hasattr(repository, name) for name in ("add", "update", "delete", "save"))

    banned_imports = {"sqlite3", "sqlalchemy", "psycopg", "redis", "requests", "boto3"}
    banned_calls = {"open", "print"}
    phase6_catalog_modules = {
        SOURCE_ROOT / "knowledge" / "sqlite_repository.py",
        SOURCE_ROOT / "knowledge" / "create_catalog.py",
    }
    for source_path in SOURCE_ROOT.rglob("*.py"):
        # The phase-6 synthetic catalog is intentionally persistent. Keep the
        # phase-5 non-persistence audit on the session and original rule paths.
        if source_path in phase6_catalog_modules:
            continue
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
        imported = {
            alias.name.split(".")[0]
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in (
                node.names
                if isinstance(node, ast.Import)
                else [ast.alias(name=node.module or "")]
            )
        }
        called = {
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert banned_imports.isdisjoint(imported), source_path
        assert banned_calls.isdisjoint(called), source_path
