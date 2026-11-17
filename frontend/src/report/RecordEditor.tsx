import { useId, useState, type Dispatch, type ReactNode, type SetStateAction } from 'react'
import { known, type Answer, type FactField, type Issue, type RecordData } from './contracts'
import { AnswerControl, Field, TimeControl } from './ReportFields'
import { editRecord, fieldId, fieldLabels, FormIssue, handoffLines, makeFact, missing, pathLabel, prepareRecord, requiredFields, timeText, type FactDraft, type RecordDraft } from './model'
import { UrgentHandoff } from './UrgentHandoff'

const qualityChoices = {
  observed: '직접 봤거나 확인함',
  received: '다른 사람에게 들음',
  estimated: '내가 추정한 내용',
}
const questionExamples: Partial<Record<FactField, string>> = {
  phenomenon: '예: 차압계 표시가 올라감',
  onset_time: '예: 09시 순찰 중 처음 확인함',
  trend: '예: 10분 간격으로 두 번 봤고 표시가 계속 올라감',
  operating_context: '예: 관찰 당시 펌프 운전 중',
  recent_change: '예: 오늘 교대 때 최근 작업을 전달받음',
}

function updateContent(entry: FactDraft, content: Answer): FactDraft {
  const next = { ...entry, content }
  if (!known(content)) { delete next.quality_state; delete next.received; delete next.measurement; delete next.comparison; delete next.numeric_text }
  return next
}
function FactEditor({ entry, index, set, remove, primaryDescription, editFragment, reuse }: {
  entry: FactDraft
  index: number
  set: (entry: FactDraft) => void
  remove?: () => void
  primaryDescription?: boolean
  editFragment?: boolean
  reuse?: { label: string; entry: FactDraft }
}) {
  const path = `record.entries.${index}`, label = fieldLabels[entry.field_key]
  const received = entry.received ?? { role: missing(), time: missing() }
  const measurement = entry.measurement ?? { unit: missing(), measurement_point: missing(), instrument_source: missing(), time: missing() }
  const reporting = entry.reporting ?? { target_role: missing(), time: missing() }
  const action = entry.performed_action ?? { time: missing(), observed_result: missing(), approval: missing() }
  const comparison = entry.comparison ?? { baseline: missing(), time: missing() }
  return <article className={primaryDescription ? 'rf-description-fact' : 'rf-fact'} id={fieldId(path)} tabIndex={-1}>
    {(!primaryDescription || editFragment) && <div className="rf-fact-heading"><h3>{label}</h3>{remove && <button type="button" className="button button--ghost" onClick={remove}>{label} 제외</button>}</div>}
    {questionExamples[entry.field_key] && <p className="rf-hint">{questionExamples[entry.field_key]}</p>}
    {reuse && <button type="button" className="button button--secondary rf-reuse" onClick={() => set(reuse.entry)}>{reuse.label}</button>}
    {entry.field_key === 'description' ? (!primaryDescription || editFragment) && <Field label="원문에서 구분할 구절" path={`${path}.content`} importance="필수">{id => <textarea id={id} aria-required="true" rows={2} value={entry.content.value ?? ''} onChange={e => set({ ...entry, content: { ...entry.content, value: e.target.value } })} />}</Field>
      : <AnswerControl label={label} path={`${path}.content`} value={entry.content} importance="필수" onChange={content => set(updateContent(entry, content))} />}
    {known(entry.content) && <Field label={primaryDescription && !editFragment ? '이 내용은 어떻게 알았나요?' : `${label} 정보 성격`} path={`${path}.quality_state`} importance="필수">{id => <select id={id} aria-required="true" value={entry.quality_state ?? ''} onChange={e => {
      const next = { ...entry, quality_state: e.target.value as FactDraft['quality_state'] }
      if (e.target.value === 'received') next.received = received; else delete next.received
      if (!e.target.value) delete next.quality_state
      set(next)
    }}><option value="" disabled hidden>선택해 주세요</option>{Object.entries(qualityChoices).map(([key, text]) => <option key={key} value={key}>{text}</option>)}</select>}</Field>}
    {entry.quality_state === 'received' && <div className="rf-context" id={fieldId(`${path}.received`)} tabIndex={-1}><h4>누구에게 언제 들었나요?</h4>
      <AnswerControl label={`${label} 전달 업무 역할`} path={`${path}.received.role`} value={received.role} importance="필수" onChange={role => set({ ...entry, received: { ...received, role } })} />
      <TimeControl label={`${label} 전달 시각`} path={`${path}.received.time`} value={received.time} importance="필수" onChange={time => set({ ...entry, received: { ...received, time } })} />
    </div>}
    {entry.field_key === 'measurement' && known(entry.content) && <div className="rf-context" id={fieldId(`${path}.measurement`)} tabIndex={-1}><h4>계측 맥락</h4>
      <p className="rf-hint">단위 등을 모르면 위 내용에 계기 표시를 설명하고 아래에 미확인 상태를 남겨 주세요. 완성 숫자 칸은 비워 둡니다.</p>
      <Field label="완성 계측값 (선택)" path={`${path}.measurement.numeric_value`} importance="선택">{id => <input id={id} inputMode="decimal" value={entry.numeric_text ?? ''} onChange={e => set({ ...entry, numeric_text: e.target.value, measurement })} />}</Field>
      {(['unit', 'measurement_point', 'instrument_source'] as const).map(key => <AnswerControl key={key} label={`${label} ${fieldLabels[key]}`} path={`${path}.measurement.${key}`} value={measurement[key]} importance="필수" onChange={value => set({ ...entry, measurement: { ...measurement, [key]: value } })} />)}
      <TimeControl label="계측 시각" path={`${path}.measurement.time`} value={measurement.time} importance="필수" onChange={time => set({ ...entry, measurement: { ...measurement, time } })} />
    </div>}
    {entry.field_key === 'alarm' && <TimeControl label="경보 시각" path={`${path}.occurrence_time`} value={entry.occurrence_time ?? missing()} importance="필수" onChange={occurrence_time => set({ ...entry, occurrence_time })} />}
    {entry.field_key === 'reporting' && <div className="rf-context"><h4>이미 보고한 맥락</h4>
      <AnswerControl label="보고 대상 역할" path={`${path}.reporting.target_role`} value={reporting.target_role} importance="필수" onChange={target_role => set({ ...entry, reporting: { ...reporting, target_role } })} />
      <TimeControl label="보고 시각" path={`${path}.reporting.time`} value={reporting.time} importance="필수" onChange={time => set({ ...entry, reporting: { ...reporting, time } })} />
    </div>}
    {entry.field_key === 'performed_action' && <div className="rf-context"><h4>기수행 조치의 맥락</h4>
      <TimeControl label="수행 시각" path={`${path}.performed_action.time`} value={action.time} importance="필수" onChange={time => set({ ...entry, performed_action: { ...action, time } })} />
      <AnswerControl label="조치 후 관찰 결과" path={`${path}.performed_action.observed_result`} value={action.observed_result} importance="필수" onChange={observed_result => set({ ...entry, performed_action: { ...action, observed_result } })} />
      <AnswerControl label="조치 승인 상태" path={`${path}.performed_action.approval`} value={action.approval} importance="필수" choices={{ approved: '승인됨', not_approved: '승인되지 않음' }} onChange={approval => set({ ...entry, performed_action: { ...action, approval } })} />
    </div>}
    {known(entry.content) && <>
      <details className="rf-help" hidden={primaryDescription && !editFragment && !entry.comparison && !entry.context_key && !/평소|평상시|전보다|이전보다|비교/.test(entry.content.value ?? '')}
        open={entry.comparison !== undefined || /평소|평상시|전보다|이전보다|비교/.test(entry.content.value ?? '') || undefined}><summary>비교 기준이나 기록 묶음 추가</summary>
        <p className="rf-hint">비교 표현이 있으면 기준과 시점을 기록합니다. 같은 시점·위치·계기의 값을 대조하려면 같은 묶음 이름을 직접 입력하세요.</p>
        <Field label={`${label} 맥락 묶음 (선택)`} path={`${path}.context_key`}>{id => <input id={id} value={entry.context_key ?? ''} onChange={e => { const next = { ...entry }; if (e.target.value.trim()) next.context_key = e.target.value; else delete next.context_key; set(next) }} />}</Field>
        <AnswerControl label={`${label} 비교 기준`} path={`${path}.comparison.baseline`} value={comparison.baseline} onChange={baseline => set({ ...entry, comparison: { ...comparison, baseline } })} />
        <TimeControl label={`${label} 비교 기준 시각`} path={`${path}.comparison.time`} value={comparison.time} onChange={time => set({ ...entry, comparison: { ...comparison, time } })} />
      </details>
    </>}
  </article>
}


