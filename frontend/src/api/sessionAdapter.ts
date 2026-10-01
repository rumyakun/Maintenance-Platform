import { createSender, type Sender } from './client'
import {
  InvalidResponse, snapshot, versions, type Flow, type Operation, type RequestEnvelope,
  type ResponseEnvelope, type ScreenCode, type Snapshot, type Versions, type WireObject,
} from './contracts'

export type ConnectionPhase = 'idle' | 'busy' | 'ready' | 'uncertain' | 'conflict' | 'error' | 'ended' | 'expired'
export interface ConnectionState {
  phase: ConnectionPhase
  response: ResponseEnvelope | null
  snapshot: Snapshot | null
  versions: Versions | null
  issue: 'transport' | 'invalid-response' | 'conflict' | 'server' | null
  canRetry: boolean
}
const empty = (): ConnectionState => ({ phase: 'idle', response: null, snapshot: null, versions: null, issue: null, canRetry: false })
interface Pending { request: RequestEnvelope; body: string; generation: number }
const snapshotOperations = new Set<Operation>(['submit_situation', 'answer_followup', 'prepare_summary', 'confirm_summary', 'revise_situation',
  'search_knowledge', 'open_evidence', 'select_evidence', 'remove_evidence', 'build_report_draft'])

export class SessionAdapter {
  private state = empty()
  private listeners = new Set<() => void>()
  private pending: Pending | null = null
  private locked = false
  private generation = 0
  private disposed = false
  private sessionId: string | null = null
  constructor(private readonly sender: Sender = createSender(), private readonly makeId: () => string = () => crypto.randomUUID()) {}
  getState = () => this.state
  hasSession = () => this.sessionId !== null
  subscribe = (callback: () => void) => { this.listeners.add(callback); return () => { this.listeners.delete(callback) } }
  private publish(state: ConnectionState) {
    this.state = state
    this.listeners.forEach(fn => fn())
  }
  dispose() {
    this.disposed = true; this.generation += 1; this.pending = null
    this.sessionId = null
    this.state = empty(); this.listeners.clear()
  }
  private async exclusive(task: () => Promise<void>) {
    if (this.locked || this.disposed) return
    this.locked = true
    try { await task() } finally { this.locked = false }
  }
  private envelope(operation: Operation, payload: WireObject, clientScreen?: ScreenCode): RequestEnvelope {
    const response = this.state.response
    const request: RequestEnvelope = {
      contract_version: 'v1', operation, request_id: this.makeId(),
      client_screen: clientScreen ?? response?.current_screen ?? 'SC-01', payload,
    }
    if (operation !== 'start_session') {
      const sessionId = response?.session?.session_id ?? this.sessionId
      if (!sessionId) throw new InvalidResponse()
      request.session_id = sessionId
      // Ending does not depend on stale business versions. The server permits this.
      if (operation !== 'sync_session_state' && operation !== 'end_session') {
        if (response?.state_code) request.expected_state_code = response.state_code
        if (this.state.versions) request.expected_versions = Object.fromEntries(
          Object.entries(this.state.versions).filter(([, value]) => value !== null),
        )
      }
    }
    return request
  }
  private async send(request: RequestEnvelope, replay?: Pending) {
    const ending = request.operation === 'end_session'
    const prior = ending ? empty() : this.state
    const pending = replay ?? { request: structuredClone(request), body: JSON.stringify(request), generation: this.generation }
    this.pending = pending
    this.publish({ ...prior, phase: 'busy', issue: null, canRetry: false,
      ...(ending ? { response: null, snapshot: null, versions: null } : {}) })
    try {
      const { status, response } = await this.sender(request.operation, pending.body)
      if (this.disposed || pending.generation !== this.generation) return
      if (response.request_id !== request.request_id && !(response.request_id === null && response.error !== null)) throw new InvalidResponse()
      if (response.session && request.session_id && response.session.session_id !== request.session_id) throw new InvalidResponse()
      if (status === 410 || response.outcome === 'ended') {
        this.generation += 1; this.pending = null
        this.sessionId = null
        this.publish({ ...empty(), phase: status === 410 ? 'expired' : 'ended' }); return
      }
      if (response.session) this.sessionId = response.session.session_id
      if (ending && response.error) {
        // Retain only the minimal end envelope, never the preceding business content.
        this.publish({ ...empty(), phase: 'error', issue: 'server', canRetry: response.error.retry_mode === 'same_request' })
        if (!this.state.canRetry) this.pending = null
        return
      }
      const held = response.state_code?.startsWith('B-')
      let currentSnapshot = prior.snapshot
      if (request.operation === 'sync_session_state' && response.error === null) {
        if (!response.data || !('snapshot' in response.data)) throw new InvalidResponse()
        currentSnapshot = response.data.snapshot === null ? null : snapshot(response.data.snapshot)
        if (!held && currentSnapshot === null) throw new InvalidResponse()
      } else if (response.effects.some(e => ['invalidated', 'removed', 'deleted'].includes(e.effect))) {
        currentSnapshot = null
      }
      // These operations return different partial projections. Recover the complete
      // current object set through sync before a screen can continue business work.
      if (snapshotOperations.has(request.operation) && response.error === null) currentSnapshot = null
      if (request.operation === 'acknowledge_draft_review' && response.error === null && response.data?.review_acknowledged !== true) throw new InvalidResponse()
      if (held || response.input_disposition === 'discarded') currentSnapshot = null
      const currentVersions = response.data?.current_versions
        ? versions(response.data.current_versions) : response.error?.current_versions ?? prior.versions
      if (request.operation === 'sync_session_state' && response.error === null && !held && currentSnapshot) {
        if (!currentVersions || (currentSnapshot.summary?.summary_version ?? null) !== currentVersions.summary_version ||
            (currentSnapshot.report_draft?.draft_version ?? null) !== currentVersions.draft_version ||
            (currentSnapshot.matches.length ? Math.max(...currentSnapshot.matches.map(m => m.knowledge_version as number)) : null) !== currentVersions.knowledge_version) {
          throw new InvalidResponse()
        }
      }
      const phase = status === 409 ? 'conflict' : response.error ? 'error' : 'ready'
      const retry = response.error?.retry_mode === 'same_request' && response.input_disposition !== 'discarded'
      this.pending = retry ? pending : null
      this.publish({ phase, response, snapshot: status === 409 ? null : currentSnapshot, versions: currentVersions,
        issue: status === 409 ? 'conflict' : response.error ? 'server' : null, canRetry: Boolean(retry) })
    } catch (error) {
      if (this.disposed || pending.generation !== this.generation) return
      this.publish({ ...prior, phase: 'uncertain', snapshot: null,
        ...(ending ? { response: null, versions: null } : {}),
        issue: error instanceof InvalidResponse ? 'invalid-response' : 'transport', canRetry: true })
      // The exact serialized envelope stays private in memory until retry/discard.
    }
  }
  private async chooseAfterStart(flow: Flow) {
    if (this.state.phase === 'ready') await this.send(this.envelope('choose_flow', { flow }))
  }
  private async recoverObjects(operation: Operation) {
    if (snapshotOperations.has(operation) && this.state.phase === 'ready' && !this.state.response?.state_code?.startsWith('B-')) {
      await this.send(this.envelope('sync_session_state', {}))
    }
  }
  canOperate = () => this.state.phase === 'ready' || (this.state.phase === 'error' &&
    this.state.response?.error?.retry_mode === 'new_request' && this.state.response.input_disposition !== 'discarded')
  start(flow: Flow) {
    return this.exclusive(async () => {
      if (!['idle', 'ended', 'expired'].includes(this.state.phase)) return
      this.generation += 1
      this.sessionId = null
      this.publish(empty())
      await this.send(this.envelope('start_session', { initial_flow: flow }))
      await this.chooseAfterStart(flow)
    })
  }
  retry() {
    return this.exclusive(async () => {
      const pending = this.pending
      if (!this.state.canRetry || !pending) return
      await this.send(pending.request, pending)
      if (pending.request.operation === 'start_session') await this.chooseAfterStart(pending.request.payload.initial_flow as Flow)
      if (pending.request.operation === 'acknowledge_draft_review' && this.state.phase === 'ready') await this.endCurrent()
      else await this.recoverObjects(pending.request.operation)
    })
  }
  sync() {
    return this.exclusive(async () => {
      if (!this.sessionId || this.pending?.request.operation === 'end_session' || this.pending?.request.operation === 'start_session') return
      await this.send(this.envelope('sync_session_state', {}))
    })
  }
  end() {
    return this.exclusive(async () => {
      await this.endCurrent()
    })
  }
  private async endCurrent() {
    if (!this.sessionId) return
    const request = this.envelope('end_session', {})
    this.generation += 1
    this.sessionId = null
    await this.send(request)
  }
  finishReport() {
    return this.exclusive(async () => {
      if (!this.canOperate() || !this.state.snapshot?.report_draft || !this.state.response?.allowed_actions.includes('review_draft')) return
      await this.send(this.envelope('acknowledge_draft_review', {}, 'SC-07'))
      if (this.state.phase === 'ready') await this.endCurrent()
    })
  }
  changeToSituation() {
    return this.exclusive(async () => {
      if (!this.canOperate() || this.state.response?.session?.current_flow !== 'knowledge') return
      await this.endCurrent()
      if (!['ended', 'expired'].includes(this.state.phase)) return
      this.generation += 1; this.publish(empty())
      await this.send(this.envelope('start_session', { initial_flow: 'situation' }))
      await this.chooseAfterStart('situation')
    })
  }
  resetUnavailable() {
    if (this.locked || this.state.phase !== 'error' || this.sessionId || this.pending) return
    this.generation += 1
    this.publish(empty())
  }
  /** Future screen handlers must pass through this serialized, versioned boundary. */
  operate(operation: Exclude<Operation, 'start_session' | 'end_session' | 'sync_session_state'>, payload: WireObject, screen?: ScreenCode) {
    return this.exclusive(async () => {
      if (!this.canOperate() || !this.state.response?.session) return
      await this.send(this.envelope(operation, payload, screen))
      await this.recoverObjects(operation)
    })
  }
  restartSituation() {
    return this.exclusive(async () => {
      if (!this.canOperate() || !this.state.response?.allowed_actions.includes('restart_situation')) return
      await this.send(this.envelope('restart_after_hold', { target_state: 'N-01' }))
      await this.chooseAfterStart('situation')
    })
  }
}
