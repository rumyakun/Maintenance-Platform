import { known, parseRecord, type Answer, type Fact, type FactField, type RecordData, type TimeAnswer } from './contracts'

export const missing = () => ({ resolution: 'missing' as const })
export const fieldLabels: Record<string, string> = {
  observer_role: '작성 역할', equipment_context: '장비 정보', functional_label: '일반 장비 표현', functional_location: '일반 위치', operating_state: '장비 운전 상태', original_description: '관찰 설명 원문', observation_time: '관찰 시각', safety: '안전 관련 직접 응답', safety_concern: '현장 위험 징후', immediate_risk_concern: '즉각 위험 우려', memo: '선택 메모', measurement_status: '계측 기록 여부', alarm_status: '경보 여부', reporting_status: '책임자 보고 상태', action_status: '기수행 조치 여부',
  description: '설명 내용', phenomenon: '관찰 현상', onset_time: '처음 확인한 시점', trend: '변화 추세', operating_context: '운전 조건', recent_change: '최근 변경·작업', environment: '해수·환경 맥락', measurement: '계측 기록', alarm: '경보 내용', reporting: '이미 보고한 내용', performed_action: '기수행 조치', related_observation: '연관 관찰', impact_scope: '관찰된 영향 범위', unknown_items: '그 밖의 미확인 정보',
  received: '전달 맥락', role: '전달 업무 역할', time: '시각', target_role: '보고 대상 역할', observed_result: '관찰 결과', approval: '승인 상태', comparison: '비교 맥락', baseline: '비교 기준', unit: '단위', measurement_point: '계측 위치', instrument_source: '계기 출처', occurrence_time: '발생 시각', context_key: '맥락 묶음', content: '내용', quality_state: '정보 성격',
}
export const resolutionLabels = { missing: '미응답', answered: '내용 기록', unknown: '미확인', unavailable: '현재 확인 불가', conflicting: '상충' }
export const qualityLabels = { observed: '직접 관찰', received: '전달받은 정보', estimated: '사용자 추정' }
export const valueLabels: Record<string, string> = { running: '운전 중', stopped: '정지', standby: '대기', recorded: '계측 기록 있음', none: '없음', present: '경보 있음', reported: '이미 보고함', not_reported: '미보고', performed: '기수행 조치 있음', approved: '승인됨', not_approved: '승인되지 않음', clear: '위험 징후를 관찰하지 않음', observed: '위험 징후 관찰', unknown: '확인하지 못함' }
export const requiredFields: FactField[] = ['phenomenon', 'onset_time', 'trend', 'operating_context', 'recent_change']
export type FactDraft = Fact & { numeric_text?: string }
export type RecordDraft = Omit<RecordData, 'safety' | 'entries'> & { safety: { safety_concern: RecordData['safety']['safety_concern'] | ''; immediate_risk_concern: boolean | '' }; entries: FactDraft[] }
export const makeFact = (field: FactField): FactDraft => ({ entry_id: crypto.randomUUID(), field_key: field, content: missing() })
export function emptyRecord(): RecordDraft {
  return { observer_role: '', equipment_context: { system_scope: 'sea_water_cooling', equipment_type: 'strainer', functional_label: '', operating_state: missing() }, original_description: '', observation_time: missing(), safety: { safety_concern: '', immediate_risk_concern: '' }, measurement_status: missing(), alarm_status: missing(), reporting_status: missing(), action_status: missing(), entries: [{ ...makeFact('description'), content: { resolution: 'answered', value: '' } }, ...requiredFields.map(makeFact)] }
}
export function editRecord(record?: RecordData): RecordDraft {
  if (!record) return emptyRecord()
  return { ...structuredClone(record), entries: [...record.entries.map(e => ({ ...structuredClone(e), ...(e.measurement?.numeric_value !== undefined ? { numeric_text: String(e.measurement.numeric_value) } : {}) })), ...requiredFields.filter(field => !record.entries.some(e => e.field_key === field)).map(makeFact)] }
}
export class FormIssue extends Error { constructor(public readonly path: string, public readonly messageText: string) { super('REPORT_INPUT_REQUIRED') } }
export function pathLabel(path: string, record?: Pick<RecordData, 'entries'>): string {
  const tokens = path.split('.').filter(p => p !== 'record' && p !== 'entries')
  return tokens.map(p => /^\d+$/.test(p) ? fieldLabels[record?.entries[Number(p)]?.field_key ?? ''] ?? '기록 항목' : fieldLabels[p] ?? '입력 항목').filter((p, i, list) => !i || p !== list[i - 1]).join(' · ')
}
export function fieldId(path: string) { return `report-${path.replace(/[^a-zA-Z0-9_-]/g, '-')}` }

export function formatTimestamp(value: string): string {
  const offset = value.match(/(?:Z|[+-]\d{2}:\d{2})$/)?.[0]
  if (!offset || !Number.isFinite(Date.parse(value))) return ''
  return `${value.slice(0, -offset.length).replace('T', ' ')} (UTC${offset === 'Z' ? '+00:00' : offset})`
}

export function timeText(answer: TimeAnswer): string {
  if (answer.resolution !== 'answered') return answer.resolution === 'missing' ? '' : resolutionLabels[answer.resolution]
  const time = answer.value
  if (!time) return ''
  if (time.time_kind === 'exact') return formatTimestamp(time.timestamp ?? '')
  if (time.time_kind === 'relative' && time.reference_time) {
    const reference = formatTimestamp(time.reference_time)
    return time.display_text && reference ? `${time.display_text} · 기준 ${reference}` : ''
  }
  return time.display_text ?? ''
}

