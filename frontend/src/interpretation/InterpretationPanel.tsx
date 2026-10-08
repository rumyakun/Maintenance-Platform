import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { Snapshot, WireObject } from '../api/contracts'
import type { SessionAdapter } from '../api/sessionAdapter'
import { searchPayload, type SearchDraft } from '../knowledge/model'
import { AnswerFields, Field, IntakeForm } from '../situation/SituationWorkspace'
import { displayValue, DraftError, fieldLabels, qualityLabels } from '../situation/model'
import type { Candidate, Draft, Safety, Target } from './contracts'
import { canAccept, contextLabels, initialReview, intakeFields, issueCopy, reviewedTerms, reviewsPayload, situationConfirmation, type Review } from './model'

function SafetyFields({ safety, immediate, setSafety, setImmediate }: {
  safety: Safety; immediate: '' | 'yes' | 'no'; setSafety: (v: Safety) => void; setImmediate: (v: '' | 'yes' | 'no') => void
}) {
  return <div className="field-grid">
    <Field label="해석 현장 안전 확인">{id => <select id={id} className="field-control" value={safety} onChange={e => setSafety(e.target.value as Safety)}>
      <option value="">선택해 주세요</option><option value="clear">위험 징후를 관찰하지 않음</option><option value="observed">위험 징후 관찰</option><option value="unknown">확인하지 못함</option>
    </select>}</Field>
    <Field label="해석 즉각 위험 우려">{id => <select id={id} className="field-control" value={immediate} onChange={e => setImmediate(e.target.value as '' | 'yes' | 'no')}>
      <option value="">선택해 주세요</option><option value="yes">우려 있음</option><option value="no">우려를 표시하지 않음</option>
    </select>}</Field>
  </div>
}
function SourceInput({ adapter }: { adapter: SessionAdapter }) {
  const [source, setSource] = useState(''), [safety, setSafety] = useState<Safety>(''), [immediate, setImmediate] = useState<'' | 'yes' | 'no'>('')
  return <form noValidate onSubmit={e => { e.preventDefault(); void adapter.interpretation.request(source, safety, immediate) }}>
    <Field label="해석할 원문" help="가상 또는 비식별 상황·질문만 입력하세요. 선박명·개인 이름·실제 장비 태그를 넣지 마세요.">{id => <textarea autoFocus id={id} className="field-control" rows={5} value={source} onChange={e => setSource(e.target.value)} aria-describedby={`${id}-help`} />}</Field>
    <p className="field-help" role="status">{Array.from(source).length} / 1,000자 · 원문 공백과 기호를 그대로 사용합니다.</p>
    <SafetyFields safety={safety} immediate={immediate} setSafety={setSafety} setImmediate={setImmediate} />
    {(safety === 'observed' || immediate === 'yes') && <p className="alert alert--warning">위험 우려를 표시했습니다. 현장 안전과 책임자 보고를 우선하세요.</p>}
    <button type="submit" className="button button--primary">원문 해석 요청</button>
  </form>
}
function Evidence({ source, candidate }: { source: string; candidate: Candidate }) {
  const chars = Array.from(source), e = candidate.evidence
  return <details className="interpretation-evidence"><summary>원문에서 근거 위치 확인</summary>
    <p className="field-help">원문 영역 · 표시한 구간은 근거 인용이며 생성 문구가 아닙니다.</p>
    <p className="preserve-lines">{chars.slice(0, e.start).join('')}<mark>{chars.slice(e.start, e.end).join('')}</mark>{chars.slice(e.end).join('')}</p>
  </details>
}
function CandidateReviews({ draft, reviews, setReviews }: { draft: Draft; reviews: Record<string, Review>; setReviews: (v: Record<string, Review>) => void }) {
  const update = (id: string, next: Partial<Review>) => setReviews({ ...reviews, [id]: { ...reviews[id], ...next } })
  return <section className="interpretation-candidates" aria-label="해석 후보 검토">
    <h3>항목별 후보 검토</h3>
    <p className="field-help">처음에는 어떤 후보도 선택하지 않습니다. 맥락·정보 구분이 필요한 후보는 직접 수정하거나 제외하세요.</p>
    {!draft.candidates.length && <p>원문에서 확인할 후보를 찾지 못했습니다. 필수 정보를 직접 입력하거나 수동 입력으로 돌아가세요.</p>}
    {draft.candidates.map((c, i) => {
      const r = reviews[c.candidate_id], label = fieldLabels[c.field_key] ?? (c.field_key === 'intent' ? '찾을 정보 종류' : '검색어')
      return <article className="interpretation-candidate" key={c.candidate_id} aria-label={`후보 ${i + 1} ${label}`}>
        <h4>후보 {i + 1} · {label}</h4>
        <p><span className="quality-tag">{c.status === 'ambiguous' ? '의미 확인 필요' : c.status === 'needs_context' ? '맥락 보완 필요' : '원문 후보'}</span>
          <span className="field-help">{c.origin === 'source_rule_omission' ? '모델 누락을 원문 규칙으로 보완' : '모델 선택 후 원문 규칙으로 검증'}</span></p>
        <p>{c.value_kind === 'unknown' ? '명시 미확인' : c.value_kind === 'unavailable' ? '명시 확인 불가' : c.value === null ? '자동 채택할 값 없음' : `${displayValue(c.value)}${c.unit ? ` ${c.unit}` : ''}`}</p>
        {c.quality_hint !== 'unassigned' && <p className="field-help">원문 정보 구분 후보: {qualityLabels[c.quality_hint]} · 확인 입력에서 직접 선택해야 합니다.</p>}
        {c.missing_context.length > 0 && <ul className="field-help">{c.missing_context.map(key => <li key={key}>{contextLabels[key] ?? '원문과 필수 맥락을 직접 확인해 주세요.'}</li>)}</ul>}
        <p className="preserve-lines interpretation-quote">원문 인용: {c.evidence.quote}</p>
        <Evidence source={draft.raw_text!} candidate={c} />
        <Field label={`후보 ${i + 1} 검토`}>{id => <select id={id} className="field-control" value={r.decision} onChange={e => update(c.candidate_id, { decision: e.target.value as Review['decision'] })}>
          <option value="">선택해 주세요</option>{canAccept(c, draft.target) && <option value="accept">원문 후보 채택</option>}
          <option value="edit">직접 확인·수정</option><option value="omit">이번 적용에서 제외</option>
        </select>}</Field>
        {r.decision === 'edit' && draft.target === 'situation_intake' && (intakeFields.has(c.field_key)
          ? <p className="field-help">위의 접수 정보에서 {label}을 직접 확인해 입력하세요.</p>
          : <AnswerFields label={`후보 ${i + 1} ${label}`} draft={r.answer} set={answer => update(c.candidate_id, { answer })} />)}
        {r.decision === 'edit' && draft.target !== 'situation_intake' && (c.field_key === 'search_term'
          ? <Field label={`후보 ${i + 1} 검색어 수정`}>{id => <input id={id} className="field-control" value={r.term} onChange={e => update(c.candidate_id, { term: e.target.value })} />}</Field>
          : <p className="field-help">아래의 찾을 정보 종류에서 직접 선택하세요. 흐름을 자동으로 전환하지 않습니다.</p>)}
      </article>
    })}
  </section>
}
function ReviewForm({ draft, adapter, snapshot }: { draft: Draft; adapter: SessionAdapter; snapshot: Snapshot | null }) {
  const [reviews, setReviews] = useState<Record<string, Review>>(() => Object.fromEntries(draft.candidates.map(c => [c.candidate_id, initialReview(c)])))
  const [hint, setHint] = useState(''), [category, setCategory] = useState<SearchDraft['category']>(''), [extraTerms, setExtraTerms] = useState('')
  const [contextIds, setContextIds] = useState<string[]>([]), [safety, setSafety] = useState<Safety>(''), [immediate, setImmediate] = useState<'' | 'yes' | 'no'>('')
  const apply = (payload: WireObject) => {
    try {
      const policy = payload.policy as WireObject
      const confirmed = draft.target === 'situation_intake' ? situationConfirmation(draft, reviews, payload) : payload
      const reviewed = reviewsPayload(draft, reviews)
      setHint('')
      void adapter.interpretation.apply(confirmed, reviewed, policy.safety_concern as Safety, policy.immediate_risk_concern ? 'yes' : 'no')
    } catch (e) { setHint(e instanceof DraftError ? e.hint : '확인 입력을 다시 확인해 주세요.') }
  }
  const candidates = <CandidateReviews draft={draft} reviews={reviews} setReviews={next => { setReviews(next); setHint('') }} />
  const error = hint && <p role="alert" className="alert alert--error">{hint}</p>
  if (draft.target === 'situation_intake') return <IntakeForm source={draft.raw_text!} intake={null} disabled={false}
    title="확인할 접수 정보" submitLabel="확인한 내용으로 상황 적용" extraContent={<>{candidates}{error}</>} onSubmit={apply} />
  const context = snapshot?.observations.filter(o => snapshot.current_observation_ids[o.field_key as string] === o.observation_id && ['observed', 'received', 'estimated'].includes(o.quality_state as string)) ?? []
  return <form noValidate onSubmit={e => {
    e.preventDefault()
    try {
      if (!safety || !immediate) throw new DraftError('현장 안전 확인과 즉각 위험 우려를 직접 선택해 주세요.')
      const terms = [...new Set([...reviewedTerms(draft, reviews), ...extraTerms.trim().split(/\s+/).filter(Boolean)])]
      if (terms.length > 6) throw new DraftError('검색어는 6개 이내로 확인해 주세요.')
      const payload = searchPayload({ question: draft.raw_text!, category, terms: terms.join(' '), contextIds }, draft.target === 'direct_search' ? 'direct' : 'from_summary', snapshot)
      payload.policy = { safety_concern: safety, immediate_risk_concern: immediate === 'yes' }
      apply(payload)
    } catch (err) { setHint(err instanceof DraftError ? err.hint : '현재 요약과 확인 입력을 다시 확인해 주세요.') }
  }}>
    {candidates}
    <h3>확인할 검색 조건</h3>
    <Field label="해석 찾을 정보 종류">{id => <select id={id} className="field-control" value={category} onChange={e => setCategory(e.target.value as SearchDraft['category'])}>
      <option value="">선택해 주세요</option><option value="fault_knowledge">관찰·고장 관련 정보</option><option value="maintenance_knowledge">정비·보고 관련 정보</option>
    </select>}</Field>
    <Field label="직접 추가할 검색어 (선택)" help="채택·수정한 검색어 후보와 함께 사용합니다. 공백으로 구분하며 전체 6개 이내입니다.">{id => <input id={id} className="field-control" value={extraTerms} onChange={e => setExtraTerms(e.target.value)} />}</Field>
    {draft.target === 'summary_search' && <details><summary>현재 요약에서 검색 맥락 선택</summary>
      <p className="field-help">선택은 검색어 생성이나 실제 근거·원인 판단으로 사용하지 않습니다.</p>
      {context.map(o => <label key={o.observation_id as string} className="context-choice"><input type="checkbox" checked={contextIds.includes(o.observation_id as string)} onChange={e => setContextIds(e.target.checked ? [...contextIds, o.observation_id as string] : contextIds.filter(id => id !== o.observation_id))} />
        <span>{fieldLabels[o.field_key as string]} · {qualityLabels[o.quality_state as string]} · {displayValue(o.value)}</span></label>)}
    </details>}
    <SafetyFields safety={safety} immediate={immediate} setSafety={setSafety} setImmediate={setImmediate} />
    {error}<button type="submit" className="button button--primary">확인한 조건으로 가상 자료 검색</button>
  </form>
}
export function InterpretationPanel({ adapter, target, snapshot }: { adapter: SessionAdapter; target: Target | null; snapshot: Snapshot | null }) {
  const state = useSyncExternalStore(adapter.interpretation.subscribe, adapter.interpretation.getState)
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => { if (state.phase !== 'closed') title.current?.focus() }, [state.phase])
  if (!target && state.phase === 'closed') return null
  return <section className="content-card interpretation-panel" aria-label="원문 해석" aria-busy={['loading', 'applying', 'closing'].includes(state.phase)}>
    <h2 ref={title} tabIndex={-1}>{state.phase === 'closed' ? '원문 해석 (선택)' : '해석 초안 확인'}</h2>
    <p className="field-help">연구용 EXAONE과 원문 규칙의 후보입니다. 전체 품질 검증은 완료되지 않았습니다. 자동 진단 또는 조작 지시를 제공하지 않습니다.</p>
    {state.issue && <p role="alert" className="alert alert--error">{issueCopy[state.issue] ?? '해석 요청을 완료하지 못했습니다. 현재 상태를 확인하거나 수동 입력을 사용할 수 있습니다.'}</p>}
    {state.phase === 'closed' && target && <button className="button button--secondary" disabled={!adapter.canOperate()} onClick={() => adapter.interpretation.open(target)}>해석 초안 사용</button>}
    {state.phase === 'input' && <SourceInput adapter={adapter} />}
    {state.phase === 'loading' && <p role="status">원문을 검증하고 로컬 해석 결과를 기다립니다. 아직 업무에 반영하지 않았습니다.</p>}
    {state.phase === 'applying' && <p role="status">확인 입력을 검증하고 있습니다. 결과가 불명확하면 같은 확인 요청으로 조회합니다.</p>}
    {state.phase === 'closing' && <p role="status">화면의 원문·후보를 지웠습니다. 서버의 초안 폐기를 확인하고 있습니다.</p>}
    {state.phase === 'review' && state.draft && <>
      <p role="status">확인 전 초안 · 업무 미반영 · 후보 {state.draft.candidates.length}개</p>
      <details open className="interpretation-source"><summary>입력 원문</summary><p className="preserve-lines">{state.draft.raw_text}</p></details>
      {state.draft.warnings.includes('MODEL_OMITTED_EXPLICIT_RESOLUTION') && <p className="alert alert--info">모델이 놓친 명시 미확인 정보를 원문 규칙으로 보완했습니다. 해당 후보의 출처와 원문을 확인하세요.</p>}
      <ReviewForm key={state.draft.draft_id} draft={state.draft} adapter={adapter} snapshot={snapshot} />
    </>}
    {state.phase === 'uncertain' && <button className="button button--secondary" onClick={() => { void (state.canReplayApply ? adapter.interpretation.replayApply() : adapter.interpretation.recover()) }}>
      {state.canReplayApply ? '같은 확인 요청으로 결과 확인' : '모델 재호출 없이 초안 확인'}</button>}
    {['review', 'failed'].includes(state.phase) && <button className="button button--secondary" onClick={() => { void adapter.interpretation.rewrite() }}>원문 수정·다시 해석</button>}
    {state.phase !== 'closed' && state.phase !== 'closing' && <button className="button button--ghost" onClick={() => { void adapter.interpretation.close() }}>
      {state.phase === 'loading' ? '해석 취소·수동 입력으로' : '초안 폐기·수동 입력으로'}</button>}
  </section>
}
