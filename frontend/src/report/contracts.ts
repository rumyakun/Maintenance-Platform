import { InvalidResponse, states, screens } from '../api/contracts'
import { validateMaterials, validateSearch, type Material, type SearchFields, type SearchConditions, type Review, type Selection } from './searchContracts'

export type Resolution = 'missing' | 'answered' | 'unknown' | 'unavailable' | 'conflicting'
export type Quality = 'observed' | 'received' | 'estimated'
export interface Answer<T = string> { resolution: Resolution; value?: T }
export interface TimeValue { time_kind: 'exact' | 'approximate' | 'relative'; timestamp?: string; display_text?: string; reference_time?: string }
export type TimeAnswer = Answer<TimeValue>
export const factFields = ['description', 'phenomenon', 'onset_time', 'trend', 'operating_context', 'recent_change', 'environment', 'measurement', 'alarm', 'reporting', 'performed_action', 'related_observation', 'impact_scope', 'unknown_items'] as const
export type FactField = typeof factFields[number]
export interface Fact {
  entry_id: string; field_key: FactField; content: Answer; quality_state?: Quality; context_key?: string
  source_span?: { start: number; end: number }; occurrence_time?: TimeAnswer
  received?: { role: Answer; time: TimeAnswer }
  measurement?: { numeric_value?: number; unit: Answer; measurement_point: Answer; instrument_source: Answer; time: TimeAnswer }
  reporting?: { target_role: Answer; time: TimeAnswer }
  performed_action?: { time: TimeAnswer; observed_result: Answer; approval: Answer }
  comparison?: { baseline: Answer; time: TimeAnswer }
}
export interface RecordData {
  observer_role: string
  equipment_context: { system_scope: 'sea_water_cooling'; equipment_type: 'strainer'; functional_label: string; functional_location?: string; operating_state: Answer }
  original_description: string; observation_time: TimeAnswer
  safety: { safety_concern: 'clear' | 'observed' | 'unknown'; immediate_risk_concern: boolean }
  memo?: string; measurement_status: Answer; alarm_status: Answer; reporting_status: Answer; action_status: Answer
  entries: Fact[]
}
export const operations = ['start_session', 'update_report', 'prepare_summary', 'confirm_summary', 'build_report_draft', 'acknowledge_draft_review', 'sync_session_state', 'restart_after_hold', 'end_session', 'search_materials', 'select_material', 'remove_material', 'request_search_assistance', 'discard_search_assistance', 'apply_search_assistance', 'analyze_report_intake', 'review_report_materials', 'begin_guided_report', 'answer_guided_report', 'compose_guided_draft', 'update_guided_author', 'lookup_materials'] as const
export type Operation = typeof operations[number]
const intakeFields = ['observer_role', 'observation_time', 'phenomenon', 'onset_time', 'trend', 'operating_context', 'recent_change', 'operating_state', 'alarm_status', 'reporting_status', 'action_status'] as const
export interface IntakeAnalysis { status: 'pending' | 'review_ready' | 'unavailable'; source: string; excerpts: { field: typeof intakeFields[number]; quote: string }[]; reference_time?: string }
export type MaterialDecision = { match_id: string; decision: 'omit' } | { match_id: string; decision: 'accept'; limitation_acknowledged: true }
export const guidedQuestions = {
  persistence: '현재도 차압 표시 변동이 지속되나요?',
  temperature_values: '냉각수 온도는 이전 몇 도에서 현재 몇 도로 변했나요? 상승량만 알아도 적어 주세요.',
  operating_state: '이상을 확인했을 때 장비가 운전 중이었나요?',
  observation_time: '이상 현상을 처음 확인한 때는 언제인가요?',
  observed_change: '표시나 계기에서 어떤 변화가 보였나요?',
} as const
export interface PublicReference {
  match_id: string; review_state: 'expert_review_pending'; matches_query: boolean
  source: {
    reference_id: string; reference_version: number; title: string; publisher_document: string
    source_kind: 'safety_digest' | 'accident_report' | 'manufacturer_description'
    locator: string; summary: string; limitation: string; url: string; link_label: string
    link_hint?: string; attribution?: string
  }
}
export interface GuidedReport {
  stage: 'intake' | 'analyzing' | 'question' | 'finding' | 'candidates' | 'draft'
  observation?: string; question?: keyof typeof guidedQuestions; answer?: string; catalog_version?: string
  cards: Material[]; public_references?: PublicReference[]; model_used: boolean; author_role?: string
  questions?: (keyof typeof guidedQuestions)[]; excerpts?: string[]; analysis_status?: 'pending' | 'complete' | 'unavailable'
}
export interface MaterialLookup { query?: string; catalog_version: string; cards: Material[]; public_references?: PublicReference[] }
export interface Issue { field_path: string; code: 'required' | 'conflicting' | 'format_invalid' | 'prohibited' }
export interface Section { section_id: string; title: string; field_refs: string[]; entry_refs: string[]; empty_message_key?: string; selection_refs?: string[] }
export interface Snapshot extends SearchFields {
  record?: RecordData; record_version: number; issues: Issue[]
  summary?: { summary_id: string; summary_version: number; record_version: number; entry_refs: string[]; confirmed: boolean }
  draft?: { draft_id: string; draft_version: number; record_version: number; summary_id: string; summary_version: number; sections: Section[] }
  review?: { draft_id: string; draft_version: number }
  evidence_selection_refs: string[]
  intake?: IntakeAnalysis; material_review_pending?: true
  guided?: GuidedReport; lookup?: MaterialLookup
}
export interface ReportResponse {
  contract_version: 'report-v1'; request_id?: string; outcome: 'completed' | 'needs_input' | 'blocked' | 'conflict' | 'failed' | 'ended'
  state_code?: string; session?: { session_id: string; state_code: string; current_screen: string; current_flow: 'situation' | 'knowledge' }
  version?: number; allowed_operations: Operation[]; snapshot?: Snapshot; handoff_allowed?: true; error_code?: string; field_issues: Issue[]
  input_disposition: 'accepted' | 'not_committed' | 'discarded' | 'not_received'; replayed: boolean
}
export interface ReportRequest { contract_version: 'report-v1'; operation: Operation; request_id: string; session_id?: string; expected_version?: number; record?: RecordData; handoff_requested?: true; mode?: 'browse' | 'guided'; search?: SearchConditions; assistance_input?: Pick<SearchConditions, 'question' | 'safety'>; assistance_id?: string; reviews?: Review[]; match_id?: string; limitation_acknowledged?: boolean; selection_id?: string; narrative?: string; intake_safety?: RecordData['safety']; material_decisions?: MaterialDecision[]; lookup_query?: string; author_role?: string }
export const sectionTitles = ['기본 정보', '관찰 현상', '계측 기록', '운전·환경 맥락', '관련 경보·연관 관찰', '전달받은 정보', '사용자 추정', '안전 관련 응답', '책임자 보고 상태', '기수행 조치', '미확인·확인 불가·상충', '선택한 참고자료']

