import { describe, expect, it, vi } from 'vitest'
import { createSender } from './client'
import { parseResponse, snapshot, type RequestEnvelope, type WireObject } from './contracts'
import { SessionAdapter } from './sessionAdapter'

const now = '2026-10-01T00:00:00Z'
const emptySnapshot = () => ({ intake: null, observations: [], current_observation_ids: {}, followups: [], summary: null, knowledge_query: null, matches: [], selections: [], report_draft: null })
const currentVersions = () => ({ summary_version: null, knowledge_version: null, selection_version: null, draft_version: null, policy_version: 'policy-v1', catalog_version: 'catalog-v1' })
function wire(request: RequestEnvelope, changes: WireObject = {}) {
  return {
    contract_version: 'v1', request_id: request.request_id, outcome: 'completed',
    state_code: 'N-01', current_screen: request.operation === 'choose_flow' ? 'SC-02' : 'SC-01',
    allowed_actions: ['end_session', 'sync_state'],
    session: { session_id: request.session_id ?? 'session-1', state_code: 'N-01',
      current_screen: request.operation === 'choose_flow' ? 'SC-02' : 'SC-01',
      current_flow: 'situation', created_at: now, last_activity_at: now,
      idle_expires_at: now, absolute_expires_at: now, policy_version: 'policy-v1',
      copy_version: 'copy-v1', knowledge_catalog_version: 'catalog-v1' },
    effects: [], input_disposition: 'accepted', replayed: false,
    data: { current_versions: currentVersions(), ...(request.operation === 'sync_session_state' ? { snapshot: emptySnapshot() } : {}) },
    ...changes,
  }
}
function harness(handler?: (req: RequestEnvelope, index: number) => Promise<Response> | Response) {
  const bodies: string[] = []
  const fetcher = vi.fn(async (_url: string | URL | Request, init?: RequestInit) => {
    bodies.push(init?.body as string)
    const request = JSON.parse(init?.body as string) as RequestEnvelope
    return handler ? handler(request, bodies.length) : Response.json(wire(request))
  })
  let id = 0
  return { adapter: new SessionAdapter(createSender(fetcher as typeof fetch), () => `request-${++id}`), bodies, fetcher }
}
function error(code: string, retryMode = 'new_request') {
  return { code, category: 'conflict', message_key: `error.${code.toLowerCase()}`, retryable: retryMode === 'same_request', retry_mode: retryMode, recovery_actions: ['sync_state', 'end_session'] }
}