const eventQuestions = {
  alarm_status: { field: 'alarm', present: 'present', choices: { present: '경보가 있었음', none: '경보를 관찰하지 않음' } },
  reporting_status: { field: 'reporting', present: 'reported', choices: { reported: '이미 보고함', not_reported: '아직 보고하지 않음' } },
  action_status: { field: 'performed_action', present: 'performed', choices: { performed: '이미 한 조치가 있음', none: '수행한 조치 없음' } },
  measurement_status: { field: 'measurement', present: 'recorded', choices: { recorded: '계측 기록 있음', none: '계측 기록 없음' } },
} as const
type EventStatus = keyof typeof eventQuestions
const requiredEvents = ['alarm_status', 'reporting_status', 'action_status'] as const
const extraFields: FactField[] = ['phenomenon', 'environment', 'measurement', 'alarm', 'reporting', 'performed_action', 'related_observation', 'impact_scope', 'unknown_items']
const unknown = { resolution: 'unknown' as const }

function QuestionGroup({ title, badge, caption, visible, initiallyOpen, children }: {
  title: string
  badge: '필수' | '선택'
  caption: string
  visible: boolean
  initiallyOpen: boolean
  children: ReactNode
}) {
  const id = useId()
  const [open, setOpen] = useState(initiallyOpen)
  return <details className="rf-question-group" open={open} onToggle={event => setOpen(event.currentTarget.open)} hidden={!visible}>
    <summary aria-describedby={id}>
      <span className="rf-question-title"><strong>{title}</strong><span className={badge === '필수' ? 'rf-required' : 'rf-optional'}>{badge}</span></span>
      <span className="rf-question-caption" id={id}>{caption}</span>
    </summary>
    <div className="rf-question-body">{children}</div>
  </details>
}

