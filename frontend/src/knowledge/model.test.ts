import { describe, expect, it } from 'vitest'
import { InvalidResponse, reportSections, validateEvidenceCard, type Snapshot } from '../api/contracts'
import { searchPayload } from './model'
import { DraftError } from '../situation/model'

const card = () => ({ match_id: 'm1', query_id: 'q1', knowledge_id: 'virtual1', knowledge_version: 1, display_order: 1,
  relevance_level: 'reference', applicability_display: 'partial_match', match_reason_codes: ['normalized_term_match'], limitation_refs: ['limit1'],
  title: '서버 가상 제목', summary_text: '서버 가상 요약', limitations: ['실제 근거가 아닙니다.'],
  material_kind: 'synthetic_validation', review_state: 'synthetic_only', source_access_applicable: false })
function current(): Snapshot {
  return { intake: { safety_responses: ['unknown', 'False'] }, followups: [], knowledge_query: null, matches: [card()],
    observations: [
      { observation_id: 'o1', field_key: 'phenomenon', quality_state: 'observed', value: '가상 관찰' },
      { observation_id: 'o2', field_key: 'trend', quality_state: 'estimated', value: '가상 추정' },
      { observation_id: 'o3', field_key: 'reporting_status', quality_state: 'unknown', value: null },
    ], current_observation_ids: { phenomenon: 'o1', trend: 'o2', reporting_status: 'o3' },
    summary: { summary_id: 's1', summary_version: 2, confirmation_state: 'confirmed', observed_refs: ['o1'], received_refs: [],
      estimated_refs: ['o2'], unknown_refs: ['o3'], conflict_groups: [], reporting_status_ref: 'o3', performed_action_refs: [] },
    selections: [{ selection_id: 'sel1', match_id: 'm1', summary_id: 's1', summary_version: 2, limitation_acknowledged: true }],
    report_draft: { draft_id: 'd1', draft_version: 1, draft_state: 'review_only', summary_id: 's1', summary_version: 2,
      observation_refs: ['o1', 'o2'], unknown_refs: ['o3'], performed_action_refs: [], evidence_selection_refs: ['sel1'],
      rendered_sections: { 'report.observed_refs': 'o1', 'report.received_refs': '', 'report.estimated_refs': 'o2',
        'report.unknown_refs': 'o3', 'report.conflict_refs': '', 'report.reporting_status_ref': 'o3',
        'report.performed_action_refs': '', 'report.reviewed_evidence_refs': '', 'report.synthetic_validation_refs': 'sel1' } } }
}
const draft = () => ({ question: '가상 차압 기록 찾기', terms: ' 차압  압력 차압 ', category: 'fault_knowledge' as const, contextIds: [] as string[] })

describe('7-4 검색과 참조 보고 경계', () => {
  it('검색어는 명시적 입력만 공백으로 나누고 중복을 제거한다', () => {
    expect(searchPayload(draft(), 'direct', null)).toMatchObject({ query_terms: ['차압', '압력'],
      question_text: '가상 차압 기록 찾기', phenomenon_codes: [], context_codes: [], context_observation_refs: [] })
    expect(() => searchPayload({ ...draft(), terms: '' }, 'direct', null)).toThrow(DraftError)
    expect(() => searchPayload({ ...draft(), category: '' }, 'direct', null)).toThrow(DraftError)
    expect(() => searchPayload({ ...draft(), question: '' }, 'direct', null)).toThrow(DraftError)
  })
  it('현재 확정 요약의 명시적 관찰·추정만 맥락 참조로 전달한다', () => {
    expect(searchPayload({ ...draft(), contextIds: ['o1', 'o2'] }, 'from_summary', current()).context_observation_refs).toEqual(['o1', 'o2'])
    for (const id of ['old', 'o3']) expect(() => searchPayload({ ...draft(), contextIds: [id] }, 'from_summary', current())).toThrow(InvalidResponse)
    const state = current(); state.summary!.confirmation_state = 'draft'
    expect(() => searchPayload(draft(), 'from_summary', state)).toThrow(InvalidResponse)
    expect(() => searchPayload({ ...draft(), contextIds: ['o1'] }, 'direct', null)).toThrow(InvalidResponse)
  })
  it('카드에 실제 원문·전문가 검토 표시를 허용하지 않는다', () => {
    expect(validateEvidenceCard(card()).title).toBe('서버 가상 제목')
    for (const changes of [{ source_access_applicable: true }, { review_state: 'expert_reviewed' }, { limitations: [] }]) {
      expect(() => validateEvidenceCard({ ...card(), ...changes })).toThrow(InvalidResponse)
    }
  })
  it('참조를 현재 관찰과 가상 자료로 해석하고 품질과 실제 근거 공백을 유지한다', () => {
    const sections = reportSections(current())
    expect(sections.find(s => s.key === 'report.estimated_refs')!.observations[0].quality_state).toBe('estimated')
    expect(sections.find(s => s.key === 'report.synthetic_validation_refs')!.cards[0].title).toBe('서버 가상 제목')
    expect(sections.find(s => s.key === 'report.reviewed_evidence_refs')).toMatchObject({ observations: [], cards: [] })
  })
  it('이전 요약이나 현재 항목에 없는 참조를 초안으로 표시하지 않는다', () => {
    const oldSummary = current(); oldSummary.report_draft!.summary_version = 1
    expect(() => reportSections(oldSummary)).toThrow(InvalidResponse)
    const oldRef = current(); oldRef.current_observation_ids.phenomenon = 'replaced'
    expect(() => reportSections(oldRef)).toThrow(InvalidResponse)
    const raw = current(); (raw.report_draft!.rendered_sections as Record<string, string>)['report.observed_refs'] = '임의 문장'
    expect(() => reportSections(raw)).toThrow(InvalidResponse)
  })
  it('선택 제외·확인 없는 선택·잘못된 실제 근거 참조를 거부한다', () => {
    const removed = current(); removed.selections = []
    expect(() => reportSections(removed)).toThrow(InvalidResponse)
    const unacknowledged = current(); unacknowledged.selections[0].limitation_acknowledged = false
    expect(() => reportSections(unacknowledged)).toThrow(InvalidResponse)
    const real = current(); (real.report_draft!.rendered_sections as Record<string, string>)['report.reviewed_evidence_refs'] = 'sel1'
    expect(() => reportSections(real)).toThrow(InvalidResponse)
  })
})
