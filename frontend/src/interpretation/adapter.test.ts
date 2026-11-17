import { describe, expect, it } from 'vitest'
import { business, draftValue, harness, interpretation, source } from './fixtures.test-helper'
import type { InterpretationResult } from './contracts'

describe('8-4 해석 수명·업무 동기화', () => {
  it('수동 세션에서는 해석 API를 호출하지 않고 명시 요청 후에만 초안을 만든다', async () => {
    const { adapter, bodies, businessBodies } = harness()
    await adapter.start('situation')
    expect(bodies).toHaveLength(0)
    adapter.interpretation.open('situation_intake')
    expect(adapter.canOperate()).toBe(false)
    await adapter.interpretation.request(source, '', '')
    expect(bodies).toHaveLength(0)
    await adapter.interpretation.request(source, 'clear', 'no')
    expect(adapter.interpretation.getState().phase).toBe('review')
    expect(businessBodies).toHaveLength(2)
    expect(JSON.parse(bodies[1])).toMatchObject({ raw_text: source, expected_generation: 1 })
    await adapter.operate('submit_situation', {})
    expect(businessBodies).toHaveLength(2)
  })
  it('취소로 내용을 지우고 늦은 모델 응답을 무시한다', async () => {
    let finish: ((r: InterpretationResult) => void) | undefined, pendingRequest = false
    const { adapter, bodies } = harness(async req => {
      if (req.operation === 'request_interpretation') {
        pendingRequest = true
        return new Promise(resolve => { finish = resolve })
      }
      if (req.operation === 'get_interpretation' && pendingRequest) return { status: 200, response: interpretation(req, { status: 'pending', draft: { ...draftValue(), status: 'pending', candidates: [] } }) }
      return { status: 200, response: interpretation(req, req.operation === 'discard_interpretation' ? { status: 'discarded' } : {}) }
    })
    await adapter.start('situation'); adapter.interpretation.open('situation_intake')
    const run = adapter.interpretation.request(source, 'clear', 'no')
    await new Promise(resolve => setTimeout(resolve, 0))
    expect(pendingRequest).toBe(true)
    await adapter.interpretation.close()
    expect(adapter.interpretation.getState()).toMatchObject({ phase: 'closed', draft: null })
    const req = JSON.parse(bodies.find(b => JSON.parse(b).operation === 'request_interpretation')!)
    finish!({ status: 200, response: interpretation(req, { status: 'review_ready', draft: draftValue() }) }); await run
    expect(adapter.interpretation.getState().draft).toBeNull()
    expect(bodies.filter(b => JSON.parse(b).operation === 'discard_interpretation')).toHaveLength(1)
  })
  it('결과 유실 후에는 조회만 하며 추론을 재호출하지 않는다', async () => {
    let generated = false
    const { adapter, bodies } = harness(async req => {
      if (req.operation === 'request_interpretation') { generated = true; throw new Error('private-network-details') }
      return { status: 200, response: interpretation(req, generated ? { status: 'review_ready', draft: draftValue() } : {}) }
    })
    await adapter.start('situation'); adapter.interpretation.open('situation_intake')
    await adapter.interpretation.request(source, 'clear', 'no')
    expect(adapter.interpretation.getState()).toMatchObject({ phase: 'uncertain', issue: 'RESULT_UNCERTAIN' })
    expect(JSON.stringify(adapter.interpretation.getState())).not.toContain('private-network-details')
    await adapter.interpretation.recover()
    expect(adapter.interpretation.getState().phase).toBe('review')
    expect(bodies.filter(b => JSON.parse(b).operation === 'request_interpretation')).toHaveLength(1)
  })
  it('확인 적용 유실을 동일 봉투로 재전달하고 v1 snapshot만 동기화한다', async () => {
    let applied = 0
    const { adapter, bodies, businessBodies } = harness(async req => {
      if (req.operation === 'apply_interpretation') {
        if (++applied === 1) throw new Error('lost')
        return { status: 200, response: interpretation(req, { status: 'applied', generation: 2, business_result: business({ request_id: req.request_id, session_id: req.session_id }), review_origins: { 'candidate-test': 'user_accept' }, replayed: true }) }
      }
      return { status: 200, response: interpretation(req, req.operation === 'request_interpretation' ? { status: 'review_ready', draft: draftValue() } : {}) }
    })
    await adapter.start('situation'); adapter.interpretation.open('situation_intake')
    await adapter.interpretation.request(source, 'clear', 'no')
    await adapter.interpretation.apply({ policy: { safety_concern: 'clear', immediate_risk_concern: false } }, [{ candidate_id: 'candidate-test', decision: 'accept' }], 'clear', 'no')
    expect(adapter.interpretation.getState()).toMatchObject({ phase: 'uncertain', draft: null, canReplayApply: true })
    await adapter.interpretation.replayApply()
    const applies = bodies.filter(b => JSON.parse(b).operation === 'apply_interpretation')
    expect(applies[0]).toBe(applies[1])
    expect(adapter.interpretation.getState().phase).toBe('closed')
    expect(adapter.getState().snapshot?.intake).toBeNull()
    expect(businessBodies.map(b => JSON.parse(b).operation)).toEqual(['start_session', 'choose_flow', 'sync_session_state'])
  })
  it('종료·만료는 원문·후보를 지우고 뒤늦은 응답을 복원하지 않는다', async () => {
    const { adapter } = harness()
    await adapter.start('situation'); adapter.interpretation.open('situation_intake')
    await adapter.interpretation.request(source, 'clear', 'no')
    await adapter.end()
    expect(adapter.getState().phase).toBe('ended')
    expect(adapter.interpretation.getState()).toMatchObject({ phase: 'closed', draft: null, target: null })
    const expired = harness(async req => ({ status: 410, response: interpretation(req, { generation: null, status: 'unavailable', error_code: 'SESSION_UNAVAILABLE' }) }))
    await expired.adapter.start('situation'); expired.adapter.interpretation.open('situation_intake')
    await expired.adapter.interpretation.request(source, 'clear', 'no')
    expect(expired.adapter.getState().phase).toBe('expired')
    expect(expired.adapter.interpretation.getState().draft).toBeNull()
  })
  it('다른 원문·세션의 결과를 채택하지 않는다', async () => {
    const { adapter } = harness(async req => ({ status: 200, response: interpretation(req, req.operation === 'request_interpretation' ? { status: 'review_ready', draft: draftValue('다른 가상 원문') } : {}) }))
    await adapter.start('situation'); adapter.interpretation.open('situation_intake')
    await adapter.interpretation.request(source, 'clear', 'no')
    expect(adapter.interpretation.getState()).toMatchObject({ phase: 'uncertain', draft: null })
  })
})
