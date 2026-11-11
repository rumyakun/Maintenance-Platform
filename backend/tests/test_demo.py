from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from maintenance_platform.demo import create_demo_app
from maintenance_platform.interpretation.service import UnavailableAdapter
from test_report_search import conditions, prepared, search
from test_report_workflow import post


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    build = tmp_path / "dist"
    (build / "assets").mkdir(parents=True)
    (build / "index.html").write_text('<html><script src="/assets/app.js"></script></html>', encoding="utf-8")
    (build / "assets" / "app.js").write_text('console.log("demo");', encoding="utf-8")
    (build / "legacy.html").write_text("legacy", encoding="utf-8")
    (tmp_path / "private.txt").write_text("not public", encoding="utf-8")
    return build


def test_same_origin_ui_health_and_report_api(dist: Path) -> None:
    with TestClient(create_demo_app(dist)) as client:
        home = client.get("/")
        assert home.status_code == 200 and "/assets/app.js" in home.text
        assert home.headers["cache-control"] == "no-store"
        script = client.get("/assets/app.js")
        assert script.status_code == 200 and 'console.log("demo")' in script.text
        assert script.headers["cache-control"] == "no-store"
        health = client.get("/healthz")
        assert health.json() == {"status": "ok", "mode": "demo", "sessions": "memory", "llm": "disabled"}
        response = client.post("/api/report-v1/sessions/start", json={
            "contract_version": "report-v1", "operation": "start_session",
            "request_id": "demo-start-1",
        })
        assert response.status_code == 200
        assert response.json()["session"]["session_id"]
        assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path", [
    "/legacy.html", "/src/main.tsx", "/docs/CURRENT_STATUS.md", "/.git/config",
    "/private.txt", "/assets/%2e%2e/%2e%2e/private.txt", "/api/does-not-exist",
])
def test_only_public_build_assets_are_served(dist: Path, path: str) -> None:
    with TestClient(create_demo_app(dist)) as client:
        response = client.get(path)
        assert response.status_code == 404
        assert "not public" not in response.text
        assert "<html>" not in response.text


def test_demo_ignores_research_model_and_catalog_settings(dist: Path, monkeypatch) -> None:
    monkeypatch.setenv("MAINTENANCE_SYNTHETIC_CATALOG_DB", "nonexistent.sqlite3")
    monkeypatch.setenv("MAINTENANCE_EXAONE_SERVER", "not-a-server.exe")
    monkeypatch.setenv("MAINTENANCE_EXAONE_MODEL", "not-a-model.gguf")
    monkeypatch.setenv("MAINTENANCE_INTERPRETATION_LEDGER", "not-a-ledger.json")
    monkeypatch.setenv("MAINTENANCE_INTERPRETATION_CALL_LIMIT", "invalid")
    app = create_demo_app(dist)
    assert isinstance(app.state.interpretation_service.adapter, UnavailableAdapter)
    with TestClient(app) as client:
        assert client.get("/healthz").status_code == 200


@pytest.mark.parametrize("browse", [True, False], ids=["browse", "confirmed-report"])
def test_demo_search_assistance_is_disabled_with_general_search_available(dist: Path, browse: bool) -> None:
    with TestClient(create_demo_app(dist)) as client:
        if browse:
            response = client.post("/api/report-v1/sessions/start", json={
                "contract_version": "report-v1", "operation": "start_session",
                "request_id": "demo-browse", "mode": "browse",
            })
            assert response.status_code == 200
            state = response.json()
        else:
            state = prepared(client)
        allowed = state["allowed_operations"]
        assert "search_materials" in allowed
        assert not {"request_search_assistance", "discard_search_assistance", "apply_search_assistance"}.intersection(allowed)

        query = conditions()
        rejected = post(client, state, "request_search_assistance", "demo-disabled-assistance",
                        assistance_input={"question": query["question"], "safety": query["safety"]})
        assert rejected.status_code == 409
        assert rejected.json()["error_code"] == "OPERATION_NOT_ALLOWED"
        result = search(client, state)
        assert result["snapshot"]["search"]["cards"]
        assert "assistance" not in result["snapshot"]


def test_missing_build_fails_before_starting(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="Frontend build missing"):
        create_demo_app(tmp_path)
