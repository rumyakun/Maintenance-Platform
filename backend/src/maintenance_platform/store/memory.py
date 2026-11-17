"""Atomic in-memory session store used only by the phase-5 single process.

The store never writes to disk.  A transaction receives a deep copy and only
replaces the live aggregate when the callback explicitly requests a commit.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
from threading import RLock
from typing import Callable, TypeVar

from maintenance_platform.contracts.interpretation import InterpretationDraft

from maintenance_platform.contracts.domain import (
    EvidenceMatch,
    EvidenceSelection,
    KnowledgeQuery,
    PolicyDecision,
    ReportDraft,
    SessionContext,
    SituationSummary,
    SituationIntake,
    ObservationItem,
    FollowupExchange,
)
from maintenance_platform.contracts.transport import ResponseEnvelope
from maintenance_platform.contracts.report_workflow import (
    DraftReview, ReportDocument, ReportRecord, ReportResponse, ReportSummary,
    GuidedReport, MaterialLookup, MaterialSearch, MaterialSelection, ReportIntakeAnalysis, SearchAssistance,
)
from maintenance_platform.rules.session import FieldResolution, SessionVersions


class SessionExpired(LookupError):
    pass


class SessionUnavailable(LookupError):
    pass


class RequestIdConflict(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class CachedOperation:
    operation: str
    payload_fingerprint: str
    state_code: str
    replay_guard_versions: SessionVersions
    response: ResponseEnvelope


@dataclass(slots=True)
class ReportReceipt:
    fingerprint: str
    version: int
    response: ReportResponse | None


@dataclass(slots=True)
class ReportSessionData:
    version: int = 0
    record_version: int = 0
    record: ReportRecord | None = None
    summary: ReportSummary | None = None
    draft: ReportDocument | None = None
    review: DraftReview | None = None
    next_summary_version: int = 1
    next_draft_version: int = 1
    receipts: dict[str, ReportReceipt] = field(default_factory=dict)
    browse: bool = False
    search: MaterialSearch | None = None
    selections: list[MaterialSelection] = field(default_factory=list)
    assistance: SearchAssistance | None = None
    assistance_call_count: int = 0
    assistance_last_started_at: datetime | None = None
    intake: ReportIntakeAnalysis | None = None
    intake_attempted: bool = False
    intake_material_ids: tuple[str, ...] = ()
    intake_catalog_version: str | None = None
    material_review_pending: bool = False
    guided: GuidedReport | None = None
    lookup: MaterialLookup | None = None


@dataclass(slots=True)
class MemorySession:
    context: SessionContext
    workflow_contract: str = "v1"
    report_workflow: ReportSessionData | None = None
    intake: SituationIntake | None = None
    observations: dict[str, ObservationItem] = field(default_factory=dict)
    current_observation_ids: dict[str, str] = field(default_factory=dict)
    followups: dict[str, FollowupExchange] = field(default_factory=dict)
    pending_question_ids: dict[str, str] = field(default_factory=dict)
    field_resolutions: dict[str, FieldResolution] = field(default_factory=dict)
    summary: SituationSummary | None = None
    knowledge_query: KnowledgeQuery | None = None
    evidence_matches: dict[str, EvidenceMatch] = field(default_factory=dict)
    evidence_selections: dict[str, EvidenceSelection] = field(default_factory=dict)
    report_draft: ReportDraft | None = None
    policy_decision: PolicyDecision | None = None
    selection_version: int | None = None
    next_summary_version: int = 1
    next_draft_version: int = 1
    requests: dict[str, CachedOperation] = field(default_factory=dict)
    interpretation_generation: int = 0
    interpretation_draft: InterpretationDraft | None = None
    # Content-free receipts survive invalidation, preventing deleted-input replay.
    interpretation_receipts: dict[str, dict[str, object]] = field(default_factory=dict)
    interpretation_call_count: int = 0
    interpretation_last_started_at: datetime | None = None

    def versions(self) -> SessionVersions:
        knowledge_version = None
        if self.evidence_matches:
            knowledge_version = max(
                match.knowledge_version for match in self.evidence_matches.values()
            )
        return SessionVersions(
            summary_version=(
                self.summary.summary_version if self.summary is not None else None
            ),
            knowledge_version=knowledge_version,
            selection_version=self.selection_version,
            draft_version=(
                self.report_draft.draft_version
                if self.report_draft is not None
                else None
            ),
            policy_version=self.context.policy_version,
            catalog_version=self.context.knowledge_catalog_version,
        )


@dataclass(frozen=True, slots=True)
class StartCacheEntry:
    payload_fingerprint: str
    session_id: str
    response: ResponseEnvelope | ReportResponse


T = TypeVar("T")
Transaction = Callable[[MemorySession], tuple[T, bool]]


class SessionStore:
    """Thread-safe, process-local T-data store without recovery history."""

    def __init__(self) -> None:
        self._sessions: dict[str, MemorySession] = {}
        self._start_cache: dict[str, StartCacheEntry] = {}
        self._lock = RLock()

    def create(
        self,
        *,
        request_id: str,
        payload_fingerprint: str,
        session: MemorySession,
        response: ResponseEnvelope | ReportResponse,
    ) -> None:
        with self._lock:
            if request_id in self._start_cache:
                raise RequestIdConflict("request_id already exists")
            if session.context.session_id in self._sessions:
                raise ValueError("duplicate session_id")
            self._sessions[session.context.session_id] = deepcopy(session)
            self._start_cache[request_id] = StartCacheEntry(
                payload_fingerprint=payload_fingerprint,
                session_id=session.context.session_id,
                response=response.model_copy(deep=True),
            )

    def start_once(
        self, *, request_id: str, payload_fingerprint: str, now: datetime,
        factory: Callable[[], tuple[MemorySession, ResponseEnvelope | ReportResponse]],
    ) -> ResponseEnvelope | ReportResponse:
        """Lookup, expiry, conflict check and creation share one lock."""
        with self._lock:
            entry = self._start_cache.get(request_id)
            if entry is not None:
                self._active_session(entry.session_id, now)
                if entry.payload_fingerprint != payload_fingerprint:
                    raise RequestIdConflict("request_id already exists")
                return entry.response.model_copy(update={"replayed": True}, deep=True)
            session, response = factory()
            self.create(request_id=request_id, payload_fingerprint=payload_fingerprint,
                        session=session, response=response)
            return response

    def sweep_expired(self, *, now: datetime) -> int:
        """Physically discard abandoned sessions without retaining tombstones."""
        with self._lock:
            expired = [key for key, item in self._sessions.items()
                       if now >= min(item.context.idle_expires_at, item.context.absolute_expires_at)]
            for key in expired:
                self._discard(key)
            return len(expired)

    def _discard(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)
        for request_id, entry in tuple(self._start_cache.items()):
            if entry.session_id == session_id:
                self._start_cache.pop(request_id, None)

    def transact(
        self,
        session_id: str,
        *,
        now: datetime,
        callback: Transaction[T],
    ) -> T:
        with self._lock:
            live = self._active_session(session_id, now)
            working = deepcopy(live)
            result, commit = callback(working)
            if commit:
                self._sessions[session_id] = working
            return result

    def end(self, session_id: str, *, now: datetime) -> MemorySession:
        with self._lock:
            live = self._active_session(session_id, now)
            removed = self._sessions.pop(session_id)
            for request_id, entry in tuple(self._start_cache.items()):
                if entry.session_id == session_id:
                    self._start_cache.pop(request_id, None)
            return deepcopy(removed)

    def transact_and_end(
        self,
        session_id: str,
        *,
        now: datetime,
        callback: Callable[[MemorySession], tuple[T, bool]],
    ) -> T:
        """Validate and remove an active session under one lock acquisition."""

        with self._lock:
            live = self._active_session(session_id, now)
            working = deepcopy(live)
            result, remove = callback(working)
            if remove:
                self._sessions.pop(session_id, None)
                for request_id, entry in tuple(self._start_cache.items()):
                    if entry.session_id == session_id:
                        self._start_cache.pop(request_id, None)
            return result

    def active_count(self) -> int:
        with self._lock:
            return len(self._sessions)

    def _active_session(self, session_id: str, now: datetime) -> MemorySession:
        live = self._sessions.get(session_id)
        if live is None:
            raise SessionUnavailable(session_id)
        context = live.context
        if now >= context.idle_expires_at or now >= context.absolute_expires_at:
            self._discard(session_id)
            raise SessionExpired(session_id)
        return live

    def clear(self) -> None:
        """Test/application-lifecycle helper; never persists a recovery copy."""

        with self._lock:
            self._sessions.clear()
            self._start_cache.clear()
