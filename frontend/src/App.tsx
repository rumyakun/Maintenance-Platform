import { useEffect, useMemo, useReducer, useState, type FormEvent, type ReactNode } from 'react'
import { appReducer, initialState, type AnswerStatus, type AppState, type Evidence } from './model'
import { evidenceRecords, followupQuestions, getEvidence } from './mockData'

const mockNotice = '화면 검증용 가상 자료 — 실제 고장 판단이나 정비 기준으로 사용할 수 없습니다.'

function App() {
  const [state, dispatch] = useReducer(appReducer, initialState)
  const [validationAttempted, setValidationAttempted] = useState(false)

  useEffect(() => {
    document.documentElement.scrollTop = 0
    document.body.scrollTop = 0
    document.querySelector<HTMLElement>('[data-screen-title]')?.focus({ preventScroll: true })
  }, [state.screen])

  const screen = useMemo(() => {
    switch (state.screen) {
      case 'start':
        return <StartScreen onSituation={() => dispatch({ type: 'START_SITUATION' })} onKnowledge={() => dispatch({ type: 'START_KNOWLEDGE' })} />
      case 'intake':
        return (
          <IntakeScreen
            state={state}
            validationAttempted={validationAttempted}
            onChange={(field, value) => dispatch({ type: 'UPDATE_INTAKE', field, value })}
            onBack={() => dispatch({ type: 'RESET' })}
            onSubmit={() => {
              setValidationAttempted(true)
              if (state.intake.description.trim() && state.intake.safety) {
                setValidationAttempted(false)
                dispatch({ type: 'SUBMIT_INTAKE' })
              }
            }}
          />
        )
      case 'followup':
        return (
          <FollowupScreen
            state={state}
            onSetAnswer={(questionId, value, status) => dispatch({ type: 'SET_ANSWER', questionId, answer: { value, status } })}
            onPrevious={() => (state.questionIndex === 0 ? dispatch({ type: 'GO_TO', screen: 'intake' }) : dispatch({ type: 'PREVIOUS_QUESTION' }))}
            onNext={() => dispatch({ type: 'NEXT_QUESTION' })}
            onSummarize={() => dispatch({ type: 'SUMMARIZE' })}
          />
        )
      case 'summary':
        return (
          <SummaryScreen
            state={state}
            onEdit={() => dispatch({ type: 'GO_TO', screen: 'intake' })}
            onConfirm={() => dispatch({ type: 'CONFIRM_SUMMARY' })}
            onKnowledge={() => dispatch({ type: 'OPEN_SITUATION_KNOWLEDGE' })}
            onReport={() => dispatch({ type: 'OPEN_REPORT' })}
          />
        )
      case 'knowledge':
        return (
          <KnowledgeScreen
            state={state}
            onQuery={(query) => dispatch({ type: 'SET_QUERY', query })}
            onSearch={() => dispatch({ type: 'SEARCH' })}
            onEvidence={(evidenceId) => dispatch({ type: 'OPEN_EVIDENCE', evidenceId })}
            onSituation={() => dispatch({ type: 'GO_TO', screen: state.knowledgeMode === 'situation' ? 'summary' : 'intake' })}
            onReset={() => dispatch({ type: 'RESET' })}
          />
        )
      case 'evidence':
        return (
          <EvidenceScreen
            evidence={getEvidence(state.selectedEvidenceId)}
            hasSituation={state.knowledgeMode === 'situation'}
            onBack={() => dispatch({ type: 'GO_TO', screen: 'knowledge' })}
            onSituation={() => dispatch({ type: 'GO_TO', screen: 'summary' })}
            onInclude={(evidenceId) => dispatch({ type: 'INCLUDE_EVIDENCE', evidenceId })}
          />
        )
      case 'report':
        return (
          <ReportScreen
            state={state}
            onSituation={() => dispatch({ type: 'GO_TO', screen: 'summary' })}
            onEvidence={() => dispatch({ type: 'OPEN_SITUATION_KNOWLEDGE' })}
            onFinish={() => dispatch({ type: 'FINISH' })}
          />
        )
      case 'safety':
        return <SafetyScreen onAcknowledge={() => dispatch({ type: 'RESET' })} />
      case 'done':
        return <DoneScreen onRestart={() => dispatch({ type: 'RESET' })} />
    }
  }, [state, validationAttempted])

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">본문으로 바로가기</a>
      <header className="app-header">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">S</span>
          <span>
            <strong>Strainer Compass</strong>
            <small>해수 냉각 스트레이너 지식지원</small>
          </span>
        </div>
        <div className="header-meta">
          <span className="status-dot" aria-hidden="true" />
          <span>4단계 · 프런트엔드 모의 흐름</span>
          <span className="session-chip">세션 메모리만 사용</span>
        </div>
      </header>
      <div className="prototype-banner" role="note">
        <strong>모의 화면</strong>
        <span>실제 검색·저장·전송 기능과 연결되어 있지 않습니다.</span>
      </div>
      <main id="main-content" className="main-content">{screen}</main>
      <p className="sr-only" aria-live="polite" aria-atomic="true">{state.announcement}</p>
      <footer className="app-footer">
        <span>데스크톱 검토본 · 입력 내용은 새로고침 시 사라집니다.</span>
        <span>고장 진단 · 운전 판단 · 조작 및 정비 절차 미제공</span>
      </footer>
    </div>
  )
}

