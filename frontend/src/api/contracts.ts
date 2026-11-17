// Wire validation is independent of the mock screen model.
export const states = ['N-01', 'N-02', 'N-03', 'N-04', 'E-01', 'E-02', 'E-03', 'E-04', 'E-05', 'B-01', 'B-02', 'B-03'] as const
export const screens = ['SC-01', 'SC-02', 'SC-03', 'SC-04', 'SC-05', 'SC-06', 'SC-07'] as const
export const actions = ['enter_situation', 'edit_situation', 'answer_followup', 'mark_unknown', 'preserve_conflict', 'revise_question', 'review_summary', 'confirm_summary', 'review_evidence', 'select_evidence', 'remove_evidence', 'review_draft', 'search_knowledge', 'build_report', 'restart_situation', 'retry_same_request', 'retry_new_request', 'go_back', 'sync_state', 'acknowledge_notice', 'end_session'] as const
export const operations = ['start_session', 'choose_flow', 'submit_situation', 'answer_followup', 'prepare_summary', 'confirm_summary', 'revise_situation', 'search_knowledge', 'open_evidence', 'select_evidence', 'remove_evidence', 'build_report_draft', 'acknowledge_draft_review', 'acknowledge_policy_notice', 'restart_after_hold', 'sync_session_state', 'end_session'] as const
export type StateCode = typeof states[number]
export type ScreenCode = typeof screens[number]
export type AllowedAction = typeof actions[number]
export type Operation = typeof operations[number]
export type Flow = 'situation' | 'knowledge'
export type JsonValue = null | string | number | boolean | JsonValue[] | { [key: string]: JsonValue }
export type WireObject = { [key: string]: JsonValue }
export interface Versions {
  summary_version: number | null
  knowledge_version: number | null
  selection_version: number | null
  draft_version: number | null
  policy_version: string | null
  catalog_version: string | null
}
export interface Session extends WireObject {
  session_id: string
  current_flow: Flow
  current_screen: ScreenCode
  state_code: StateCode
  policy_version: string
  knowledge_catalog_version: string | null
}
export interface Snapshot {
  // Client-only opt-in projection keyed to current observations, never a v1 field.
  resolution_refs?: Record<string, 'answered' | 'unknown' | 'unavailable' | 'conflicting'>
  intake: WireObject | null
  observations: WireObject[]
  current_observation_ids: Record<string, string>
  followups: WireObject[]
  summary: WireObject | null
  knowledge_query: WireObject | null
  matches: WireObject[]
  selections: WireObject[]
  report_draft: WireObject | null
}
export interface RequestEnvelope {
  contract_version: 'v1'
  operation: Operation
  request_id: string
  client_screen: ScreenCode
  session_id?: string
  expected_state_code?: StateCode
  expected_versions?: Partial<Versions>
  payload: WireObject
}
export interface ApiError {
  code: string
  category: string
  message_key: string
  retryable: boolean
  retry_mode: 'same_request' | 'new_request' | 'new_session' | 'not_allowed'
  field_issues: { field_key: string; issue_code: string }[] | null
  current_versions: Versions | null
  recovery_actions: AllowedAction[]
}
export interface ResponseEnvelope {
  contract_version: 'v1'
  request_id: string | null
  outcome: 'completed' | 'needs_input' | 'blocked' | 'no_result' | 'unavailable' | 'conflict' | 'failed' | 'ended'
  state_code: StateCode | null
  current_screen: ScreenCode | null
  allowed_actions: AllowedAction[]
  session: Session | null
  policy_decision: WireObject | null
  data: WireObject | null
  effects: { effect: string; object_type: string; object_id: string; object_version: number | null }[]
  input_disposition: 'accepted' | 'held_in_session' | 'not_committed' | 'discarded' | 'not_received'
  error: ApiError | null
  replayed: boolean
}

