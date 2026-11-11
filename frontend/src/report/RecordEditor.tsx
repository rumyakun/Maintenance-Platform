import { useState } from 'react'
import { known, type Answer, type FactField, type Issue, type RecordData } from './contracts'
import { AnswerControl, Field, TimeControl } from './ReportFields'
import { editRecord, fieldId, fieldLabels, FormIssue, makeFact, missing, pathLabel, prepareRecord, qualityLabels, requiredFields, type FactDraft, type RecordDraft } from './model'

function updateContent(entry: FactDraft, content: Answer): FactDraft {
  const next = { ...entry, content }
  if (!known(content)) { delete next.quality_state; delete next.received; delete next.measurement; delete next.comparison; delete next.numeric_text }
  return next
}
function FactEditor({ entry, index, set, remove }: { entry: FactDraft; index: number; set: (entry: FactDraft) => void; remove?: () => void }) {
  const path = `record.entries.${index}`, label = fieldLabels[entry.field_key]
  const received = entry.received ?? { role: missing(), time: missing() }
  const measurement = entry.measurement ?? { unit: missing(), measurement_point: missing(), instrument_source: missing(), time: missing() }
  const reporting = entry.reporting ?? { target_role: missing(), time: missing() }
  const action = entry.performed_action ?? { time: missing(), observed_result: missing(), approval: missing() }
  const comparison = entry.comparison ?? { baseline: missing(), time: missing() }
  return <article className="rf-fact" id={fieldId(path)} tabIndex={-1}>
    <div className="rf-fact-heading"><h3>{label}</h3>{remove && <button type="button" className="button button--ghost" onClick={remove}>{label} 제외</button>}</div>
    {entry.field_key === 'description' ? <Field label="원문에서 구분할 구절" path={`${path}.content`}>{id => <textarea id={id} rows={2} value={entry.content.value ?? ''} onChange={e => set({ ...entry, content: { ...entry.content, value: e.target.value } })} />}</Field>
      : <AnswerControl label={label} path={`${path}.content`} value={entry.content} onChange={content => set(updateContent(entry, content))} />}
    {known(entry.content) && <Field label={`${label} 정보 성격`} path={`${path}.quality_state`}>{id => <select id={id} value={entry.quality_state ?? ''} onChange={e => {
      const next = { ...entry, quality_state: e.target.value as FactDraft['quality_state'] }
      if (e.target.value === 'received') next.received = received; else delete next.received
      if (!e.target.value) delete next.quality_state
      set(next)
    }}><option value="">직접 선택해 주세요</option>{Object.entries(qualityLabels).map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select>}</Field>}
    {entry.quality_state === 'received' && <div className="rf-context"><h4>전달 맥락</h4>
      <AnswerControl label={`${label} 전달 업무 역할`} path={`${path}.received.role`} value={received.role} onChange={role => set({ ...entry, received: { ...received, role } })} />
      <TimeControl label={`${label} 전달 시각`} path={`${path}.received.time`} value={received.time} onChange={time => set({ ...entry, received: { ...received, time } })} />
    </div>}
    {entry.field_key === 'measurement' && known(entry.content) && <div className="rf-context" id={fieldId(`${path}.measurement`)} tabIndex={-1}><h4>계측 맥락</h4>
      <p className="rf-hint">단위 등을 모르면 위 내용에 계기 표시를 설명하고 아래에 미확인 상태를 남겨 주세요. 완성 숫자 칸은 비워 둡니다.</p>
      <Field label="완성 계측값 (선택)" path={`${path}.measurement.numeric_value`}>{id => <input id={id} inputMode="decimal" value={entry.numeric_text ?? ''} onChange={e => set({ ...entry, numeric_text: e.target.value, measurement })} />}</Field>
      {(['unit', 'measurement_point', 'instrument_source'] as const).map(key => <AnswerControl key={key} label={`${label} ${fieldLabels[key]}`} path={`${path}.measurement.${key}`} value={measurement[key]} onChange={value => set({ ...entry, measurement: { ...measurement, [key]: value } })} />)}
      <TimeControl label="계측 시각" path={`${path}.measurement.time`} value={measurement.time} onChange={time => set({ ...entry, measurement: { ...measurement, time } })} />
    </div>}
    {entry.field_key === 'alarm' && <TimeControl label="경보 시각" path={`${path}.occurrence_time`} value={entry.occurrence_time ?? missing()} onChange={occurrence_time => set({ ...entry, occurrence_time })} />}
    {entry.field_key === 'reporting' && <div className="rf-context"><h4>이미 보고한 맥락</h4>
      <AnswerControl label="보고 대상 역할" path={`${path}.reporting.target_role`} value={reporting.target_role} onChange={target_role => set({ ...entry, reporting: { ...reporting, target_role } })} />
      <TimeControl label="보고 시각" path={`${path}.reporting.time`} value={reporting.time} onChange={time => set({ ...entry, reporting: { ...reporting, time } })} />
    </div>}
    {entry.field_key === 'performed_action' && <div className="rf-context"><h4>기수행 조치의 맥락</h4>
      <TimeControl label="수행 시각" path={`${path}.performed_action.time`} value={action.time} onChange={time => set({ ...entry, performed_action: { ...action, time } })} />
      <AnswerControl label="조치 후 관찰 결과" path={`${path}.performed_action.observed_result`} value={action.observed_result} onChange={observed_result => set({ ...entry, performed_action: { ...action, observed_result } })} />
      <AnswerControl label="조치 승인 상태" path={`${path}.performed_action.approval`} value={action.approval} choices={{ approved: '승인됨', not_approved: '승인되지 않음' }} onChange={approval => set({ ...entry, performed_action: { ...action, approval } })} />
    </div>}
    {known(entry.content) && <>
      <details className="rf-help" open={entry.comparison !== undefined || /평소|평상시|전보다|이전보다|비교/.test(entry.content.value ?? '') || undefined}><summary>비교 맥락과 같은 맥락의 기록</summary>
        <p className="rf-hint">비교 표현이 있으면 기준과 시점을 기록합니다. 같은 시점·위치·계기의 값을 대조하려면 같은 묶음 이름을 직접 입력하세요.</p>
        <Field label={`${label} 맥락 묶음 (선택)`} path={`${path}.context_key`}>{id => <input id={id} value={entry.context_key ?? ''} onChange={e => { const next = { ...entry }; if (e.target.value.trim()) next.context_key = e.target.value; else delete next.context_key; set(next) }} />}</Field>
        <AnswerControl label={`${label} 비교 기준`} path={`${path}.comparison.baseline`} value={comparison.baseline} onChange={baseline => set({ ...entry, comparison: { ...comparison, baseline } })} />
        <TimeControl label={`${label} 비교 기준 시각`} path={`${path}.comparison.time`} value={comparison.time} onChange={time => set({ ...entry, comparison: { ...comparison, time } })} />
      </details>
    </>}
  </article>
}

export function RecordEditor({ record, issues, disabled, onSubmit, onCancel }: { record?: RecordData; issues: Issue[]; disabled: boolean; onSubmit: (record: RecordData) => void; onCancel?: () => void }) {
  const [draft, setDraft] = useState<RecordDraft>(() => editRecord(record))
  const [localIssue, setLocalIssue] = useState<FormIssue | null>(null)
  const [onlyMissing, setOnlyMissing] = useState(issues.length > 0)
  const [extraField, setExtraField] = useState<FactField>('environment')
  const patch = <K extends keyof RecordDraft>(key: K, value: RecordDraft[K]) => setDraft(prev => ({ ...prev, [key]: value }))
  // Server issue paths index the submitted record. Follow the same row as the draft changes.
  const currentIssues = issues.flatMap(issue => {
    const match = /^record\.entries\.(\d+)(\..*)?$/.exec(issue.field_path)
    if (!match) return [issue]
    const original = record?.entries[Number(match[1])]
    if (!original) return [issue]
    const index = draft.entries.findIndex(entry => entry.entry_id === original.entry_id)
    return index < 0 ? [] : [{ ...issue, field_path: `record.entries.${index}${match[2] ?? ''}` }]
  })
  const filterIssues = onlyMissing && currentIssues.length > 0
  const shown = (path: string) => !filterIssues || currentIssues.some(({ field_path }) =>
    field_path === path || field_path.startsWith(`${path}.`) || path.startsWith(`${field_path}.`))
  const showEntry = (entry: FactDraft, i: number) => shown(`record.entries.${i}`) || currentIssues.some(issue => issue.field_path === `record.entries.${entry.field_key}`)
  const status = (key: 'measurement_status' | 'alarm_status' | 'reporting_status' | 'action_status', value: Answer) => {
    const field: FactField = { measurement_status: 'measurement', alarm_status: 'alarm', reporting_status: 'reporting', action_status: 'performed_action' }[key] as FactField
    const present = { measurement_status: 'recorded', alarm_status: 'present', reporting_status: 'reported', action_status: 'performed' }[key]
    let entries = draft.entries
    if (value.resolution === 'answered' && value.value === present && !entries.some(e => e.field_key === field)) entries = [...entries, makeFact(field)]
    if (value.resolution !== 'answered' || value.value !== present) entries = entries.filter(e => e.field_key !== field)
    setDraft({ ...draft, [key]: value, entries })
  }
  const focus = (path: string) => { const node = document.getElementById(fieldId(path)) ?? document.getElementById('report-editor'); node?.focus(); node?.scrollIntoView?.({ block: 'center' }) }
  const displayedIssues = localIssue ? [{ field_path: localIssue.path, code: 'format_invalid', message: localIssue.messageText }] : currentIssues.map(i => ({ ...i, message: i.code === 'conflicting' ? '같은 맥락의 상충 내용을 수정·재확인해 주세요.' : '값 또는 허용 상태를 기록해 주세요.' }))
  return <form className="rf-editor" id="report-editor" tabIndex={-1} noValidate onSubmit={event => {
    event.preventDefault()
    try { const data = prepareRecord(draft); setLocalIssue(null); onSubmit(data) }
    catch (error) { const issue = error instanceof FormIssue ? error : new FormIssue('record', '입력 항목을 확인해 주세요.'); setLocalIssue(issue); setOnlyMissing(false); requestAnimationFrame(() => focus(issue.path)) }
  }}>
    <div className="rf-page-heading"><div><p className="rf-eyebrow">상황 기록</p><h1 data-report-title tabIndex={-1}>{issues.length ? '보고에 필요한 정보를 확인해 주세요' : '관찰한 상황을 기록해 주세요'}</h1></div><span className="rf-badge">사용자 확인 입력</span></div>
    {displayedIssues.length > 0 && <section className="rf-alert" role="alert" aria-label="확인할 항목"><h2>확인할 항목 {displayedIssues.length}개</h2><ul>{displayedIssues.map((i, index) => <li key={`${i.field_path}-${index}`}><button type="button" onClick={() => { setOnlyMissing(false); requestAnimationFrame(() => focus(i.field_path)) }}>{pathLabel(i.field_path, { entries: draft.entries })}: {i.message}</button></li>)}</ul></section>}
    {currentIssues.length > 0 && <label className="rf-toggle"><input type="checkbox" checked={filterIssues} onChange={e => setOnlyMissing(e.target.checked)} />확인할 항목만 보기</label>}
    <fieldset disabled={disabled} className="rf-fieldset">
      {shown('record.safety') && <section className="rf-card" id={fieldId('record.safety')} tabIndex={-1}><h2>안전 관련 직접 응답</h2><p className="rf-hint">위험 징후 없음은 안전 판정이 아닙니다. 새 현장 확인이나 조작을 요청하지 않습니다.</p><div className="rf-grid">
        <Field label="현장 위험 징후" path="record.safety.safety_concern">{id => <select id={id} value={draft.safety.safety_concern} onChange={e => patch('safety', { ...draft.safety, safety_concern: e.target.value as RecordDraft['safety']['safety_concern'] })}><option value="">직접 선택해 주세요</option><option value="clear">위험 징후를 관찰하지 않음</option><option value="observed">위험 징후 관찰</option><option value="unknown">확인하지 못함</option></select>}</Field>
        <Field label="즉각 위험 우려" path="record.safety.immediate_risk_concern">{id => <select id={id} value={draft.safety.immediate_risk_concern === '' ? '' : draft.safety.immediate_risk_concern ? 'yes' : 'no'} onChange={e => patch('safety', { ...draft.safety, immediate_risk_concern: e.target.value === '' ? '' : e.target.value === 'yes' })}><option value="">직접 선택해 주세요</option><option value="yes">우려 있음</option><option value="no">우려 없음</option></select>}</Field>
      </div></section>}
      <section className="rf-card" hidden={!['record.observer_role', 'record.equipment_context', 'record.observation_time', 'record.original_description'].some(shown)}><h2>기본 정보와 관찰 설명</h2><div className="rf-grid">
        <Field label="작성 역할" path="record.observer_role">{id => <input id={id} value={draft.observer_role} placeholder="예: 당직 기관사" onChange={e => patch('observer_role', e.target.value)} />}</Field>
        <Field label="일반 장비 표현" path="record.equipment_context.functional_label">{id => <input id={id} value={draft.equipment_context.functional_label} placeholder="예: 해수 냉각 스트레이너" onChange={e => patch('equipment_context', { ...draft.equipment_context, functional_label: e.target.value })} />}</Field>
        <Field label="일반 위치 (선택)" path="record.equipment_context.functional_location">{id => <input id={id} value={draft.equipment_context.functional_location ?? ''} onChange={e => patch('equipment_context', { ...draft.equipment_context, functional_location: e.target.value })} />}</Field>
        <AnswerControl label="장비 운전 상태" path="record.equipment_context.operating_state" value={draft.equipment_context.operating_state} choices={{ running: '운전 중', stopped: '정지', standby: '대기' }} onChange={operating_state => patch('equipment_context', { ...draft.equipment_context, operating_state })} />
      </div><TimeControl label="관찰 시각" path="record.observation_time" value={draft.observation_time} onChange={v => patch('observation_time', v)} />
        <Field label="관찰 설명 원문" path="record.original_description">{id => <textarea id={id} rows={4} value={draft.original_description} onChange={e => {
          const descriptions = draft.entries.filter(f => f.field_key === 'description'), single = descriptions.length === 1 && descriptions[0].content.value === draft.original_description
          patch('original_description', e.target.value)
          if (single) setDraft(prev => ({ ...prev, entries: prev.entries.map(f => f.field_key === 'description' ? { ...f, content: { resolution: 'answered', value: e.target.value }, quality_state: undefined, received: undefined } : f) }))
        }} />}</Field>
        <details className="rf-help"><summary>설명의 정보 성격을 구분하는 방법</summary><p>한 성격이면 설명 전체를 아래 구절로 사용합니다. 관찰·전달·추정이 섞였으면 원문 구절을 직접 나누고 각 성격을 선택하세요. 자동 추출하지 않습니다.</p></details>
      </section>
      <section className="rf-card" hidden={!draft.entries.some(showEntry)}><h2>항목별 기록과 정보 성격</h2>
        {draft.entries.map((entry, index) => {
          if (!showEntry(entry, index)) return null
          const required = entry.field_key === 'description' || requiredFields.includes(entry.field_key)
          const canRemove = !required || draft.entries.some(other => other.field_key === entry.field_key && other.entry_id !== entry.entry_id)
          return <FactEditor key={entry.entry_id} entry={entry} index={index}
            set={next => patch('entries', draft.entries.map((f, i) => i === index ? next : f))}
            remove={canRemove ? () => {
              patch('entries', draft.entries.filter(other => other.entry_id !== entry.entry_id))
              setLocalIssue(null)
            } : undefined} />
        })}
      </section>
      <section className="rf-card" hidden={!['measurement_status', 'alarm_status', 'reporting_status', 'action_status'].some(k => shown(`record.${k}`))}><h2>계측·경보·이미 보고한 내용과 조치</h2><p className="rf-hint">없음과 미확인은 다릅니다. 상태를 바꾸면 해당 세부 기록이 입력에서 제외됩니다. 이미 수행한 내용만 기록하며 새로운 조치나 승인을 만들지 않습니다.</p>
        {(['measurement_status', 'alarm_status', 'reporting_status', 'action_status'] as const).map(key => shown(`record.${key}`) && <AnswerControl key={key} label={fieldLabels[key]} path={`record.${key}`} value={draft[key]} choices={key === 'measurement_status' ? { recorded: '계측 기록 있음', none: '계측 기록 없음' } : key === 'alarm_status' ? { present: '경보 있음', none: '경보를 관찰하지 않음' } : key === 'reporting_status' ? { reported: '이미 보고함', not_reported: '미보고' } : { performed: '기수행 조치 있음', none: '기수행 조치 없음' }} onChange={v => status(key, v)} />)}
      </section>
      {!filterIssues && <section className="rf-card"><h2>기록 추가와 선택 메모</h2><div className="rf-add-row"><Field label="추가할 항목" path="record.add">{id => <select id={id} value={extraField} onChange={e => setExtraField(e.target.value as FactField)}>{(['description', 'phenomenon', 'environment', 'measurement', 'alarm', 'reporting', 'performed_action', 'related_observation', 'impact_scope', 'unknown_items'] as FactField[]).map(key => <option key={key} value={key}>{fieldLabels[key]}</option>)}</select>}</Field><button type="button" className="button button--secondary" onClick={() => {
        let next = { ...draft, entries: [...draft.entries, extraField === 'description' ? { ...makeFact(extraField), content: { resolution: 'answered' as const, value: '' } } : makeFact(extraField)] }
        const statusKey = { measurement: 'measurement_status', alarm: 'alarm_status', reporting: 'reporting_status', performed_action: 'action_status' }[extraField as 'measurement']
        if (statusKey) next = { ...next, [statusKey]: { resolution: 'answered', value: { measurement: 'recorded', alarm: 'present', reporting: 'reported', performed_action: 'performed' }[extraField as 'measurement'] } }
        setDraft(next)
      }}>항목 추가</button></div><Field label="선택 메모" path="record.memo">{id => <textarea id={id} rows={2} value={draft.memo ?? ''} onChange={e => patch('memo', e.target.value)} />}</Field></section>}
      <div className="rf-form-actions"><button className="button button--primary" type="submit">{issues.length ? '답변 반영' : '기록하고 누락 항목 확인'}</button>{onCancel && <button className="button button--ghost" type="button" onClick={onCancel}>수정 취소</button>}</div>
    </fieldset>
  </form>
}