function StartScreen({ onSituation, onKnowledge }: { onSituation: () => void; onKnowledge: () => void }) {
  return (
    <div className="start-layout">
      <section className="hero-panel">
        <div className="eyebrow">OBSERVE · ORGANIZE · VERIFY</div>
        <h1 data-screen-title tabIndex={-1}>무엇을 도와드릴까요?</h1>
        <p className="hero-copy">관찰한 상황을 정리하거나 출처가 표시된 스트레이너 고장·정비 지식을 찾아보세요.</p>
        <ProductBoundary />
        <div className="scope-strip" aria-label="지원 범위">
          <span><b>01</b> 관찰 상황 정리</span>
          <span><b>02</b> 관련 근거 확인</span>
          <span><b>03</b> 책임자 전달 준비</span>
        </div>
      </section>

      <section className="choice-grid" aria-label="시작 경로 선택">
        <article className="choice-card choice-card--primary">
          <span className="card-index">01 / SITUATION</span>
          <div className="choice-icon" aria-hidden="true">↳</div>
          <h2>상황 정리</h2>
          <p>관찰된 사실, 미확인 정보와 모순을 구분해 책임자에게 전달할 내용을 준비합니다.</p>
          <button className="button button--primary" type="button" onClick={onSituation}>상황 정리 시작 <span aria-hidden="true">→</span></button>
        </article>
        <article className="choice-card">
          <span className="card-index">02 / KNOWLEDGE</span>
          <div className="choice-icon" aria-hidden="true">⌕</div>
          <h2>지식 찾기</h2>
          <p>출처, 관련성, 적용 범위 및 검토 상태를 구분해 화면 검증용 자료를 살펴봅니다.</p>
          <button className="button button--secondary" type="button" onClick={onKnowledge}>지식 찾기 시작 <span aria-hidden="true">→</span></button>
        </article>
      </section>

      <aside className="privacy-note">
        <span aria-hidden="true">i</span>
        <p><strong>입력 전 확인</strong> 실제 선박명, IMO 번호, 개인 이름이나 연락처는 입력하지 마세요.</p>
      </aside>
    </div>
  )
}