type Obj = Record<string, unknown>
function obj(value: unknown): Obj { if (!value || typeof value !== 'object' || Array.isArray(value)) throw new InvalidResponse(); return value as Obj }
function keys(v: Obj, allowed: string[]) { if (Object.keys(v).some(k => !allowed.includes(k))) throw new InvalidResponse() }
function text(v: unknown) { if (typeof v !== 'string' || !v.trim()) throw new InvalidResponse() }
function integer(v: unknown, min = 0) { if (!Number.isSafeInteger(v) || (v as number) < min) throw new InvalidResponse() }
function choice(v: unknown, allowed: readonly string[]) { if (typeof v !== 'string' || !allowed.includes(v)) throw new InvalidResponse() }
function array(v: unknown): unknown[] { if (!Array.isArray(v)) throw new InvalidResponse(); return v }
function strings(v: unknown): string[] { const a = array(v); a.forEach(text); return a as string[] }
function bool(v: unknown) { if (typeof v !== 'boolean') throw new InvalidResponse() }
function timestamp(v: unknown) { text(v); if (!/(?:Z|[+-]\d{2}:\d{2})$/.test(v as string) || !Number.isFinite(Date.parse(v as string))) throw new InvalidResponse() }
export function known(a: Answer<unknown>) { return a.resolution === 'answered' || a.resolution === 'conflicting' }
function answer(value: unknown, time = false, allowed?: string[]) {
  const v = obj(value); keys(v, ['resolution', 'value']); choice(v.resolution, ['missing', 'answered', 'unknown', 'unavailable', 'conflicting'])
  const has = v.resolution === 'answered' || v.resolution === 'conflicting'
  if (has !== ('value' in v)) throw new InvalidResponse()
  if (!has) return
  if (!time) { text(v.value); if (allowed) choice(v.value, allowed); return }
  const t = obj(v.value); keys(t, ['time_kind', 'timestamp', 'display_text', 'reference_time']); choice(t.time_kind, ['exact', 'approximate', 'relative'])
  if (t.time_kind === 'exact') timestamp(t.timestamp); else text(t.display_text)
  if (t.time_kind === 'relative') timestamp(t.reference_time)
  if ('timestamp' in t) timestamp(t.timestamp)
  if ('reference_time' in t) timestamp(t.reference_time)
}
function context(value: unknown, spec: Record<string, boolean | string[]>) {
  const v = obj(value); keys(v, Object.keys(spec))
  for (const [key, type] of Object.entries(spec)) answer(v[key], type === true, Array.isArray(type) ? type : undefined)
}
export function parseRecord(value: unknown): RecordData {
  const v = obj(value); keys(v, ['observer_role', 'equipment_context', 'original_description', 'observation_time', 'safety', 'memo', 'measurement_status', 'alarm_status', 'reporting_status', 'action_status', 'entries'])
  text(v.observer_role); text(v.original_description); if ('memo' in v) text(v.memo)
  const e = obj(v.equipment_context); keys(e, ['system_scope', 'equipment_type', 'functional_label', 'functional_location', 'operating_state'])
  choice(e.system_scope, ['sea_water_cooling']); choice(e.equipment_type, ['strainer']); text(e.functional_label)
  if ('functional_location' in e) text(e.functional_location)
  answer(e.operating_state, false, ['running', 'stopped', 'standby']); answer(v.observation_time, true)
  const s = obj(v.safety); keys(s, ['safety_concern', 'immediate_risk_concern']); choice(s.safety_concern, ['clear', 'observed', 'unknown']); bool(s.immediate_risk_concern)
  for (const [key, options] of Object.entries({ measurement_status: ['recorded', 'none'], alarm_status: ['present', 'none'], reporting_status: ['reported', 'not_reported'], action_status: ['performed', 'none'] })) answer(v[key], false, options)
  const entries = array(v.entries); if (!entries.length || entries.length > 128) throw new InvalidResponse()
  const ids = new Set<string>(); let descriptions = 0
  for (const value of entries) {
    const f = obj(value); keys(f, ['entry_id', 'field_key', 'content', 'quality_state', 'context_key', 'source_span', 'occurrence_time', 'received', 'measurement', 'reporting', 'performed_action', 'comparison'])
    text(f.entry_id); if (ids.has(f.entry_id as string)) throw new InvalidResponse(); ids.add(f.entry_id as string)
    choice(f.field_key, factFields); answer(f.content); const a = obj(f.content), has = ['answered', 'conflicting'].includes(a.resolution as string)
    if (has !== ('quality_state' in f)) throw new InvalidResponse()
    if (has) choice(f.quality_state, ['observed', 'received', 'estimated'])
    if ('context_key' in f) text(f.context_key)
    if ('source_span' in f) { const span = obj(f.source_span); keys(span, ['start', 'end']); integer(span.start); integer(span.end, 1); if ((span.end as number) <= (span.start as number) || (span.end as number) > Array.from(v.original_description as string).length) throw new InvalidResponse() }
    if (f.field_key === 'description') { descriptions++; if (!has || !('source_span' in f)) throw new InvalidResponse() }
    if ('occurrence_time' in f) answer(f.occurrence_time, true)
    if ('received' in f) { if (f.quality_state !== 'received') throw new InvalidResponse(); context(f.received, { role: false, time: true }) }
    if ('reporting' in f) { if (f.field_key !== 'reporting') throw new InvalidResponse(); context(f.reporting, { target_role: false, time: true }) }
    if ('performed_action' in f) { if (f.field_key !== 'performed_action') throw new InvalidResponse(); context(f.performed_action, { time: true, observed_result: false, approval: ['approved', 'not_approved'] }) }
    if ('comparison' in f) context(f.comparison, { baseline: false, time: true })
    if ('measurement' in f) {
      if (f.field_key !== 'measurement') throw new InvalidResponse()
      const m = obj(f.measurement); keys(m, ['numeric_value', 'unit', 'measurement_point', 'instrument_source', 'time'])
      for (const key of ['unit', 'measurement_point', 'instrument_source']) answer(m[key]); answer(m.time, true)
      if ('numeric_value' in m && (typeof m.numeric_value !== 'number' || !Number.isFinite(m.numeric_value) || obj(m.unit).resolution !== 'answered' || obj(m.measurement_point).resolution !== 'answered' || obj(m.time).resolution === 'missing' || obj(m.time).resolution === 'conflicting')) throw new InvalidResponse()
    }
    if (!has && !['alarm', 'reporting', 'performed_action'].includes(f.field_key as string) && (['received', 'measurement', 'reporting', 'performed_action', 'comparison'].some(key => key in f) || ('occurrence_time' in f && obj(f.occurrence_time).resolution !== 'missing'))) throw new InvalidResponse()
  }
  if (!descriptions) throw new InvalidResponse()
  for (const [field, status, present] of [['measurement', 'measurement_status', 'recorded'], ['alarm', 'alarm_status', 'present'], ['reporting', 'reporting_status', 'reported'], ['performed_action', 'action_status', 'performed']]) {
    const items = entries.map(obj).filter(e => e.field_key === field), state = obj(v[status])
    if (items.length && state.resolution === 'answered' && state.value !== present) throw new InvalidResponse()
    if (['unknown', 'unavailable'].includes(state.resolution as string) && items.some(e => ['answered', 'conflicting'].includes(obj(e.content).resolution as string) || 'reporting' in e || 'performed_action' in e || ('occurrence_time' in e && obj(e.occurrence_time).resolution !== 'missing'))) throw new InvalidResponse()
  }
  return v as unknown as RecordData
}
export function answerPaths(value: unknown, path = 'record'): string[] {
  if (!value || typeof value !== 'object') return []
  if (Array.isArray(value)) return value.flatMap((v, i) => answerPaths(v, `${path}.${i}`))
  const v = value as Obj
  if ('resolution' in v) return ['unknown', 'unavailable', 'conflicting'].includes(v.resolution as string) ? [path] : []
  return Object.entries(v).flatMap(([k, child]) => answerPaths(child, `${path}.${k}`))
}
export function expectedSections(record: RecordData, selections: Selection[] = []): Section[] {
  const groups: FactField[][] = [[], ['description', 'phenomenon', 'onset_time', 'trend'], ['measurement'], ['operating_context', 'recent_change', 'environment'], ['alarm', 'related_observation', 'impact_scope'], [], [], [], ['reporting'], ['performed_action'], ['unknown_items'], []]
  const fields: Record<number, string[]> = { 1: ['record.observer_role', 'record.equipment_context.functional_label', 'record.equipment_context.operating_state', 'record.observation_time'], 3: ['record.measurement_status'], 5: ['record.alarm_status'], 8: ['record.safety'], 9: ['record.reporting_status'], 10: ['record.action_status'] }
  if (record.equipment_context.functional_location) fields[1].push('record.equipment_context.functional_location')
  if (record.memo !== undefined) fields[2] = ['record.memo']
  return sectionTitles.map((title, index) => {
    const n = index + 1; let refs = record.entries.filter(e => groups[index].includes(e.field_key)).map(e => e.entry_id)
    let paths = fields[n] ?? []
    if (n === 6 || n === 7) refs = record.entries.filter(e => e.quality_state === (n === 6 ? 'received' : 'estimated')).map(e => e.entry_id)
    if (n === 11) { paths = answerPaths(record); refs = [...new Set([...refs, ...record.entries.filter(e => answerPaths(e).length).map(e => e.entry_id)])] }
    let empty: string | undefined
    if (n === 12 && !selections.length) empty = 'report.no_selected_materials_no_actual_evidence'
    else if (n === 3 && !refs.length) empty = record.measurement_status.value === 'none' ? 'report.rp_03.no_entries' : 'report.rp_03.not_included'
    else if (!refs.length && [6, 7, 11].includes(n)) empty = `report.rp_${String(n).padStart(2, '0')}.no_entries`
    return { section_id: `RP-${String(n).padStart(2, '0')}`, title, field_refs: paths, entry_refs: refs, ...(empty ? { empty_message_key: empty } : {}), ...(n === 12 && selections.length ? { selection_refs: selections.map(s => s.selection_id) } : {}) }
  })
}
function issues(value: unknown) {
  for (const item of array(value)) { const i = obj(item); keys(i, ['field_path', 'code']); text(i.field_path); choice(i.code, ['required', 'conflicting', 'format_invalid', 'prohibited']) }
}
function validatePublicReferences(value: unknown, materials: Obj[]) {
  if (value === undefined) return []
  const cards = array(value).map(obj)
  const matches = new Set(materials.map(card => card.match_id))
  const sources = new Set<unknown>()
  for (const card of cards) {
    keys(card, ['match_id', 'source', 'review_state', 'matches_query'])
    text(card.match_id); choice(card.review_state, ['expert_review_pending']); bool(card.matches_query)
    const source = obj(card.source)
    keys(source, ['reference_id', 'reference_version', 'title', 'publisher_document', 'source_kind', 'locator', 'summary', 'limitation', 'url', 'link_label', 'link_hint', 'attribution'])
    for (const field of ['reference_id', 'title', 'publisher_document', 'locator', 'summary', 'limitation', 'url', 'link_label']) text(source[field])
    for (const field of ['link_hint', 'attribution']) if (field in source) text(source[field])
    integer(source.reference_version, 1)
    choice(source.source_kind, ['safety_digest', 'accident_report', 'manufacturer_description'])
    let url: URL
    try { url = new URL(source.url as string) } catch { throw new InvalidResponse() }
    if (url.protocol !== 'https:' || url.username || url.password || matches.has(card.match_id) || sources.has(source.reference_id)) throw new InvalidResponse()
    matches.add(card.match_id); sources.add(source.reference_id)
  }
  return cards
}
function validateGuided(snapshot: Obj, catalog: unknown) {
  if (snapshot.guided !== undefined) {
    if (snapshot.browse || snapshot.record || snapshot.summary || snapshot.search || snapshot.assistance || snapshot.intake || snapshot.lookup) throw new InvalidResponse()
    const guided = obj(snapshot.guided)
    keys(guided, ['stage', 'observation', 'question', 'answer', 'catalog_version', 'cards', 'public_references', 'model_used', 'author_role', 'questions', 'excerpts', 'analysis_status'])
    choice(guided.stage, ['intake', 'analyzing', 'question', 'finding', 'candidates', 'draft'])
    bool(guided.model_used)
    if (guided.questions !== undefined) array(guided.questions).forEach(item => choice(item, Object.keys(guidedQuestions)))
    if (guided.excerpts !== undefined) array(guided.excerpts).forEach(item => text(item))
    if (guided.analysis_status !== undefined) choice(guided.analysis_status, ['pending', 'complete', 'unavailable'])
    if (guided.stage === 'intake') {
      if (guided.observation !== undefined) throw new InvalidResponse()
    } else text(guided.observation)
    if (guided.question !== undefined) choice(guided.question, Object.keys(guidedQuestions))
    if (['question', 'finding'].includes(String(guided.stage)) && !guided.question) throw new InvalidResponse()
    if (guided.answer !== undefined) { text(guided.answer); if (!guided.question || guided.stage === 'question') throw new InvalidResponse() }
    const cards = validateMaterials(guided.cards)
    const publicReferences = validatePublicReferences(guided.public_references, cards)
    if (guided.stage === 'candidates' || guided.stage === 'draft') {
      text(guided.catalog_version)
      if (guided.catalog_version !== catalog || cards.length + publicReferences.length > 16) throw new InvalidResponse()
      if (guided.author_role !== undefined) text(guided.author_role)
    } else if (cards.length || publicReferences.length || guided.catalog_version !== undefined || guided.author_role !== undefined) throw new InvalidResponse()
  }
  if (snapshot.lookup !== undefined) {
    if (snapshot.browse !== true || snapshot.search !== undefined) throw new InvalidResponse()
    const lookup = obj(snapshot.lookup)
    keys(lookup, ['query', 'catalog_version', 'cards', 'public_references']); text(lookup.catalog_version)
    const cards = validateMaterials(lookup.cards)
    const publicReferences = validatePublicReferences(lookup.public_references, cards)
    if (lookup.query === undefined) {
      if (cards.length || !publicReferences.length || publicReferences.some(card => !card.matches_query)) throw new InvalidResponse()
    } else text(lookup.query)
    if (lookup.catalog_version !== catalog || cards.length > 16 || publicReferences.length > 16) throw new InvalidResponse()
  }
}
export function parseResponse(value: unknown): ReportResponse {
  const v = obj(value); keys(v, ['contract_version', 'request_id', 'outcome', 'state_code', 'session', 'version', 'allowed_operations', 'snapshot', 'handoff_allowed', 'error_code', 'field_issues', 'input_disposition', 'replayed'])
  choice(v.contract_version, ['report-v1']); choice(v.outcome, ['completed', 'needs_input', 'blocked', 'conflict', 'failed', 'ended']); choice(v.input_disposition, ['accepted', 'not_committed', 'discarded', 'not_received']); bool(v.replayed)
  array(v.allowed_operations).forEach(a => choice(a, operations)); issues(v.field_issues)
  if ('request_id' in v) text(v.request_id); if ('version' in v) integer(v.version); if ('error_code' in v) text(v.error_code)
  if ('state_code' in v) choice(v.state_code, states)
  if ('handoff_allowed' in v && (v.handoff_allowed !== true || v.state_code !== 'B-01' ||
      v.outcome !== 'blocked' || v.input_disposition !== 'discarded' || 'snapshot' in v)) throw new InvalidResponse()
  if (['failed', 'conflict'].includes(v.outcome as string) && !v.error_code) throw new InvalidResponse()
  if ('session' in v) {
    const s = obj(v.session); keys(s, ['session_id', 'created_at', 'last_activity_at', 'idle_expires_at', 'absolute_expires_at', 'current_flow', 'current_screen', 'state_code', 'policy_version', 'copy_version', 'knowledge_catalog_version'])
    text(s.session_id); choice(s.state_code, states); choice(s.current_screen, screens); choice(s.current_flow, ['situation', 'knowledge']); text(s.policy_version); text(s.copy_version)
    for (const key of ['created_at', 'last_activity_at', 'idle_expires_at', 'absolute_expires_at']) timestamp(s[key])
    if (s.state_code !== v.state_code || !('version' in v)) throw new InvalidResponse()
  }
  const held = typeof v.state_code === 'string' && v.state_code.startsWith('B-')
  if ((held || v.input_disposition === 'discarded') && 'snapshot' in v) throw new InvalidResponse()
  if ('snapshot' in v) {
    if (!v.session || !['completed', 'needs_input'].includes(v.outcome as string)) throw new InvalidResponse()
    const s = obj(v.snapshot); keys(s, ['record', 'record_version', 'issues', 'summary', 'draft', 'review', 'evidence_selection_refs', 'search', 'selections', 'assistance', 'browse', 'intake', 'material_review_pending', 'guided', 'lookup']); integer(s.record_version); issues(s.issues)
    const record = s.record === undefined ? undefined : parseRecord(s.record)
    if (record && (s.record_version as number) < 1) throw new InvalidResponse()
    const summary = s.summary === undefined ? undefined : obj(s.summary)
    if (summary) {
      keys(summary, ['summary_id', 'summary_version', 'record_version', 'entry_refs', 'confirmed']); text(summary.summary_id); integer(summary.summary_version, 1); bool(summary.confirmed)
      if (!record || summary.record_version !== s.record_version || JSON.stringify(strings(summary.entry_refs)) !== JSON.stringify(record.entries.map(e => e.entry_id)) || array(s.issues).length) throw new InvalidResponse()
    }
    validateSearch(s, summary, obj(v.session).knowledge_catalog_version)
    validateGuided(s, obj(v.session).knowledge_catalog_version)
    if (s.intake !== undefined) {
      if (record || s.browse) throw new InvalidResponse()
      const a = obj(s.intake); keys(a, ['status', 'source', 'excerpts', 'reference_time']); choice(a.status, ['pending', 'review_ready', 'unavailable'])
      const excerpts = array(a.excerpts).map(obj)
      text(a.source); if (Array.from(a.source as string).length > 1000) throw new InvalidResponse()
      if (a.status === 'review_ready') {
        timestamp(a.reference_time)
        if (new Set(excerpts.map(e => e.field)).size !== excerpts.length) throw new InvalidResponse()
        for (const e of excerpts) {
          keys(e, ['field', 'quote']); choice(e.field, intakeFields); text(e.quote)
          if (!(a.source as string).includes(e.quote as string)) throw new InvalidResponse()
        }
      } else if (excerpts.length || a.reference_time !== undefined) throw new InvalidResponse()
    }
    if ('material_review_pending' in s && (s.material_review_pending !== true || !summary?.confirmed || !s.search ||
      obj(s.search).conditions !== undefined || s.selections !== undefined || s.draft !== undefined)) throw new InvalidResponse()
    const draft = s.draft === undefined ? undefined : obj(s.draft)
    if (draft) {
      keys(draft, ['draft_id', 'draft_version', 'record_version', 'summary_id', 'summary_version', 'sections']); text(draft.draft_id); integer(draft.draft_version, 1)
      if (!record || !summary?.confirmed || draft.record_version !== s.record_version || draft.summary_id !== summary.summary_id || draft.summary_version !== summary.summary_version) throw new InvalidResponse()
      const expected = expectedSections(record, s.selections as Selection[] | undefined), sections = array(draft.sections)
      if (sections.length !== 12) throw new InvalidResponse()
      sections.forEach((item, i) => { const section = obj(item); keys(section, ['section_id', 'title', 'field_refs', 'entry_refs', 'empty_message_key', 'selection_refs']); const e = expected[i]
        if (section.section_id !== e.section_id || section.title !== e.title || JSON.stringify(strings(section.field_refs)) !== JSON.stringify(e.field_refs) || JSON.stringify(strings(section.entry_refs)) !== JSON.stringify(e.entry_refs) || section.empty_message_key !== e.empty_message_key || JSON.stringify(section.selection_refs) !== JSON.stringify(e.selection_refs)) throw new InvalidResponse()
      })
    }
    if ('review' in s) { const r = obj(s.review); keys(r, ['draft_id', 'draft_version']); if (!draft || r.draft_id !== draft.draft_id || r.draft_version !== draft.draft_version) throw new InvalidResponse() }
    if (!record && (summary || draft || s.review)) throw new InvalidResponse()
  }
  if (v.outcome === 'completed' && (!v.session || (!held && !v.snapshot))) throw new InvalidResponse()
  if (v.outcome === 'ended' && (v.session || v.snapshot || array(v.allowed_operations).length)) throw new InvalidResponse()
  return v as unknown as ReportResponse
}
