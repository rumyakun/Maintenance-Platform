import { InvalidResponse, type Snapshot, type WireObject } from '../api/contracts'
import { DraftError } from '../situation/model'

export interface SearchDraft { question: string; terms: string; category: '' | 'fault_knowledge' | 'maintenance_knowledge'; contextIds: string[] }
export const emptySearch = (): SearchDraft => ({ question: '', terms: '', category: '', contextIds: [] })
export function searchPayload(draft: SearchDraft, mode: 'direct' | 'from_summary', snapshot: Snapshot | null): WireObject {
  const terms = [...new Set(draft.terms.trim().split(/\s+/).filter(Boolean))]
  if (!draft.category) throw new DraftError('찾을 정보 종류를 선택해 주세요.')
  if (!terms.length) throw new DraftError('검색에 사용할 단어를 직접 입력해 주세요. 질문에서 자동 추출하지 않습니다.')
  if (mode === 'direct' && !draft.question.trim()) throw new DraftError('찾고 싶은 내용을 입력해 주세요.')
  const policy: WireObject = { safety_concern: 'unknown', immediate_risk_concern: false }
  if (mode === 'from_summary') {
    if (!snapshot?.intake || snapshot.summary?.confirmation_state !== 'confirmed') throw new InvalidResponse()
    if (draft.contextIds.some(id => !snapshot.observations.some(o => o.observation_id === id &&
      snapshot.current_observation_ids[o.field_key as string] === id && ['observed', 'received', 'estimated'].includes(o.quality_state as string)))) throw new InvalidResponse()
    const safety = snapshot.intake.safety_responses as string[]
    policy.safety_concern = safety[0]; policy.immediate_risk_concern = safety[1] === 'True'
  } else if (draft.contextIds.length) throw new InvalidResponse()
  return { entry_mode: mode, knowledge_category: draft.category, equipment_scope: 'sea_water_cooling_strainer',
    query_terms: terms, phenomenon_codes: [], context_codes: [], excluded_context_codes: [],
    context_observation_refs: [...new Set(draft.contextIds)], ...(draft.question.trim() ? { question_text: draft.question } : {}), policy }
}
export const relevanceLabels: Record<string, string> = {
  direct: '가상 조건의 현상 코드 일치', similar: '가상 조건의 맥락 코드 일치', reference: '검색어 일치에 따른 참고',
}
export const applicabilityLabels: Record<string, string> = {
  equipment_match: '같은 장비 범위의 가상 검증 일치', partial_match: '가상 자료의 일부 조건만 일치', unknown: '적용 범위 미확인', not_directly_applicable: '직접 적용 대상 아님',
}
export const reasonLabels: Record<string, string> = {
  equipment_scope_match: '장비 범위 일치', phenomenon_scope_match: '현상 코드 일치', context_code_match: '맥락 코드 일치', normalized_term_match: '입력한 검색어 일치',
}
export function workspaceKey(snapshot: Snapshot | null) {
  return `${snapshot?.knowledge_query?.query_id ?? ''}:${snapshot?.summary?.summary_id ?? ''}:${snapshot?.summary?.summary_version ?? ''}:${snapshot?.summary?.confirmation_state ?? ''}`
}