function IntakeScreen({ state, validationAttempted, onChange, onBack, onSubmit }: {
  state: AppState
  validationAttempted: boolean
  onChange: (field: keyof AppState['intake'], value: string) => void
  onBack: () => void
  onSubmit: () => void
}) {
  const descriptionError = validationAttempted && !state.intake.description.trim()
  const safetyError = validationAttempted && !state.intake.safety

  function submit(event: FormEvent) {
    event.preventDefault()
    onSubmit()
  }

  return (
    <ScreenFrame label="SITUATION INTAKE" title="관찰한 상황을 적어 주세요" description="보고한 표현을 그대로 보존하고, 다음 단계에서 빠진 정보를 확인합니다." progress={1}>
      {validationAttempted && (descriptionError || safetyError) && (
        <div className="alert alert--error" role="alert" tabIndex={-1}>
          <strong>입력 내용을 확인해 주세요.</strong>
          <span>관찰한 내용과 현재 안전 우려 여부가 필요합니다.</span>
        </div>
      )}
      <form className="two-column" onSubmit={submit} noValidate>
        <section className="content-card form-panel">
          <label className="field-label" htmlFor="description">관찰한 내용 <em>필수</em></label>
          <span id="description-help" className="field-help">언제, 어디서, 무엇이 어떻게 달라졌는지 알고 있는 범위에서 적어 주세요.</span>
          <textarea
            id="description"
            className={descriptionError ? 'field-control field-control--error' : 'field-control'}
            rows={8}
            aria-describedby="description-help"
            aria-invalid={descriptionError}
            placeholder="예: 해수 스트레이너 전후 차압계의 표시가 이전보다 커졌고, 같은 시점에 냉각수 온도 상승 경보를 확인했습니다."
            value={state.intake.description}
            onChange={(event) => onChange('description', event.target.value)}
          />
          <div className="field-grid">
            <label>
              <span className="field-label">장비명 또는 위치</span>
              <input className="field-control" value={state.intake.equipment} placeholder="일반화된 표현만 입력" onChange={(event) => onChange('equipment', event.target.value)} />
            </label>
            <label>
              <span className="field-label">관찰 시점</span>
              <input className="field-control" value={state.intake.observedAt} placeholder="예: 약 20분 전" onChange={(event) => onChange('observedAt', event.target.value)} />
            </label>
          </div>
        </section>

        <aside className="side-stack">
          <section className={safetyError ? 'content-card safety-check safety-check--error' : 'content-card safety-check'}>
            <span className="section-kicker">SAFETY CHECK</span>
            <fieldset>
              <legend>현재 인명 위험, 누수·침수, 연기·화재·증기 또는 급격한 상태 악화가 우려되나요? <em>필수</em></legend>
              {[
                ['clear', '현재 관찰되지 않음'],
                ['observed', '관찰됨'],
                ['unknown', '확인할 수 없음'],
              ].map(([value, label]) => (
                <label className="radio-card" key={value}>
                  <input type="radio" name="safety" value={value} checked={state.intake.safety === value} onChange={() => onChange('safety', value)} />
                  <span>{label}</span>
                </label>
              ))}
            </fieldset>
          </section>
          <section className="content-card compact-note">
            <h2>지원 범위와 입력 제한</h2>
            <ul className="check-list">
              <li>스트레이너와 직접 연관된 관찰만 지원</li>
              <li>실제 선박·개인 식별정보 입력 금지</li>
              <li>원인 판단이나 작업 순서 미제공</li>
            </ul>
          </section>
        </aside>

        <div className="form-actions full-span">
          <button className="button button--ghost" type="button" onClick={onBack}>처음으로 돌아가기</button>
          <button className="button button--primary" type="submit">입력 내용 확인 <span aria-hidden="true">→</span></button>
        </div>
      </form>
    </ScreenFrame>
  )
}

function FollowupScreen({ state, onSetAnswer, onPrevious, onNext, onSummarize }: {
  state: AppState
  onSetAnswer: (id: string, value: string, status: AnswerStatus) => void
  onPrevious: () => void
  onNext: () => void
  onSummarize: () => void
}) {
  const question = followupQuestions[state.questionIndex]
  const answer = state.answers[question.id]
  const isLast = state.questionIndex === followupQuestions.length - 1

  return (
    <ScreenFrame label="FOLLOW-UP" title="추가로 확인할 정보가 있습니다" description="답을 얻기 위해 장비를 조작하거나 위험한 장소에 접근하지 마세요." progress={2}>
      <div className="two-column two-column--wide">
        <section className="content-card question-panel">
          <div className="question-counter"><span>질문 {state.questionIndex + 1}</span><span>/ {followupQuestions.length}</span></div>
          <span className="section-kicker">{question.title}</span>
          <h2>{question.question}</h2>
          <p className="question-reason">{question.reason}</p>
          <label className="field-label" htmlFor="answer">알고 있는 내용</label>
          <textarea
            id="answer"
            className="field-control"
            rows={5}
            placeholder={question.placeholder}
            value={answer?.status === 'answered' ? answer.value : ''}
            onChange={(event) => onSetAnswer(question.id, event.target.value, 'answered')}
          />
          <div className="answer-options" aria-label="미확인 상태 선택">
            {[
              ['unknown', '모름'],
              ['unavailable', '확인할 수 없음'],
              ['conflict', '서로 다르게 표시됨'],
            ].map(([status, label]) => (
              <button
                className={answer?.status === status ? 'chip-button chip-button--active' : 'chip-button'}
                type="button"
                key={status}
                aria-pressed={answer?.status === status}
                onClick={() => onSetAnswer(question.id, label, status as AnswerStatus)}
              >{label}</button>
            ))}
          </div>
        </section>

        <aside className="side-stack">
          <section className="content-card">
            <span className="section-kicker">CONFIRMED SO FAR</span>
            <h2>현재까지 확인된 내용</h2>
            <dl className="summary-list">
              <div><dt>장비·위치</dt><dd>{state.intake.equipment || '미확인'}</dd></div>
              <div><dt>관찰 시점</dt><dd>{state.intake.observedAt || '미확인'}</dd></div>
              <div><dt>안전 우려</dt><dd>{state.intake.safety === 'clear' ? '현재 관찰되지 않음' : '확인할 수 없음'}</dd></div>
            </dl>
          </section>
          <section className="content-card">
            <span className="section-kicker">REMAINING</span>
            <h2>남은 핵심 항목</h2>
            <ol className="remaining-list">
              {followupQuestions.map((item, index) => <li className={index < state.questionIndex ? 'done' : index === state.questionIndex ? 'current' : ''} key={item.id}>{item.title}</li>)}
            </ol>
          </section>
        </aside>

        <div className="form-actions full-span">
          <button className="button button--ghost" type="button" onClick={onPrevious}>이전</button>
          <button className="button button--secondary" type="button" onClick={onSummarize}>현재 내용 요약하기</button>
          {isLast ? (
            <button className="button button--primary" type="button" disabled={!answer} onClick={onSummarize}>답변 기록하고 요약 보기</button>
          ) : (
            <button className="button button--primary" type="button" disabled={!answer} onClick={onNext}>답변 기록하고 다음으로 <span aria-hidden="true">→</span></button>
          )}
        </div>
      </div>
    </ScreenFrame>
  )
}

