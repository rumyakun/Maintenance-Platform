import { useId, useState, type ReactNode } from 'react'
import type { Snapshot, WireObject } from '../api/contracts'
import type { ConnectionState, SessionAdapter } from '../api/sessionAdapter'
import {
  currentObservation, displayValue, DraftError, emptyAnswer, fieldLabels, followupPayload, intakeDraft,
  intakePayload, knownQuestions, pendingQuestions, qualityLabels, questionCopy,
  type AnswerDraft, type IntakeDraft, type TimeDraft,
} from './model'

export function Field({ label, help, children }: { label: string; help?: string; children: (id: string) => ReactNode }) {
  const id = useId()
  return <div className="connected-field"><label className="field-label" htmlFor={id}>{label}</label>
    {help && <span id={`${id}-help`} className="field-help">{help}</span>}{children(id)}</div>
}
export function TimeFields({ label, draft, set }: { label: string; draft: TimeDraft; set: (draft: TimeDraft) => void }) {
  return <div className="time-fields">
    <Field label={`${label} 정확도`}>{id => <select id={id} className="field-control" value={draft.kind} onChange={e => set({ kind: e.target.value as TimeDraft['kind'], value: '' })}>
      <option value="">선택해 주세요</option><option value="exact">정확한 시각</option><option value="approximate">대략적인 시각</option><option value="unknown">시각 미확인</option>
    </select>}</Field>
    {draft.kind && draft.kind !== 'unknown' && <Field label={label} help={draft.kind === 'exact' ? '시간대를 포함한 시각. 예: 2026-10-01T09:00:00+09:00' : '예: 오늘 오전 당직 중. 정확한 시각으로 변환하지 않습니다.'}>
      {id => <input id={id} className="field-control" value={draft.value} onChange={e => set({ ...draft, value: e.target.value })} />}
    </Field>}
  </div>
}
function localError(error: unknown) { return error instanceof DraftError ? error.hint : '서버 객체를 확인하지 못했습니다. 현재 상태를 다시 확인해 주세요.' }

