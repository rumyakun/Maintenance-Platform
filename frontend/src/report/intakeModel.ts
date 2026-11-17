import type { Answer, IntakeAnalysis, Quality, RecordData } from './contracts'
import { emptyRecord, missing, type RecordDraft } from './model'

export type IntakeContext = { safety?: RecordData['safety']; quality?: Quality }

function unresolved(quote?: string): { resolution: 'unknown' | 'unavailable' } | undefined {
  if (!quote) return undefined
  if (/(?:확인 불가|확인할 수 없음|알 수 없음)[.!。]?$/.test(quote)) return { resolution: 'unavailable' }
  if (/(?:미확인|모름|모릅니다|확인하지 못함)[.!。]?$/.test(quote)) return { resolution: 'unknown' }
}

export function seedIntake(source: string, context: IntakeContext, analysis?: IntakeAnalysis): RecordDraft {
  const draft = emptyRecord()
  draft.original_description = source
  draft.equipment_context.functional_label = '해수 냉각 스트레이너'
  if (context.safety) draft.safety = context.safety
  const quoted = (field: IntakeAnalysis['excerpts'][number]['field']) => analysis?.excerpts.find(entry => entry.field === field)?.quote.trim()
  const role = quoted('observer_role')
  if (role && /^(?:당직 )?(?:기관사|기관장|일등기관사|이등기관사|삼등기관사)$/.test(role)) draft.observer_role = role
  const observation = quoted('observation_time')
  if (observation && analysis?.reference_time && /^(?:약\s*)?\d+\s*(?:시간|분|초)\s*전$|^(?:방금|조금 전)$/.test(observation)) {
    draft.observation_time = { resolution: 'answered', value: { time_kind: 'relative', display_text: observation, reference_time: analysis.reference_time } }
  } else if (observation && /^(?:(?:오전|오후)\s*)?\d{1,2}시(?:\s*\d{1,2}분)?(?:\s*(?:쯤|무렵))?$/.test(observation)) {
    draft.observation_time = { resolution: 'answered', value: { time_kind: 'approximate', display_text: observation } }
  } else {
    draft.observation_time = unresolved(observation) ?? missing()
  }
  function applyStatus(field: 'operating_state' | 'alarm_status' | 'reporting_status' | 'action_status', choices: Record<string, string>): Answer {
    const quote = quoted(field)?.replace(/[.!。]$/, '')
    const value = quote ? choices[quote] : undefined
    return typeof value === 'string' ? { resolution: 'answered', value } : unresolved(quote) ?? missing()
  }
  draft.equipment_context.operating_state = applyStatus('operating_state', { '운전 중': 'running', '정지 상태': 'stopped', '대기 중': 'standby' })
  draft.alarm_status = applyStatus('alarm_status', { '경보 없음': 'none', '경보가 없었음': 'none' })
  draft.reporting_status = applyStatus('reporting_status', { '아직 보고하지 않음': 'not_reported', '미보고': 'not_reported' })
  draft.action_status = applyStatus('action_status', { '수행한 조치 없음': 'none', '조치 없음': 'none' })
  draft.entries = draft.entries.map(entry => {
    const quote = entry.field_key === 'description' ? source : analysis?.excerpts.find(excerpt => excerpt.field === entry.field_key)?.quote
    if (!quote?.trim()) return entry
    const resolution = entry.field_key !== 'description' && unresolved(quote.trim())
    if (resolution) return { ...entry, content: resolution }
    return { ...entry, content: { resolution: 'answered', value: quote }, quality_state: context.quality }
  })
  return draft
}