export type HandoffLine = { label: string; text: string }

export function handoffLines(record: RecordDraft): HandoffLine[] {
  const lines: HandoffLine[] = []
  const add = (label: string, text?: string) => {
    if (text?.trim() && !lines.some(line => line.label === label && line.text === text)) lines.push({ label, text })
  }
  const addStatus = (label: string, answer: Answer) => {
    if (answer.resolution === 'answered') add(label, valueLabels[answer.value ?? ''])
    else if (answer.resolution !== 'missing') add(label, resolutionLabels[answer.resolution])
  }
  add('장비', record.equipment_context.functional_label)
  add('위치', record.equipment_context.functional_location)
  add('관찰 시각', timeText(record.observation_time))
  if (record.safety.safety_concern === 'observed') add('위험 징후', '위험 징후를 봄')
  if (record.safety.immediate_risk_concern === true) add('즉각 위험 우려', '우려 있음')
  const descriptions = record.entries.filter(entry => entry.field_key === 'description')
  const single = descriptions.length === 1 && descriptions[0].content.value === record.original_description ? descriptions[0] : undefined
  add(single?.quality_state ? qualityLabels[single.quality_state] : '입력한 상황 설명', record.original_description)
  for (const entry of record.entries) {
    if (!['phenomenon', 'alarm', 'measurement', 'impact_scope', 'performed_action', 'reporting'].includes(entry.field_key)) continue
    if (entry.content.resolution !== 'answered' || !entry.content.value || !entry.quality_state) continue
    if (entry.field_key === 'phenomenon' && entry.content.value === single?.content.value && entry.quality_state === single?.quality_state) continue
    add(`${fieldLabels[entry.field_key]} · ${qualityLabels[entry.quality_state]}`, entry.content.value)
  }
  addStatus('책임자 보고 상태', record.reporting_status)
  addStatus('이미 한 조치 여부', record.action_status)
  return lines
}
export function resolveField(record: RecordData, path: string): unknown {
  if (!path.startsWith('record.')) return undefined
  let value: unknown = record
  for (const token of path.slice(7).split('.')) {
    if (!value || typeof value !== 'object' || !Object.hasOwn(value, token)) return undefined
    value = (value as Record<string, unknown>)[token]
  }
  return value
}
export function prepareRecord(draft: RecordDraft): RecordData {
  const requireText = (value: string, path: string) => { if (!value.trim()) throw new FormIssue(path, '내용을 입력해 주세요.') }
  requireText(draft.observer_role, 'record.observer_role'); requireText(draft.equipment_context.functional_label, 'record.equipment_context.functional_label'); requireText(draft.original_description, 'record.original_description')
  if (!draft.safety.safety_concern || draft.safety.immediate_risk_concern === '') throw new FormIssue('record.safety', '두 안전 관련 질문에 직접 답해 주세요.')
  const entries = draft.entries.map((entry, index) => {
    const { numeric_text, ...fact } = structuredClone(entry), path = `record.entries.${index}`
    if (known(fact.content)) {
      requireText(fact.content.value ?? '', `${path}.content`)
      if (!fact.quality_state) throw new FormIssue(`${path}.quality_state`, '직접 관찰·전달받은 정보·사용자 추정 중 하나를 선택해 주세요.')
    }
    if (fact.field_key === 'description') {
      const fragment = fact.content.value ?? '', start = draft.original_description.indexOf(fragment)
      if (!known(fact.content) || !fragment || start < 0 || draft.original_description.indexOf(fragment, start + 1) >= 0) throw new FormIssue(`${path}.content`, '원문에서 한 번만 나타나는 구절을 그대로 입력해 주세요. 반복되면 구절을 더 넓게 선택해 주세요.')
      fact.source_span = { start: Array.from(draft.original_description.slice(0, start)).length, end: Array.from(draft.original_description.slice(0, start)).length + Array.from(fragment).length }
    }
    if (fact.measurement && numeric_text !== undefined) {
      delete fact.measurement.numeric_value
      if (numeric_text.trim()) {
        if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(numeric_text.trim()) || !Number.isFinite(Number(numeric_text))) throw new FormIssue(`${path}.measurement`, '완성 계측값은 유한한 숫자로 입력해 주세요. 맥락이 미확인이면 숫자 칸을 비우고 내용에 설명해 주세요.')
        if (fact.measurement.unit.resolution !== 'answered' || fact.measurement.measurement_point.resolution !== 'answered' || ['missing', 'conflicting'].includes(fact.measurement.time.resolution)) throw new FormIssue(`${path}.measurement`, '숫자에는 단위·계측 위치와 명시한 시각 상태가 필요합니다. 불완전하면 숫자 칸을 비우고 설명으로 남겨 주세요.')
        fact.measurement.numeric_value = Number(numeric_text)
      }
    }
    return fact
  })
  const candidate = JSON.parse(JSON.stringify({ ...draft, entries, ...(draft.memo?.trim() ? {} : { memo: undefined }), equipment_context: { ...draft.equipment_context, ...(draft.equipment_context.functional_location?.trim() ? {} : { functional_location: undefined }) } }))
  try { return parseRecord(candidate) } catch { throw new FormIssue('record', '시각 형식과 값·답변 상태·정보 성격을 확인해 주세요. 정확 시각은 시간대를 포함하고, 불완전 계측은 숫자 대신 설명으로 남겨 주세요.') }
}