describe('7-2 API 연결 기반', () => {
  it('7-5: 25초 타임아웃은 미반영 성공으로 처리하지 않고 동일 시작 봉투를 재전달한다', async () => {
    vi.useFakeTimers()
    try {
      const bodies: string[] = []
      const fetcher: typeof fetch = async (_url, init) => {
        bodies.push(init!.body as string)
        if (bodies.length === 1) return new Promise((_resolve, reject) => {
          init!.signal!.addEventListener('abort', () => reject(new Error('private-timeout-detail')), { once: true })
        })
        return Response.json(wire(JSON.parse(init!.body as string)))
      }
      let id = 0
      const adapter = new SessionAdapter(createSender(fetcher), () => `timeout-${++id}`)
      const started = adapter.start('situation')
      await vi.advanceTimersByTimeAsync(25000)
      await started
      expect(adapter.getState()).toMatchObject({ phase: 'uncertain', issue: 'transport', snapshot: null, canRetry: true })
      expect(JSON.stringify(adapter.getState())).not.toContain('private-timeout-detail')
      await adapter.retry()
      expect(bodies[1]).toBe(bodies[0])
      expect(bodies.map(b => JSON.parse(b).operation)).toEqual(['start_session', 'start_session', 'choose_flow'])
      expect(adapter.getState().phase).toBe('ready')
      expect(vi.getTimerCount()).toBe(0)
    } finally { vi.useRealTimers() }
  })
  it('상황 변경 뒤 현재 snapshot을 동기화하고 이중 제출을 막는다', async () => {
    const { adapter, bodies } = harness()
    await adapter.start('situation')
    await Promise.all([adapter.operate('submit_situation', { intake: {} }), adapter.operate('submit_situation', { intake: {} })])
    expect(bodies.map(body => JSON.parse(body).operation)).toEqual(['start_session', 'choose_flow', 'submit_situation', 'sync_session_state'])
    expect(adapter.getState().snapshot).toEqual(emptySnapshot())
  })
  it('업무 성공 뒤 sync 유실은 업무를 다시 실행하지 않고 sync만 재전달한다', async () => {
    const { adapter, bodies } = harness((req, index) => {
      if (index === 4) throw new Error('sync-lost')
      return Response.json(wire(req))
    })
    await adapter.start('situation'); await adapter.operate('submit_situation', { intake: {} })
    expect(adapter.getState()).toMatchObject({ phase: 'uncertain', snapshot: null })
    await adapter.retry()
    expect(bodies[3]).toBe(bodies[4])
    expect(bodies.map(body => JSON.parse(body).operation).filter(op => op === 'submit_situation')).toHaveLength(1)
  })
  it('422 new_request 입력 오류는 수정된 새 요청으로 재제출한다', async () => {
    const { adapter, bodies } = harness((req, index) => Response.json(wire(req, index === 3 ? {
      outcome: 'failed', error: { ...error('VALUE_FORMAT_INVALID'), category: 'input' }, input_disposition: 'not_committed',
    } : {}), { status: index === 3 ? 422 : 200 }))
    await adapter.start('situation'); await adapter.operate('submit_situation', { intake: { original_narrative: '가상 첫 입력' } })
    expect(adapter.canOperate()).toBe(true)
    await adapter.operate('submit_situation', { intake: { original_narrative: '가상 수정 입력' } })
    expect(JSON.parse(bodies[3]).request_id).not.toBe(JSON.parse(bodies[2]).request_id)
    expect(adapter.getState().phase).toBe('ready')
  })
  it('본문 POST와 서버 버전으로 시작·경로 선택을 직렬화한다', async () => {
    const { adapter, fetcher, bodies } = harness()
    await adapter.start('situation')
    expect(adapter.getState().phase).toBe('ready')
    const choose = JSON.parse(bodies[1])
    expect(choose.operation).toBe('choose_flow')
    expect(choose.session_id).toBe('session-1')
    expect(choose.expected_state_code).toBe('N-01')
    expect(choose.expected_versions).toEqual({ policy_version: 'policy-v1', catalog_version: 'catalog-v1' })
    expect(fetcher.mock.calls.map(c => c[0])).toEqual(['/api/v1/sessions/start', '/api/v1/session-operations'])
    expect(fetcher.mock.calls[0][1]).toMatchObject({ method: 'POST', credentials: 'omit', cache: 'no-store', redirect: 'error' })
  })
  it('시작 버튼 이중 클릭에서 세션 시작을 한 번만 보낸다', async () => {
    const { adapter, bodies } = harness()
    await Promise.all([adapter.start('situation'), adapter.start('knowledge')])
    expect(bodies).toHaveLength(2)
  })
  it('시작 응답 유실은 같은 전체 봉투로 재시도한 뒤 경로를 선택한다', async () => {
    const { adapter, bodies } = harness((req, index) => {
      if (index === 1) throw new Error('private-network-details')
      return Response.json(wire(req, { replayed: index === 2 }))
    })
    await adapter.start('situation')
    expect(adapter.getState().phase).toBe('uncertain')
    await adapter.start('knowledge')
    expect(bodies).toHaveLength(1)
    await adapter.retry()
    expect(bodies[0]).toBe(bodies[1])
    expect(JSON.parse(bodies[2]).operation).toBe('choose_flow')
    expect(adapter.getState().phase).toBe('ready')
    expect(JSON.stringify(adapter.getState())).not.toContain('private-network-details')
  })
  it('업무 응답 유실 중 후속 업무를 막고 변경되지 않은 본문을 재전달한다', async () => {
    const { adapter, bodies } = harness((req, index) => {
      if (index === 3) throw new Error('lost')
      return Response.json(wire(req))
    })
    await adapter.start('situation')
    const payload = { flow: 'knowledge' }
    await adapter.operate('choose_flow', payload)
    payload.flow = 'situation'
    await adapter.operate('choose_flow', payload)
    expect(bodies).toHaveLength(3)
    await adapter.retry()
    expect(bodies[2]).toBe(bodies[3])
  })
  it('409는 오래된 업무 결과를 비우고 새 ID의 sync로 복구한다', async () => {
    const { adapter, bodies } = harness((req, index) => Response.json(wire(req, index === 3 ? {
      outcome: 'conflict', input_disposition: 'not_committed', error: error('STATE_TRANSITION_CONFLICT'),
    } : {}), { status: index === 3 ? 409 : 200 }))
    await adapter.start('situation')
    await adapter.operate('choose_flow', { flow: 'situation' })
    expect(adapter.getState().phase).toBe('conflict')
    await adapter.sync()
    expect(adapter.getState().snapshot).toEqual(emptySnapshot())
    expect(JSON.parse(bodies[3])).not.toHaveProperty('expected_state_code')
    expect(JSON.parse(bodies[3]).request_id).not.toBe(JSON.parse(bodies[2]).request_id)
  })
  it('폐기 지시는 snapshot과 재시도 본문을 보존하지 않는다', async () => {
    const { adapter, bodies } = harness((req, index) => Response.json(wire(req, index === 4 ? {
      outcome: 'failed', input_disposition: 'discarded', error: error('INPUT_REENTRY_REQUIRED', 'new_request'),
    } : {}), { status: index === 4 ? 422 : 200 }))
    await adapter.start('situation'); await adapter.sync()
    await adapter.operate('submit_situation', { original_narrative: 'synthetic-discard-marker' })
    expect(adapter.getState().snapshot).toBeNull()
    expect(adapter.getState().canRetry).toBe(false)
    await adapter.retry()
    expect(bodies).toHaveLength(4)
    expect(JSON.stringify(adapter.getState())).not.toContain('synthetic-discard-marker')
  })
  it('종료 요청 전 상태를 비우고 응답 유실은 최소 종료 봉투만 재전달한다', async () => {
    const { adapter, bodies } = harness((req, index) => {
      if (index === 4) throw new Error('end-lost')
      return Response.json(index === 5 ? {
        contract_version: 'v1', request_id: req.request_id, outcome: 'failed', effects: [],
        allowed_actions: [], input_disposition: 'not_received', replayed: false,
        error: { ...error('SESSION_UNAVAILABLE', 'new_session'), category: 'session' },
      } : wire(req), { status: index === 5 ? 410 : 200 })
    })
    await adapter.start('situation'); await adapter.sync(); await adapter.end()
    expect(adapter.getState()).toMatchObject({ phase: 'uncertain', response: null, snapshot: null, versions: null })
    const end = JSON.parse(bodies[3])
    expect(end.payload).toEqual({})
    expect(end).not.toHaveProperty('expected_versions')
    await adapter.retry()
    expect(bodies[3]).toBe(bodies[4])
    expect(adapter.getState().phase).toBe('expired')
  })
  it('삭제된 클라이언트의 늦은 시작 응답을 적용하지 않는다', async () => {
    let release!: (response: Response) => void
    const { adapter, bodies } = harness(() => new Promise(resolve => { release = resolve }))
    const started = adapter.start('situation')
    adapter.dispose()
    release(Response.json(wire(JSON.parse(bodies[0]))))
    await started
    expect(adapter.getState()).toEqual({ phase: 'idle', response: null, snapshot: null, versions: null, issue: null, canRetry: false })
    expect(bodies).toHaveLength(1)
  })
  it('다른 요청 또는 다른 세션의 응답을 성공으로 반영하지 않는다', async () => {
    const { adapter } = harness(req => Response.json(wire(req, { request_id: 'foreign-request' })))
    await adapter.start('situation')
    expect(adapter.getState()).toMatchObject({ phase: 'uncertain', issue: 'invalid-response', response: null })
  })
  it('HTML·비JSON 오류는 정제된 결과 불확실 상태로 표시한다', async () => {
    const { adapter } = harness(() => new Response('<html>private-error</html>', { status: 502 }))
    await adapter.start('situation')
    expect(adapter.getState().issue).toBe('invalid-response')
    expect(JSON.stringify(adapter.getState())).not.toContain('private-error')
  })
  it('서버 보류와 null snapshot을 유지하고 업무 내용을 비운다', async () => {
    const { adapter } = harness((req, index) => {
      const value = wire(req)
      if (index === 3) {
        value.state_code = 'B-01'; value.session.state_code = 'B-01'
        value.outcome = 'blocked'; Object.assign(value, { data: { current_versions: currentVersions(), snapshot: null } })
        value.allowed_actions = ['end_session', 'acknowledge_notice']
      }
      return Response.json(value)
    })
    await adapter.start('situation'); await adapter.sync()
    expect(adapter.getState().response?.state_code).toBe('B-01')
    expect(adapter.getState().snapshot).toBeNull()
  })
  it('unknown code·부정확한 snapshot은 계약 검사에서 거부한다', () => {
    const req: RequestEnvelope = { contract_version: 'v1', operation: 'start_session', request_id: 'r', client_screen: 'SC-01', payload: {} }
    expect(() => parseResponse(wire(req, { state_code: 'UNKNOWN' }))).toThrow('API_RESPONSE_INVALID')
    expect(() => snapshot({ ...emptySnapshot(), current_observation_ids: { trend: 'missing-observation' } })).toThrow('API_RESPONSE_INVALID')
    expect(() => snapshot({ ...emptySnapshot(), matches: [{ match_id: 'bad' }] })).toThrow('API_RESPONSE_INVALID')
  })
  it('snapshot이 없는 성공 sync를 복구 완료로 표현하지 않는다', async () => {
    const { adapter } = harness((req, index) => Response.json(wire(req, index === 3 ? { data: { current_versions: currentVersions() } } : {})))
    await adapter.start('situation'); await adapter.sync()
    expect(adapter.getState()).toMatchObject({ phase: 'uncertain', issue: 'invalid-response', snapshot: null })
  })
  it('서버 버전과 snapshot 객체가 다르면 복구를 거부한다', async () => {
    const { adapter } = harness((req, index) => Response.json(wire(req, index === 3 ? {
      data: { current_versions: { ...currentVersions(), summary_version: 2 }, snapshot: emptySnapshot() },
    } : {})))
    await adapter.start('situation'); await adapter.sync()
    expect(adapter.getState()).toMatchObject({ phase: 'uncertain', issue: 'invalid-response', snapshot: null })
  })
  it('동기화의 null 버전으로 이전 버전을 완전히 교체한다', async () => {
    const { adapter } = harness((req, index) => Response.json(wire(req, index === 2 ? {
      data: { current_versions: { ...currentVersions(), summary_version: 1 } },
    } : {})))
    await adapter.start('situation')
    expect(adapter.getState().versions?.summary_version).toBe(1)
    await adapter.sync()
    expect(adapter.getState().versions?.summary_version).toBeNull()
  })
  it('세션 정보 없는 정제된 서버 오류 후에도 알려진 세션을 종료할 수 있다', async () => {
    const { adapter, bodies } = harness((req, index) => {
      if (index === 3) return Response.json({
        contract_version: 'v1', outcome: 'failed', allowed_actions: [], effects: [],
        input_disposition: 'not_received', replayed: false,
        error: { ...error('TEMPORARY_PROCESSING_FAILURE', 'same_request'), category: 'temporary' },
      }, { status: 500 })
      if (index === 4) return Response.json({
        contract_version: 'v1', request_id: req.request_id, outcome: 'ended',
        allowed_actions: [], effects: [], input_disposition: 'accepted', replayed: false,
      })
      return Response.json(wire(req))
    })
    await adapter.start('situation'); await adapter.sync()
    expect(adapter.getState().response?.session).toBeNull()
    expect(adapter.hasSession()).toBe(true)
    await adapter.end()
    expect(JSON.parse(bodies[3]).session_id).toBe('session-1')
    expect(adapter.getState().phase).toBe('ended')
    expect(adapter.hasSession()).toBe(false)
  })
})
