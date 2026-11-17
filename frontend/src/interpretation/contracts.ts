import { InvalidResponse, object, parseResponse, type ResponseEnvelope, type ScreenCode, type StateCode, type Versions, type WireObject } from '../api/contracts'

export type Target = 'situation_intake' | 'direct_search' | 'summary_search'
export type Decision = 'accept' | 'edit' | 'omit'
export type Safety = '' | 'clear' | 'observed' | 'unknown'
export type ResolutionRefs = Record<string, 'answered' | 'unknown' | 'unavailable' | 'conflicting'>
export interface Candidate {
  candidate_id: string; field_key: string; status: 'proposed' | 'needs_context' | 'ambiguous'
  value_kind: 'text' | 'number' | 'unknown' | 'unavailable'; value: string | number | null; unit: string | null
  quality_hint: 'observed' | 'received' | 'estimated' | 'unassigned'; missing_context: string[]
  origin: 'model_selection_source_rule' | 'source_rule_omission'
  evidence: { segment_id: string; start: number; end: number; quote: string }
}
export interface Draft {
  draft_id: string; source_id: string; source_revision: string; target: Target; generation: number
  status: 'pending' | 'review_ready' | 'unavailable' | 'discarded' | 'stale' | 'applied'
  raw_text: string | null; candidates: Candidate[]; warnings: string[]
  model_version: string; prompt_version: string; rules_version: string
}
export interface InterpretationResponse {
  contract_version: 'interpretation-v1'; request_id: string | null; generation: number | null
  status: Draft['status'] | 'blocked' | 'empty'; draft: Draft | null; error_code: string | null
  business_result: ResponseEnvelope | null; review_origins: Record<string, 'user_accept' | 'user_edit' | 'user_omit'> | null
  replayed: boolean
  resolution_refs?: ResolutionRefs
}
export interface InterpretationRequest {
  contract_version: 'interpretation-v1'; operation: 'request_interpretation' | 'get_interpretation' | 'discard_interpretation' | 'apply_interpretation'
  request_id: string; session_id: string; client_screen: ScreenCode; expected_generation: number
  expected_state_code?: StateCode; expected_versions?: Partial<Versions>
  target?: Target; raw_text?: string; draft_id?: string; source_revision?: string
  reviews?: { candidate_id: string; decision: Decision }[]; confirmed_payload?: WireObject
  safety_concern?: Exclude<Safety, ''>; immediate_risk_concern?: boolean
}
const fields = ['observer_role', 'equipment_context', 'observation_time', 'operating_state', 'phenomenon', 'onset_time', 'trend', 'measurement_context', 'alarm_state', 'impact_scope', 'operating_context', 'recent_change', 'reporting_status', 'performed_actions', 'unknown_items', 'intent', 'search_term']
function fail(): never { throw new InvalidResponse() }
function record(value: unknown, keys: string[]) {
  const v = { ...object(value) }
  if (Object.keys(v).some(k => !keys.includes(k))) fail()
  return v
}
function text(value: unknown): string { if (typeof value !== 'string' || !value.trim()) fail(); return value }
function code<T extends string>(value: unknown, choices: readonly T[]): T { if (typeof value !== 'string' || !choices.includes(value as T)) fail(); return value as T }
function integer(value: unknown): number { if (!Number.isSafeInteger(value) || (value as number) < 0) fail(); return value as number }
function array(value: unknown): unknown[] { if (!Array.isArray(value)) fail(); return value }
function strings(value: unknown) { return array(value).map(text) }
function candidate(value: unknown, source: string | null): Candidate {
  const c = record(value, ['candidate_id', 'field_key', 'status', 'value_kind', 'value', 'unit', 'quality_hint', 'missing_context', 'origin', 'evidence'])
  const e = record(c.evidence, ['segment_id', 'start', 'end', 'quote'])
  const start = integer(e.start), end = integer(e.end), quote = e.quote
  if (typeof quote !== 'string' || quote.length === 0) fail()
  if (source === null || end <= start || end > Array.from(source).length || Array.from(source).slice(start, end).join('') !== quote) fail()
  const kind = code(c.value_kind, ['text', 'number', 'unknown', 'unavailable'])
  const v = c.value ?? null
  if (v !== null && (kind === 'text' ? typeof v !== 'string' : kind === 'number' ? typeof v !== 'number' || !Number.isFinite(v) : true)) fail()
  return { candidate_id: text(c.candidate_id), field_key: code(c.field_key, fields), status: code(c.status, ['proposed', 'needs_context', 'ambiguous']), value_kind: kind,
    value: v as Candidate['value'], unit: c.unit == null ? null : text(c.unit), quality_hint: code(c.quality_hint, ['observed', 'received', 'estimated', 'unassigned']),
    missing_context: strings(c.missing_context), origin: code(c.origin, ['model_selection_source_rule', 'source_rule_omission']), evidence: { segment_id: text(e.segment_id), start, end, quote } }
}
export function parseInterpretation(value: unknown): InterpretationResponse {
  const v = record(value, ['contract_version', 'request_id', 'generation', 'status', 'draft', 'error_code', 'business_result', 'review_origins', 'resolution_refs', 'replayed'])
  if (v.contract_version !== 'interpretation-v1' || typeof v.replayed !== 'boolean') fail()
  const status = code(v.status, ['pending', 'review_ready', 'unavailable', 'discarded', 'stale', 'applied', 'blocked', 'empty'])
  const generation = v.generation == null ? null : integer(v.generation)
  let draft: Draft | null = null
  if (v.draft != null) {
    const d = record(v.draft, ['draft_id', 'source_id', 'source_revision', 'target', 'generation', 'status', 'raw_text', 'candidates', 'warnings', 'model_version', 'prompt_version', 'rules_version'])
    const raw = d.raw_text ?? null
    if (raw !== null && (typeof raw !== 'string' || !raw.trim() || Array.from(raw).length > 1000)) fail()
    const candidates = array(d.candidates).map(c => candidate(c, raw as string | null))
    if (candidates.length > 32 || new Set(candidates.map(c => c.candidate_id)).size !== candidates.length) fail()
    const draftStatus = code(d.status, ['pending', 'review_ready', 'unavailable', 'discarded', 'stale', 'applied'])
    if (draftStatus !== status || integer(d.generation) !== generation) fail()
    if (['pending', 'review_ready'].includes(draftStatus) ? raw === null : raw !== null || candidates.length !== 0) fail()
    if (d.model_version !== 'exaone-3.5-2.4b-q4_k_m-142acae' || d.prompt_version !== 'selection-8-3-v2' || d.rules_version !== 'source-rules-8-3-v2') fail()
    draft = { draft_id: text(d.draft_id), source_id: text(d.source_id), source_revision: text(d.source_revision), generation: integer(d.generation),
      target: code(d.target, ['situation_intake', 'direct_search', 'summary_search']), status: draftStatus, raw_text: raw as string | null, candidates, warnings: strings(d.warnings),
      model_version: d.model_version, prompt_version: d.prompt_version, rules_version: d.rules_version }
  }
  if (['pending', 'review_ready'].includes(status) && draft === null && v.business_result == null) fail()
  let origins: InterpretationResponse['review_origins'] = null
  if (v.review_origins != null) origins = Object.fromEntries(Object.entries(object(v.review_origins)).map(([k, val]) => [text(k), code(val, ['user_accept', 'user_edit', 'user_omit'])]))
  const business = v.business_result == null ? null : parseResponse(v.business_result)
  const resolutions = v.resolution_refs == null ? undefined : Object.fromEntries(Object.entries(object(v.resolution_refs)).map(([id, val]) => [text(id), code(val, ['answered', 'unknown', 'unavailable', 'conflicting'])]))
  if (status === 'applied' && (!business?.session || business.error || ['blocked', 'ended'].includes(business.outcome))) fail()
  return { contract_version: 'interpretation-v1', request_id: v.request_id == null ? null : text(v.request_id), generation, status, draft,
    error_code: v.error_code == null ? null : text(v.error_code), business_result: business, review_origins: origins, resolution_refs: resolutions, replayed: v.replayed }
}
export interface InterpretationResult { status: number; response: InterpretationResponse }
export type InterpretationSender = (body: string, signal?: AbortSignal) => Promise<InterpretationResult>
export function createInterpretationSender(fetcher: typeof fetch = (...args) => fetch(...args)): InterpretationSender {
  return async (body, signal) => {
    const controller = new AbortController()
    const abort = () => controller.abort()
    if (signal?.aborted) abort()
    signal?.addEventListener('abort', abort, { once: true })
    // The backend's 80-second bound includes preparation and cleanup.
    const timeout = setTimeout(abort, 85000)
    try {
      const http = await fetcher('/api/interpretation-v1/session-operations', { method: 'POST', body, signal: controller.signal,
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, credentials: 'omit', cache: 'no-store', redirect: 'error' })
      if (!http.headers.get('content-type')?.includes('application/json')) fail()
      const response = parseInterpretation(await http.json())
      if ((!http.ok && !response.error_code && !response.business_result?.error) || (http.ok && response.status === 'applied' && response.error_code)) fail()
      return { status: http.status, response }
    } finally { clearTimeout(timeout); signal?.removeEventListener('abort', abort) }
  }
}