export class InvalidResponse extends Error {
  constructor() { super('API_RESPONSE_INVALID') }
}
export function object(value: unknown): WireObject {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new InvalidResponse()
  return value as WireObject
}
function text(value: unknown): asserts value is string {
  if (typeof value !== 'string' || !value.trim()) throw new InvalidResponse()
}
function list(value: unknown): unknown[] {
  if (!Array.isArray(value)) throw new InvalidResponse()
  return value
}
function oneOf(value: unknown, options: readonly string[]) {
  if (typeof value !== 'string' || !options.includes(value)) throw new InvalidResponse()
}
function positive(value: unknown) {
  if (!Number.isSafeInteger(value) || (value as number) < 1) throw new InvalidResponse()
}
function strings(value: unknown) { list(value).forEach(text) }
function actionList(value: unknown) { list(value).forEach(v => oneOf(v, actions)) }
function nullable(value: unknown, validate: (v: unknown) => void) { if (value !== null) validate(value) }
export function versions(value: unknown): Versions {
  const v = { ...object(value) }
  for (const key of ['summary_version', 'knowledge_version', 'selection_version', 'draft_version', 'policy_version', 'catalog_version']) {
    if (!(key in v)) v[key] = null
  }
  for (const key of ['summary_version', 'knowledge_version', 'selection_version', 'draft_version']) nullable(v[key], positive)
  for (const key of ['policy_version', 'catalog_version']) nullable(v[key], text)
  return v as unknown as Versions
}
function validateTime(value: unknown) {
  const v = object(value)
  oneOf(v.time_kind, ['exact', 'approximate', 'relative', 'unknown'])
  if (v.time_kind === 'exact') text(v.timestamp)
  if (v.time_kind === 'approximate' || v.time_kind === 'relative') text(v.display_text)
  if (v.time_kind === 'relative') text(v.reference_time)
}
function validateObservation(v: WireObject) {
  text(v.field_key)
  oneOf(v.quality_state, ['observed', 'received', 'estimated', 'unknown', 'conflicting'])
  oneOf(v.value_kind, ['text', 'number', 'choice', 'boolean', 'time'])
  oneOf(v.origin_type, ['narrative', 'followup_answer'])
  text(v.origin_ref)
  if (v.quality_state === 'unknown') { if (v.value !== null) throw new InvalidResponse() }
  else if (v.value_kind === 'number') {
    if (typeof v.value !== 'number' || !Number.isFinite(v.value)) throw new InvalidResponse()
    text(v.unit); text(v.measurement_point); validateTime(v.observed_time)
  } else if (v.value_kind === 'boolean') {
    if (typeof v.value !== 'boolean') throw new InvalidResponse()
  } else if (v.value_kind === 'time') validateTime(v.value)
  else text(v.value)
  if (v.quality_state === 'conflicting') text(v.conflict_group_id)
}
function recordList(value: unknown, idKey: string, validate: (v: WireObject) => void): WireObject[] {
  const ids = new Set<string>()
  return list(value).map(item => {
    const v = object(item); text(v[idKey]); validate(v)
    const id = v[idKey] as string
    if (ids.has(id)) throw new InvalidResponse()
    ids.add(id); return v
  })
}
export function validateEvidenceCard(value: unknown): WireObject {
  const m = object(value)
  text(m.match_id); text(m.query_id); text(m.knowledge_id); positive(m.knowledge_version); positive(m.display_order)
  oneOf(m.relevance_level, ['direct', 'similar', 'reference'])
  oneOf(m.applicability_display, ['equipment_match', 'partial_match', 'unknown', 'not_directly_applicable'])
  strings(m.match_reason_codes); strings(m.limitation_refs)
  text(m.title); text(m.summary_text); strings(m.limitations)
  if (!(m.limitations as string[]).length || m.material_kind !== 'synthetic_validation' || m.review_state !== 'synthetic_only' || m.source_access_applicable !== false) throw new InvalidResponse()
  return m
}
export function snapshot(value: unknown): Snapshot {
  const v = object(value)
  nullable(v.intake, value => {
    const i = object(value); text(i.intake_id); text(i.original_narrative); text(i.observer_role)
    const e = object(i.equipment_context)
    oneOf(e.system_scope, ['sea_water_cooling']); oneOf(e.equipment_type, ['strainer'])
    oneOf(e.operating_state, ['running', 'stopped', 'standby', 'unknown']); validateTime(i.observation_time)
    strings(i.safety_responses)
    const safety = i.safety_responses as string[]
    oneOf(safety[0], ['clear', 'observed', 'unknown']); oneOf(safety[1], ['True', 'False'])
  })
  const observations = recordList(v.observations, 'observation_id', validateObservation)
  const current = object(v.current_observation_ids)
  const byId = new Map(observations.map(o => [o.observation_id, o]))
  for (const [field, id] of Object.entries(current)) {
    text(id)
    if (byId.get(id)?.field_key !== field) throw new InvalidResponse()
  }
  if (new Set(Object.values(current)).size !== observations.length) throw new InvalidResponse()
  const followups = recordList(v.followups, 'question_id', q => {
    text(q.target_field_key); text(q.template_key); positive(q.priority)
    oneOf(q.response_state, ['pending', 'answered', 'unknown', 'unavailable', 'conflicting'])
    nullable(q.observation_refs, strings)
    if (Array.isArray(q.observation_refs) && q.observation_refs.some(id => !byId.has(id))) throw new InvalidResponse()
  })
  nullable(v.summary, value => {
    const s = object(value); text(s.summary_id); text(s.intake_id); positive(s.summary_version)
    oneOf(s.confirmation_state, ['draft', 'confirmed', 'invalidated'])
    for (const k of ['observed_refs', 'received_refs', 'estimated_refs', 'unknown_refs', 'performed_action_refs', 'conflict_groups']) strings(s[k])
    text(s.reporting_status_ref)
    if (s.confirmation_state !== 'invalidated') {
      if (object(v.intake).intake_id !== s.intake_id) throw new InvalidResponse()
      for (const key of ['observed_refs', 'received_refs', 'estimated_refs', 'unknown_refs', 'performed_action_refs']) {
        if ((s[key] as string[]).some(id => !byId.has(id))) throw new InvalidResponse()
      }
      for (const [key, quality] of [['observed_refs', 'observed'], ['received_refs', 'received'], ['estimated_refs', 'estimated'], ['unknown_refs', 'unknown']]) {
        if ((s[key] as string[]).some(id => byId.get(id)?.quality_state !== quality)) throw new InvalidResponse()
      }
      if (byId.get(s.reporting_status_ref)?.field_key !== 'reporting_status' ||
          (s.performed_action_refs as string[]).some(id => byId.get(id)?.field_key !== 'performed_actions')) throw new InvalidResponse()
    }
  })
  nullable(v.knowledge_query, value => {
    const q = object(value); text(q.query_id); text(q.catalog_version)
    oneOf(q.entry_mode, ['direct', 'from_summary']); oneOf(q.knowledge_category, ['fault_knowledge', 'maintenance_knowledge'])
    strings(q.query_terms)
    if (q.entry_mode === 'direct') { text(q.question_text); if (q.summary_id != null || q.summary_version != null) throw new InvalidResponse() }
    else {
      const summary = object(v.summary)
      if (summary.confirmation_state !== 'confirmed' || summary.summary_id !== q.summary_id || summary.summary_version !== q.summary_version) throw new InvalidResponse()
    }
    if (q.context_observation_refs != null) {
      strings(q.context_observation_refs)
      if ((q.context_observation_refs as string[]).some(id => !byId.has(id))) throw new InvalidResponse()
    }
  })
  const matches = recordList(v.matches, 'match_id', m => {
    validateEvidenceCard(m)
    if (object(v.knowledge_query).query_id !== m.query_id) throw new InvalidResponse()
  })
  const selections = recordList(v.selections, 'selection_id', s => {
    text(s.match_id); text(s.summary_id); positive(s.summary_version)
    if (s.limitation_acknowledged !== true || !matches.some(m => m.match_id === s.match_id)) throw new InvalidResponse()
    const summary = object(v.summary)
    if (summary.confirmation_state !== 'confirmed' || summary.summary_id !== s.summary_id || summary.summary_version !== s.summary_version) throw new InvalidResponse()
  })
  nullable(v.report_draft, value => {
    const d = object(value); text(d.draft_id); positive(d.draft_version); text(d.summary_id); positive(d.summary_version)
    oneOf(d.draft_state, ['review_only', 'invalidated'])
    const s = object(v.summary)
    if (s.confirmation_state !== 'confirmed' || s.summary_id !== d.summary_id || s.summary_version !== d.summary_version) throw new InvalidResponse()
  })
  const result = { intake: v.intake as WireObject | null, observations, current_observation_ids: current as Record<string, string>, followups,
    summary: v.summary as WireObject | null, knowledge_query: v.knowledge_query as WireObject | null,
    matches, selections, report_draft: v.report_draft as WireObject | null }
  if (result.report_draft) reportSections(result)
  return result
}

