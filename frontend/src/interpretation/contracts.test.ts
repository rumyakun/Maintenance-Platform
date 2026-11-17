import { describe, expect, it, vi } from 'vitest'
import { createInterpretationSender, parseInterpretation } from './contracts'
import { draftValue } from './fixtures.test-helper'

const response = () => ({ contract_version: 'interpretation-v1', request_id: 'r', generation: 1, status: 'review_ready', draft: draftValue(), replayed: false })
describe('8-4 해석 응답 경계', () => {
  it('널 생략과 정확한 코드 포인트 근거를 검증한다', () => {
    const value = response(), raw = '🙂 해수 스트레이너 차압 미확인'
    value.draft.raw_text = raw
    value.draft.candidates[0].evidence = { segment_id: 'SEG_0', start: 2, end: Array.from(raw).length, quote: Array.from(raw).slice(2).join('') }
    expect(parseInterpretation(value).draft?.raw_text).toBe(raw)
    value.draft.candidates[0].evidence.start = 3
    expect(() => parseInterpretation(value)).toThrow()
  })
  it('공백 원문 구간도 문자열을 바꾸지 않고 정확히 대조한다', () => {
    const value = response(), d = value.draft, c = d.candidates[0]
    d.raw_text = '스트레이너 질문\n  '
    c.field_key = 'intent'; c.status = 'needs_context'; c.value_kind = 'text'
    const end = Array.from(d.raw_text).length
    c.evidence = { segment_id: 'SEG_1', start: end - 2, end, quote: '  ' }
    expect(parseInterpretation(value).draft?.candidates[0].evidence.quote).toBe('  ')
  })
  it.each(['version', 'evidence', 'generation', 'extra', 'duplicate', 'kind', 'size'])('잘못된 %s 응답을 화면에서 거부한다', kind => {
    const value: Record<string, unknown> = response(), d = value.draft as ReturnType<typeof draftValue>
    if (kind === 'version') d.prompt_version = 'unknown'
    if (kind === 'evidence') d.candidates[0].evidence.quote = '다른 원문'
    if (kind === 'generation') d.generation = 2
    if (kind === 'extra') value.secret_detail = 'not-for-display'
    if (kind === 'duplicate') d.candidates.push(d.candidates[0])
    if (kind === 'kind') d.candidates[0].value_kind = 'diagnosis'
    if (kind === 'size') d.raw_text = 'a'.repeat(1001)
    expect(() => parseInterpretation(value)).toThrow()
  })
  it('후보 없는 applied 응답도 업무 결과가 있어야 한다', () => {
    expect(() => parseInterpretation({ ...response(), status: 'applied', draft: undefined })).toThrow()
  })
  it('관찰 답변 상태의 별도 projection에는 알려진 상태만 허용한다', () => {
    expect(parseInterpretation({ ...response(), resolution_refs: { 'observation-1': 'unavailable' } }).resolution_refs).toEqual({ 'observation-1': 'unavailable' })
    expect(() => parseInterpretation({ ...response(), resolution_refs: { 'observation-1': 'approved_safe' } })).toThrow()
  })
  it('본문 POST·비보관·무인증·외부 이동 차단을 사용한다', async () => {
    const fetcher = vi.fn(async () => Response.json(response()))
    await createInterpretationSender(fetcher)('{"request_id":"r"}')
    expect(fetcher).toHaveBeenCalledWith('/api/interpretation-v1/session-operations', expect.objectContaining({ method: 'POST', credentials: 'omit', cache: 'no-store', redirect: 'error', body: '{"request_id":"r"}' }))
  })
  it('85초 대기는 중단되며 자동 재호출하지 않는다', async () => {
    vi.useFakeTimers()
    try {
      let calls = 0
      const send = createInterpretationSender(async (_url, init) => new Promise((_resolve, reject) => {
        calls++; init!.signal!.addEventListener('abort', () => reject(new Error('timeout')))
      }))
      const completed = send('{}').catch(() => 'failed')
      await vi.advanceTimersByTimeAsync(85000)
      expect(await completed).toBe('failed'); expect(calls).toBe(1); expect(vi.getTimerCount()).toBe(0)
    } finally { vi.useRealTimers() }
  })
})
