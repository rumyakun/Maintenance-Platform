"""FastAPI transport boundary for the phase-5 backend."""

from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from maintenance_platform.contracts.enums import (
    ErrorCategory,
    ErrorCode,
    InputDisposition,
    Outcome,
    RetryMode,
    StateCode,
)
from maintenance_platform.contracts.transport import (
    ErrorDetail,
    FieldIssue,
    RequestEnvelope,
    ResponseEnvelope,
)
from maintenance_platform.services import CONTRACT_VERSION, SessionService
from maintenance_platform.knowledge import SqliteSyntheticKnowledgeRepository
from maintenance_platform.contracts.errors import sanitized_issues
from maintenance_platform.contracts.interpretation import InterpretationRequest, InterpretationResponse
from maintenance_platform.interpretation.service import InterpretationService
from maintenance_platform.interpretation.runtime import adapter_from_environment
from maintenance_platform.contracts.report_workflow import ReportIssue, ReportRequest, ReportResponse
from maintenance_platform.services.report_workflow import ReportWorkflowService, report_error


MAX_REQUEST_BYTES = 256 * 1024


def _error_envelope(
    *,
    code: ErrorCode,
    category: ErrorCategory,
    retry_mode: RetryMode,
    field_issues: list[FieldIssue] | None = None,
    state_code: StateCode | None = None,
) -> ResponseEnvelope:
    return ResponseEnvelope(
        contract_version=CONTRACT_VERSION,
        outcome=Outcome.FAILED,
        state_code=state_code,
        allowed_actions=[],
        effects=[],
        input_disposition=InputDisposition.NOT_RECEIVED,
        error=ErrorDetail(
            code=code,
            category=category,
            message_key=f"error.{code.value.lower()}",
            retryable=retry_mode == RetryMode.SAME_REQUEST,
            retry_mode=retry_mode,
            field_issues=field_issues,
            recovery_actions=[],
        ),
        replayed=False,
    )


def _json_response(envelope: ResponseEnvelope, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json", exclude_none=True),
        headers={"Cache-Control": "no-store"},
    )