export interface ReportSection { key: string; title: string; observations: WireObject[]; cards: WireObject[] }
export function reportSections(state: Snapshot): ReportSection[] {
  const draft = object(state.report_draft), summary = object(state.summary)
  if (draft.draft_state !== 'review_only' || summary.confirmation_state !== 'confirmed' ||
      summary.summary_id !== draft.summary_id || summary.summary_version !== draft.summary_version) throw new InvalidResponse()
  const spec: [string, string, string[]][] = [
    ['report.observed_refs', '직접 관찰', summary.observed_refs as string[]],
    ['report.received_refs', '전달받은 정보', summary.received_refs as string[]],
    ['report.estimated_refs', '추정', summary.estimated_refs as string[]],
    ['report.unknown_refs', '미확인·확인 불가', summary.unknown_refs as string[]],
    ['report.conflict_refs', '모순', summary.conflict_groups as string[]],
    ['report.reporting_status_ref', '책임자 보고 여부', [summary.reporting_status_ref as string]],
    ['report.performed_action_refs', '이미 수행된 승인 조치와 결과', summary.performed_action_refs as string[]],
    ['report.reviewed_evidence_refs', '검토된 실제 근거', []],
    ['report.synthetic_validation_refs', '가상 검증자료·실제 근거 아님', state.selections.map(s => s.selection_id as string)],
  ]
  const rendered = object(draft.rendered_sections)
  if (Object.keys(rendered).some(key => !spec.some(([known]) => key === known))) throw new InvalidResponse()
  function same(value: unknown, expected: string[]) { strings(value); if (JSON.stringify(value) !== JSON.stringify(expected)) throw new InvalidResponse() }
  same(draft.observation_refs, [...summary.observed_refs as string[], ...summary.received_refs as string[], ...summary.estimated_refs as string[]])
  same(draft.unknown_refs, [...summary.unknown_refs as string[], ...summary.conflict_groups as string[]])
  same(draft.performed_action_refs, summary.performed_action_refs as string[])
  same(draft.evidence_selection_refs ?? [], state.selections.map(s => s.selection_id as string))
  return spec.map(([key, title, expected]) => {
    const value = rendered[key] ?? ''
    if (typeof value !== 'string') throw new InvalidResponse()
    const refs = value === '' ? [] : value.split(',')
    same(refs, expected)
    if (key === 'report.synthetic_validation_refs') {
      const cards = refs.map(id => {
        const selection = state.selections.find(s => s.selection_id === id)
        const card = state.matches.find(m => m.match_id === selection?.match_id)
        if (!card || selection?.summary_id !== summary.summary_id || selection.summary_version !== summary.summary_version || selection.limitation_acknowledged !== true) throw new InvalidResponse()
        return validateEvidenceCard(card)
      })
      return { key, title, observations: [], cards }
    }
    const observations = refs.map(id => {
      const o = key === 'report.conflict_refs' ? state.observations.find(o => o.conflict_group_id === id) : state.observations.find(o => o.observation_id === id)
      if (!o || state.current_observation_ids[o.field_key as string] !== o.observation_id) throw new InvalidResponse()
      return o
    })
    return { key, title, observations, cards: [] }
  })
}

