import { InvalidResponse } from '../api/contracts'
import { parseResponse, type Operation, type RecordData, type ReportRequest, type ReportResponse } from './contracts'
import { handoffLines, type HandoffLine } from './model'

export type Sender = (operation: Operation, body: string) => Promise<{ status: number; response: ReportResponse }>
export function createSender(fetcher: typeof fetch = (...args) => fetch(...args)): Sender {
  return async (operation, body) => {
    const suffix = operation === 'start_session' ? 'sessions/start' : operation === 'end_session' ? 'sessions/end' : 'session-operations'
    const inference = ['analyze_report_intake', 'begin_guided_report', 'answer_guided_report'].includes(operation)
    const controller = new AbortController(), timeout = setTimeout(() => controller.abort(), inference ? 85000 : 25000)
    try {
      const result = await fetcher(`/api/report-v1/${suffix}`, { method: 'POST', body, headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, credentials: 'omit', cache: 'no-store', redirect: 'error', signal: controller.signal })
      if (!result.headers.get('content-type')?.includes('application/json')) throw new InvalidResponse()
      const response = parseResponse(await result.json())
      if ((result.ok && ['failed', 'conflict'].includes(response.outcome)) || (!result.ok && !response.error_code)) throw new InvalidResponse()
      return { status: result.status, response }
    } finally { clearTimeout(timeout) }
  }
}
export interface ReportState {
  phase: 'idle' | 'busy' | 'ready' | 'recover' | 'uncertain' | 'ended' | 'expired'
  response: ReportResponse | null
  issue: 'format' | 'discarded' | 'conflict' | 'server' | 'transport' | 'invalid' | null
  canRetry: boolean; epoch: number
  handoff?: HandoffLine[]
}
const empty = (): ReportState => ({ phase: 'idle', response: null, issue: null, canRetry: false, epoch: 0 })
interface Pending { request: ReportRequest; body: string; generation: number }
type OperationPayload = Pick<ReportRequest, 'search' | 'assistance_input' | 'assistance_id' | 'reviews' | 'match_id' | 'limitation_acknowledged' | 'selection_id' | 'narrative' | 'intake_safety' | 'material_decisions' | 'lookup_query' | 'author_role'>
export class ReportAdapter {
  private state = empty()
  private listeners = new Set<() => void>()
  private locked = false
  private lockToken = 0
  private cancelRequested = false
  private disposed = false
  private generation = 0
  private sessionId: string | null = null
  private version: number | null = null
  private pending: Pending | null = null
  constructor(private readonly sender: Sender = createSender(), private readonly makeId: () => string = () => crypto.randomUUID()) {}
  getState = () => this.state
  subscribe = (fn: () => void) => { this.listeners.add(fn); return () => { this.listeners.delete(fn) } }
  hasSession = () => this.sessionId !== null
  canSync = () => this.hasSession() && !this.locked && !this.disposed
  can = (operation: Operation) => !this.locked && !this.disposed && (!this.cancelRequested || operation === 'discard_search_assistance' || operation === 'end_session') && this.state.phase === 'ready' && Boolean(this.state.response?.allowed_operations.includes(operation))
  private publish(state: ReportState) { this.state = state; this.listeners.forEach(fn => fn()) }
  dispose() { this.generation++; this.disposed = true; this.cancelRequested = false; this.pending = null; this.sessionId = null; this.version = null; this.state = empty(); this.listeners.clear() }
  private async exclusive(task: () => Promise<void>) { if (this.locked || this.disposed) return; const token = ++this.lockToken; this.locked = true; try { await task() } finally { if (token === this.lockToken) { this.locked = false; this.publish({ ...this.state }) } } }
  private request(operation: Operation, record?: RecordData): ReportRequest {
    const request: ReportRequest = { contract_version: 'report-v1', operation, request_id: this.makeId() }
    if (operation !== 'start_session') {
      if (!this.sessionId) throw new InvalidResponse()
      request.session_id = this.sessionId
      if (operation !== 'sync_session_state') { if (this.version === null) throw new InvalidResponse(); request.expected_version = this.version }
    }
    if (record) {
      request.record = record
      request.handoff_requested = true
    }
    return request
  }
  private async send(request: ReportRequest, replay?: Pending) {
    const prior = this.state, pending = replay ?? { request: structuredClone(request), body: JSON.stringify(request), generation: this.generation }
    this.pending = pending
    this.publish({ ...prior, phase: 'busy', issue: null, canRetry: false, ...(request.operation === 'end_session' ? { response: null, epoch: prior.epoch + 1 } : {}) })
    try {
      const { status, response: raw } = await this.sender(request.operation, pending.body)
      if (this.disposed || pending.generation !== this.generation) return
      // Validate injected senders as well as HTTP, then bind the envelope to this request.
      const response = parseResponse(raw)
      if (response.request_id !== request.request_id && !(response.request_id === undefined && response.error_code)) throw new InvalidResponse()
      if (response.session && request.session_id && response.session.session_id !== request.session_id) throw new InvalidResponse()
      if (status === 410 || response.outcome === 'ended') {
        this.generation++; this.pending = null; this.sessionId = null; this.version = null
        this.publish({ ...empty(), phase: status === 410 ? 'expired' : 'ended', epoch: prior.epoch + 1 }); return
      }
      if (status >= 500) throw new Error('RESULT_UNCERTAIN')
      if (status === 409 || response.input_disposition === 'discarded' && response.outcome !== 'blocked') {
        this.pending = null
        if (response.version !== undefined) this.version = Math.max(this.version ?? 0, response.version)
        this.publish({ ...empty(), phase: 'recover', issue: status === 409 ? 'conflict' : 'discarded', epoch: prior.epoch + 1 }); return
      }
      if (status >= 400) {
        this.pending = null
        this.publish({ ...prior, phase: this.sessionId && request.operation !== 'end_session' ? 'ready' : 'recover', response: request.operation === 'end_session' ? null : prior.response, issue: 'format', canRetry: false }); return
      }
      if (!response.session || response.version === undefined || (response.handoff_allowed && !request.record && !request.narrative)) throw new InvalidResponse()
      if (this.version !== null && response.version < this.version) throw new InvalidResponse()
      if (request.expected_version !== undefined && response.version !== request.expected_version + 1) throw new InvalidResponse()
      this.sessionId = response.session.session_id; this.version = response.version; this.pending = null
      if (request.operation === 'discard_search_assistance' && !response.snapshot?.assistance) this.cancelRequested = false
      const original = request.operation === 'answer_guided_report' ? prior.response?.snapshot?.guided?.observation : undefined
      const handoff = response.handoff_allowed
        ? request.record ? handoffLines(request.record) : [
          ...(original ? [{ label: '입력한 상황 설명', text: original }] : []),
          { label: original ? '추가 답변' : '입력한 상황 설명', text: request.narrative! },
        ]
        : request.operation === 'sync_session_state' && response.state_code === 'B-01' && prior.response?.version === response.version
          ? prior.handoff : undefined
      this.publish({ phase: 'ready', response, issue: null, canRetry: false, epoch: prior.epoch + 1, handoff })
    } catch (error) {
      if (this.disposed || pending.generation !== this.generation) return
      this.publish({ ...empty(), phase: 'uncertain', issue: error instanceof InvalidResponse ? 'invalid' : 'transport', canRetry: true, epoch: prior.epoch + 1 })
    }
  }
  start(mode?: ReportRequest['mode']) { return this.exclusive(async () => { if (this.sessionId || !['idle', 'ended', 'expired'].includes(this.state.phase)) return; this.generation++; await this.send({ ...this.request('start_session'), ...(mode ? { mode } : {}) }) }) }
  operate(operation: Exclude<Operation, 'start_session' | 'sync_session_state'>, record?: RecordData) {
    const allowed = this.can(operation)
    return this.exclusive(async () => { if (!allowed) return; await this.send(this.request(operation, record)) })
  }
  perform(operation: Exclude<Operation, 'start_session' | 'sync_session_state'>, payload: OperationPayload = {}) {
    const allowed = this.can(operation)
    return this.exclusive(async () => {
      if (!allowed) return
      const request = this.request(operation)
      if (payload.narrative && ['analyze_report_intake', 'begin_guided_report', 'answer_guided_report'].includes(operation)) request.handoff_requested = true
      await this.send({ ...request, ...payload })
    })
  }
  assistanceInFlight = () => this.locked && this.pending?.request.operation === 'request_search_assistance'
  async cancelAssistance() {
    if (this.disposed || !this.sessionId) return
    if (this.assistanceInFlight()) { this.generation++; this.pending = null; this.lockToken++; this.locked = false }
    if (this.locked) return
    this.cancelRequested = true
    await this.sync()
  }
  private async completeCancellation() {
    for (let attempt = 0; this.cancelRequested && attempt < 2; attempt++) {
      if (['ended', 'expired'].includes(this.state.phase) || this.state.response?.state_code?.startsWith('B-')) { this.cancelRequested = false; return }
      if (this.state.phase !== 'ready') return
      if (!this.can('discard_search_assistance')) { this.cancelRequested = false; this.publish({ ...this.state }); return }
      await this.perform('discard_search_assistance')
      if (this.getState().phase === 'ready' && !this.getState().response?.snapshot?.assistance) { this.cancelRequested = false; this.publish({ ...this.state }); return }
      if (this.getState().issue !== 'conflict') return
      await this.exclusive(async () => { this.generation++; this.pending = null; await this.send(this.request('sync_session_state')) })
    }
  }
  async retry() { await this.exclusive(async () => { if (!this.pending || !this.state.canRetry) return; const p = this.pending; await this.send(p.request, p) }); await this.completeCancellation() }
  async sync() { await this.exclusive(async () => { if (!this.sessionId) return; this.generation++; this.pending = null; await this.send(this.request('sync_session_state')) }); await this.completeCancellation() }
  reset() { if (this.locked || this.sessionId || this.pending) return; this.generation++; this.publish(empty()) }
}