export function RecordEditor({ record, initialDraft, issues, disabled, onSubmit, onCancel, onDirty, assisted, analysisUnavailable, showSafetyReminder }: {
  record?: RecordData
  initialDraft?: () => RecordDraft
  issues: Issue[]
  disabled: boolean
  onSubmit: (record: RecordData) => void
  onCancel?: () => void
  onDirty: () => void
  assisted?: boolean
  analysisUnavailable?: boolean
  showSafetyReminder: boolean
}) {
  const [firstDraft] = useState<RecordDraft>(() => !record && initialDraft ? initialDraft() : editRecord(record))
  const [draft, setDraftState] = useState(firstDraft)
  const setDraft: Dispatch<SetStateAction<RecordDraft>> = value => {
    onDirty()
    setDraftState(value)
  }
  const [localIssue, setLocalIssue] = useState<FormIssue | null>(null)
  const [onlyMissing, setOnlyMissing] = useState(issues.length > 0)
  const [extraField, setExtraField] = useState<FactField>('environment')
  const descriptions = draft.entries.filter(entry => entry.field_key === 'description')
  const urgent = draft.safety.safety_concern === 'observed' || draft.safety.immediate_risk_concern === true
  const [splitting, setSplitting] = useState(() => descriptions.length > 1 || descriptions[0]?.content.value !== draft.original_description)
  const patch = <K extends keyof RecordDraft>(key: K, value: RecordDraft[K]) => setDraft(prev => ({ ...prev, [key]: value }))

  // Server issue paths use the submitted row index. Follow its ID after removals.
  const currentIssues = issues.flatMap(issue => {
    const match = /^record\.entries\.(\d+)(\..*)?$/.exec(issue.field_path)
    if (!match) return [issue]
    const original = record?.entries[Number(match[1])]
    if (!original) return [issue]
    const index = draft.entries.findIndex(entry => entry.entry_id === original.entry_id)
    return index < 0 ? [] : [{ ...issue, field_path: 'record.entries.' + index + (match[2] ?? '') }]
  })
  const filterIssues = onlyMissing && currentIssues.length > 0
  const shown = (path: string) => !filterIssues || currentIssues.some(({ field_path }) =>
    field_path === path || field_path.startsWith(path + '.') || path.startsWith(field_path + '.'))
  const showEntry = (entry: FactDraft, i: number) => shown('record.entries.' + i) ||
    currentIssues.some(issue => issue.field_path === 'record.entries.' + entry.field_key)

  const missingFacts = requiredFields.flatMap(field => {
    const entries = draft.entries.filter(entry => entry.field_key === field)
    return entries.length === 1 && entries[0].content.resolution === 'missing' ? entries : []
  })
  const missingEvents = requiredEvents.filter(key => draft[key].resolution === 'missing')
  const missingOperatingState = draft.equipment_context.operating_state.resolution === 'missing'
  const missingObservationTime = Boolean(assisted && draft.observation_time.resolution === 'missing')
  const missingLabels = [
    ...(missingObservationTime ? [fieldLabels.observation_time] : []),
    ...(missingOperatingState ? [fieldLabels.operating_state] : []),
    ...missingFacts.map(entry => fieldLabels[entry.field_key]),
    ...missingEvents.map(key => fieldLabels[key]),
  ]
  const needsContext = missingLabels.length > 0 || !draft.observer_role.trim() || !draft.safety.safety_concern ||
    draft.safety.immediate_risk_concern === '' || draft.entries.some(entry => known(entry.content) &&
      (!entry.quality_state || entry.quality_state === 'received' &&
        (!entry.received || entry.received.role.resolution === 'missing' || entry.received.time.resolution === 'missing')))
  const [askedForContext] = useState(() => Boolean(assisted && needsContext))

  function markRemainingUnknown() {
    const ids = new Set(missingFacts.map(entry => entry.entry_id))
    setDraft(previous => ({
      ...previous,
      observation_time: missingObservationTime ? unknown : previous.observation_time,
      equipment_context: missingOperatingState
        ? { ...previous.equipment_context, operating_state: unknown } : previous.equipment_context,
      ...Object.fromEntries(missingEvents.map(key => [key, unknown])),
      entries: previous.entries.map(entry => ids.has(entry.entry_id) ? { ...entry, content: unknown } : entry),
    }))
    requestAnimationFrame(() => document.getElementById('report-check-record')?.focus())
  }

  function status(key: EventStatus, value: Answer) {
    const question = eventQuestions[key]
    let entries = draft.entries
    if (known(value) && value.value === question.present) {
      if (!entries.some(entry => entry.field_key === question.field)) entries = [...entries, makeFact(question.field)]
    } else if (value.resolution !== 'conflicting') {
      entries = entries.filter(entry => entry.field_key !== question.field)
    }
    setDraft({ ...draft, [key]: value, entries })
  }

  function focus(path: string) {
    let target: HTMLElement | null = null
    let ancestor = path
    while (!target && ancestor.includes('.')) {
      target = document.getElementById(fieldId(ancestor))
      ancestor = ancestor.slice(0, ancestor.lastIndexOf('.'))
    }
    target ??= document.getElementById('report-editor')
    for (let parent = target?.parentElement; parent; parent = parent.parentElement) {
      if (parent instanceof HTMLDetailsElement) parent.open = true
    }
    const control = target?.classList.contains('rf-field')
      ? target.querySelector<HTMLElement>('input, select, textarea') : target
    control?.focus()
    control?.scrollIntoView?.({ block: 'center' })
  }

  function addEntry(field: FactField) {
    let entry = makeFact(field)
    if (field === 'description') {
      entry = { ...entry, content: { resolution: 'answered', value: '' } }
      setSplitting(true)
    }
    const event = (Object.keys(eventQuestions) as EventStatus[]).find(key => eventQuestions[key].field === field)
    setDraft({
      ...draft,
      entries: [...draft.entries, entry],
      ...(event ? { [event]: { resolution: 'answered', value: eventQuestions[event].present } } : {}),
    })
    requestAnimationFrame(() => focus('record.entries.' + draft.entries.length))
  }

  function renderEntry(entry: FactDraft, index: number) {
    const primaryDescription = entry.entry_id === descriptions[0]?.entry_id
    const event = (Object.keys(eventQuestions) as EventStatus[]).find(key => eventQuestions[key].field === entry.field_key)
    const required = entry.field_key === 'description' || requiredFields.includes(entry.field_key) ||
      (event && known(draft[event]) && draft[event].value === eventQuestions[event].present)
    const canRemove = !required || draft.entries.some(other => other.field_key === entry.field_key && other.entry_id !== entry.entry_id)
    const description = descriptions.length === 1 && descriptions[0].content.value === draft.original_description ? descriptions[0] : undefined
    const canReuse = entry.content.resolution !== 'answered' && entry.content.resolution !== 'conflicting' &&
      draft.entries.find(fact => fact.field_key === entry.field_key)?.entry_id === entry.entry_id
    const observedAt = draft.observation_time.resolution === 'answered' ? timeText(draft.observation_time) : ''
    const reuse = !canReuse ? undefined
      : entry.field_key === 'phenomenon' && description?.quality_state && description.content.value?.trim() ? {
        label: '관찰 설명 가져오기',
        entry: { ...entry, content: description.content, quality_state: description.quality_state,
          received: description.received, comparison: description.comparison },
      } : entry.field_key === 'onset_time' && observedAt ? {
        label: '관찰 시각 가져오기',
        entry: { ...entry, content: { resolution: 'answered' as const, value: observedAt } },
      } : undefined
    return <FactEditor key={entry.entry_id} entry={entry} index={index} primaryDescription={primaryDescription} editFragment={splitting} reuse={reuse}
      set={next => patch('entries', draft.entries.map((fact, i) => i === index ? next : fact))}
      remove={canRemove ? () => {
        patch('entries', draft.entries.filter(other => other.entry_id !== entry.entry_id))
        setLocalIssue(null)
      } : undefined} />
  }
  const entriesFor = (predicate: (entry: FactDraft) => boolean) => draft.entries.map((entry, index) =>
    predicate(entry) && showEntry(entry, index) ? renderEntry(entry, index) : null)
  const requiredContext = (entry: FactDraft) => requiredFields.includes(entry.field_key) ||
    requiredEvents.some(key => eventQuestions[key].field === entry.field_key)
  const optionalContext = (entry: FactDraft) => entry.field_key !== 'description' && !requiredContext(entry)
  const hasEntry = (predicate: (entry: FactDraft) => boolean) => draft.entries.some((entry, index) =>
    predicate(entry) && showEntry(entry, index))
  const showDescription = shown('record.original_description') || hasEntry(entry => entry.field_key === 'description')

  function eventQuestion(key: EventStatus, importance: '필수' | '선택') {
    const { field, choices } = eventQuestions[key]
    const showStatus = shown('record.' + key) || hasEntry(entry => entry.field_key === field)
    return showStatus && <div className="rf-event-question" key={key}>
      <AnswerControl label={fieldLabels[key]} path={'record.' + key} value={draft[key]} importance={importance}
        choices={choices} onChange={value => status(key, value)} />
      {draft.entries.some(entry => entry.field_key === field) &&
        <p className="rf-hint">이미 입력한 세부 기록은 이 답변을 미확인이나 없음으로 바꾸면 제외됩니다.</p>}
      {entriesFor(entry => entry.field_key === field)}
    </div>
  }

  const displayedIssues = [
    ...(localIssue ? [{ field_path: localIssue.path, message: localIssue.messageText }] : []),
    ...currentIssues.map(issue => ({
      field_path: issue.field_path,
      message: issue.code === 'conflicting' ? '상충하는 기록을 확인해 주세요.' : '아는 내용을 적거나 미확인을 선택해 주세요.',
    })),
  ]

  return <form className="rf-editor" id="report-editor" tabIndex={-1} noValidate onSubmit={event => {
    event.preventDefault()
    try {
      const data = prepareRecord(draft)
      setLocalIssue(null)
      onSubmit(data)
    } catch (error) {
      const issue = error instanceof FormIssue ? error : new FormIssue('record', '입력 항목을 확인해 주세요.')
      setLocalIssue(issue)
      setOnlyMissing(false)
      requestAnimationFrame(() => focus(issue.path))
    }
  }}>
    <div className="rf-page-heading"><div><p className="rf-eyebrow">상황 기록</p>
      <h1 data-report-title tabIndex={-1}>{assisted ? askedForContext || issues.length ? '추가로 필요한 정보를 한 번에 확인해 주세요' : 'AI가 정리한 내용을 확인해 주세요'
        : issues.length ? '보고에 필요한 정보를 확인해 주세요' : '어떤 상황이 있었나요?'}</h1>
      <p>{assisted ? askedForContext || issues.length ? '원문에서 가져온 내용을 확인하고, 빈 항목은 아는 범위에서 한 번에 답해 주세요. 모르면 미확인으로 남길 수 있습니다.'
        : '원문과 정리된 내용이 일치하는지 확인해 주세요.'
        : '먼저 안전과 관찰 내용을 적어 주세요. 필수 질문에 답을 모르면 미확인을 선택할 수 있습니다.'}</p>
    </div></div>
    {analysisUnavailable && <p className="rf-alert" role="status">AI 검토를 이용하지 못했습니다. 입력한 상황을 바탕으로 계속 작성할 수 있습니다.</p>}
    {displayedIssues.length > 0 && <section className="rf-alert" role="alert" aria-label="확인할 항목">
      <h2>확인할 항목 {displayedIssues.length}개</h2>
      {currentIssues.length > 0 && <p>항목 이름을 누르면 입력칸으로 이동합니다. 수정한 뒤 답변을 반영하면 다시 확인할 수 있습니다.</p>}
      <ul>{displayedIssues.map((issue, index) => <li key={issue.field_path + '-' + index}>
        <button type="button" onClick={() => { setOnlyMissing(false); requestAnimationFrame(() => focus(issue.field_path)) }}>
          {pathLabel(issue.field_path, { entries: draft.entries }) || '입력 형식'} · {issue.message}
        </button>
      </li>)}</ul>
    </section>}
    {currentIssues.length > 0 && <label className="rf-toggle">
      <input type="checkbox" checked={filterIssues} onChange={e => setOnlyMissing(e.target.checked)} />확인할 항목만 보기
    </label>}
    <fieldset disabled={disabled} className="rf-fieldset">
      {shown('record.safety') && <section className="rf-card rf-editor-card" id={fieldId('record.safety')} tabIndex={-1}>
        <h2>안전 확인</h2>
        <div className="rf-grid">
          <Field label="현장 위험 징후" path="record.safety.safety_concern" importance="필수">{id => <select id={id} aria-required="true" value={draft.safety.safety_concern} onChange={e => patch('safety', { ...draft.safety, safety_concern: e.target.value as RecordDraft['safety']['safety_concern'] })}>
            <option value="" disabled hidden>선택해 주세요</option><option value="clear">위험 징후를 관찰하지 않음</option><option value="observed">위험 징후를 봄</option><option value="unknown">확인하지 못함</option>
          </select>}</Field>
          <Field label="즉각 위험 우려" path="record.safety.immediate_risk_concern" importance="필수">{id => <select id={id} aria-required="true" value={draft.safety.immediate_risk_concern === '' ? '' : draft.safety.immediate_risk_concern ? 'yes' : 'no'} onChange={e => patch('safety', { ...draft.safety, immediate_risk_concern: e.target.value === '' ? '' : e.target.value === 'yes' })}>
            <option value="" disabled hidden>선택해 주세요</option><option value="yes">지금 위험할 우려가 있음</option><option value="no">지금 위험할 우려가 없음</option>
          </select>}</Field>
        </div>
        <p className="rf-hint">이미 관찰한 상황을 기준으로 직접 답해 주세요.</p>
        {urgent && <>
          {showSafetyReminder && <p className="rf-alert" role="status">위험 징후나 우려가 있다면 현장 안전 확보와 책임자 보고를 우선하세요.</p>}
          <UrgentHandoff lines={handoffLines(draft)} />
        </>}
      </section>}
      {(showDescription || ['record.observer_role', 'record.equipment_context.functional_label', 'record.observation_time'].some(shown)) &&
        <section className="rf-card rf-editor-card">
        <h2>관찰한 상황</h2>
        {['record.observer_role', 'record.equipment_context.functional_label'].some(shown) && <div className="rf-grid">
          {shown('record.observer_role') && <Field label="작성 역할" path="record.observer_role" importance="필수">{id => <input id={id} aria-required="true" value={draft.observer_role} placeholder="예: 당직 기관사" onChange={e => patch('observer_role', e.target.value)} />}</Field>}
          {shown('record.equipment_context.functional_label') && <Field label="일반 장비 표현" path="record.equipment_context.functional_label" importance="필수">{id => <input id={id} aria-required="true" value={draft.equipment_context.functional_label} placeholder="예: 해수 냉각 스트레이너" onChange={e => patch('equipment_context', { ...draft.equipment_context, functional_label: e.target.value })} />}</Field>}
        </div>}
        {showDescription && <Field label="관찰 설명 원문" path="record.original_description" importance="필수">{id => <textarea id={id} rows={3} aria-required="true"
          placeholder="예: 당직 중 스트레이너 차압계 표시가 올라가는 것을 봤습니다."
          value={draft.original_description} onChange={e => {
            const text = e.target.value
            setDraft(previous => {
              const replaceSource = assisted && !record && previous.original_description === firstDraft.original_description && text !== previous.original_description
              // Prefill belongs to the original; keep independently entered answers.
              const keepAnswer = <T,>(current: T, original: T, fallback: T) => replaceSource && current === original ? fallback : current
              return {
                ...previous,
                original_description: text,
                observer_role: keepAnswer(previous.observer_role, firstDraft.observer_role, ''),
                observation_time: keepAnswer(previous.observation_time, firstDraft.observation_time, missing()),
                equipment_context: { ...previous.equipment_context,
                  operating_state: keepAnswer(previous.equipment_context.operating_state, firstDraft.equipment_context.operating_state, missing()) },
                alarm_status: keepAnswer(previous.alarm_status, firstDraft.alarm_status, missing()),
                reporting_status: keepAnswer(previous.reporting_status, firstDraft.reporting_status, missing()),
                action_status: keepAnswer(previous.action_status, firstDraft.action_status, missing()),
                entries: previous.entries.map(entry => {
                  if (entry.field_key === 'description') return splitting ? entry
                    : { ...entry, content: { resolution: 'answered', value: text }, quality_state: undefined, received: undefined }
                  const initial = firstDraft.entries.find(item => item.entry_id === entry.entry_id)
                  return replaceSource && initial?.content === entry.content ? updateContent(entry, missing()) : entry
                }),
              }
            })
          }} />}</Field>}
        <div className={!filterIssues && !splitting && descriptions[0]?.quality_state !== 'received' ? 'rf-grid rf-observation-meta' : 'rf-observation-meta'}>
          {showDescription && <div>{entriesFor(entry => entry.field_key === 'description')}</div>}
          {shown('record.observation_time') && <TimeControl label="관찰 시각" path="record.observation_time" value={draft.observation_time} importance="필수" onChange={value => patch('observation_time', value)} />}
        </div>
        {showDescription && <details className="rf-help"><summary>설명의 정보 성격을 구분하는 방법</summary>
          <p>직접 확인한 내용, 들은 내용, 추정이 섞였다면 원문 구절을 직접 나누고 각 성격을 선택하세요.</p>
          {!splitting
            ? <button type="button" className="button button--secondary" onClick={() => setSplitting(true)}>원문을 구절로 나누기</button>
            : <button type="button" className="button button--secondary" onClick={() => addEntry('description')}>원문 구절 추가</button>}
        </details>}
      </section>}
      <QuestionGroup title="보고에 필요한 추가 질문" badge="필수"
        caption={missingLabels.length ? '답변하지 않은 항목 ' + missingLabels.length + '개' : '운전 상태, 변화, 경보, 보고와 조치 여부'}
        visible={['record.equipment_context.operating_state', ...requiredEvents.map(key => 'record.' + key)].some(shown) || hasEntry(requiredContext)}
        initiallyOpen={filterIssues || Boolean(assisted)}>
        <p className="rf-hint">아는 내용부터 답해 주세요. 미확인은 아직 모르는 상태이며, 없음은 없다는 사실을 알고 있을 때 선택합니다.</p>
        {missingLabels.length > 0 && <div className="rf-unknown-panel">
          <strong>아직 답하지 않은 항목</strong>
          <p>{missingLabels.join(' · ')}</p>
          <button type="button" className="button button--secondary" onClick={markRemainingUnknown}>위 {missingLabels.length}개를 미확인으로 표시</button>
        </div>}
        {shown('record.equipment_context.operating_state') && <AnswerControl label="장비 운전 상태"
          path="record.equipment_context.operating_state" value={draft.equipment_context.operating_state}
          choices={{ running: '운전 중', stopped: '정지', standby: '대기' }} importance="필수"
          onChange={operating_state => patch('equipment_context', { ...draft.equipment_context, operating_state })} />}
        <div className="rf-grid rf-required-facts">{entriesFor(entry => requiredFields.includes(entry.field_key))}</div>
        {requiredEvents.map(key => eventQuestion(key, '필수'))}
      </QuestionGroup>
      <QuestionGroup title="알고 있는 세부 정보 추가" badge="선택"
        caption="계측 기록, 장비 위치, 메모 등 · 비워 두고 진행할 수 있어요"
        visible={!filterIssues || shown('record.measurement_status') || shown('record.equipment_context.functional_location') || shown('record.memo') || hasEntry(optionalContext)}
        initiallyOpen={filterIssues}>
        <p className="rf-hint">추가한 항목에 답하기 어렵다면 미확인으로 표시하거나 해당 행을 제외하세요.</p>
        {shown('record.equipment_context.functional_location') && <Field label="장비 위치" path="record.equipment_context.functional_location" importance="선택">{id =>
          <input id={id} value={draft.equipment_context.functional_location ?? ''} placeholder="예: 기관실"
            onChange={e => patch('equipment_context', { ...draft.equipment_context, functional_location: e.target.value })} />}</Field>}
        {eventQuestion('measurement_status', '선택')}
        {entriesFor(entry => optionalContext(entry) && entry.field_key !== 'measurement')}
        {!filterIssues && <div className="rf-add-row"><Field label="추가할 항목" path="record.add">{id =>
          <select id={id} value={extraField} onChange={e => setExtraField(e.target.value as FactField)}>
            {extraFields.map(key => <option key={key} value={key}>{fieldLabels[key]}</option>)}
          </select>}</Field>
          <button type="button" className="button button--secondary" onClick={() => addEntry(extraField)}>항목 추가</button>
        </div>}
        {shown('record.memo') && <Field label="선택 메모" path="record.memo" importance="선택">{id =>
          <textarea id={id} rows={2} value={draft.memo ?? ''} onChange={e => patch('memo', e.target.value)} />}</Field>}
      </QuestionGroup>
      <div className="rf-form-actions">
        <button className="button button--primary" id="report-check-record" type="submit">{assisted ? '확인하고 근거 후보 보기' : issues.length ? '답변 반영' : '기록하고 누락 항목 확인'}</button>
        {onCancel && <button className="button button--ghost" type="button" onClick={onCancel}>수정 취소</button>}
      </div>
    </fieldset>
  </form>
}