def create_app(service: SessionService | None = None, *, cleanup_interval: float = 30.0,
               interpretation_adapter=None, report_search_assistance_enabled: bool = True,
               report_public_references_enabled: bool = False) -> FastAPI:
    if cleanup_interval <= 0:
        raise ValueError("cleanup_interval must be positive")
    catalog_path = os.environ.get("MAINTENANCE_SYNTHETIC_CATALOG_DB")
    session_service = service or SessionService(
        repository=(SqliteSyntheticKnowledgeRepository(catalog_path) if catalog_path else None)
    )
    interpretation_service = InterpretationService(session_service,
        adapter=interpretation_adapter or adapter_from_environment())
    report_service = ReportWorkflowService(
        session_service, adapter=interpretation_service.adapter,
        search_assistance_enabled=report_search_assistance_enabled,
        public_references_enabled=report_public_references_enabled,
    )

    @asynccontextmanager
    async def lifespan(_application: FastAPI):
        async def expire_sessions() -> None:
            while True:
                session_service.store.sweep_expired(now=session_service.clock())
                await asyncio.sleep(cleanup_interval)

        cleanup = asyncio.create_task(expire_sessions())
        try:
            yield
        finally:
            close = getattr(interpretation_service.adapter, "close", None)
            if close:
                close()
            cleanup.cancel()
            with suppress(asyncio.CancelledError):
                await cleanup
            session_service.store.clear()

    application = FastAPI(
        title="Maintenance Platform API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    application.state.session_service = session_service
    application.state.interpretation_service = interpretation_service
    application.state.report_service = report_service

    def transport_error(request, code, category, retry_mode, status_code):
        if request.url.path.startswith("/api/report-v1/"):
            return JSONResponse(status_code=status_code,
                content=report_error(code.value).model_dump(mode="json", exclude_none=True),
                headers={"Cache-Control": "no-store"})
        return _json_response(_error_envelope(code=code, category=category, retry_mode=retry_mode), status_code)

    @application.middleware("http")
    async def protect_transport(request: Request, call_next):  # type: ignore[no-untyped-def]
        if request.url.path.startswith("/api/"):
            content_type = request.headers.get("content-type", "")
            if request.method == "POST" and not content_type.lower().startswith(
                "application/json"
            ):
                return transport_error(request, ErrorCode.UNSUPPORTED_MEDIA_TYPE,
                    ErrorCategory.CONTRACT, RetryMode.NEW_REQUEST, 415)
            content_length = request.headers.get("content-length")
            if content_length is not None:
                try:
                    too_large = int(content_length) > MAX_REQUEST_BYTES
                except ValueError:
                    too_large = True
                if too_large:
                    return transport_error(request, ErrorCode.PAYLOAD_TOO_LARGE,
                        ErrorCategory.CONTRACT, RetryMode.NEW_REQUEST, 413)
            body = await request.body()
            if len(body) > MAX_REQUEST_BYTES:
                return transport_error(request, ErrorCode.PAYLOAD_TOO_LARGE,
                    ErrorCategory.CONTRACT, RetryMode.NEW_REQUEST, 413)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(RequestValidationError)
    async def request_validation_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        if _request.url.path.startswith("/api/report-v1/"):
            issues = sanitized_issues(exc.errors(), ReportRequest, prefix="", code="format_invalid")
            return JSONResponse(status_code=422, content=report_error("REQUEST_MALFORMED",
                issues=[ReportIssue(field_path=i.field_key, code="format_invalid") for i in issues]
                ).model_dump(mode="json", exclude_none=True), headers={"Cache-Control": "no-store"})
        if _request.url.path == "/api/interpretation-v1/session-operations":
            return JSONResponse(status_code=422, content=InterpretationResponse(status="unavailable",
                error_code="REQUEST_MALFORMED").model_dump(mode="json", exclude_none=True), headers={"Cache-Control": "no-store"})
        issues = sanitized_issues(exc.errors(), RequestEnvelope, prefix="", code="REQUEST_MALFORMED")
        return _json_response(
            _error_envelope(
                code=ErrorCode.REQUEST_MALFORMED,
                category=ErrorCategory.CONTRACT,
                retry_mode=RetryMode.NEW_REQUEST,
                field_issues=issues,
            ),
            422,
        )

    @application.exception_handler(Exception)
    async def internal_error_handler(
        _request: Request, _exc: Exception
    ) -> JSONResponse:
        if _request.url.path.startswith("/api/report-v1/"):
            return JSONResponse(status_code=500, content=report_error("TEMPORARY_PROCESSING_FAILURE"
                ).model_dump(mode="json", exclude_none=True), headers={"Cache-Control": "no-store"})
        return _json_response(
            _error_envelope(
                code=ErrorCode.TEMPORARY_PROCESSING_FAILURE,
                category=ErrorCategory.TEMPORARY,
                retry_mode=RetryMode.SAME_REQUEST,
                state_code=StateCode.E_05,
            ),
            500,
        )

    @application.post(
        "/api/v1/sessions/start",
        response_model=ResponseEnvelope,
        response_model_exclude_none=True,
    )
    def start_session(request: RequestEnvelope, response: Response) -> ResponseEnvelope:
        result = session_service.start(request)
        response.status_code = result.status_code
        return result.response

    @application.post(
        "/api/v1/session-operations",
        response_model=ResponseEnvelope,
        response_model_exclude_none=True,
    )
    def session_operation(
        request: RequestEnvelope, response: Response
    ) -> ResponseEnvelope:
        result = session_service.operate(request)
        response.status_code = result.status_code
        return result.response

    @application.post("/api/interpretation-v1/session-operations", response_model=InterpretationResponse,
                      response_model_exclude_none=True)
    def interpretation_operation(request: InterpretationRequest, response: Response) -> InterpretationResponse:
        result = interpretation_service.operate(request)
        response.status_code = result.status_code
        return result.response

    @application.post(
        "/api/v1/sessions/end",
        response_model=ResponseEnvelope,
        response_model_exclude_none=True,
    )
    def end_session(request: RequestEnvelope, response: Response) -> ResponseEnvelope:
        result = session_service.end(request)
        response.status_code = result.status_code
        return result.response

    @application.post("/api/report-v1/sessions/start", response_model=ReportResponse,
                      response_model_exclude_none=True)
    def start_report_session(request: ReportRequest, response: Response) -> ReportResponse:
        result = report_service.start(request)
        response.status_code = result.status_code
        return result.response

    @application.post("/api/report-v1/session-operations", response_model=ReportResponse,
                      response_model_exclude_none=True)
    def report_operation(request: ReportRequest, response: Response) -> ReportResponse:
        result = report_service.operate(request)
        response.status_code = result.status_code
        return result.response

    @application.post("/api/report-v1/sessions/end", response_model=ReportResponse,
                      response_model_exclude_none=True)
    def end_report_session(request: ReportRequest, response: Response) -> ReportResponse:
        result = report_service.end(request)
        response.status_code = result.status_code
        return result.response

    return application


app = create_app()
