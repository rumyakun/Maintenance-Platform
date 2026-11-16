"""Presentation-only server using the ordinary report workflow and catalog."""

import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import Response

from maintenance_platform.app import create_app
from maintenance_platform.demo import mount_demo_ui
from maintenance_platform.interpretation.runtime import ExaoneAdapter
from maintenance_platform.interpretation.service import RuntimeFault
from maintenance_platform.services import SessionService

PRESENTATION_DIST = Path(__file__).resolve().parents[3] / "frontend" / "presentation" / "dist"


class SimulatedSearchAdapter:
    """Select the first supported source segment per field for a repeatable demo."""

    def generate(self, *, messages, schema, cancelled):
        if cancelled():
            raise RuntimeFault("RUNTIME_CANCELLED")
        if json.loads(messages[-1]["content"]).get("target") != "search_conditions":
            raise RuntimeFault("MODEL_NOT_CONFIGURED")
        choices = schema["properties"]["candidates"]["items"].get("oneOf", [])
        candidates = []
        for choice in choices:
            fields = choice["properties"]
            candidates.append({"field": fields["field"]["const"], "claim_id": fields["claim_id"]["enum"][0]})
        return json.dumps({"candidates": candidates})


def create_presentation_app(frontend_dist: Path = PRESENTATION_DIST, *, live_adapter: ExaoneAdapter | None = None) -> FastAPI:
    application = create_app(service=SessionService(), interpretation_adapter=live_adapter or SimulatedSearchAdapter())

    @application.middleware("http")
    async def report_api_only(request: Request, call_next):
        path = request.url.path
        if path == "/openapi.json" or (path.startswith("/api/") and not path.startswith("/api/report-v1/")):
            return Response(status_code=404, headers={"Cache-Control": "no-store"})
        return await call_next(request)

    @application.get("/healthz", include_in_schema=False)
    def health() -> dict[str, str]:
        return {"status": "ok", "mode": "presentation", "sessions": "memory",
                "llm": "live" if live_adapter else "simulated"}

    mount_demo_ui(application, frontend_dist, "presentation.html", "Start-Presentation-Demo.cmd")
    return application