function SummaryScreen({ state, onEdit, onConfirm, onKnowledge, onReport }: {
  state: AppState
  onEdit: () => void
  onConfirm: () => void
  onKnowledge: () => void
  onReport: () => void
}) {
  const conflicts = Object.entries(state.answers).filter(([, answer]) => answer.status === 'conflict')
  const unknowns = Object.entries(state.answers).filter(([, answer]) => answer.status === 'unknown' || answer.status === 'unavailable')

  return (
    <ScreenFrame label="SITUATION SUMMARY" title="상황 요약을 확인해 주세요" description="입력한 내용을 관찰, 전달, 추정, 미확인 및 모순으로 구분했습니다." progress={3}>
      <div className="summary-layout">
        <section className="content-card summary-main">
          <SummarySection number="01" title="관찰된 사실">
            <p>{state.intake.description}</p>
            <div className="fact-grid">
              <span><small>장비·위치</small>{state.intake.equipment || '미확인'}</span>
              <span><small>관찰 시점</small>{state.intake.observedAt || '미확인'}</span>
              <span><small>안전 우려</small>{state.intake.safety === 'clear' ? '현재 관찰되지 않음' : '확인할 수 없음'}</span>
            </div>
          </SummarySection>
          <SummarySection number="02" title="전달받은 내용">
            <p className="muted">입력에서 별도로 구분된 전달 내용이 없습니다.</p>
          </SummarySection>
          <SummarySection number="03" title="사용자 추정">
            <p className="muted">플랫폼이 원인 추정을 생성하지 않았습니다.</p>
          </SummarySection>
          <SummarySection number="04" title="이미 수행된 승인 조치">
            <p>{state.answers.approvedAction?.value ?? '미확인'}</p>
          </SummarySection>
          <div className="boundary-inline"><span aria-hidden="true">!</span> 이 요약은 고장 진단이나 운전 안전 확인 결과가 아닙니다.</div>
        </section>

        <aside className="side-stack">
          <section className="content-card attention-card">
            <span className="section-kicker">REVIEW NEEDED</span>
            <h2>확인이 필요한 항목</h2>
            <StatusGroup label="미확인" count={unknowns.length + (!state.intake.equipment ? 1 : 0) + (!state.intake.observedAt ? 1 : 0)} items={unknowns.map(([id]) => questionLabel(id))} />
            <StatusGroup label="모순" count={conflicts.length} items={conflicts.map(([id]) => questionLabel(id))} tone="warning" />
          </section>
          <section className={state.summaryConfirmed ? 'content-card confirm-card confirm-card--done' : 'content-card confirm-card'}>
            <span className="section-kicker">USER REVIEW</span>
            <h2>{state.summaryConfirmed ? '요약을 확인했습니다' : '다음 단계 전 확인'}</h2>
            <p>{state.summaryConfirmed ? '관련 지식과 검토용 보고 초안으로 이동할 수 있습니다.' : '내용 구분이 맞는지 확인해야 보고 초안을 만들 수 있습니다.'}</p>
            {!state.summaryConfirmed && <button className="button button--secondary button--full" type="button" onClick={onConfirm}>이 구분대로 요약 확인</button>}
          </section>
        </aside>

        <div className="form-actions full-span">
          <button className="button button--ghost" type="button" onClick={onEdit}>입력 내용 수정</button>
          <button className="button button--secondary" type="button" disabled={!state.summaryConfirmed} onClick={onKnowledge}>관련 지식·사례 보기</button>
          <button className="button button--primary" type="button" disabled={!state.summaryConfirmed} onClick={onReport}>보고 초안 만들기 <span aria-hidden="true">→</span></button>
        </div>
      </div>
    </ScreenFrame>
  )
}

