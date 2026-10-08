import { describe, expect, it } from 'vitest'
import { parseInterpretation } from './contracts'
import { draftValue } from './fixtures.test-helper'
import { canAccept, initialReview, reviewedTerms, reviewsPayload, situationConfirmation } from './model'

function draft() { return parseInterpretation({ contract_version: 'interpretation-v1', request_id: 'r', generation: 1, status: 'review_ready', draft: draftValue(), replayed: false }).draft! }
const intake = { intake: { original_narrative: '가상 원문' }, policy: { safety_concern: 'clear', immediate_risk_concern: false } }
describe('8-4 명시 확인 payload', () => {
  it('기본 채택 없이 모든 후보를 직접 검토해야 한다', () => {
    const d = draft(), c = d.candidates[0], r = initialReview(c)
    expect(r.decision).toBe(''); expect(r.answer.quality).toBe('')
    expect(() => reviewsPayload(d, { [c.candidate_id]: r })).toThrow(/모든 후보/)
    const result = situationConfirmation(d, { [c.candidate_id]: { ...r, decision: 'accept' } }, intake)
    expect(result.field_states).toEqual([{ field_key: 'measurement_context', resolution: 'unknown' }])
  })
  it('수치에는 정보 품질·단위·위치·시각을 직접 입력해야 한다', () => {
    const d = draft(), c = d.candidates[0]
    c.status = 'needs_context'; c.value_kind = 'number'; c.value = 0.4; c.unit = 'bar'
    expect(canAccept(c, d.target)).toBe(false)
    const r = { ...initialReview(c), decision: 'edit' as const }
    expect(() => situationConfirmation(d, { [c.candidate_id]: r }, intake)).toThrow(/정보 구분/)
    r.answer.quality = 'received'
    expect(() => situationConfirmation(d, { [c.candidate_id]: r }, intake)).toThrow(/계측 위치/)
    r.answer.point = '스트레이너 전후'; r.answer.time = { kind: 'unknown', value: '' }
    expect(situationConfirmation(d, { [c.candidate_id]: r }, intake).field_states).toEqual([{ field_key: 'measurement_context', resolution: 'answered', quality_state: 'received', value_kind: 'number', value: 0.4, unit: 'bar', measurement_point: '스트레이너 전후', observed_time: { time_kind: 'unknown' } }])
  })
  it('같은 항목의 중복 후보를 자동 병합하지 않는다', () => {
    const d = draft(), c = d.candidates[0]
    d.candidates.push({ ...c, candidate_id: 'second' })
    const r = { ...initialReview(c), decision: 'accept' as const }
    expect(() => situationConfirmation(d, { [c.candidate_id]: r, second: r }, intake)).toThrow(/같은 항목/)
    expect(situationConfirmation(d, { [c.candidate_id]: r, second: { ...r, decision: 'omit' } }, intake).field_states).toHaveLength(1)
  })
  it('검색어는 선택한 원문 후보·직접 수정만 포함한다', () => {
    const d = draft(), c = d.candidates[0]
    d.target = 'direct_search'; c.field_key = 'search_term'; c.value_kind = 'text'; c.value = '차압'
    const r = initialReview(c)
    expect(reviewedTerms(d, { [c.candidate_id]: { ...r, decision: 'omit' } })).toEqual([])
    expect(reviewedTerms(d, { [c.candidate_id]: { ...r, decision: 'accept' } })).toEqual(['차압'])
    expect(reviewedTerms(d, { [c.candidate_id]: { ...r, decision: 'edit', term: '보고 미확인' } })).toEqual(['보고', '미확인'])
    c.field_key = 'intent'; expect(canAccept(c, d.target)).toBe(false)
  })
})