export function IntakeForm({ intake, disabled, onSubmit, onCancel, source, extraContent, title, submitLabel }: {
  intake: WireObject | null; disabled: boolean; onSubmit: (payload: WireObject) => void; onCancel?: () => void
  source?: string; extraContent?: ReactNode; title?: string; submitLabel?: string
}) {
  const [draft, setDraft] = useState<IntakeDraft>(() => ({ ...intakeDraft(intake), ...(source !== undefined ? { narrative: source } : {}) }))
  const [hint, setHint] = useState('')
  const update = <K extends keyof IntakeDraft>(key: K, value: IntakeDraft[K]) => setDraft(prev => ({ ...prev, [key]: value }))
  return <section className="content-card connected-intake">
    <h2 data-screen-title tabIndex={-1}>{title ?? (intake ? '접수 정보 수정' : '상황 입력')}</h2>
    <p className="field-help">해수 냉각 스트레이너의 관찰 내용을 기록합니다. 원인·정상 여부를 판정하지 않습니다. 선박명·개인 이름·실제 장비 태그는 입력하지 마세요.</p>
    <form noValidate onSubmit={e => { e.preventDefault(); try { const payload = intakePayload(draft); setHint(''); onSubmit(payload) } catch (error) { setHint(localError(error)) } }}>
      <fieldset disabled={disabled} className="connected-fieldset">
        <Field label="관찰한 내용" help={source !== undefined ? '해석에 사용한 원문입니다. 내용을 바꾸려면 원문 수정·다시 해석을 선택하세요.' : '자연어는 그대로 전달됩니다. 현상·계측값을 자동 추출하지 않습니다.'}>{id => <textarea id={id} className="field-control" rows={4} readOnly={source !== undefined} value={draft.narrative} onChange={e => update('narrative', e.target.value)} />}</Field>
        <div className="field-grid">
          <Field label="관찰자 역할">{id => <select id={id} className="field-control" value={draft.role} onChange={e => update('role', e.target.value)}>
            <option value="">선택해 주세요</option>{['초급 기관사', '당직 기관사', '책임 기관사', '기타 기관 업무 역할'].map(role => <option key={role}>{role}</option>)}
            {draft.role && !['초급 기관사', '당직 기관사', '책임 기관사', '기타 기관 업무 역할'].includes(draft.role) && <option>{draft.role}</option>}
          </select>}</Field>
          <Field label="장비 표현" help="일반화된 장비명. 실제 태그를 넣지 않습니다.">{id => <input id={id} className="field-control" value={draft.equipment} onChange={e => update('equipment', e.target.value)} placeholder="예: 해수 냉각 스트레이너" />}</Field>
          <Field label="일반 위치 (선택)">{id => <input id={id} className="field-control" value={draft.location} onChange={e => update('location', e.target.value)} placeholder="예: 기관실" />}</Field>
          <Field label="장비 운전 상태">{id => <select id={id} className="field-control" value={draft.operating} onChange={e => update('operating', e.target.value as IntakeDraft['operating'])}>
            <option value="">선택해 주세요</option><option value="running">운전 중</option><option value="stopped">정지</option><option value="standby">대기</option><option value="unknown">미확인</option>
          </select>}</Field>
        </div>
        <TimeFields label="관찰 시각" draft={draft.time} set={time => update('time', time)} />
        <div className="field-grid">
          <Field label="현장 안전 확인">{id => <select id={id} className="field-control" value={draft.safety} onChange={e => update('safety', e.target.value as IntakeDraft['safety'])}>
            <option value="">선택해 주세요</option><option value="clear">위험 징후를 관찰하지 않음</option><option value="observed">위험 징후 관찰</option><option value="unknown">확인하지 못함</option>
          </select>}</Field>
          <Field label="즉각 위험 우려">{id => <select id={id} className="field-control" value={draft.immediate} onChange={e => update('immediate', e.target.value as IntakeDraft['immediate'])}>
            <option value="">선택해 주세요</option><option value="yes">우려 있음</option><option value="no">우려를 표시하지 않음</option>
          </select>}</Field>
        </div>
        {(draft.safety === 'observed' || draft.immediate === 'yes') && <p className="alert alert--warning" role="note">위험 우려를 표시했습니다. 현장 안전과 책임자 보고를 우선하세요. 아직 서버의 보류 판정은 받지 않았습니다.</p>}
        {extraContent}
        {hint && <p className="alert alert--error" role="alert">{hint}</p>}
        <div className="form-actions"><button className="button button--primary" type="submit">{submitLabel ?? (intake ? '접수 수정 제출' : '상황 제출')}</button>
          {onCancel && <button type="button" className="button button--ghost" onClick={onCancel}>질문으로 돌아가기</button>}
        </div>
      </fieldset>
    </form>
  </section>
}

