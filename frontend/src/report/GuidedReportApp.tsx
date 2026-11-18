import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { ReportAdapter } from './adapter'
import { guidedQuestions, type GuidedReport, type MaterialDecision, type MaterialLookup } from './contracts'
import { ReportSafetyNotice } from './ReportSafetyNotice'
import { UrgentHandoff } from './UrgentHandoff'
import { AdoptedPublicReference, PublicReferences } from './PublicReferences'
import type { Material } from './searchContracts'
import './report.css'

type Presentation = {
  simulated: boolean
  sampleObservation: string
}

function MaterialDetails({ card }: { card: Material }) {
  return <details className="rf-compact-details">
    <summary>자료 상세 및 적용 제한</summary>
    <p>가상 검증자료 · 버전 {card.knowledge_version} · 출처 원문 없음</p>
    <h3>적용 조건</h3><ul>{card.applicability_conditions.map(value => <li key={value}>{value}</li>)}</ul>
    <h3>적용 제한</h3><ul>{card.limitations.map(value => <li key={value}>{value}</li>)}</ul>
  </details>
}

function FollowUp({ guided, disabled, onSubmit }: {
  guided: GuidedReport; disabled: boolean; onSubmit: (value: string) => void
}) {
  const questions = guided.questions?.length ? guided.questions : guided.question ? [guided.question] : []
  const [answers, setAnswers] = useState<Record<string, string>>({})
  return <>
    <h1 data-report-title tabIndex={-1}>상황을 조금 더 알려 주세요</h1>
    {guided.excerpts?.length ? <section aria-label="원문에서 확인한 내용" className="rf-compact-card">
      <h2>원문에서 확인한 내용</h2><ul>{guided.excerpts.map((quote, index) => <li key={index}>{quote}</li>)}</ul>
    </section> : null}
    <form className="rf-compact-entry" onSubmit={event => {
      event.preventDefault()
      onSubmit(questions.map(key => guidedQuestions[key] + ' ' + answers[key].trim()).join('\n'))
    }}>
      {questions.map(key => <div key={key}>
        <label htmlFor={'answer-' + key}>{guidedQuestions[key]}</label>
        <input id={'answer-' + key} value={answers[key] ?? ''} disabled={disabled} maxLength={120}
          onChange={event => setAnswers(previous => ({ ...previous, [key]: event.target.value }))} />
        <button type="button" className="button button--secondary" disabled={disabled}
          onClick={() => setAnswers(previous => ({ ...previous, [key]: '모름' }))}>이 항목은 모름</button>
      </div>)}
      <button className="button button--primary" disabled={disabled || questions.some(key => !answers[key]?.trim())}>
        답변하고 근거 찾기
      </button>
    </form>
  </>
}

function EvidenceChoices({ guided, disabled, simulated, onSubmit }: {
  guided: GuidedReport; disabled: boolean; simulated?: boolean; onSubmit: (decisions: MaterialDecision[]) => void
}) {
  const [choices, setChoices] = useState<Record<string, MaterialDecision['decision']>>({})
  const references = guided.public_references
  const accepted = new Set(references?.filter(card => choices[card.match_id] === 'accept').map(card => card.match_id))
  const reviewed = guided.cards.every(card => choices[card.match_id])
  const toggleReference = (id: string) => setChoices(previous => ({
    ...previous, [id]: previous[id] === 'accept' ? 'omit' : 'accept',
  }))
  const compose = () => {
    const decisions: MaterialDecision[] = guided.cards.map(({ match_id }) => choices[match_id] === 'accept'
      ? { match_id, decision: 'accept', limitation_acknowledged: true } : { match_id, decision: 'omit' })
    for (const match_id of accepted) decisions.push({ match_id, decision: 'accept', limitation_acknowledged: true })
    onSubmit(decisions)
  }
  return <>
    <h1 data-report-title tabIndex={-1}>근거 후보</h1>
    <p className="rf-compact-data">{guided.model_used
      ? `${simulated ? '모의 추론으로' : 'AI가'} 찾은 가상 검증자료`
      : '일반 검색으로 찾은 가상 검증자료'}</p>
    {!guided.cards.length && !references?.length && <p className="rf-empty">관련 자료를 찾지 못했습니다. 자료 없이 초안을 만들 수 있습니다.</p>}
    {guided.cards.map(card => <article className="rf-compact-card" aria-label={card.title} key={card.match_id}>
      <h2>{card.title}</h2><p>{card.summary_text}</p>
      <MaterialDetails card={card} />
      <div className="rf-compact-actions">
        <button className="button button--secondary" type="button" disabled={disabled} aria-pressed={choices[card.match_id] === 'accept'}
          onClick={() => setChoices(previous => ({ ...previous, [card.match_id]: 'accept' }))}>제한 확인 후 채택</button>
        <button className="button button--secondary" type="button" disabled={disabled} aria-pressed={choices[card.match_id] === 'omit'}
          onClick={() => setChoices(previous => ({ ...previous, [card.match_id]: 'omit' }))}>폐기</button>
      </div>
    </article>)}
    {references && <PublicReferences references={references} selection={{ accepted, disabled, toggle: toggleReference }} />}
    <button className="button button--primary" disabled={disabled || !reviewed} onClick={compose}>
      보고 초안 만들기
    </button>
  </>
}

