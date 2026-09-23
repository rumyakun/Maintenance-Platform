from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from maintenance_platform.contracts.domain import SessionContext
from maintenance_platform.contracts.enums import FlowCode, ScreenCode, StateCode
from maintenance_platform.contracts.transport import ResponseEnvelope
from maintenance_platform.store import MemorySession, SessionExpired, SessionStore


NOW = datetime(2026, 9, 22, 9, 0, tzinfo=UTC)


def memory_session() -> MemorySession:
    return MemorySession(
        context=SessionContext(
            session_id="session-1",
            created_at=NOW,
            last_activity_at=NOW,
            idle_expires_at=NOW + timedelta(minutes=60),
            absolute_expires_at=NOW + timedelta(hours=24),
            current_flow=FlowCode.SITUATION,
            current_screen=ScreenCode.SC_01,
            state_code=StateCode.N_01,
            policy_version="policy-v1",
            copy_version="copy-v1",
            knowledge_catalog_version="catalog-v1",
        )
    )


def start_response() -> ResponseEnvelope:
    return ResponseEnvelope(
        contract_version="v1",
        request_id="start-1",
        outcome="completed",
        state_code="N-01",
        current_screen="SC-01",
        allowed_actions=["end_session"],
        session=memory_session().context,
        effects=[],
        input_disposition="accepted",
        replayed=False,
    )


def test_transaction_commits_only_when_callback_requests_it() -> None:
    store = SessionStore()
    store.create(
        request_id="start-1",
        payload_fingerprint="sha256:start",
        session=memory_session(),
        response=start_response(),
    )

    def rejected(working: MemorySession) -> tuple[str, bool]:
        working.context = working.context.model_copy(update={"state_code": "B-01"})
        return "rejected", False

    assert store.transact("session-1", now=NOW, callback=rejected) == "rejected"
    state = store.transact(
        "session-1",
        now=NOW,
        callback=lambda working: (working.context.state_code, False),
    )
    assert state == StateCode.N_01


def test_callback_exception_never_replaces_live_aggregate() -> None:
    store = SessionStore()
    store.create(
        request_id="start-1",
        payload_fingerprint="sha256:start",
        session=memory_session(),
        response=start_response(),
    )

    def failing(working: MemorySession) -> tuple[None, bool]:
        working.field_resolutions["phenomenon"] = "answered"  # type: ignore[assignment]
        raise RuntimeError("synthetic failure")

    with pytest.raises(RuntimeError, match="synthetic failure"):
        store.transact("session-1", now=NOW, callback=failing)

    fields = store.transact(
        "session-1",
        now=NOW,
        callback=lambda working: (working.field_resolutions, False),
    )
    assert fields == {}


def test_expiry_drops_session_and_start_cache_without_recovery_copy() -> None:
    store = SessionStore()
    store.create(
        request_id="start-1",
        payload_fingerprint="sha256:start",
        session=memory_session(),
        response=start_response(),
    )

    with pytest.raises(SessionExpired):
        store.transact(
            "session-1",
            now=NOW + timedelta(minutes=60),
            callback=lambda working: (working, False),
        )

    assert store.active_count() == 0
    assert store.start_cache_entry("start-1") is None


def test_failed_end_precondition_keeps_session_active() -> None:
    store = SessionStore()
    store.create(
        request_id="start-1",
        payload_fingerprint="sha256:start",
        session=memory_session(),
        response=start_response(),
    )

    result = store.transact_and_end(
        "session-1",
        now=NOW,
        callback=lambda working: ("conflict", False),
    )

    assert result == "conflict"
    assert store.active_count() == 1
