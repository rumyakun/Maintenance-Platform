import { useId, type ReactNode } from 'react'
import { known, type Answer, type TimeAnswer, type TimeValue } from './contracts'
import { fieldId, resolutionLabels } from './model'

type Importance = '필수' | '선택'
const answerResolutions = ['answered', 'unknown', 'unavailable', 'conflicting'] as const

export function Field({ label, path, importance, children }: { label: string; path: string; importance?: Importance; children: (id: string) => ReactNode }) {
  const id = useId()
  return <div className="rf-field" id={fieldId(path)} tabIndex={-1}>
    <div className="rf-field-label"><label htmlFor={id}>{label}</label>{importance && <span className={importance === '필수' ? 'rf-required' : 'rf-optional'}>{importance}</span>}</div>
    {children(id)}
  </div>
}
export function AnswerControl({ label, path, value, onChange, choices, importance }: { label: string; path: string; value: Answer; onChange: (value: Answer) => void; choices?: Record<string, string>; importance?: Importance }) {
  // With a fixed list of values, one selection carries both the answer and its state.
  // Keep explicit conflict editing available for records with a conflicting value.
  const combined = choices && value.resolution !== 'conflicting'
  const required = importance === '필수'
  if (combined) return <Field label={label} path={path} importance={importance}>{id =>
    <select id={id} aria-required={required || undefined}
      value={known(value) && value.value ? `value:${value.value}` : known(value) ? 'missing' : value.resolution}
      onChange={e => {
        const selected = e.target.value
        onChange(selected.startsWith('value:') ? { resolution: 'answered', value: selected.slice(6) }
          : selected === 'conflicting' ? { resolution: 'conflicting', value: value.value ?? '' }
            : { resolution: selected as 'missing' | 'unknown' | 'unavailable' })
      }}>
      <option value="missing" disabled={required} hidden={required}>{required ? '선택해 주세요' : '비워 두기'}</option>
      {Object.entries(choices).map(([key, text]) => <option key={key} value={`value:${key}`}>{text}</option>)}
      <option value="unknown">미확인</option><option value="unavailable">현재 확인 불가</option>
      <option value="conflicting">기록이 서로 다름</option>
    </select>
  }</Field>
  return <div className="rf-answer">
    <Field label={`${label} 답변 상태`} path={path} importance={importance}>{id => <select id={id} aria-required={required || undefined} value={value.resolution} onChange={e => onChange(['answered', 'conflicting'].includes(e.target.value) ? { resolution: e.target.value as Answer['resolution'], value: value.value ?? '' } : { resolution: e.target.value as Answer['resolution'] })}>
      <option value="missing" disabled={required} hidden={required}>{required ? '선택해 주세요' : '비워 두기'}</option>
      {answerResolutions.map(key => <option key={key} value={key}>{resolutionLabels[key]}</option>)}
    </select>}</Field>
    {known(value) && <Field label={label} path={`${path}.value`}>{id => choices
      ? <select id={id} aria-required="true" value={value.value ?? ''} onChange={e => onChange({ ...value, value: e.target.value })}><option value="" disabled hidden>선택해 주세요</option>{Object.entries(choices).map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select>
      : <textarea id={id} rows={2} value={value.value ?? ''} onChange={e => onChange({ ...value, value: e.target.value })} />}</Field>}
  </div>
}
const offsets = ['Z', ...Array.from({ length: 105 }, (_, index) => {
  const minutes = (index - 48) * 15
  if (!minutes) return ''
  const hour = String(Math.floor(Math.abs(minutes) / 60)).padStart(2, '0')
  const minute = String(Math.abs(minutes) % 60).padStart(2, '0')
  return `${minutes < 0 ? '-' : '+'}${hour}:${minute}`
}).filter(Boolean)]

function TimestampFields({ label, path, value, onChange }: { label: string; path: string; value: string; onChange: (value: string) => void }) {
  const offset = value.match(/(?:Z|[+-]\d{2}:\d{2})$/)?.[0] ?? ''
  const local = (offset ? value.slice(0, -offset.length) : value).replace(' ', 'T')
  return <div className="rf-grid">
    <Field label={label} path={path}>{id => <input id={id} type="datetime-local" step="any" aria-required="true"
      value={local} onChange={e => onChange(e.target.value + offset)} />}</Field>
    <Field label={`${label} 시간대`} path={`${path}.offset`}>{id => <select id={id} aria-required="true"
      value={offset} onChange={e => onChange(local + e.target.value)}>
      <option value="" hidden disabled>시간대를 선택해 주세요</option>
      <option value="+09:00">UTC+09:00 (한국)</option><option value="Z">UTC+00:00</option>
      {!offsets.includes(offset) && offset && <option value={offset}>UTC{offset}</option>}
      {offsets.filter(code => code !== 'Z' && code !== '+09:00').map(code => <option key={code} value={code}>UTC{code}</option>)}
    </select>}</Field>
  </div>
}

export function TimeControl({ label, path, value, onChange, importance }: { label: string; path: string; value: TimeAnswer; onChange: (value: TimeAnswer) => void; importance?: Importance }) {
  const current = known(value) ? `${value.resolution}/${value.value?.time_kind}` : value.resolution
  const required = importance === '필수'
  return <div className="rf-time">
    <Field label={`${label} 상태·정확도`} path={path} importance={importance}>{id => <select id={id} aria-required={required || undefined} value={current} onChange={e => {
      const [resolution, kind] = e.target.value.split('/')
      if (!kind) onChange({ resolution: resolution as TimeAnswer['resolution'] })
      else onChange({ resolution: resolution as TimeAnswer['resolution'], value: { time_kind: kind as TimeValue['time_kind'], ...(kind === 'exact' ? { timestamp: '' } : { display_text: '', ...(kind === 'relative' ? { reference_time: '' } : {}) }) } })
    }}>
      <option value="missing" disabled={required} hidden={required}>{required ? '선택해 주세요' : '비워 두기'}</option>
      <option value="unknown">미확인</option><option value="unavailable">현재 확인 불가</option>
      {['answered', 'conflicting'].flatMap(state => [['exact', '정확 시각'], ['approximate', '대략 시각'], ['relative', '상대 시각']].map(([kind, text]) => <option key={`${state}/${kind}`} value={`${state}/${kind}`}>{state === 'conflicting' ? '상충 · ' : ''}{text} 기록</option>))}
    </select>}</Field>
    {known(value) && value.value && <>
      {value.value.time_kind === 'exact' ? <TimestampFields label={label} path={`${path}.value`} value={value.value.timestamp ?? ''}
        onChange={timestamp => onChange({ ...value, value: { ...value.value!, timestamp } })} />
        : <Field label={label} path={`${path}.value`}>{id => <input id={id} value={value.value!.display_text ?? ''}
          onChange={e => onChange({ ...value, value: { ...value.value!, display_text: e.target.value } })}
          placeholder={value.value!.time_kind === 'relative' ? '예: 약 20분 전' : '예: 오전 9시 무렵'} />}</Field>}
      {value.value.time_kind === 'relative' && <TimestampFields label={`${label} 기준 시각`} path={`${path}.reference_time`}
        value={value.value.reference_time ?? ''} onChange={reference_time => onChange({ ...value, value: { ...value.value!, reference_time } })} />}
    </>}
  </div>
}