function GuidedDraft({ guided, disabled, onAuthor }: { guided: GuidedReport; disabled: boolean; onAuthor: (role: string) => void }) {
  const [role, setRole] = useState(guided.author_role ?? '')
  const references = guided.public_references ?? []
  return <>
    <h1 data-report-title tabIndex={-1}>보고 초안</h1>
    <section className="rf-compact-card" aria-label="보고 내용">
      <h2>입력한 이상 현상</h2><p className="rf-preserve">{guided.observation}</p>
      {guided.question && <><h2>추가 확인</h2><p className="rf-preserve">{guided.answer ?? '미확인'}</p></>}
      {guided.author_role && <><h2>작성자 역할</h2><p>{guided.author_role}</p></>}
    </section>
    <section className="rf-compact-card" aria-label="채택한 참고자료">
      <h2>채택한 참고자료</h2>
      {guided.cards.length > 0 && <p className="rf-compact-data">가상 검증자료</p>}
      {guided.cards.length > 0 && <ul className="rf-compact-draft-materials">{guided.cards.map(card => <li key={card.match_id}>
        <strong>{card.title}</strong><MaterialDetails card={card} />
      </li>)}</ul>}
      {references.length > 0 && <ul className="rf-compact-draft-materials">{references.map(reference =>
        <AdoptedPublicReference key={reference.match_id} reference={reference} />)}</ul>}
      {!guided.cards.length && !references.length && <p>채택한 자료 없음</p>}
    </section>
    <details className="rf-compact-card rf-compact-details">
      <summary>작성 정보 추가</summary>
      <form onSubmit={event => { event.preventDefault(); onAuthor(role) }}>
        <label htmlFor="guided-author">작성자 역할 (선택)</label>
        <input id="guided-author" value={role} maxLength={80} disabled={disabled} placeholder="예를 들어 당직 기관사"
          onChange={event => setRole(event.target.value)} />
        <button className="button button--secondary" type="submit" disabled={disabled}>작성자 역할 반영</button>
      </form>
    </details>
  </>
}

function Lookup({ result, disabled, onSubmit }: {
  result?: MaterialLookup; disabled: boolean; onSubmit: (query: string) => void
}) {
  const [query, setQuery] = useState(result?.query ?? '')
  return <>
    <h1 data-report-title tabIndex={-1}>근거 자료 검색</h1>
    <form className="rf-compact-entry" onSubmit={event => { event.preventDefault(); if (query.trim()) onSubmit(query) }}>
      <input type="search" aria-label="검색어" value={query} onChange={event => setQuery(event.target.value)} disabled={disabled}
        maxLength={1000} placeholder="찾고 싶은 내용 입력" />
      <button className="button button--primary" type="submit" disabled={disabled || !query.trim()}>검색</button>
    </form>
    {result?.query && <section aria-label="검색 결과">
      <p className="rf-compact-data" role="status">‘{result.query}’ 검색 결과 · 가상 검증자료 {result.cards.length}건</p>
      {!result.cards.length && <p className="rf-empty">검색어와 일치하는 가상 검증자료가 없습니다.</p>}
      {result.cards.map(card => <article className="rf-compact-card" key={card.match_id}>
        <h2>{card.title}</h2><p>{card.summary_text}</p><MaterialDetails card={card} />
      </article>)}
    </section>}
    {result?.public_references && <PublicReferences key={result.query} references={result.public_references} />}
  </>
}

