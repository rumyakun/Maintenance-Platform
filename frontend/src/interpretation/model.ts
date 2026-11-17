import type { WireObject } from '../api/contracts'
import { DraftError, emptyAnswer, followupPayload, type AnswerDraft } from '../situation/model'
import type { Candidate, Decision, Draft } from './contracts'

export interface Review { decision: '' | Decision; answer: AnswerDraft; term: string }
export const intakeFields = new Set(['observer_role', 'equipment_context', 'observation_time', 'operating_state'])
export function canAccept(candidate: Candidate, target: Draft['target']) {
  return candidate.status === 'proposed' && (target === 'situation_intake'
    ? !intakeFields.has(candidate.field_key) && ['unknown', 'unavailable'].includes(candidate.value_kind)
    : candidate.field_key === 'search_term' && typeof candidate.value === 'string')
}
export function initialReview(candidate: Candidate): Review {
  return { decision: '', term: typeof candidate.value === 'string' ? candidate.value : '', answer: { ...emptyAnswer(), resolution: 'answered',
    kind: candidate.value_kind === 'number' ? 'number' : 'text', value: candidate.value === null ? '' : String(candidate.value), unit: candidate.unit ?? '' } }
}
export function reviewsPayload(draft: Draft, reviews: Record<string, Review>) {
  return draft.candidates.map(c => {
    const r = reviews[c.candidate_id]
    if (!r?.decision) throw new DraftError('모든 후보에서 채택·수정·제외 중 하나를 선택해 주세요.')
    if (r.decision === 'accept' && !canAccept(c, draft.target)) throw new DraftError('이 후보는 원문과 맥락을 확인해 수정하거나 제외해 주세요.')
    return { candidate_id: c.candidate_id, decision: r.decision }
  })
}
export function situationConfirmation(draft: Draft, reviews: Record<string, Review>, intake: WireObject): WireObject {
  reviewsPayload(draft, reviews)
  const included = draft.candidates.filter(c => reviews[c.candidate_id].decision !== 'omit' && !intakeFields.has(c.field_key))
  if (new Set(included.map(c => c.field_key)).size !== included.length) throw new DraftError('같은 항목의 후보가 여러 개입니다. 하나에 함께 기록하고 나머지는 제외해 주세요.')
  const policy = intake.policy as WireObject
  const fields = included.map(c => {
    const r = reviews[c.candidate_id]
    if (r.decision === 'accept') return { field_key: c.field_key, resolution: c.value_kind }
    const payload = followupPayload([{ question_id: c.candidate_id, target_field_key: c.field_key }], { [c.candidate_id]: r.answer },
      { safety_responses: [policy.safety_concern as string, policy.immediate_risk_concern ? 'True' : 'False'] })
    const field = { ...(payload.field_states as WireObject[])[0] }
    delete field.question_id
    return field
  })
  return { ...intake, field_states: fields }
}
export function reviewedTerms(draft: Draft, reviews: Record<string, Review>): string[] {
  reviewsPayload(draft, reviews)
  return [...new Set(draft.candidates.filter(c => c.field_key === 'search_term' && reviews[c.candidate_id].decision !== 'omit').flatMap(c => {
    const r = reviews[c.candidate_id], term = r.decision === 'accept' ? c.value as string : r.term
    if (!term.trim()) throw new DraftError('수정한 검색어를 입력하거나 후보를 제외해 주세요.')
    return term.trim().split(/\s+/)
  }))]
}
export const contextLabels: Record<string, string> = {
  user_selected_category: '찾을 정보 종류를 직접 선택해 주세요.', source_meaning: '원문의 의미를 직접 확인해 주세요.',
  unknown_subject: '무엇이 미확인인지 분명하지 않습니다.', resolution: '답변 상태를 직접 선택해 주세요.', resolution_subject: '미확인 대상이 분명하지 않습니다.',
  measurement_value: '계측값을 직접 확인해 주세요.', quality: '직접 관찰·전달·추정 구분을 선택해 주세요.',
  source_contains_emoji: '원문의 그림문자가 포함된 값은 자동 채택하지 않습니다.', multiple_claims: '같은 항목에 여러 원문 후보가 있습니다.',
  unit: '단위가 필요합니다.', measurement_point: '계측 위치가 필요합니다.', observed_time: '계측 시각이 필요합니다.',
  time: '시각을 직접 확인해 주세요.', user_confirmation: '내용을 직접 확인해 주세요.',
}
export const issueCopy: Record<string, string> = {
  INPUT_REQUIRED: '원문 1,000자 이내와 현장 안전·즉각 위험 답변을 입력해 주세요.',
  MODEL_NOT_CONFIGURED: '현재 로컬 해석 모델이 설정되지 않았습니다. 수동 입력을 사용할 수 있습니다.',
  CALL_BUDGET_EXHAUSTED: '승인된 해석 호출 한도를 모두 사용했습니다. 수동 입력을 사용할 수 있습니다.',
  RESULT_UNCERTAIN: '해석 결과를 확인하지 못했습니다. 모델을 다시 호출하지 않고 현재 초안을 확인할 수 있습니다.',
  APPLY_UNCERTAIN: '확인 적용 결과가 불명확합니다. 같은 확인 요청으로 결과를 다시 확인하거나 현재 상태를 확인하세요.',
  DISCARD_UNCONFIRMED: '서버의 초안 폐기를 확인하지 못했습니다. 현재 상태를 확인하거나 세션을 종료해 주세요.',
  REVIEW_INVALID: '선택한 후보와 확인 입력의 상태·필수 맥락을 다시 확인해 주세요.',
  ALL_CANDIDATES_REQUIRE_REVIEW: '모든 후보를 항목별로 검토해 주세요.',
  BUSINESS_VALIDATION_FAILED: '기존 입력 검증을 통과하지 못했습니다. 확인 입력을 수정해 주세요.',
  STALE_CONTEXT: '상황이나 요약이 바뀌어 초안을 사용할 수 없습니다. 현재 상태를 확인해 주세요.',
  STALE_SOURCE: '현재 원문과 연결되지 않는 초안입니다. 현재 상태를 확인해 주세요.',
  INVALID_OUTPUT: '해석 출력이 원문 검증을 통과하지 못해 폐기했습니다. 수동 입력을 사용할 수 있습니다.',
  RUNTIME_TIMEOUT: '해석 시간이 초과되었습니다. 수동 입력을 사용할 수 있습니다.',
  RUNTIME_CANCELLED: '해석 실행을 취소했습니다.',
  CALL_INTERVAL: '해석 요청 사이에는 5초 이상의 간격이 필요합니다.',
  SESSION_CALL_LIMIT: '이 세션의 해석 요청 한도에 도달했습니다.',
  RUNTIME_BUSY: '로컬 해석 모델을 사용 중입니다. 수동 입력을 사용할 수 있습니다.',
}
