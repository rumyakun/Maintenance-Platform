"""Controlled codes defined by the approved phase-3 contracts."""

from enum import StrEnum


class FlowCode(StrEnum):
    SITUATION = "situation"
    KNOWLEDGE = "knowledge"


class ScreenCode(StrEnum):
    SC_01 = "SC-01"
    SC_02 = "SC-02"
    SC_03 = "SC-03"
    SC_04 = "SC-04"
    SC_05 = "SC-05"
    SC_06 = "SC-06"
    SC_07 = "SC-07"


class StateCode(StrEnum):
    N_01 = "N-01"
    N_02 = "N-02"
    N_03 = "N-03"
    N_04 = "N-04"
    E_01 = "E-01"
    E_02 = "E-02"
    E_03 = "E-03"
    E_04 = "E-04"
    E_05 = "E-05"
    B_01 = "B-01"
    B_02 = "B-02"
    B_03 = "B-03"


class DecisionCode(StrEnum):
    ALLOW = "allow"
    B_01 = "B-01"
    B_02 = "B-02"
    B_03 = "B-03"


class AllowedAction(StrEnum):
    ENTER_SITUATION = "enter_situation"
    EDIT_SITUATION = "edit_situation"
    ANSWER_FOLLOWUP = "answer_followup"
    MARK_UNKNOWN = "mark_unknown"
    PRESERVE_CONFLICT = "preserve_conflict"
    REVISE_QUESTION = "revise_question"
    REVIEW_SUMMARY = "review_summary"
    CONFIRM_SUMMARY = "confirm_summary"
    REVIEW_EVIDENCE = "review_evidence"
    SELECT_EVIDENCE = "select_evidence"
    REMOVE_EVIDENCE = "remove_evidence"
    REVIEW_DRAFT = "review_draft"
    SEARCH_KNOWLEDGE = "search_knowledge"
    BUILD_REPORT = "build_report"
    RESTART_SITUATION = "restart_situation"
    RETRY_SAME_REQUEST = "retry_same_request"
    RETRY_NEW_REQUEST = "retry_new_request"
    GO_BACK = "go_back"
    SYNC_STATE = "sync_state"
    ACKNOWLEDGE_NOTICE = "acknowledge_notice"
    END_SESSION = "end_session"


class OperatingState(StrEnum):
    RUNNING = "running"
    STOPPED = "stopped"
    STANDBY = "standby"
    UNKNOWN = "unknown"


class TimeKind(StrEnum):
    EXACT = "exact"
    APPROXIMATE = "approximate"
    RELATIVE = "relative"
    UNKNOWN = "unknown"


class ValueKind(StrEnum):
    TEXT = "text"
    NUMBER = "number"
    CHOICE = "choice"
    BOOLEAN = "boolean"
    TIME = "time"


class Trend(StrEnum):
    RISING = "rising"
    FALLING = "falling"
    FLUCTUATING = "fluctuating"
    STEADY = "steady"
    TEMPORARY = "temporary"
    UNKNOWN = "unknown"


class QualityState(StrEnum):
    OBSERVED = "observed"
    RECEIVED = "received"
    ESTIMATED = "estimated"
    UNKNOWN = "unknown"
    CONFLICTING = "conflicting"


class OriginType(StrEnum):
    NARRATIVE = "narrative"
    FOLLOWUP_ANSWER = "followup_answer"


class ResponseState(StrEnum):
    PENDING = "pending"
    ANSWERED = "answered"
    UNKNOWN = "unknown"
    UNAVAILABLE = "unavailable"
    CONFLICTING = "conflicting"


