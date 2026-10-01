import { describe, expect, it } from 'vitest'
import { snapshot, type Snapshot, type WireObject } from '../api/contracts'
import { currentObservation, emptyAnswer, emptyIntake, followupPayload, intakePayload, knownQuestions, pendingQuestions, timePayload, type IntakeDraft } from './model'

const intake: WireObject = { safety_responses: ['unknown', 'False'] }
const question = (key: string, id = `question-${key}`): WireObject => ({ question_id: id, target_field_key: key, template_key: `followup.${key}`, priority: 3, response_state: 'pending' })
const validIntake = (): IntakeDraft => ({ ...emptyIntake(), narrative: '가상 관찰 문장', role: '초급 기관사', equipment: '해수 스트레이너', operating: 'unknown', time: { kind: 'unknown', value: '' }, safety: 'unknown', immediate: 'no' })
const summarySnapshot = () => ({
  intake: { ...(intakePayload(validIntake()).intake as WireObject), intake_id: 'intake-1', safety_responses: ['unknown', 'False'] },
  observations: [{ observation_id: 'report', field_key: 'reporting_status', value_kind: 'text', value: '가상 보고 기록', quality_state: 'received', origin_type: 'narrative', origin_ref: 'intake-1' },
    { observation_id: 'action', field_key: 'performed_actions', value_kind: 'text', value: null, quality_state: 'unknown', origin_type: 'narrative', origin_ref: 'intake-1' }],
  current_observation_ids: { reporting_status: 'report', performed_actions: 'action' }, followups: [],
  summary: { summary_id: 'summary-1', intake_id: 'intake-1', summary_version: 1, confirmation_state: 'draft', observed_refs: [] as string[], received_refs: ['report'], estimated_refs: [], unknown_refs: ['action'], conflict_groups: [], reporting_status_ref: 'report', performed_action_refs: ['action'] },
  knowledge_query: null, matches: [], selections: [], report_draft: null,
})

