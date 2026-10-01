"""Read-only projections for the phase-7 client; never expand business authority."""

from maintenance_platform.contracts.enums import (
    AllowedAction as A, ConfirmationState, EntryMode, FlowCode, StateCode,
)
from maintenance_platform.contracts.transport import SessionSnapshot
from maintenance_platform.rules import allowed_actions_for, evaluate_situation_progress, SituationFieldState
from maintenance_platform.store import MemorySession


def context_actions(session: MemorySession) -> tuple[A, ...]:
    state = StateCode(session.context.state_code)
    if state in {StateCode.B_01, StateCode.B_02, StateCode.B_03, StateCode.E_05}:
        return allowed_actions_for(state)
    actions = [A.END_SESSION, A.SYNC_STATE]
    summary = session.summary
    confirmed = summary is not None and summary.confirmation_state == ConfirmationState.CONFIRMED
    if state == StateCode.N_01:
        actions.append(A.ENTER_SITUATION if session.context.current_flow == FlowCode.SITUATION else A.REVISE_QUESTION)
    editable = state in {StateCode.N_01, StateCode.N_02, StateCode.N_03, StateCode.N_04, StateCode.E_01, StateCode.E_02}
    if editable and (summary is None or summary.confirmation_state == ConfirmationState.INVALIDATED):
        if session.intake is not None:
            actions.append(A.EDIT_SITUATION)
        if session.pending_question_ids and state in {StateCode.N_02, StateCode.E_01, StateCode.E_02}:
            actions.extend([A.ANSWER_FOLLOWUP, A.MARK_UNKNOWN])
        progress = evaluate_situation_progress(tuple(
            SituationFieldState(field_key=k, resolution=v) for k, v in session.field_resolutions.items()
        ))
        if state == StateCode.N_03 and progress.state_code == StateCode.N_03:
            actions.append(A.REVIEW_SUMMARY)
    if summary is not None and summary.confirmation_state == ConfirmationState.DRAFT and state == StateCode.N_03:
        actions.extend([A.REVIEW_SUMMARY, A.CONFIRM_SUMMARY])
    if summary is not None and state in {StateCode.N_02, StateCode.N_03, StateCode.N_04, StateCode.E_01, StateCode.E_02, StateCode.E_03}:
        actions.append(A.EDIT_SITUATION)
    if (session.context.current_flow == FlowCode.KNOWLEDGE or confirmed or
            (session.knowledge_query is not None and session.knowledge_query.entry_mode == EntryMode.DIRECT)):
        actions.extend([A.REVISE_QUESTION, A.SEARCH_KNOWLEDGE])
    if session.evidence_matches:
        actions.extend([A.REVIEW_EVIDENCE, A.GO_BACK])
        if confirmed and session.knowledge_query is not None and session.knowledge_query.entry_mode == EntryMode.FROM_SUMMARY:
            actions.append(A.SELECT_EVIDENCE)
    if confirmed:
        actions.append(A.BUILD_REPORT)
        if session.evidence_selections:
            actions.append(A.REMOVE_EVIDENCE)
        if session.report_draft is not None:
            actions.append(A.REVIEW_DRAFT)
    # Public API has no preserve_conflict operation. Do not advertise it.
    return tuple(dict.fromkeys(actions))


def current_snapshot(session: MemorySession) -> SessionSnapshot | None:
    if StateCode(session.context.state_code) in {StateCode.B_01, StateCode.B_02, StateCode.B_03}:
        return None
    current_ids = set(session.current_observation_ids.values())
    followups = [q for q in session.followups.values()
                 if q.question_id in session.pending_question_ids.values()
                 or current_ids.intersection(q.observation_refs or [])]
    return SessionSnapshot(
        intake=session.intake,
        observations=[session.observations[key] for key in session.current_observation_ids.values()],
        current_observation_ids=dict(session.current_observation_ids),
        followups=sorted(followups, key=lambda q: (q.priority, q.question_id)),
        summary=session.summary, knowledge_query=session.knowledge_query,
        matches=sorted(session.evidence_matches.values(), key=lambda m: m.display_order),
        selections=list(session.evidence_selections.values()), report_draft=session.report_draft,
    )
