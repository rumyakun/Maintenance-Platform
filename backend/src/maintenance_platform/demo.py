"""Single-process demo: compiled UI and the existing API on the same origin."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from maintenance_platform.app import create_app
from maintenance_platform.interpretation.runtime import ExaoneAdapter
from maintenance_platform.interpretation.service import UnavailableAdapter
from maintenance_platform.services import SessionService


DEFAULT_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"


def create_demo_app(frontend_dist: Path = DEFAULT_DIST, *, live_adapter: ExaoneAdapter | None = None) -> FastAPI:
    # Model use is an explicit launcher option. The catalog stays in memory.
    application = create_app(
        service=SessionService(), interpretation_adapter=live_adapter or UnavailableAdapter(),
        report_search_assistance_enabled=False,
    )

    @application.get("/healthz", include_in_schema=False)
    def health() -> dict[str, str]:
        return {"status": "ok", "mode": "demo", "sessions": "memory", "llm": "live" if live_adapter else "disabled"}

    mount_demo_ui(application, frontend_dist, "index.html", "Start-Demo.cmd")
    return application


def mount_demo_ui(application: FastAPI, frontend_dist: Path, entrypoint: str, launcher: str) -> None:
    dist = frontend_dist.resolve()
    index = dist / entrypoint
    assets = dist / "assets"
    if not index.is_file() or not assets.is_dir():
        raise RuntimeError(f"Frontend build missing. Run {launcher} without --skip-build.")
    if not index.resolve().is_relative_to(dist) or not assets.resolve().is_relative_to(dist):
        raise RuntimeError("Frontend build must be contained in its dist directory.")

    @application.get("/", include_in_schema=False)
    def home() -> FileResponse:
        return FileResponse(index, media_type="text/html")

    # Only these build assets are public. No repository directory, legacy page,
    # source tree, or catch-all HTML fallback is mounted.
    application.mount("/assets", StaticFiles(directory=assets), name="demo-assets")