function ObservationInput({ question, sample, disabled, onSubmit }: {
  question?: string; sample?: string; disabled: boolean; onSubmit: (value?: string) => void
}) {
  const [value, setValue] = useState('')
  return <>
    <h1 data-report-title tabIndex={-1}>{question ?? '어떤 이상 현상이 있었나요?'}</h1>
    <form className="rf-compact-entry" onSubmit={event => { event.preventDefault(); if (value.trim()) onSubmit(value) }}>
      <textarea aria-label={question ? '추가 답변' : '이상 현상'} value={value} disabled={disabled} maxLength={1000}
        rows={question ? 3 : 4} placeholder={question ? '알고 있는 내용을 입력해 주세요' : '예를 들어 약 20분 전 차압계 표시가 흔들렸습니다'}
        onChange={event => setValue(event.target.value)} />
      {!question && <p className="rf-hint">실제 선박명, 장비 태그, 개인 이름은 빼고 적어 주세요.</p>}
      <div className="rf-compact-actions">
        <button className="button button--primary" type="submit" disabled={disabled || !value.trim()}>
          {question ? '답변하고 근거 찾기' : '근거 찾기'}
        </button>
        {question && <button className="button button--secondary" type="button" disabled={disabled} onClick={() => onSubmit()}>모르겠어요</button>}
        {sample && <button className="button button--secondary" type="button" disabled={disabled} onClick={() => setValue(sample)}>가상 예시 입력</button>}
      </div>
    </form>
  </>
}

const holdMessages: Record<string, string> = {
  'B-01': '현장 위험이 있다면 안전 확보와 상급자 보고를 우선하세요.',
  'B-02': '운전 판단과 조작·정비 절차는 승인된 현장 절차에 따라 확인하세요.',
  'B-03': '해수 냉각 스트레이너와 직접 관련된 상황과 자료를 지원합니다.',
}

