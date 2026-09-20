import { describe, expect, it } from 'vitest'
import { evaluateFollowup, evaluateIntake, searchMockKnowledge } from './mockAdapter'
import { appReducer, initialState, type AppState } from './model'

function startSituation(description = '스트레이너 전후 차압 표시가 달라졌습니다.', equipment = '해수 스트레이너') {
  let state: AppState = appReducer(initialState, { type: 'START_SITUATION' })
  state = appReducer(state, { type: 'UPDATE_INTAKE', field: 'description', value: description })
  state = appReducer(state, { type: 'UPDATE_INTAKE', field: 'equipment', value: equipment })
  state = appReducer(state, { type: 'UPDATE_INTAKE', field: 'safety', value: 'clear' })
  return state
}

function confirmedSummary() {
  let state = startSituation()
  state = appReducer(state, { type: 'SUBMIT_INTAKE', outcome: evaluateIntake(state.intake) })
  state = appReducer(state, { type: 'SUMMARIZE' })
  return appReducer(state, { type: 'CONFIRM_SUMMARY' })
}

describe('4단계 상태·경계 계약', () => {
  it('상황 원문, 직접 지식 질문, 후속 답변의 안전 신호를 모두 우선 보류한다', () => {
    let intake = startSituation('스트레이너 주변에 연기가 나고 화재가 발생했습니다.')
    intake = appReducer(intake, { type: 'UPDATE_INTAKE', field: 'safety', value: 'unknown' })
    expect(appReducer(intake, { type: 'SUBMIT_INTAKE', outcome: evaluateIntake(intake.intake) }).screen).toBe('safety')

    let knowledge = appReducer(initialState, { type: 'START_KNOWLEDGE' })
    knowledge = appReducer(knowledge, { type: 'SET_QUERY', query: '스트레이너 주변에서 화재가 발생했습니다.' })
    knowledge = appReducer(knowledge, { type: 'SEARCH', outcome: searchMockKnowledge(knowledge.query) })
    expect(knowledge.screen).toBe('safety')

    let followup = startSituation()
    followup = appReducer(followup, { type: 'SUBMIT_INTAKE', outcome: evaluateIntake(followup.intake) })
    followup = appReducer(followup, {
      type: 'UPDATE_ANSWER_TEXT',
      questionId: 'alarm',
      value: '연기와 화재를 확인했습니다.',
      outcome: evaluateFollowup('연기와 화재를 확인했습니다.'),
    })
    expect(followup.screen).toBe('safety')
  })

  it('범위 밖 상황과 정보 부족 상황이 근거·보고 흐름에 들어가지 못하게 한다', () => {
    let outOfScope = startSituation('발전기 고장 원인을 알고 싶습니다.', '발전기')
    outOfScope = appReducer(outOfScope, { type: 'SUBMIT_INTAKE', outcome: evaluateIntake(outOfScope.intake) })
    expect(outOfScope.screen).toBe('boundary')
    expect(outOfScope.boundaryStatus).toBe('out-of-scope')

    let insufficient = startSituation('잘 모르겠습니다.', '')
    insufficient = appReducer(insufficient, { type: 'SUBMIT_INTAKE', outcome: evaluateIntake(insufficient.intake) })
    expect(insufficient.screen).toBe('intake')
    expect(insufficient.intakeIssue).toBe('insufficient')
  })

  it('과거에 수행된 사실 기록은 절차 요청으로 오인하지 않는다', () => {
    expect(evaluateFollowup('책임자 지시로 스트레이너를 개방했습니다.')).toBe('allow')
    expect(searchMockKnowledge('스트레이너 개방 순서를 알려줘')).toBe('blocked-procedure')
  })

  it('상황 수정 시 확인 상태와 이전 근거 선택을 무효화한다', () => {
    let state = confirmedSummary()
    state = appReducer(state, { type: 'OPEN_SITUATION_KNOWLEDGE', outcome: 'results' })
    state = appReducer(state, { type: 'OPEN_EVIDENCE', evidenceId: 'fixture-01' })
    state = appReducer(state, { type: 'INCLUDE_EVIDENCE', evidenceId: 'fixture-01' })
    state = appReducer(state, { type: 'GO_TO', screen: 'summary' })
    state = appReducer(state, { type: 'GO_TO', screen: 'intake' })
    state = appReducer(state, { type: 'UPDATE_INTAKE', field: 'description', value: '스트레이너 주변 소음을 직접 관찰했습니다.' })

    expect(state.summaryConfirmed).toBe(false)
    expect(state.reportEvidenceIds).toEqual([])
    expect(state.searchStatus).toBe('idle')
  })

  it('모순 상세 내용을 보존하고 빈 답변을 미확인으로 정규화한다', () => {
    let state = startSituation()
    state = appReducer(state, { type: 'SUBMIT_INTAKE', outcome: evaluateIntake(state.intake) })
    state = appReducer(state, {
      type: 'UPDATE_ANSWER_TEXT',
      questionId: 'measurement',
      value: '현장 0.2 bar, 제어실 0.8 bar (가상)',
      outcome: 'allow',
    })
    state = appReducer(state, { type: 'SET_ANSWER_STATUS', questionId: 'measurement', status: 'conflict', label: '서로 다르게 표시됨' })
    expect(state.answers.measurement).toEqual({ value: '현장 0.2 bar, 제어실 0.8 bar (가상)', status: 'conflict' })

    state = appReducer(state, { type: 'UPDATE_ANSWER_TEXT', questionId: 'measurement', value: '', outcome: 'allow' })
    expect(state.answers.measurement).toBeUndefined()
    state = appReducer(state, { type: 'SUMMARIZE' })
    expect(state.answers.measurement).toEqual({ value: '미확인', status: 'unknown' })
  })

  it('참고 근거를 제외할 수 있고 완료 시 세션 데이터를 폐기한다', () => {
    let state = confirmedSummary()
    state = appReducer(state, { type: 'OPEN_SITUATION_KNOWLEDGE', outcome: 'results' })
    state = appReducer(state, { type: 'OPEN_EVIDENCE', evidenceId: 'fixture-01' })
    state = appReducer(state, { type: 'INCLUDE_EVIDENCE', evidenceId: 'fixture-01' })
    state = appReducer(state, { type: 'OPEN_SITUATION_KNOWLEDGE', outcome: 'results' })
    state = appReducer(state, { type: 'OPEN_EVIDENCE', evidenceId: 'fixture-01' })
    state = appReducer(state, { type: 'REMOVE_EVIDENCE', evidenceId: 'fixture-01' })
    expect(state.reportEvidenceIds).toEqual([])

    state = appReducer(state, { type: 'FINISH' })
    expect(state.screen).toBe('done')
    expect(state.intake).toEqual(initialState.intake)
    expect(state.answers).toEqual({})
    expect(state.reportEvidenceIds).toEqual([])
  })

  it('빈 검색과 정상 무결과를 서로 다른 상태로 유지한다', () => {
    let state = appReducer(initialState, { type: 'START_KNOWLEDGE' })
    state = appReducer(state, { type: 'SEARCH', outcome: searchMockKnowledge('   ') })
    expect(state.searchStatus).toBe('empty')

    state = appReducer(state, { type: 'SET_QUERY', query: '도장 색상' })
    state = appReducer(state, { type: 'SEARCH', outcome: searchMockKnowledge(state.query) })
    expect(state.searchStatus).toBe('no-results')
  })

  it('확인되지 않은 요약과 불가능한 화면 전이를 reducer에서 차단한다', () => {
    let state = startSituation()
    state = appReducer(state, { type: 'SUBMIT_INTAKE', outcome: evaluateIntake(state.intake) })
    state = appReducer(state, { type: 'SUMMARIZE' })

    expect(appReducer(state, { type: 'OPEN_REPORT' }).screen).toBe('summary')
    expect(appReducer(state, { type: 'OPEN_SITUATION_KNOWLEDGE', outcome: 'results' }).screen).toBe('summary')
    expect(appReducer(initialState, { type: 'GO_TO', screen: 'report' }).screen).toBe('start')
  })
})
