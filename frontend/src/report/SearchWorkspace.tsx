import { Fragment, useState, type ReactNode } from 'react'
import type { ReportAdapter } from './adapter'
import type { Snapshot } from './contracts'
import { Field } from './ReportFields'
import { MaterialCard } from './MaterialCard'
import { categoryLabels, type Assistance, type Category, type Material, type Review, type SearchConditions, type Selection } from './searchContracts'

type Safety = '' | 'clear' | 'observed' | 'unknown'
type PresentationSearch = { question: string; simulated: boolean; renderPublicReferences: (conditions: SearchConditions) => ReactNode }
function SafetyFields({ safety, immediate, onSafety, onImmediate }: { safety: Safety; immediate: string; onSafety: (v: Safety) => void; onImmediate: (v: string) => void }) {
  return <div className="rf-grid"><Field label="검색 현장 위험 징후" path="search.safety">{id => <select id={id} value={safety} onChange={e => onSafety(e.target.value as Safety)}><option value="">직접 선택해 주세요</option><option value="clear">위험 징후를 관찰하지 않음</option><option value="observed">위험 징후 관찰</option><option value="unknown">확인하지 못함</option></select>}</Field>
    <Field label="검색 즉각 위험 우려" path="search.immediate">{id => <select id={id} value={immediate} onChange={e => onImmediate(e.target.value)}><option value="">직접 선택해 주세요</option><option value="yes">우려 있음</option><option value="no">우려 없음</option></select>}</Field></div>
}
function CategoryField({ value, onChange }: { value: Category | ''; onChange: (v: Category | '') => void }) {
  return <Field label="찾을 정보 종류" path="search.category">{id => <select id={id} value={value} onChange={e => onChange(e.target.value as Category | '')}><option value="">직접 선택해 주세요</option>{Object.entries(categoryLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>}</Field>
}
function conditions(question: string, category: Category | '', text: string, safety: Safety, immediate: string): SearchConditions {
  if (!question.trim() || Array.from(question).length > 1000) throw new Error('질문 원문을 1,000자 이내로 입력해 주세요.')
  if (!safety || !immediate) throw new Error('검색의 두 안전 관련 질문에 직접 답해 주세요.')
  if (!category) throw new Error('찾을 정보 종류를 직접 선택해 주세요.')
  const terms = [...new Set(text.trim().split(/\s+/).filter(Boolean))]
  if (!terms.length || terms.length > 6) throw new Error('검색어를 공백으로 구분해 1개 이상 6개 이내로 확인해 주세요.')
  return { question, category, terms, safety: { safety_concern: safety, immediate_risk_concern: immediate === 'yes' } }
}

function SearchForm({ adapter, initial, recordSafety, disabled, presentation }: {
  adapter: ReportAdapter; initial?: SearchConditions; recordSafety?: SearchConditions['safety']; disabled: boolean; presentation?: PresentationSearch
}) {
  const [question, setQuestion] = useState(initial?.question ?? '')
  const [category, setCategory] = useState<Category | ''>(initial?.category ?? 'fault_knowledge')
  const [terms, setTerms] = useState(initial && initial.terms.join(' ') !== initial.question.trim() ? initial.terms.join(' ') : '')
  const previousSafety = initial?.safety ?? recordSafety
  const [safety, setSafety] = useState<Safety>(previousSafety?.safety_concern ?? '')
  const [immediate, setImmediate] = useState(previousSafety ? previousSafety.immediate_risk_concern ? 'yes' : 'no' : '')
  const [changeSafety, setChangeSafety] = useState(!previousSafety)
  const [error, setError] = useState('')
  const assistanceOffered = adapter.getState().response?.allowed_operations.includes('request_search_assistance')
  const submit = (assisted: boolean) => {
    try {
      setError('')
      if (assisted) {
        if (!question.trim() || Array.from(question).length > 1000 || !safety || !immediate) throw new Error('1,000자 이내 질문과 두 안전 관련 응답을 직접 입력해 주세요.')
        void adapter.perform('request_search_assistance', { assistance_input: { question, safety: { safety_concern: safety, immediate_risk_concern: immediate === 'yes' } } })
      } else void adapter.perform('search_materials', { search: conditions(question, category, terms.trim() || question, safety, immediate) })
    } catch (e) { setError((e as Error).message) }
  }
  return <form className="rf-card rf-editor" noValidate onSubmit={e => { e.preventDefault(); submit(false) }}>
    <h2>{assistanceOffered ? '일반 검색 또는 선택적 검색 보조' : '가상 자료 검색'}</h2>
    <p>{assistanceOffered
      ? '질문과 직접 확인한 조건으로 가상 자료를 찾습니다. 검색 보조는 조건 후보만 제안하며 사실이나 근거를 확인하지 않습니다.'
      : '이 환경에서는 LLM 검색 보조가 꺼져 있습니다. 찾고 싶은 단어를 입력하면 가상 자료를 검색합니다.'}</p>
    {error && <p className="rf-alert" role="alert">{error}</p>}
    <fieldset disabled={disabled} className="rf-fieldset">
      {presentation && <button type="button" className="button button--secondary rf-reuse" onClick={() => { setQuestion(presentation.question); setTerms(''); setError('') }}>시연 질문 넣기</button>}
      <Field label="찾고 싶은 내용" path="search.question">{id => <input id={id} value={question} placeholder="예: 차압 표시" onChange={e => { setQuestion(e.target.value); setTerms('') }} />}</Field>
      <p className="rf-hint">검색어는 공백으로 구분해 6개까지 입력할 수 있습니다.</p>
      {changeSafety ? <SafetyFields safety={safety} immediate={immediate} onSafety={setSafety} onImmediate={setImmediate} />
        : <div className="rf-search-safety"><span>{initial ? '이전 검색' : '현재 상황 기록'}의 안전 답변을 사용합니다.</span>
          <button type="button" className="button button--ghost" onClick={() => setChangeSafety(true)}>안전 답변 바꾸기</button></div>}
      <details className="rf-help"><summary>검색 조건 자세히 · {category ? categoryLabels[category] : '정보 종류 선택'}</summary>
        <CategoryField value={category} onChange={setCategory} />
        <Field label="검색에 사용할 단어" path="search.terms">{id => <input id={id} value={terms} placeholder="비워 두면 위에 입력한 단어를 사용합니다" onChange={e => setTerms(e.target.value)} />}</Field>
      </details>
      <div className="rf-form-actions"><button className="button button--primary" disabled={!adapter.can('search_materials')} type="submit">가상 자료 검색</button>
        {assistanceOffered && <button className="button button--secondary" disabled={!adapter.can('request_search_assistance')} type="button" onClick={() => submit(true)}>검색 조건 후보 요청</button>}</div>
    </fieldset>
  </form>
}

function CandidateReview({ adapter, assistance, disabled, simulated = false }: { adapter: ReportAdapter; assistance: Assistance; disabled: boolean; simulated?: boolean }) {
  const [reviews, setReviews] = useState<Record<string, Review>>({}), [category, setCategory] = useState<Category | ''>(''), [terms, setTerms] = useState('')
  const [safety, setSafety] = useState<Safety>(''), [immediate, setImmediate] = useState(''), [error, setError] = useState('')
  const submit = () => {
    try {
      const all = assistance.candidates.map(c => { const review = reviews[c.candidate_id]; if (!review) throw new Error('모든 후보의 채택·수정·제외를 직접 선택해 주세요.'); if (review.decision === 'edit' && !review.value?.trim()) throw new Error('수정한 후보의 값을 직접 입력해 주세요.'); return review })
      const accepted = assistance.candidates.flatMap(c => { const review = reviews[c.candidate_id]; return c.field === 'search_term' && review.decision !== 'omit' ? [review.decision === 'edit' ? review.value ?? '' : c.value] : [] })
      const search = conditions(assistance.question!, category, [...accepted, terms].join(' '), safety, immediate)
      for (const c of assistance.candidates.filter(c => c.field === 'category')) { const r = reviews[c.candidate_id]; if (r.decision !== 'omit' && (r.decision === 'edit' ? r.value : c.value) !== category) throw new Error('범주 후보의 검토 결과와 확인할 정보 종류를 일치시켜 주세요.') }
      setError('')
      void adapter.perform('apply_search_assistance', { assistance_id: assistance.assistance_id, reviews: all, search })
    } catch (e) { setError((e as Error).message) }
  }
  return <section className="rf-card rf-editor" aria-label="검색 조건 후보 확인">
    <h2>검색 조건 후보를 확인해 주세요</h2>{simulated && <p className="rf-badge">모의 추론 결과</p>}<p>후보는 검색 조건이며 자료나 관찰 사실이 아닙니다. 자동 채택하지 않습니다.</p>
    <details className="rf-help"><summary>질문 원문 확인</summary><p className="rf-preserve">{assistance.question}</p></details>
    {error && <p role="alert" className="rf-alert">{error}</p>}
    <fieldset disabled={disabled} className="rf-fieldset">
      {!assistance.candidates.length && <p>원문에서 조건 후보를 찾지 못했습니다. 검색 조건을 직접 입력하거나 일반 검색으로 돌아갈 수 있습니다.</p>}
      {assistance.candidates.map((candidate, index) => {
        const review = reviews[candidate.candidate_id]
        return <article className="rf-fact" key={candidate.candidate_id} aria-label={`검색 후보 ${index + 1}`}>
          <h3>후보 {index + 1} · {candidate.field === 'category' ? '정보 종류' : '검색어'}</h3>
          <p>{candidate.field === 'category' ? categoryLabels[candidate.value as Category] : candidate.value}</p>
          <p className="rf-preserve">원문 인용: {candidate.quote}</p><small>원문 위치 {candidate.start}∼{candidate.end} · {simulated ? '모의 구간 선택' : '모델 구간 선택'} 후 원문 규칙 검증</small>
          <Field label={`검색 후보 ${index + 1} 검토`} path={`search.candidates.${index}`}>{id => <select id={id} value={review?.decision ?? ''} onChange={e => {
            const decision = e.target.value as Review['decision'] | ''
            const next = { ...reviews }
            if (!decision) delete next[candidate.candidate_id]
            else next[candidate.candidate_id] = { candidate_id: candidate.candidate_id, decision, ...(decision === 'edit' ? { value: '' } : {}) }
            setReviews(next)
          }}><option value="">직접 선택해 주세요</option><option value="accept">원문 후보 채택</option><option value="edit">직접 확인·수정</option><option value="omit">이번 검색에서 제외</option></select>}</Field>
          {review?.decision === 'edit' && <Field label={`검색 후보 ${index + 1} 수정값`} path={`search.edits.${index}`}>{id => candidate.field === 'category'
            ? <select id={id} value={review.value} onChange={e => setReviews({ ...reviews, [candidate.candidate_id]: { ...review, value: e.target.value } })}><option value="">선택해 주세요</option>{Object.entries(categoryLabels).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select>
            : <input id={id} value={review.value} onChange={e => setReviews({ ...reviews, [candidate.candidate_id]: { ...review, value: e.target.value } })} />}</Field>}
        </article>
      })}
      <h3>확인할 검색 조건</h3><CategoryField value={category} onChange={setCategory} />
      <Field label="직접 추가할 검색어 (선택)" path="search.extra">{id => <input id={id} value={terms} onChange={e => setTerms(e.target.value)} />}</Field>
      <SafetyFields safety={safety} immediate={immediate} onSafety={setSafety} onImmediate={setImmediate} />
      <div className="rf-form-actions"><button className="button button--primary" disabled={!adapter.can('apply_search_assistance')} onClick={submit}>확인한 조건으로 검색</button>
        <button className="button button--secondary" onClick={() => { void adapter.perform('discard_search_assistance') }}>후보를 버리고 일반 검색으로</button></div>
    </fieldset>
  </section>
}

function MaterialResult({ adapter, card, selection, browse, disabled }: { adapter: ReportAdapter; card: Material; selection?: Selection; browse: boolean; disabled: boolean }) {
  const [acknowledged, setAcknowledged] = useState(false)
  return <article className="rf-card"><h3>{card.title}</h3><p className="rf-badge">가상 검증자료</p>
    <details className="rf-help"><summary>자료 상세·출처와 제한 확인</summary><MaterialCard card={card} />
      {!browse && !selection && <><label className="rf-toggle"><input type="checkbox" disabled={disabled} checked={acknowledged} onChange={e => setAcknowledged(e.target.checked)} />적용 제한을 읽었으며 가상 검증자료임을 확인했습니다.</label>
        <button className="button button--primary" disabled={disabled || !acknowledged || !adapter.can('select_material')} onClick={() => { void adapter.perform('select_material', { match_id: card.match_id, limitation_acknowledged: acknowledged }) }}>보고 초안에 가상 자료 선택</button></>}
    </details>
    {selection && <><p role="status">현재 요약에 연결해 선택했습니다. 실제 근거는 아닙니다.</p><button className="button button--secondary" disabled={disabled || !adapter.can('remove_material')} onClick={() => { void adapter.perform('remove_material', { selection_id: selection.selection_id }) }}>선택에서 제외</button></>}
  </article>
}

export function SearchWorkspace({ adapter, snapshot, busy, onBack, presentation }: { adapter: ReportAdapter; snapshot: Snapshot; busy: boolean; onBack: () => void; presentation?: PresentationSearch }) {
  const assistance = snapshot.assistance, waiting = adapter.assistanceInFlight() || assistance?.status === 'pending'
  return <>
    <div className="rf-page-heading"><div><p className="rf-eyebrow">{presentation ? '선택적 자료 탐색' : '가상 검증자료 · 실제 자료 제공 보류'}</p><h1 data-report-title tabIndex={-1}>{snapshot.browse ? '근거 자료 검색' : '현재 보고에 참고할 자료를 찾습니다'}</h1>
      <p>{snapshot.browse ? '자료를 열어 출처 정보와 적용 제한을 확인하세요.' : '현재 확인한 요약에 연결합니다. 자료 없이도 보고를 완료할 수 있습니다.'}</p></div></div>
    {waiting ? <section className="rf-card"><h2>검색 조건 후보를 요청하고 있습니다</h2><p>추가 요청은 자동으로 보내지 않습니다. 취소하면 후보를 폐기한 뒤 일반 검색으로 돌아갑니다.</p>
      <button className="button button--secondary" onClick={() => { void adapter.cancelAssistance() }}>후보 요청 취소</button></section>
      : assistance?.status === 'review_ready' ? <CandidateReview key={assistance.assistance_id} adapter={adapter} assistance={assistance} disabled={busy} simulated={presentation?.simulated} />
        : <>
          {assistance?.status === 'unavailable' && <section className="rf-alert" role="alert"><h2>검색 보조를 이용하지 못했습니다</h2><p>설정·실행 또는 출력 확인 문제입니다. 검색 결과 0건을 뜻하지 않습니다. 자동으로 다시 요청하지 않습니다.</p><button className="button button--secondary" disabled={busy} onClick={() => { void adapter.perform('discard_search_assistance') }}>일반 검색으로 돌아가기</button></section>}
          <SearchForm key={assistance?.assistance_id ?? snapshot.search?.query_id ?? 'empty'} adapter={adapter} initial={assistance ? undefined : snapshot.search?.conditions}
            recordSafety={snapshot.browse ? undefined : snapshot.record?.safety} disabled={busy} presentation={presentation} />
          {snapshot.search && <>
            {presentation && snapshot.search.conditions && <Fragment key={snapshot.search.query_id}>{presentation.renderPublicReferences(snapshot.search.conditions)}</Fragment>}
            <section aria-label="현재 검색 결과"><h2>{presentation ? '가상 검증자료 검색 결과' : '현재 검색 결과'} · {snapshot.search.cards.length}건</h2>
            {snapshot.search.conditions && <p>{categoryLabels[snapshot.search.conditions.category]} · 검색어: {snapshot.search.conditions.terms.join(', ')}</p>}
            {!snapshot.search.cards.length && <p className="rf-empty">현재 가상 카탈로그에 일치하는 자료가 없습니다. 현상의 부재나 안전 확인을 뜻하지 않습니다.</p>}
            {snapshot.search.cards.map(card => <MaterialResult key={card.match_id} adapter={adapter} card={card} selection={snapshot.selections?.find(s => s.match_id === card.match_id)} browse={Boolean(snapshot.browse)} disabled={busy} />)}</section>
          </>}
        </>}
    {!snapshot.browse && <button className="button button--secondary" disabled={busy || Boolean(assistance)} onClick={onBack}>현재 보고로 돌아가기</button>}
  </>
}