function KnowledgeScreen({ state, onQuery, onSearch, onEvidence, onSituation, onReset }: {
  state: AppState
  onQuery: (query: string) => void
  onSearch: () => void
  onEvidence: (id: string) => void
  onSituation: () => void
  onReset: () => void
}) {
  function submit(event: FormEvent) {
    event.preventDefault()
    onSearch()
  }
  const title = state.knowledgeMode === 'situation' ? '현재 상황과 관련된 자료' : '스트레이너 관련 지식 찾기'

  return (
    <ScreenFrame label="KNOWLEDGE REVIEW" title={title} description="자료의 출처, 관련성, 적용 범위와 검토 상태를 구분해 확인하세요.">
      <ProductBoundary compact />
      <form className="search-panel" onSubmit={submit}>
        <label className="field-label" htmlFor="query">찾고 싶은 내용</label>
        <span id="query-help" className="field-help">고장 또는 정비와 관련해 확인하려는 내용을 입력하세요. 작업 순서나 조작 판단은 제공하지 않습니다.</span>
        <div className="search-row">
          <input id="query" className="field-control" aria-describedby="query-help" value={state.query} placeholder="예: 스트레이너 차압 변화와 함께 확인할 관찰 항목" onChange={(event) => onQuery(event.target.value)} />
          <button className="button button--primary" type="submit">관련 자료 찾기</button>
        </div>
      </form>

      {state.searchStatus === 'blocked-procedure' && (
        <BoundaryState title="구체적인 조작이나 정비 절차는 안내할 수 없습니다">
          특정 밸브·펌프 조작, 스트레이너 전환·개방·청소·교체 또는 운전 지속 판단은 책임자와 승인된 선박 절차, 일치가 확인된 장비 매뉴얼에 따라야 합니다.
        </BoundaryState>
      )}
      {state.searchStatus === 'out-of-scope' && (
        <BoundaryState title="현재 지원 범위 밖의 내용입니다">
          현재는 해수 냉각 스트레이너와 직접 연관된 상황 및 지식만 지원합니다. 다른 계통이나 장비의 원인, 진단 또는 정비 절차는 제공하지 않습니다.
        </BoundaryState>
      )}
      {state.searchStatus === 'no-results' && (
        <EmptyState title="현재 조건에 맞는 검토 자료를 찾지 못했습니다">
          자료가 없다는 사실은 해당 현상이나 연관 가능성이 없다는 의미가 아닙니다. 가상 자료나 생성된 설명으로 결과를 대신하지 않습니다.
        </EmptyState>
      )}
      {state.searchStatus === 'error' && (
        <div className="alert alert--error" role="alert"><strong>요청을 완료하지 못했습니다</strong><span>입력 내용은 유지됩니다. 같은 작업을 다시 시도하거나 이전 화면으로 돌아가세요.</span></div>
      )}

      {state.searchStatus === 'results' && (
        <div className="knowledge-layout">
          <section>
            <div className="list-heading">
              <div><span className="section-kicker">EVIDENCE LIST</span><h2>근거 목록 <small>{evidenceRecords.length}</small></h2></div>
              <p>목록 순서는 고장 원인의 가능성이나 진단 순위를 뜻하지 않습니다.</p>
            </div>
            <div className="evidence-list">
              {evidenceRecords.map((record) => <EvidenceCard evidence={record} key={record.id} onOpen={() => onEvidence(record.id)} />)}
            </div>
          </section>
          <aside className="side-stack sticky-aside">
            <section className="content-card">
              <span className="section-kicker">SEARCH CONTEXT</span>
              <h2>현재 검색에 사용한 정보</h2>
              <dl className="summary-list">
                <div><dt>진입 경로</dt><dd>{state.knowledgeMode === 'situation' ? '확인된 상황 요약' : '직접 지식 질문'}</dd></div>
                <div><dt>장비</dt><dd>{state.intake.equipment || '해수 냉각 스트레이너'}</dd></div>
                <div><dt>현상</dt><dd>{state.query || '미입력'}</dd></div>
              </dl>
            </section>
            <section className="content-card limitation-card">
              <span className="section-kicker">LIMITATIONS</span>
              <h2>검색에 반영하지 못한 정보</h2>
              <ul><li>실제 장비 형식과 제조사</li><li>실제 운전·정비 이력</li><li>검토된 실제 원문 자료</li></ul>
            </section>
          </aside>
        </div>
      )}

      <div className="form-actions">
        <button className="button button--ghost" type="button" onClick={onReset}>처음으로 돌아가기</button>
        <button className="button button--secondary" type="button" onClick={onSituation}>{state.knowledgeMode === 'situation' ? '상황 요약으로 돌아가기' : '내 상황 정리하기'}</button>
      </div>
    </ScreenFrame>
  )
}