export function AnswerFields({ label, draft, set }: { label: string; draft: AnswerDraft; set: (draft: AnswerDraft) => void }) {
  const update = <K extends keyof AnswerDraft>(key: K, value: AnswerDraft[K]) => set({ ...draft, [key]: value })
  return <>
    <Field label={`${label} 답변 상태`}>{id => <select id={id} className="field-control" value={draft.resolution} onChange={e => set({ ...emptyAnswer(), resolution: e.target.value as AnswerDraft['resolution'] })}>
      <option value="">이번 제출에서 답변하지 않음</option><option value="answered">내용 기록</option><option value="unknown">미확인</option><option value="unavailable">현재 확인 불가</option><option value="conflicting">상충하는 내용 있음</option>
    </select>}</Field>
    {['answered', 'conflicting'].includes(draft.resolution) && <>
      {draft.resolution === 'answered' && <Field label={`${label} 정보 구분`}>{id => <select id={id} className="field-control" value={draft.quality} onChange={e => update('quality', e.target.value as AnswerDraft['quality'])}>
        <option value="">선택해 주세요</option><option value="observed">직접 관찰</option><option value="received">전달받은 정보</option><option value="estimated">추정</option>
      </select>}</Field>}
      <Field label={`${label} 값 형식`}>{id => <select id={id} className="field-control" value={draft.kind} onChange={e => set({ ...draft, kind: e.target.value as AnswerDraft['kind'], value: '', unit: '', point: '', time: { kind: '', value: '' } })}>
        <option value="text">내용 설명</option><option value="number">수치</option><option value="time">시각</option><option value="boolean">예·아니요</option>
      </select>}</Field>
      {draft.kind === 'time' ? <TimeFields label={`${label} 답변 시각`} draft={draft.time} set={time => update('time', time)} />
        : draft.kind === 'boolean' ? <Field label={`${label} 답변`}>{id => <select id={id} className="field-control" value={draft.value} onChange={e => update('value', e.target.value)}>
          <option value="">선택해 주세요</option><option value="yes">예</option><option value="no">아니요</option>
        </select>}</Field>
          : <Field label={`${label} 답변`}>{id => draft.kind === 'number'
            ? <input id={id} className="field-control" inputMode="decimal" value={draft.value} onChange={e => update('value', e.target.value)} />
            : <textarea id={id} className="field-control" rows={2} value={draft.value} onChange={e => update('value', e.target.value)} />}</Field>}
      {draft.kind === 'number' && <>
        <div className="field-grid"><Field label={`${label} 단위`}>{id => <input id={id} className="field-control" value={draft.unit} onChange={e => update('unit', e.target.value)} />}</Field>
          <Field label={`${label} 계측 위치`}>{id => <input id={id} className="field-control" value={draft.point} onChange={e => update('point', e.target.value)} />}</Field></div>
        <TimeFields label={`${label} 계측 시각`} draft={draft.time} set={time => update('time', time)} />
      </>}
      {draft.resolution === 'conflicting' && <p className="field-help">상충하는 내용을 함께 기록해 주세요. 해결 전에는 요약을 확정할 수 없습니다.</p>}
    </>}
  </>
}
export function Observation({ observation, snapshot }: { observation: WireObject; snapshot: Snapshot }) {
  const completed = snapshot.followups.find(q => Array.isArray(q.observation_refs) && q.observation_refs.includes(observation.observation_id))
  return <div className="connected-observation"><dt>{fieldLabels[observation.field_key as string] ?? '지원하지 않는 항목'}</dt>
    <dd><span className="quality-tag">{snapshot.resolution_refs?.[observation.observation_id as string] === 'unavailable' || completed?.response_state === 'unavailable' ? '현재 확인 불가' : qualityLabels[observation.quality_state as string]}</span>
      <span>{displayValue(observation.value)}{observation.value_kind === 'number' && <> {String(observation.unit)} · {String(observation.measurement_point)} · {displayValue(observation.observed_time)}</>}</span>
    </dd></div>
}

function QuestionsForm({ snapshot, disabled, onSubmit }: { snapshot: Snapshot; disabled: boolean; onSubmit: (payload: WireObject) => void }) {
  const questions = pendingQuestions(snapshot)
  const [drafts, setDrafts] = useState<Record<string, AnswerDraft>>({})
  const [hint, setHint] = useState('')
  if (!knownQuestions(questions)) return <p role="alert">지원하지 않는 질문이 도착했습니다. 현재 상태를 확인하거나 세션을 종료해 주세요.</p>
  return <section>
    <h2 data-screen-title tabIndex={-1}>추가 정보 확인</h2>
    <p className="field-help">서버가 반환한 질문 {questions.length}개입니다. 빈 답변은 제출하지 않습니다. 미확인·확인 불가는 항목별로 직접 선택하세요.</p>
    <form noValidate onSubmit={e => { e.preventDefault(); try { const payload = followupPayload(questions, drafts, snapshot.intake!); setHint(''); onSubmit(payload) } catch (error) { setHint(localError(error)) } }}>
      <fieldset disabled={disabled} className="connected-fieldset">
        <div className="connected-questions">{questions.map((q, index) => {
          const id = q.question_id as string, field = q.target_field_key as string, existing = currentObservation(snapshot, field)
          return <section key={id} className="content-card question-card" aria-label={fieldLabels[field]}>
            <span className="section-kicker">질문 {index + 1} / {questions.length}</span><h3>{fieldLabels[field]}</h3><p className="field-help">{questionCopy[field]}</p>
            {existing && <dl className="connected-observations"><Observation observation={existing} snapshot={snapshot} /></dl>}
            <AnswerFields label={fieldLabels[field]} draft={drafts[id] ?? emptyAnswer()} set={draft => setDrafts(prev => ({ ...prev, [id]: draft }))} />
          </section>
        })}</div>
        {hint && <p className="alert alert--error" role="alert">{hint}</p>}
        <div className="form-actions"><button className="button button--primary" type="submit">선택한 답변 제출</button></div>
      </fieldset>
    </form>
  </section>
}