export function GuidedReportApp({ presentation }: { presentation?: Presentation }) {
  const [adapter] = useState(() => new ReportAdapter())
  const state = useSyncExternalStore(adapter.subscribe, adapter.getState)
  const notice = useRef<HTMLDialogElement>(null)
  const title = useRef<HTMLElement>(null)
  const lifetime = useRef({ generation: 0 })
  const response = state.response, snapshot = response?.snapshot, guided = snapshot?.guided
  const busy = state.phase === 'busy', hasSession = adapter.hasSession()
  const home = ['idle', 'ended', 'expired'].includes(state.phase) || busy && !hasSession
  const hold = response?.state_code && holdMessages[response.state_code]
  const pending = guided?.stage === 'analyzing' || guided?.stage === 'finding'

  useEffect(() => {
    const marker = lifetime.current, token = ++marker.generation
    return () => { queueMicrotask(() => { if (marker.generation === token) adapter.dispose() }) }
  }, [adapter])

  useEffect(() => {
    if (!busy) title.current?.querySelector<HTMLElement>('[data-report-title]')?.focus()
  }, [busy, guided?.stage, home, hold, snapshot?.browse])

  const end = () => {
    if (adapter.can('end_session')) void adapter.operate('end_session')
  }

  return <div className="report-shell rf-kiosk">
    <a className="skip-link" href="#report-main">본문으로 바로가기</a>
    <header className="rf-kiosk-header rf-compact-header">
      <div>
        <strong>Strainer Compass</strong>
        {presentation && <small className="presentation-mode">발표용 데모 · {presentation.simulated ? '모의 추론' : '로컬 EXAONE'}</small>}
      </div>
      {hasSession && <button className="button button--ghost" disabled={!adapter.can('end_session')} onClick={end}>종료하고 입력 폐기</button>}
    </header>
    <main id="report-main" ref={title} className={home ? 'rf-kiosk-main' : 'rf-compact-main'} aria-busy={busy || pending}>
      {home ? <>
        <h1 data-report-title tabIndex={-1}>해수 냉각 스트레이너</h1>
        {state.phase === 'ended' && <p className="rf-success" role="status">세션을 종료하고 입력을 폐기했습니다.</p>}
        {state.phase === 'expired' && <p className="rf-alert" role="status">세션이 만료되었거나 종료되었습니다. 새로 시작해 주세요.</p>}
        {busy && <p className="rf-hint" role="status">화면을 여는 중입니다.</p>}
        <div className="rf-kiosk-actions">
          <button className="rf-kiosk-button rf-kiosk-button--primary" aria-haspopup="dialog" disabled={busy} onClick={() => notice.current?.showModal()}>
            <span className="rf-kiosk-icon rf-kiosk-icon--report" aria-hidden="true" />보고 초안 작성
          </button>
          <button className="rf-kiosk-button" disabled={busy} onClick={() => { void adapter.start('browse') }}>
            <span className="rf-kiosk-icon rf-kiosk-icon--search" aria-hidden="true" />근거 자료 검색
          </button>
        </div>
        <ReportSafetyNotice dialogRef={notice} onContinue={() => { void adapter.start('guided') }} />
      </> : <>
        {hold ? <>
          <h1 data-report-title tabIndex={-1}>{response?.session?.current_flow === 'knowledge' ? '자료 검색을 보류했습니다' : '보고 작성을 보류했습니다'}</h1>
          <p className="rf-alert" role="alert">{hold}</p>
          {response?.state_code === 'B-01' && <UrgentHandoff lines={state.handoff ?? []} />}
        </> : snapshot?.browse ? <Lookup result={snapshot.lookup} disabled={!adapter.can('lookup_materials')}
          onSubmit={lookup_query => { void adapter.perform('lookup_materials', { lookup_query }) }} />
          : guided?.stage === 'intake' ? <ObservationInput key="intake" disabled={!adapter.can('begin_guided_report')}
            sample={presentation?.sampleObservation}
            onSubmit={narrative => { void adapter.perform('begin_guided_report', { narrative }) }} />
          : guided?.stage === 'question' && guided.question ? <FollowUp key="answer" guided={guided} disabled={!adapter.can('answer_guided_report')}
            onSubmit={narrative => { void adapter.perform('answer_guided_report', { narrative }) }} />
          : guided?.stage === 'candidates' ? <>
            {guided.analysis_status === 'unavailable' && <p role="alert" className="rf-alert">AI 상황 분석을 사용할 수 없습니다. 현재 결과는 일반 검색입니다. 실제 모델 실행 설정과 연결 상태를 확인해 주세요.</p>}
            <EvidenceChoices guided={guided} simulated={presentation?.simulated} disabled={!adapter.can('compose_guided_draft')}
              onSubmit={material_decisions => { void adapter.perform('compose_guided_draft', { material_decisions }) }} />
          </>
          : guided?.stage === 'draft' ? <GuidedDraft guided={guided} disabled={!adapter.can('update_guided_author')}
            onAuthor={author_role => { void adapter.perform('update_guided_author', { author_role }) }} />
          : pending ? <h1 data-report-title tabIndex={-1}>근거를 찾고 있습니다</h1>
          : !busy && <h1 data-report-title tabIndex={-1}>진행 상태를 확인해 주세요</h1>}
        {busy && <p className="rf-hint" role="status">{guided?.stage === 'intake' || guided?.stage === 'question' ? '입력 내용을 검토하고 자료를 찾는 중입니다.' : '처리 중입니다.'}</p>}
        {state.issue && <p className="rf-alert" role="alert">{state.issue === 'discarded' ? '입력할 수 없는 정보가 있었습니다. 현재 상태를 불러온 뒤 다시 입력해 주세요.'
          : state.issue === 'format' ? '입력 내용을 확인해 주세요.' : '요청 결과를 확인해 주세요.'}</p>}
        <div className="rf-compact-actions">
          {state.canRetry && <button className="button button--secondary" disabled={busy} onClick={() => { void adapter.retry() }}>같은 요청 다시 보내기</button>}
          {(state.issue || pending) && hasSession && <button className="button button--secondary" disabled={!adapter.canSync()} onClick={() => { void adapter.sync() }}>현재 상태 불러오기</button>}
          {!hasSession && !state.canRetry && !busy && <button className="button button--secondary" onClick={() => adapter.reset()}>처음으로</button>}
        </div>
      </>}
    </main>
    <footer className="rf-kiosk-footer">자동 진단 또는 조작 지시를 제공하지 않습니다.</footer>
  </div>
}
