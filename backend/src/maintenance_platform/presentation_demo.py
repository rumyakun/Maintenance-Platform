"""Presentation-only server using the ordinary report workflow and catalog."""

import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import Response

from maintenance_platform.app import create_app
from maintenance_platform.demo import mount_demo_ui
from maintenance_platform.interpretation.runtime import ExaoneAdapter
from maintenance_platform.interpretation.service import RuntimeFault
from maintenance_platform.knowledge import KnowledgeRepository
from maintenance_platform.services import SessionService
from maintenance_platform.services.guided_report import matching_catalog_ids

PRESENTATION_DIST = Path(__file__).resolve().parents[3] / "frontend" / "presentation" / "dist"


class SimulatedPresentationAdapter:
    """Simulate the guided model with the demo's synthetic catalog."""

    def __init__(self, repository: KnowledgeRepository) -> None:
        self.repository = repository

    def generate(self, *, messages, schema, cancelled):
        if cancelled():
            raise RuntimeFault("RUNTIME_CANCELLED")
        payload = json.loads(messages[-1]["content"])
        if "allow_question" in payload:
            return self._guided(payload)
        if payload.get("target") != "search_conditions":
            raise RuntimeFault("MODEL_NOT_CONFIGURED")
        choices = schema["properties"]["candidates"]["items"].get("oneOf", [])
        candidates = []
        for choice in choices:
            fields = choice["properties"]
            candidates.append({"field": fields["field"]["const"], "claim_id": fields["claim_id"]["enum"][0]})
        return json.dumps({"candidates": candidates})

    def _guided(self, payload):
        allowed_ids = {item["id"] for item in payload["catalog"]}
        catalog = {item.knowledge_id: item for item in self.repository.list_active()
                   if item.knowledge_id in allowed_ids}
        context = " ".join(filter(None, (payload["observation"], payload["answer"])))
        ids = matching_catalog_ids(catalog, context)
        questions = []
        if payload["allow_question"]:
            questions.append("observation_time")
            if "차압" in context:
                questions.extend(["persistence", "operating_state"])
            if "온도" in context:
                questions.append("temperature_values")
        return json.dumps({"questions": questions, "excerpts": [payload["observation"]], "catalog_ids": ids})



def create_presentation_app(frontend_dist: Path = PRESENTATION_DIST, *, live_adapter: ExaoneAdapter | None = None) -> FastAPI:
    service = SessionService()
    adapter = live_adapter or SimulatedPresentationAdapter(service.repository)
    application = create_app(service=service, interpretation_adapter=adapter, report_public_references_enabled=True)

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