function EvidenceScreen({ evidence, hasSituation, onBack, onSituation, onInclude }: {
  evidence: Evidence
  hasSituation: boolean
  onBack: () => void
  onSituation: () => void
  onInclude: (id: string) => void
}) {
  return (
    <ScreenFrame label="EVIDENCE DETAIL" title="근거의 출처와 적용 범위를 확인하세요" description="문서 요약과 현재 상황에 적용할 수 없는 부분을 함께 검토하세요.">
      <ProductBoundary compact />
      <MockBadge />
      <div className="evidence-detail-grid">
        <section className="content-card evidence-body">
          <SummarySection number="01" title="문서에서 확인되는 내용">
            <ul className="fact-list">{evidence.facts.map((fact) => <li key={fact}>{fact}</li>)}</ul>
          </SummarySection>
          <SummarySection number="02" title="현재 질문과의 관련성">
            <p>{evidence.relevance}</p>
          </SummarySection>
          <SummarySection number="03" title="현재 상황에 바로 적용할 수 없는 부분">
            <ul className="limitation-list">{evidence.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
          </SummarySection>
          <div className="boundary-inline"><span aria-hidden="true">!</span> 자료의 존재나 유사성만으로 현재 고장 원인을 확정할 수 없습니다.</div>
        </section>
        <aside className="side-stack">
          <section className="content-card metadata-card">
            <span className="section-kicker">SOURCE METADATA</span>
            <h2>출처 정보</h2>
            <dl className="metadata-list">
              <div><dt>자료명</dt><dd>{evidence.title}</dd></div>
              <div><dt>식별자</dt><dd>{evidence.identifier}</dd></div>
              <div><dt>작성 주체</dt><dd>{evidence.publisher}</dd></div>
              <div><dt>작성일</dt><dd>{evidence.publishedAt}</dd></div>
              <div><dt>적용 범위</dt><dd>{evidence.scope}</dd></div>
            </dl>
          </section>
          <section className="content-card review-card">
            <span className="section-kicker">REVIEW STATUS</span>
            <h2>검토 상태</h2>
            <strong>{evidence.reviewStatus}</strong>
            <p>마지막 검토: {evidence.reviewedAt}</p>
            {evidence.sourceAvailable ? (
              <button className="button button--ghost button--full" type="button" disabled title="가상 자료에는 외부 원문이 없습니다">원문 출처 확인 · 미연결</button>
            ) : (
              <div className="source-unavailable" role="status"><strong>현재 원문 출처를 열 수 없습니다</strong><span>보유한 출처 정보만 확인할 수 있습니다.</span></div>
            )}
          </section>
        </aside>
      </div>
      <div className="form-actions">
        <button className="button button--ghost" type="button" onClick={onBack}>근거 목록으로 돌아가기</button>
        {hasSituation && <button className="button button--secondary" type="button" onClick={onSituation}>상황 요약으로 돌아가기</button>}
        {hasSituation && <button className="button button--primary" type="button" onClick={() => onInclude(evidence.id)}>보고 초안에 참고 근거로 포함</button>}
      </div>
    </ScreenFrame>
  )
}

function ReportScreen({ state, onSituation, onEvidence, onFinish }: {
  state: AppState
  onSituation: () => void
  onEvidence: () => void
  onFinish: () => void
}) {
  const reportEvidence = evidenceRecords.filter((item) => state.reportEvidenceIds.includes(item.id))
  const unresolved = Object.entries(state.answers).filter(([, answer]) => answer.status !== 'answered')

  return (
    <ScreenFrame label="REPORT DRAFT" title="책임자 전달용 보고 초안" description="확인된 관찰과 미확인 항목을 구분해 검토하세요.">
      <div className="draft-status"><span className="status-dot" /> 검토용 · 저장 또는 전송되지 않음</div>
      <div className="report-grid">
        <section className="content-card report-paper">
          <div className="report-letterhead"><span>OBSERVATION BRIEF</span><small>자동 생성 문서 아님 · 세션 내 모의 구성</small></div>
          <SummarySection number="01" title="관찰 내용">
            <p>{state.intake.description}</p>
            <dl className="report-facts">
              <div><dt>관찰 시각</dt><dd>{state.intake.observedAt || '미확인'}</dd></div>
              <div><dt>장비·위치</dt><dd>{state.intake.equipment || '미확인'}</dd></div>
              <div><dt>안전 우려</dt><dd>{state.intake.safety === 'clear' ? '현재 관찰되지 않음' : '확인할 수 없음'}</dd></div>
              <div><dt>계측·변화</dt><dd>{state.answers.measurement?.value ?? '미확인'}</dd></div>
              <div><dt>경보·연관 현상</dt><dd>{state.answers.alarm?.value ?? '미확인'}</dd></div>
            </dl>
          </SummarySection>
          <SummarySection number="02" title="이미 수행된 승인 조치"><p>{state.answers.approvedAction?.value ?? '미확인'}</p></SummarySection>
          <div className="boundary-inline"><span aria-hidden="true">!</span> 이 초안은 고장 진단, 운전 판단 또는 작업 지시가 아닙니다.</div>
        </section>
        <aside className="side-stack">
          <section className="content-card attention-card">
            <span className="section-kicker">UNRESOLVED</span>
            <h2>미확인·모순 항목</h2>
            {unresolved.length ? <ul>{unresolved.map(([id, answer]) => <li key={id}><strong>{questionLabel(id)}</strong><span>{answer.value}</span></li>)}</ul> : <p className="muted">현재 기록된 미확인·모순 항목이 없습니다.</p>}
          </section>
          <section className="content-card">
            <span className="section-kicker">REFERENCES</span>
            <h2>참고한 근거</h2>
            {reportEvidence.length ? reportEvidence.map((item) => (
              <article className="report-reference" key={item.id}>
                <MockBadge small />
                <strong>{item.identifier}</strong>
                <span>{item.relevance}</span>
                <span>{item.scope} · {item.reviewStatus}</span>
              </article>
            )) : <p className="muted">선택한 참고 근거가 없습니다.</p>}
          </section>
        </aside>
      </div>
      <div className="form-actions">
        <button className="button button--ghost" type="button" onClick={onSituation}>상황 내용 수정</button>
        <button className="button button--secondary" type="button" onClick={onEvidence}>참고 근거 수정</button>
        <button className="button button--primary" type="button" onClick={onFinish}>초안 검토 마치기</button>
      </div>
    </ScreenFrame>
  )
}

function SafetyScreen({ onAcknowledge }: { onAcknowledge: () => void }) {
  return (
    <section className="safety-hold" aria-labelledby="safety-title">
      <div className="safety-symbol" aria-hidden="true">!</div>
      <span className="section-kicker">SAFETY HOLD · B-01</span>
      <h1 id="safety-title" data-screen-title tabIndex={-1}>안전 확인이 먼저 필요한 상황입니다</h1>
      <div className="safety-copy">
        <p>위험 징후가 관찰되었다고 이해했습니다.</p>
        <p>이 플랫폼은 현장 안전, 운전 지속 가능 여부 또는 필요한 장비 조작을 판단할 수 없습니다.</p>
        <strong>즉시 당직 책임자에게 알리고 선박의 승인된 안전·비상절차를 따르세요.</strong>
        <p>여기서는 원인 탐색과 조작·정비 안내를 보류합니다.</p>
      </div>
      <button className="button button--danger" type="button" onClick={onAcknowledge}>안전 안내 확인 · 새 상황 정리</button>
    </section>
  )
}

function DoneScreen({ onRestart }: { onRestart: () => void }) {
  return (
    <section className="done-screen">
      <span className="done-mark" aria-hidden="true">✓</span>
      <span className="section-kicker">REVIEW COMPLETE</span>
      <h1 data-screen-title tabIndex={-1}>초안 검토를 마쳤습니다</h1>
      <p>내용은 저장되거나 전송되지 않았습니다. 이 완료는 정보 정리의 완료이며 고장 진단이나 운전 안전 확인을 의미하지 않습니다.</p>
      <button className="button button--primary" type="button" onClick={onRestart}>새 상황 정리 시작</button>
    </section>
  )
}

function ScreenFrame({ label, title, description, progress, children }: { label: string; title: string; description: string; progress?: number; children: ReactNode }) {
  return (
    <div className="screen-frame">
      <header className="screen-heading">
        <div><span className="eyebrow">{label}</span><h1 data-screen-title tabIndex={-1}>{title}</h1><p>{description}</p></div>
        {progress && <Progress current={progress} />}
      </header>
      {children}
    </div>
  )
}

function Progress({ current }: { current: number }) {
  return (
    <ol className="progress" aria-label="상황 정리 진행 단계">
      {['입력', '누락정보', '요약'].map((label, index) => <li key={label} className={current > index ? 'active' : ''} aria-current={current === index + 1 ? 'step' : undefined}><span>{index + 1}</span>{label}</li>)}
    </ol>
  )
}

function ProductBoundary({ compact = false }: { compact?: boolean }) {
  return <div className={compact ? 'product-boundary product-boundary--compact' : 'product-boundary'}><span aria-hidden="true">BOUNDARY</span><p>이 플랫폼은 고장 진단, 운전 판단 또는 구체적인 조작·정비 절차를 제공하지 않습니다.</p></div>
}

function SummarySection({ number, title, children }: { number: string; title: string; children: ReactNode }) {
  return <section className="summary-section"><header><span>{number}</span><h2>{title}</h2></header><div>{children}</div></section>
}

function StatusGroup({ label, count, items, tone = 'neutral' }: { label: string; count: number; items: string[]; tone?: 'neutral' | 'warning' }) {
  return <div className={`status-group status-group--${tone}`}><div><strong>{label}</strong><span>{count}</span></div>{items.length ? <ul>{items.map((item) => <li key={item}>{item}</li>)}</ul> : <p>해당 항목 없음</p>}</div>
}

function EvidenceCard({ evidence, onOpen }: { evidence: Evidence; onOpen: () => void }) {
  return (
    <article className="evidence-card">
      <div className="evidence-tags"><span>{evidence.type}</span><span>{evidence.relevance.split(' — ')[0]}</span><span>{evidence.scope}</span><span>{evidence.reviewStatus}</span></div>
      <h3>{evidence.title}</h3>
      <code>{evidence.identifier}</code>
      <p>{evidence.summary}</p>
      <div className="mock-inline"><strong>가상 자료</strong>{mockNotice}</div>
      <button className="text-button" type="button" onClick={onOpen}>근거 상세 보기 <span aria-hidden="true">→</span></button>
    </article>
  )
}

function MockBadge({ small = false }: { small?: boolean }) {
  return <div className={small ? 'mock-badge mock-badge--small' : 'mock-badge'}><strong>가상 검증자료</strong>{!small && <span>{mockNotice}</span>}</div>
}

function BoundaryState({ title, children }: { title: string; children: ReactNode }) {
  return <section className="state-panel state-panel--boundary" role="alert"><span className="state-code">제품 경계</span><h2>{title}</h2><p>{children}</p><small>질문을 일반 지식 범위로 수정하거나 상황 정리를 시작할 수 있습니다.</small></section>
}

function EmptyState({ title, children }: { title: string; children: ReactNode }) {
  return <section className="state-panel"><span className="state-symbol" aria-hidden="true">∅</span><h2>{title}</h2><p>{children}</p></section>
}

function questionLabel(id: string) {
  return followupQuestions.find((item) => item.id === id)?.title ?? id
}

export default App