function Summary({ snapshot, disabled, adapter, allowed }: { snapshot: Snapshot; disabled: boolean; adapter: SessionAdapter; allowed: string[] }) {
  const summary = snapshot.summary!
  const confirmed = summary.confirmation_state === 'confirmed'
  const groups = [['observed_refs', '직접 관찰'], ['received_refs', '전달받은 정보'], ['estimated_refs', '추정'], ['unknown_refs', '미확인·확인 불가']]
  return <section className="content-card">
    <h2 data-screen-title tabIndex={-1}>상황 요약</h2>
    <p role="status">{confirmed ? '요약을 확인했습니다.' : '확인 전 요약입니다.'} · 요약 버전 {String(summary.summary_version)}</p>
    <p className="field-help">서버의 현재 관찰 참조로 구성한 상황 기록입니다. 고장 진단이나 안전 확인 결과가 아닙니다.</p>
    {groups.map(([key, title]) => <section className="summary-group" key={key}><h3>{title}</h3>
      {(summary[key] as string[]).length ? <dl className="connected-observations">{(summary[key] as string[]).map(id => <Observation key={id} observation={snapshot.observations.find(o => o.observation_id === id)!} snapshot={snapshot} />)}</dl> : <p className="field-help">기록 없음</p>}
    </section>)}
    <div className="form-actions">
      {!confirmed && allowed.includes('confirm_summary') && <button className="button button--primary" disabled={disabled} onClick={() => { void adapter.operate('confirm_summary', {}, 'SC-04') }}>요약 확인</button>}
      {allowed.includes('edit_situation') && <button className="button button--secondary" disabled={disabled} onClick={() => { void adapter.operate('revise_situation', {}, 'SC-04') }}>상황 수정</button>}
    </div>
    {confirmed && <p className="alert alert--info">상황 정리가 완료되었습니다. 현재 요약으로 가상 자료를 검색하거나 근거 없이 보고 초안을 만들 수 있습니다.</p>}
  </section>
}

export function SituationWorkspace({ adapter, state }: { adapter: SessionAdapter; state: ConnectionState }) {
  const [editingIntake, setEditingIntake] = useState(false)
  const snapshot = state.snapshot, allowed = state.response?.allowed_actions ?? []
  const disabled = !adapter.canOperate()
  if (snapshot?.summary && snapshot.summary.confirmation_state !== 'invalidated') return <Summary snapshot={snapshot} disabled={disabled} adapter={adapter} allowed={allowed} />
  if (!snapshot?.intake || editingIntake) return <IntakeForm intake={snapshot?.intake ?? null} disabled={disabled || (!allowed.includes('enter_situation') && !allowed.includes('edit_situation'))}
    onCancel={snapshot?.intake ? () => setEditingIntake(false) : undefined}
    onSubmit={payload => { void adapter.operate('submit_situation', payload, 'SC-02').then(() => { if (adapter.getState().phase === 'ready') setEditingIntake(false) }) }} />
  const readyForSummary = state.response?.state_code === 'N-03' && allowed.includes('review_summary')
  return <>
    {snapshot.summary?.confirmation_state === 'invalidated' && <p className="alert alert--warning" role="status">이전 요약은 무효화되었습니다. 변경할 항목만 수정한 뒤 새 요약을 확인하세요.</p>}
    {state.response?.state_code === 'E-02' && <p className="alert alert--error" role="alert">상충하는 답변이 있습니다. 해당 질문을 수정하기 전에는 요약을 확정할 수 없습니다.</p>}
    <section className="content-card connected-overview"><h2>접수한 상황</h2><p className="preserve-lines">{snapshot.intake.original_narrative as string}</p>
      {allowed.includes('edit_situation') && !readyForSummary && <button className="button button--ghost" disabled={disabled} onClick={() => setEditingIntake(true)}>접수 정보 수정</button>}
    </section>
    {readyForSummary ? <section className="content-card"><h2 data-screen-title tabIndex={-1}>요약 준비</h2>
      <p>필수 항목에 답변 상태가 기록되었습니다. 미확인·추정을 구분한 요약을 검토하세요.</p>
      <button className="button button--primary" disabled={disabled} onClick={() => { void adapter.operate('prepare_summary', { intake_id: snapshot.intake!.intake_id }, 'SC-04') }}>요약 준비</button>
    </section> : allowed.includes('answer_followup') && <QuestionsForm key={snapshot.intake.updated_at as string} snapshot={snapshot} disabled={disabled} onSubmit={payload => { void adapter.operate('answer_followup', payload, 'SC-03') }} />}
  </>
}