export function parseResponse(value: unknown): ResponseEnvelope {
  const v = { ...object(value) }
  // The established HTTP serializer omits nullable envelope fields.
  for (const key of ['request_id', 'state_code', 'current_screen', 'session', 'policy_decision', 'data', 'error']) {
    if (!(key in v)) v[key] = null
  }
  if (v.contract_version !== 'v1' || typeof v.replayed !== 'boolean') throw new InvalidResponse()
  nullable(v.request_id, text); nullable(v.state_code, code => oneOf(code, states)); nullable(v.current_screen, code => oneOf(code, screens))
  oneOf(v.outcome, ['completed', 'needs_input', 'blocked', 'no_result', 'unavailable', 'conflict', 'failed', 'ended'])
  oneOf(v.input_disposition, ['accepted', 'held_in_session', 'not_committed', 'discarded', 'not_received'])
  actionList(v.allowed_actions)
  nullable(v.session, value => {
    const s = object(value); text(s.session_id); oneOf(s.current_flow, ['situation', 'knowledge'])
    oneOf(s.state_code, states); oneOf(s.current_screen, screens); text(s.policy_version)
    nullable(s.knowledge_catalog_version, text)
    for (const k of ['created_at', 'last_activity_at', 'idle_expires_at', 'absolute_expires_at']) {
      text(s[k]); if (!Number.isFinite(Date.parse(s[k] as string))) throw new InvalidResponse()
    }
    if (s.state_code !== v.state_code || s.current_screen !== v.current_screen) throw new InvalidResponse()
  })
  nullable(v.policy_decision, value => {
    const p = object(value); text(p.decision_id); text(p.policy_version)
    oneOf(p.decision_code, ['allow', 'B-01', 'B-02', 'B-03']); actionList(p.allowed_actions)
  })
  list(v.effects).forEach(value => {
    const e = object(value); oneOf(e.effect, ['created', 'updated', 'invalidated', 'review_required', 'removed', 'deleted'])
    oneOf(e.object_type, ['session', 'situation_intake', 'observation', 'situation_summary', 'knowledge_query', 'evidence_match', 'evidence_selection', 'report_draft'])
    text(e.object_id); if (!('object_version' in e)) e.object_version = null
    nullable(e.object_version, positive)
  })
  nullable(v.data, value => {
    const d = object(value)
    if ('current_versions' in d) versions(d.current_versions)
    if ('snapshot' in d && d.snapshot !== null) snapshot(d.snapshot)
    if ('matches' in d) recordList(d.matches, 'match_id', validateEvidenceCard)
    if ('source_access_applicable' in d) validateEvidenceCard(d)
  })
  nullable(v.error, value => {
    const e = object(value); text(e.code); text(e.message_key)
    if (!('current_versions' in e)) e.current_versions = null
    if (!('field_issues' in e)) e.field_issues = null
    oneOf(e.category, ['contract', 'input', 'conflict', 'session', 'temporary', 'data_handling'])
    oneOf(e.retry_mode, ['same_request', 'new_request', 'new_session', 'not_allowed'])
    if (typeof e.retryable !== 'boolean') throw new InvalidResponse()
    actionList(e.recovery_actions); nullable(e.current_versions, versions)
    nullable(e.field_issues, v => list(v).forEach(value => { const f = object(value); text(f.field_key); text(f.issue_code) }))
  })
  if (['conflict', 'failed'].includes(v.outcome as string) && v.error === null) throw new InvalidResponse()
  if (v.outcome !== 'ended' && v.error === null && (v.session === null || v.state_code === null || v.current_screen === null)) throw new InvalidResponse()
  if (typeof v.state_code === 'string' && v.state_code.startsWith('B-') && v.data && object(v.data).snapshot != null) throw new InvalidResponse()
  return v as unknown as ResponseEnvelope
}
