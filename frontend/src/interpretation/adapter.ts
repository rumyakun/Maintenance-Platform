import { InvalidResponse, type WireObject } from '../api/contracts'
import type { ConnectionState } from '../api/sessionAdapter'
import { createInterpretationSender, type Decision, type Draft, type InterpretationRequest, type InterpretationResult, type InterpretationSender, type Safety, type Target } from './contracts'

export interface InterpretationState {
  phase: 'closed' | 'input' | 'loading' | 'review' | 'applying' | 'uncertain' | 'failed' | 'closing'
  draft: Draft | null; target: Target | null; issue: string | null; canReplayApply: boolean
}
interface Owner {
  getState: () => ConnectionState
  acceptInterpretation: (result: InterpretationResult) => Promise<void>
}
const empty = (): InterpretationState => ({ phase: 'closed', draft: null, target: null, issue: null, canReplayApply: false })
const contextKey = (state: ConnectionState) => JSON.stringify([state.response?.session?.session_id, state.response?.state_code, state.versions])

/** Independent opt-in projection. No interpretation content enters v1 snapshots or storage. */
export class InterpretationAdapter {
  private state = empty()
  private listeners = new Set<() => void>()
  private token = 0
  private controller: AbortController | null = null
  private source: string | null = null
  private serverGeneration = 0
  private context: ConnectionState | null = null
  private applyBody: string | null = null
  constructor(private readonly owner: Owner, private readonly sender: InterpretationSender = createInterpretationSender(),
    private readonly makeId: () => string = () => crypto.randomUUID()) {}
  getState = () => this.state
  subscribe = (callback: () => void) => { this.listeners.add(callback); return () => { this.listeners.delete(callback) } }
  active = () => this.state.phase !== 'closed'
  private publish(state: InterpretationState) { this.state = state; this.listeners.forEach(fn => fn()) }
  invalidate() {
    this.token++; this.controller?.abort(); this.controller = null
    this.source = null; this.context = null; this.applyBody = null; this.serverGeneration = 0
    this.publish(empty())
  }
  dispose() { this.invalidate(); this.listeners.clear() }
  private ready() { const s = this.owner.getState(); return s.phase === 'ready' || (s.phase === 'error' && s.response?.error?.retry_mode === 'new_request' && s.response.input_disposition !== 'discarded') }
  open(target: Target) {
    if (this.active() || !this.ready()) return
    this.invalidate(); this.context = this.owner.getState()
    this.publish({ ...empty(), phase: 'input', target })
  }
  private envelope(operation: InterpretationRequest['operation'], state = this.context): InterpretationRequest {
    const session = state?.response?.session
    if (!session || !state?.response?.current_screen || !state.response.state_code) throw new InvalidResponse()
    return { contract_version: 'interpretation-v1', operation, request_id: this.makeId(), session_id: session.session_id,
      client_screen: state.response.current_screen, expected_state_code: state.response.state_code, expected_generation: this.serverGeneration,
      ...(state.versions ? { expected_versions: Object.fromEntries(Object.entries(state.versions).filter(([, v]) => v !== null)) } : {}) }
  }
  private current(token: number) { return token === this.token && this.context !== null && contextKey(this.context) === contextKey(this.owner.getState()) }
  private async control(request: InterpretationRequest) {
    const c = new AbortController(), timeout = setTimeout(() => c.abort(), 5000)
    try { return await this.checked(JSON.stringify(request), c.signal) } finally { clearTimeout(timeout) }
  }
  private async checked(body: string, signal?: AbortSignal): Promise<InterpretationResult> {
    const request = JSON.parse(body) as InterpretationRequest
    const result = await this.sender(body, signal)
    if (result.response.request_id !== request.request_id && !(result.response.request_id === null && result.response.error_code)) throw new InvalidResponse()
    if (result.response.business_result?.session && result.response.business_result.session.session_id !== request.session_id) throw new InvalidResponse()
    if (result.response.business_result?.request_id && result.response.business_result.request_id !== request.request_id) throw new InvalidResponse()
    return result
  }
  private async consume(result: InterpretationResult, token: number) {
    if (!this.current(token)) return
    const r = result.response
    if (r.generation !== null) this.serverGeneration = r.generation
    if (result.status === 410 || r.status === 'blocked' || r.status === 'applied') {
      this.invalidate(); await this.owner.acceptInterpretation(result); return
    }
    if (r.error_code) {
      if (['REVIEW_INVALID', 'ALL_CANDIDATES_REQUIRE_REVIEW', 'BUSINESS_VALIDATION_FAILED'].includes(r.error_code) && this.state.draft?.status === 'review_ready') {
        this.applyBody = null
        this.publish({ ...this.state, phase: 'review', issue: r.error_code, canReplayApply: false }); return
      }
      this.source = null; this.applyBody = null
      this.publish({ ...this.state, phase: 'failed', draft: null, issue: r.error_code, canReplayApply: false }); return
    }
    if (r.draft?.status === 'review_ready' || r.draft?.status === 'pending') {
      if (r.draft.target !== this.state.target || r.draft.raw_text !== this.source) throw new InvalidResponse()
      this.publish({ ...this.state, draft: r.draft, phase: r.draft.status === 'review_ready' ? 'review' : 'uncertain', issue: null, canReplayApply: false })
    } else {
      this.source = null
      this.publish({ ...this.state, phase: 'failed', draft: null, issue: r.draft?.warnings[0] ?? r.error_code ?? 'DRAFT_UNAVAILABLE', canReplayApply: false })
    }
  }
  async request(source: string, safety: Safety, immediate: '' | 'yes' | 'no') {
    if (this.state.phase !== 'input' || !this.ready() || !this.state.target) return
    if (!source.trim() || Array.from(source).length > 1000 || !safety || !immediate) {
      this.publish({ ...this.state, issue: 'INPUT_REQUIRED' }); return
    }
    const token = ++this.token
    this.source = source
    this.controller = new AbortController()
    this.publish({ ...this.state, phase: 'loading', draft: null, issue: null })
    try {
      const found = await this.control(this.envelope('get_interpretation'))
      if (!this.current(token)) return
      if (found.status === 410) { await this.consume(found, token); return }
      if (found.response.error_code || found.response.generation === null) throw new InvalidResponse()
      this.serverGeneration = found.response.generation
      const old = found.response.draft
      if (old && ['pending', 'review_ready'].includes(old.status)) {
        const discarded = await this.control({ ...this.envelope('discard_interpretation'), draft_id: old.draft_id, source_revision: old.source_revision })
        if (!this.current(token)) return
        if (discarded.response.status !== 'discarded') { await this.consume(discarded, token); return }
      }
      if (!this.current(token)) return
      const body = JSON.stringify({ ...this.envelope('request_interpretation'), target: this.state.target, raw_text: source,
        safety_concern: safety, immediate_risk_concern: immediate === 'yes' })
      await this.consume(await this.checked(body, this.controller?.signal), token)
    } catch {
      if (this.current(token)) this.publish({ ...this.state, phase: 'uncertain', draft: null, issue: 'RESULT_UNCERTAIN', canReplayApply: false })
    }
  }
  async recover() {
    if (this.state.phase !== 'uncertain' || this.state.canReplayApply) return
    const token = this.token
    try { await this.consume(await this.control(this.envelope('get_interpretation')), token) }
    catch { if (this.current(token)) this.publish({ ...this.state, issue: 'RESULT_UNCERTAIN' }) }
  }
  async apply(payload: WireObject, reviews: { candidate_id: string; decision: Decision }[], safety: Safety, immediate: '' | 'yes' | 'no') {
    const d = this.state.draft
    if (this.state.phase !== 'review' || !d || !safety || !immediate || !this.ready()) return
    this.applyBody = JSON.stringify({ ...this.envelope('apply_interpretation'), draft_id: d.draft_id, source_revision: d.source_revision,
      reviews, confirmed_payload: payload, safety_concern: safety, immediate_risk_concern: immediate === 'yes' })
    await this.sendApply()
  }
  async replayApply() { if (this.state.phase === 'uncertain' && this.state.canReplayApply) await this.sendApply() }
  private async sendApply() {
    if (!this.applyBody) return
    const token = this.token, body = this.applyBody
    this.controller = new AbortController()
    this.publish({ ...this.state, phase: 'applying', issue: null, canReplayApply: false })
    try { await this.consume(await this.checked(body, this.controller.signal), token) }
    catch { if (this.current(token)) this.publish({ ...this.state, phase: 'uncertain', draft: null, issue: 'APPLY_UNCERTAIN', canReplayApply: true }) }
  }
  async close(): Promise<boolean> {
    if (!this.active()) return true
    const context = this.context, source = this.source, known = this.state.draft, applying = this.applyBody !== null
    const get = context ? this.envelope('get_interpretation', context) : null
    this.invalidate()
    const token = this.token
    this.publish({ ...empty(), phase: 'closing' })
    let confirmed = !get
    try {
      if (get) {
        const current = await this.control(get)
        const d = current.response.draft
        if (current.status === 410) confirmed = true
        else if (!current.response.error_code && current.response.generation !== null) {
          if (d && ['pending', 'review_ready'].includes(d.status) && (known ? known.draft_id === d.draft_id : source === d.raw_text)) {
            const discarded = await this.control({ ...get, operation: 'discard_interpretation', request_id: this.makeId(),
              expected_generation: current.response.generation, draft_id: d.draft_id, source_revision: d.source_revision })
            confirmed = discarded.response.status === 'discarded'
          } else confirmed = !d || !['pending', 'review_ready'].includes(d.status)
        }
      }
    } catch { confirmed = false }
    if (token === this.token) this.publish({ ...empty(), issue: confirmed ? null : 'DISCARD_UNCONFIRMED' })
    // A lost application response must be resolved through the business snapshot,
    // never by applying a reconstructed/new request.
    if (applying && contextKey(context!) === contextKey(this.owner.getState())) await this.owner.acceptInterpretation({ status: 409,
      response: { contract_version: 'interpretation-v1', request_id: null, generation: null, status: 'stale', draft: null,
        error_code: 'APPLY_UNCERTAIN', business_result: null, review_origins: null, replayed: false } })
    return confirmed
  }
  async rewrite() {
    const target = this.state.target
    if (['applying', 'closing'].includes(this.state.phase) || this.state.canReplayApply || !target) return
    if (await this.close()) this.open(target)
  }
}
