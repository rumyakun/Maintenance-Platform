from __future__ import annotations

import pytest
from pydantic import ValidationError

from maintenance_platform.contracts import (
    ErrorDetail,
    RequestEnvelope,
    ResponseEnvelope,
)


def test_start_request_does_not_accept_session_id() -> None:
    with pytest.raises(ValidationError, match="cannot carry a session_id"):
        RequestEnvelope(
            contract_version="v1",
            operation="start_session",
            request_id="request-1",
            session_id="session-1",
            client_screen="SC-01",
        )


def test_session_operation_requires_session_id() -> None:
    with pytest.raises(ValidationError, match="session_id is required"):
        RequestEnvelope(
            contract_version="v1",
            operation="submit_situation",
            request_id="request-1",
            client_screen="SC-02",
        )


def test_request_rejects_unapproved_operation() -> None:
    with pytest.raises(ValidationError):
        RequestEnvelope(
            contract_version="v1",
            operation="diagnose_fault",
            request_id="request-1",
            session_id="session-1",
            client_screen="SC-02",
        )


def test_failed_response_requires_sanitized_error() -> None:
    with pytest.raises(ValidationError, match="require an error"):
        ResponseEnvelope(
            contract_version="v1",
            request_id="request-1",
            outcome="failed",
            allowed_actions=["retry_new_request"],
            effects=[],
            input_disposition="not_received",
            replayed=False,
        )


def test_error_contract_contains_codes_not_rejected_values() -> None:
    error = ErrorDetail(
        code="INPUT_REENTRY_REQUIRED",
        category="input",
        message_key="error.input.reentry_required",
        retryable=False,
        retry_mode="new_request",
        field_issues=[
            {"field_key": "original_narrative", "issue_code": "VESSEL_IDENTIFIER"}
        ],
        recovery_actions=["enter_situation"],
    )

    dumped = error.model_dump(mode="json")
    assert dumped["field_issues"] == [
        {"field_key": "original_narrative", "issue_code": "VESSEL_IDENTIFIER"}
    ]
    assert "input_value" not in str(dumped)