describe('7-3 명시적 상황 입력 계약', () => {
  it('입력한 장비 표현과 미확인 시각·안전을 그대로 전달한다', () => {
    const draft = validIntake(); draft.equipment = '보일러'
    expect(intakePayload(draft)).toMatchObject({ intake: {
      original_narrative: '가상 관찰 문장', equipment_context: { functional_label: '보일러', operating_state: 'unknown' }, observation_time: { time_kind: 'unknown' },
    }, policy: { safety_concern: 'unknown', immediate_risk_concern: false } })
  })
  it('미선택 역할·시각·안전을 자동 채우지 않는다', () => {
    for (const draft of [{ ...validIntake(), role: '' }, { ...validIntake(), time: { kind: '', value: '' } as const }, { ...validIntake(), safety: '' as const }]) {
      expect(() => intakePayload(draft)).toThrow()
    }
  })
  it('정확한 시각에 시간대를 요구하고 대략적인 시각은 변환하지 않는다', () => {
    expect(() => timePayload({ kind: 'exact', value: '2026-10-01T09:00:00' })).toThrow(/시간대/)
    expect(timePayload({ kind: 'exact', value: '2026-10-01T09:00:00+09:00' })).toEqual({ time_kind: 'exact', timestamp: '2026-10-01T09:00:00+09:00' })
    expect(timePayload({ kind: 'approximate', value: '오늘 오전' })).toEqual({ time_kind: 'approximate', display_text: '오늘 오전' })
  })
  it('빈 질문은 생략하며 명시적 unknown·unavailable만 값 없이 보낸다', () => {
    const a = question('trend'), b = question('phenomenon'), c = question('measurement_context')
    const data = followupPayload([a, b, c], {
      'question-trend': { ...emptyAnswer(), resolution: 'unknown', value: '보내지 않을 오래된 초안' },
      'question-measurement_context': { ...emptyAnswer(), resolution: 'unavailable' },
    }, intake)
    expect(data.field_states).toEqual([{ question_id: 'question-trend', field_key: 'trend', resolution: 'unknown' },
      { question_id: 'question-measurement_context', field_key: 'measurement_context', resolution: 'unavailable' }])
    expect(data.policy).toEqual({ safety_concern: 'unknown', immediate_risk_concern: false })
  })
  it('모든 빈 답변을 요약을 위한 미확인으로 바꾸지 않는다', () => {
    expect(() => followupPayload([question('trend')], {}, intake)).toThrow(/적어도 한 질문/)
  })
  it('답변은 값·품질을 요구하고 추정을 관찰로 바꾸지 않는다', () => {
    const q = question('trend'), draft = { ...emptyAnswer(), resolution: 'answered' as const, value: '가상 추정' }
    expect(() => followupPayload([q], { 'question-trend': draft }, intake)).toThrow(/정보 구분/)
    expect(followupPayload([q], { 'question-trend': { ...draft, quality: 'estimated' } }, intake).field_states).toEqual([
      { field_key: 'trend', question_id: 'question-trend', resolution: 'answered', quality_state: 'estimated', value_kind: 'text', value: '가상 추정' },
    ])
  })
  it('수치는 단위·위치·시각 맥락 없이 text로 대체하지 않는다', () => {
    const q = question('measurement_context'), key = 'question-measurement_context'
    const draft = { ...emptyAnswer(), resolution: 'answered' as const, quality: 'received' as const, kind: 'number' as const, value: '0.2' }
    expect(() => followupPayload([q], { [key]: draft }, intake)).toThrow(/단위/)
    expect(() => followupPayload([q], { [key]: { ...draft, unit: 'bar', point: '전후 차압 표시' } }, intake)).toThrow(/시각/)
    expect(followupPayload([q], { [key]: { ...draft, unit: 'bar', point: '전후 차압 표시', time: { kind: 'unknown', value: '' } } }, intake).field_states).toEqual([
      { field_key: 'measurement_context', question_id: key, resolution: 'answered', quality_state: 'received', value_kind: 'number', value: 0.2, unit: 'bar', measurement_point: '전후 차압 표시', observed_time: { time_kind: 'unknown' } },
    ])
  })
  it('유한하지 않은 값과 문자열 수치 조합을 거부한다', () => {
    for (const value of ['NaN', 'Infinity', '0.2 bar', '1e999']) expect(() => followupPayload([question('trend')], {
      'question-trend': { ...emptyAnswer(), resolution: 'answered', quality: 'observed', kind: 'number', value },
    }, intake)).toThrow(/숫자/)
  })
  it('모순 답변은 양쪽 내용을 보존하고 품질을 임의로 확정하지 않는다', () => {
    const data = followupPayload([question('trend')], { 'question-trend': { ...emptyAnswer(), resolution: 'conflicting', value: '가상 상충 내용' } }, intake)
    expect((data.field_states as WireObject[])[0]).toEqual({ field_key: 'trend', question_id: 'question-trend', resolution: 'conflicting', value_kind: 'text', value: '가상 상충 내용' })
  })
  it('서버 pending 질문·priority와 현재 관찰 참조만 사용한다', () => {
    const state = { followups: [{ ...question('trend'), priority: 4 }, { ...question('phenomenon'), priority: 2 }, { ...question('trend', 'old'), response_state: 'answered' }],
      current_observation_ids: { trend: 'current' }, observations: [{ observation_id: 'old', field_key: 'trend', value: '오래된 값' }, { observation_id: 'current', field_key: 'trend', value: '현재 값' }] } as unknown as Snapshot
    expect(pendingQuestions(state).map(q => q.question_id)).toEqual(['question-phenomenon', 'question-trend'])
    expect(currentObservation(state, 'trend')?.value).toBe('현재 값')
    expect(knownQuestions([question('trend')])).toBe(true)
    expect(knownQuestions([question('not-supported')])).toBe(false)
    expect(knownQuestions([{ ...question('trend'), template_key: 'unexpected' }])).toBe(false)
  })
  it('요약에서 미확인을 관찰로 승격한 참조는 성공으로 표시하지 않는다', () => {
    const state = summarySnapshot()
    expect(() => snapshot(state)).not.toThrow()
    state.summary.observed_refs = ['action']
    expect(() => snapshot(state)).toThrow('API_RESPONSE_INVALID')
  })
  it('보고·기수행 조치 참조가 다른 항목을 가리키면 요약 확인을 막는다', () => {
    const state = summarySnapshot()
    state.summary.reporting_status_ref = 'action'
    expect(() => snapshot(state)).toThrow('API_RESPONSE_INVALID')
    state.summary.reporting_status_ref = 'report'; state.summary.performed_action_refs = ['report']
    expect(() => snapshot(state)).toThrow('API_RESPONSE_INVALID')
  })
})
