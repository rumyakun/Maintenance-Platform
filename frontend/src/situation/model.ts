import { InvalidResponse, object, type JsonValue, type Snapshot, type WireObject } from '../api/contracts'

export const fieldLabels: Record<string, string> = {
  observation_time: '관찰 시각', observer_role: '관찰자 역할', system_scope: '대상 계통',
  equipment_context: '장비 표현', operating_state: '장비 운전 상태', original_narrative: '관찰한 내용',
  safety_status: '현장 안전 확인', phenomenon: '관찰한 현상', onset_time: '처음 확인한 시점',
  trend: '변화 양상', measurement_context: '계측값·단위·계측 위치', alarm_state: '경보와 동반 현상',
  impact_scope: '관찰된 영향 범위', operating_context: '당시 운전 맥락', recent_change: '최근 변경사항',
  reporting_status: '책임자 보고 여부', performed_actions: '이미 수행된 승인 조치와 결과', unknown_items: '그 밖의 미확인 정보',
}
export const questionCopy: Record<string, string> = {
  phenomenon: '직접 관찰했거나 전달받은 현상은 무엇인가요? 원인을 확정하지 않고 기록해 주세요.',
  onset_time: '현상을 처음 확인한 시점을 기록해 주세요.',
  trend: '관찰한 동안 현상이 어떻게 변했나요?',
  measurement_context: '이미 확보한 계측값이 있나요? 수치는 단위·계측 위치·관찰 시각과 함께 기록해 주세요. 새 측정이나 현장 조작을 지시하지 않습니다.',
  alarm_state: '이미 확인한 경보 또는 함께 나타난 현상을 기록해 주세요.',
  impact_scope: '관찰된 영향이 어느 범위에 나타났나요?',
  operating_context: '관찰 당시 확인된 운전 맥락을 기록해 주세요.',
  recent_change: '관찰 전에 확인된 변경사항이 있나요?',
  reporting_status: '책임자에게 보고했는지 확인된 내용을 기록해 주세요.',
  performed_actions: '이미 수행된 승인 조치와 그 결과만 기록해 주세요. 새로운 조작이나 정비를 제안하지 않습니다.',
  unknown_items: '그 밖에 미확인인 정보를 기록하거나 미확인 상태를 선택해 주세요.',
}
export const qualityLabels: Record<string, string> = { observed: '직접 관찰', received: '전달받은 정보', estimated: '추정', unknown: '미확인', conflicting: '모순' }
export interface TimeDraft { kind: '' | 'unknown' | 'approximate' | 'exact'; value: string }
export interface IntakeDraft {
  narrative: string; role: string; equipment: string; location: string
  operating: '' | 'running' | 'stopped' | 'standby' | 'unknown'
  time: TimeDraft; safety: '' | 'clear' | 'observed' | 'unknown'; immediate: '' | 'yes' | 'no'
}
export interface AnswerDraft {
  resolution: '' | 'answered' | 'unknown' | 'unavailable' | 'conflicting'
  quality: '' | 'observed' | 'received' | 'estimated'
  kind: 'text' | 'number' | 'time' | 'boolean'
  value: string; unit: string; point: string; time: TimeDraft
}
export class DraftError extends Error { constructor(public readonly hint: string) { super(hint) } }
export const emptyIntake = (): IntakeDraft => ({ narrative: '', role: '', equipment: '', location: '', operating: '', time: { kind: '', value: '' }, safety: '', immediate: '' })
export const emptyAnswer = (): AnswerDraft => ({ resolution: '', quality: '', kind: 'text', value: '', unit: '', point: '', time: { kind: '', value: '' } })
function required(value: string, label: string) { if (!value.trim()) throw new DraftError(`${label}: 입력하거나 상태를 선택해 주세요.`); return value }
export function timePayload(draft: TimeDraft): WireObject {
  if (draft.kind === 'unknown') return { time_kind: 'unknown' }
  if (draft.kind === 'approximate') return { time_kind: 'approximate', display_text: required(draft.value, '대략적인 시각') }
  if (draft.kind === 'exact') {
    const timestamp = required(draft.value.trim(), '정확한 시각')
    if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/.test(timestamp) || !Number.isFinite(Date.parse(timestamp))) {
      throw new DraftError('정확한 시각은 시간대를 포함해 입력해 주세요. 예: 2026-10-01T09:00:00+09:00')
    }
    return { time_kind: 'exact', timestamp }
  }
  throw new DraftError('시각의 정확도를 선택해 주세요.')
}
export function intakePayload(draft: IntakeDraft): WireObject {
  return {
    intake: {
      original_narrative: required(draft.narrative, '관찰한 내용'), observer_role: required(draft.role, '관찰자 역할'),
      equipment_context: { system_scope: 'sea_water_cooling', equipment_type: 'strainer',
        functional_label: required(draft.equipment, '장비 표현'), operating_state: required(draft.operating, '장비 운전 상태'),
        ...(draft.location.trim() ? { functional_location: draft.location } : {}) },
      observation_time: timePayload(draft.time),
    },
    policy: { safety_concern: required(draft.safety, '현장 안전 확인'), immediate_risk_concern: required(draft.immediate, '즉각 위험 우려') === 'yes' },
  }
}
export function followupPayload(questions: WireObject[], drafts: Record<string, AnswerDraft>, intake: WireObject): WireObject {
  const fields: WireObject[] = []
  for (const question of questions) {
    const draft = drafts[question.question_id as string]
    if (!draft?.resolution) continue
    const field: WireObject = { question_id: question.question_id, field_key: question.target_field_key, resolution: draft.resolution }
    if (draft.resolution === 'answered' || draft.resolution === 'conflicting') {
      field.value_kind = draft.kind
      if (draft.resolution === 'answered') field.quality_state = required(draft.quality, '정보 구분')
      if (draft.kind === 'number') {
        const value = required(draft.value.trim(), '계측값')
        if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value) || !Number.isFinite(Number(value))) throw new DraftError('계측값은 유한한 숫자로 입력해 주세요.')
        field.value = Number(value); field.unit = required(draft.unit, '단위'); field.measurement_point = required(draft.point, '계측 위치'); field.observed_time = timePayload(draft.time)
      } else if (draft.kind === 'time') field.value = timePayload(draft.time)
      else if (draft.kind === 'boolean') {
        if (!['yes', 'no'].includes(draft.value)) throw new DraftError('예·아니요를 선택해 주세요.')
        field.value = draft.value === 'yes'
      }
      else field.value = required(draft.value, fieldLabels[question.target_field_key as string] ?? '답변')
    }
    fields.push(field)
  }
  if (!fields.length) throw new DraftError('적어도 한 질문에 답변하거나 미확인·확인 불가를 선택해 주세요. 빈 질문은 제출하지 않습니다.')
  const safety = intake.safety_responses as string[]
  if (!Array.isArray(safety) || !['clear', 'observed', 'unknown'].includes(safety[0]) || !['True', 'False'].includes(safety[1])) throw new InvalidResponse()
  return { field_states: fields, policy: { safety_concern: safety[0], immediate_risk_concern: safety[1] === 'True' } }
}
function timeDraft(value: JsonValue): TimeDraft {
  const t = object(value)
  if (t.time_kind === 'unknown') return { kind: 'unknown', value: '' }
  if (t.time_kind === 'exact') return { kind: 'exact', value: t.timestamp as string }
  return { kind: 'approximate', value: t.display_text as string }
}
export function intakeDraft(intake: WireObject | null): IntakeDraft {
  if (!intake) return emptyIntake()
  const equipment = object(intake.equipment_context), safety = intake.safety_responses as string[]
  return { narrative: intake.original_narrative as string, role: intake.observer_role as string,
    equipment: equipment.functional_label as string ?? '', location: equipment.functional_location as string ?? '',
    operating: equipment.operating_state as IntakeDraft['operating'], time: timeDraft(intake.observation_time),
    safety: safety[0] as IntakeDraft['safety'], immediate: safety[1] === 'True' ? 'yes' : 'no' }
}
export function displayValue(value: JsonValue | undefined): string {
  if (value === null || value === undefined) return '미확인'
  if (typeof value === 'object') { const t = object(value); return t.time_kind === 'unknown' ? '시각 미확인' : (t.display_text ?? t.timestamp) as string }
  if (typeof value === 'boolean') return value ? '예' : '아니요'
  const labels: Record<string, string> = { sea_water_cooling: '해수 냉각계통', running: '운전 중', stopped: '정지', standby: '대기', clear: '위험 징후를 관찰하지 않음', observed: '위험 징후 관찰' }
  return labels[String(value)] ?? String(value)
}
export function currentObservation(state: Snapshot, field: string) { return state.observations.find(o => o.observation_id === state.current_observation_ids[field]) }
export function pendingQuestions(state: Snapshot): WireObject[] {
  return state.followups.filter(q => q.response_state === 'pending').sort((a, b) => (a.priority as number) - (b.priority as number))
}
export function knownQuestions(questions: WireObject[]): boolean {
  return questions.every(q => typeof q.target_field_key === 'string' && Object.hasOwn(questionCopy, q.target_field_key) && q.template_key === `followup.${q.target_field_key}`)
}