class ConfirmationState(StrEnum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    INVALIDATED = "invalidated"


class EntryMode(StrEnum):
    DIRECT = "direct"
    FROM_SUMMARY = "from_summary"


class KnowledgeCategory(StrEnum):
    FAULT_KNOWLEDGE = "fault_knowledge"
    MAINTENANCE_KNOWLEDGE = "maintenance_knowledge"


class SourceType(StrEnum):
    OFFICIAL_INVESTIGATION = "official_investigation"
    MANUFACTURER = "manufacturer"
    GENERAL_REFERENCE = "general_reference"


class RightsStatus(StrEnum):
    PUBLIC_METADATA_ONLY = "public_metadata_only"
    SUMMARY_ALLOWED = "summary_allowed"
    STORAGE_APPROVED = "storage_approved"
    UNKNOWN = "unknown"


class AccessStatus(StrEnum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    RESTRICTED = "restricted"
    UNCHECKED = "unchecked"


class RecordStatus(StrEnum):
    ACTIVE = "active"
    WITHDRAWN = "withdrawn"
    SUPERSEDED = "superseded"


class MaterialKind(StrEnum):
    REVIEWED_SOURCE = "reviewed_source"
    SYNTHETIC_VALIDATION = "synthetic_validation"


class EvidenceType(StrEnum):
    OFFICIAL = "official"
    MANUFACTURER = "manufacturer"
    GENERAL_REFERENCE = "general_reference"
    SYNTHETIC = "synthetic"


class ReviewState(StrEnum):
    EXPERT_REVIEWED = "expert_reviewed"
    INTERNALLY_PREPARED = "internally_prepared"
    SOURCE_UNCHECKED = "source_unchecked"
    SYNTHETIC_ONLY = "synthetic_only"


class ReviewResult(StrEnum):
    APPROVED = "approved"
    CHANGES_REQUIRED = "changes_required"
    WITHDRAWN = "withdrawn"
    PENDING = "pending"


class RelevanceLevel(StrEnum):
    DIRECT = "direct"
    SIMILAR = "similar"
    REFERENCE = "reference"


class ApplicabilityDisplay(StrEnum):
    EQUIPMENT_MATCH = "equipment_match"
    PARTIAL_MATCH = "partial_match"
    UNKNOWN = "unknown"
    NOT_DIRECTLY_APPLICABLE = "not_directly_applicable"


class DraftState(StrEnum):
    REVIEW_ONLY = "review_only"
    INVALIDATED = "invalidated"


class OperationCode(StrEnum):
    START_SESSION = "start_session"
    CHOOSE_FLOW = "choose_flow"
    SUBMIT_SITUATION = "submit_situation"
    ANSWER_FOLLOWUP = "answer_followup"
    PREPARE_SUMMARY = "prepare_summary"
    CONFIRM_SUMMARY = "confirm_summary"
    REVISE_SITUATION = "revise_situation"
    SEARCH_KNOWLEDGE = "search_knowledge"
    OPEN_EVIDENCE = "open_evidence"
    SELECT_EVIDENCE = "select_evidence"
    REMOVE_EVIDENCE = "remove_evidence"
    BUILD_REPORT_DRAFT = "build_report_draft"
    ACKNOWLEDGE_DRAFT_REVIEW = "acknowledge_draft_review"
    ACKNOWLEDGE_POLICY_NOTICE = "acknowledge_policy_notice"
    RESTART_AFTER_HOLD = "restart_after_hold"
    SYNC_SESSION_STATE = "sync_session_state"
    END_SESSION = "end_session"


class Outcome(StrEnum):
    COMPLETED = "completed"
    NEEDS_INPUT = "needs_input"
    BLOCKED = "blocked"
    NO_RESULT = "no_result"
    UNAVAILABLE = "unavailable"
    CONFLICT = "conflict"
    FAILED = "failed"
    ENDED = "ended"


class InputDisposition(StrEnum):
    ACCEPTED = "accepted"
    HELD_IN_SESSION = "held_in_session"
    NOT_COMMITTED = "not_committed"
    DISCARDED = "discarded"
    NOT_RECEIVED = "not_received"


class ErrorCategory(StrEnum):
    CONTRACT = "contract"
    INPUT = "input"
    CONFLICT = "conflict"
    SESSION = "session"
    TEMPORARY = "temporary"
    DATA_HANDLING = "data_handling"


class RetryMode(StrEnum):
    SAME_REQUEST = "same_request"
    NEW_REQUEST = "new_request"
    NEW_SESSION = "new_session"
    NOT_ALLOWED = "not_allowed"


class ErrorCode(StrEnum):
    REQUEST_MALFORMED = "REQUEST_MALFORMED"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
    UNKNOWN_OPERATION = "UNKNOWN_OPERATION"
    INPUT_REENTRY_REQUIRED = "INPUT_REENTRY_REQUIRED"
    REQUIRED_FIELD_MISSING = "REQUIRED_FIELD_MISSING"
    VALUE_FORMAT_INVALID = "VALUE_FORMAT_INVALID"
    STATE_TRANSITION_CONFLICT = "STATE_TRANSITION_CONFLICT"
    SUMMARY_VERSION_CONFLICT = "SUMMARY_VERSION_CONFLICT"
    KNOWLEDGE_VERSION_CONFLICT = "KNOWLEDGE_VERSION_CONFLICT"
    POLICY_VERSION_CONFLICT = "POLICY_VERSION_CONFLICT"
    REQUEST_ID_REUSE_CONFLICT = "REQUEST_ID_REUSE_CONFLICT"
    SESSION_EXPIRED = "SESSION_EXPIRED"
    SESSION_UNAVAILABLE = "SESSION_UNAVAILABLE"
    TEMPORARY_PROCESSING_FAILURE = "TEMPORARY_PROCESSING_FAILURE"
    SOURCE_ACCESS_CHECK_FAILED = "SOURCE_ACCESS_CHECK_FAILED"
    PERSISTENCE_POLICY_VIOLATION = "PERSISTENCE_POLICY_VIOLATION"
    DATA_HANDLING_INCIDENT = "DATA_HANDLING_INCIDENT"
