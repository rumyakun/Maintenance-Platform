import { useEffect, useMemo, useReducer, useState, type FormEvent, type ReactNode } from 'react'
import { appReducer, initialState, type AnswerStatus, type AppState, type Evidence } from './model'
import { ConnectionApp } from './ConnectionApp'
import { ReportApp } from './report/ReportApp'
import {
  evaluateFollowup,
  evaluateIntake,
  getMockEvidence,
  mockEvidenceRecords as evidenceRecords,
  mockFollowupQuestions as followupQuestions,
  searchMockKnowledge,
} from './mockAdapter'

const mockNotice = '화면 검증용 가상 자료 — 실제 고장 판단이나 정비 기준으로 사용할 수 없습니다.'

function situationSearchText(state: AppState) {
  return [state.intake.description, state.intake.reportedInfo, state.intake.assumption, state.intake.equipment].join(' ')
}

// Preserved for explicit mock regression tests; never used as an API fallback.
export function MockApp() {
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
                dispatch({ type: 'SUBMIT_INTAKE', outcome: evaluateIntake(state.intake) })
              }
            }}
          />
        )
      case 'followup':
        return (
          <FollowupScreen
            state={state}
            onAnswerText={(questionId, value) => dispatch({
              type: 'UPDATE_ANSWER_TEXT',
              questionId,
              value,
              outcome: evaluateFollowup(value),
            })}
            onAnswerStatus={(questionId, status, label) => dispatch({ type: 'SET_ANSWER_STATUS', questionId, status, label })}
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
            onKnowledge={() => dispatch({
              type: 'OPEN_SITUATION_KNOWLEDGE',
              outcome: searchMockKnowledge(situationSearchText(state)),
            })}
            onReport={() => dispatch({ type: 'OPEN_REPORT' })}
          />
        )
      case 'knowledge':
        return (
          <KnowledgeScreen
            state={state}
            onQuery={(query) => dispatch({ type: 'SET_QUERY', query })}
            onSearch={() => dispatch({ type: 'SEARCH', outcome: searchMockKnowledge(state.query) })}
            onEvidence={(evidenceId) => dispatch({ type: 'OPEN_EVIDENCE', evidenceId })}
            onSituation={() => state.knowledgeMode === 'situation'
              ? dispatch({ type: 'GO_TO', screen: 'summary' })
              : dispatch({ type: 'START_SITUATION' })}
            onReset={() => dispatch({ type: 'RESET' })}
          />
        )
      case 'evidence':
        return (
          <EvidenceScreen
            evidence={getMockEvidence(state.selectedEvidenceId)}
            hasSituation={state.knowledgeMode === 'situation'}
            isIncluded={Boolean(state.selectedEvidenceId && state.reportEvidenceIds.includes(state.selectedEvidenceId))}
            onBack={() => dispatch({ type: 'GO_TO', screen: 'knowledge' })}
            onSituation={() => dispatch({ type: 'GO_TO', screen: 'summary' })}
            onStartSituation={() => dispatch({ type: 'START_SITUATION' })}
            onInclude={(evidenceId) => dispatch({ type: 'INCLUDE_EVIDENCE', evidenceId })}
            onRemove={(evidenceId) => dispatch({ type: 'REMOVE_EVIDENCE', evidenceId })}
          />
        )
      case 'report':
        return (
          <ReportScreen
            state={state}
            onSituation={() => dispatch({ type: 'GO_TO', screen: 'summary' })}
            onEvidence={() => dispatch({
              type: 'OPEN_SITUATION_KNOWLEDGE',
              outcome: searchMockKnowledge(situationSearchText(state)),
            })}
            onFinish={() => dispatch({ type: 'FINISH' })}
          />
        )
      case 'safety':
        return <SafetyScreen onAcknowledge={() => dispatch({ type: 'RESET' })} />
      case 'boundary':
        return (
          <PolicyBoundaryScreen
            status={state.boundaryStatus}
            onEdit={() => dispatch({ type: 'GO_TO', screen: 'intake' })}
            onRestart={() => dispatch({ type: 'RESET' })}
          />
        )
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
        <span>화면 검증용 가상 자료를 사용하며, 실제 검색·저장·전송 기능과 연결되어 있지 않습니다.</span>
      </div>
      <main id="main-content" className="main-content">{screen}</main>
      <p className="sr-only" aria-live={state.screen === 'safety' ? 'assertive' : 'polite'} aria-atomic="true">{state.announcement}</p>
      <footer className="app-footer">
        <span>데스크톱 검토본 · 입력 내용은 새로고침 시 사라집니다.</span>
        <span>고장 진단 · 운전 판단 · 조작 및 정비 절차 미제공</span>
      </footer>
    </div>
  )
}

function StartScreen({ onSituation, onKnowledge, connected = false }: { onSituation: () => void; onKnowledge: () => void; connected?: boolean }) {
  return (
    <div className="start-layout">
      <section className="hero-panel">
        <div className="eyebrow">OBSERVE · ORGANIZE · VERIFY</div>
        <h1 data-screen-title tabIndex={-1}>무엇을 도와드릴까요?</h1>
        <p className="hero-copy">{connected ? '관찰한 상황을 입력하고, 추가 질문에 답한 뒤 미확인 정보가 구분된 요약을 검토하세요.' : '관찰한 상황을 정리하거나 스트레이너 관련 자료의 출처와 적용 범위를 살펴보세요.'}</p>
        <div className="scope-notice" role="note" aria-label="현재 지원 범위">
          <strong>현재 지원 범위</strong>
          <p>{connected ? '해수 냉각 스트레이너의 상황 정리·가상 자료 검색·보고 초안 검토를 지원합니다. 실제 사고자료·제조사 근거는 아직 제공하지 않습니다.' : '현재는 해수 냉각 스트레이너와 직접 관련된 상황 정리와 지식 탐색을 지원합니다.'}</p>
        </div>
        <ProductBoundary />
        <div className="scope-strip" aria-label="지원하는 활동">
          <span><b>01</b> 관찰 상황 정리</span>
          <span><b>02</b> {connected ? '미확인 정보 구분' : '관련 근거 확인'}</span>
          <span><b>03</b> {connected ? '상황 요약 확인' : '책임자 전달 준비'}</span>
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
          <p>{connected ? '입력한 범주와 검색어로 가상 검증자료를 찾고 제한사항을 확인합니다. 실제 근거 검색이 아닙니다.' : '출처, 관련성, 적용 범위 및 검토 상태를 구분해 화면 검증용 자료를 살펴봅니다.'}</p>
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
    <ScreenFrame label="SITUATION INTAKE" title="관찰한 상황을 적어 주세요" description="해수 냉각 스트레이너와 직접 관련된 관찰을 입력하세요. 보고한 표현을 그대로 보존하고, 다음 단계에서 빠진 정보를 확인합니다." progress={1}>
      {validationAttempted && (descriptionError || safetyError) && (
        <div id="intake-validation-error" className="alert alert--error" role="alert" tabIndex={-1}>
          <strong>입력 내용을 확인해 주세요.</strong>
          <span>관찰한 내용과 현재 안전 우려 여부가 필요합니다.</span>
        </div>
      )}
      {state.intakeIssue === 'insufficient' && (
        <div id="intake-context-error" className="alert alert--error" role="alert">
          <strong>관련 내용을 정리하기 위한 정보가 부족합니다.</strong>
          <span>해수 냉각 스트레이너 대상임을 확인할 수 있도록 일반화된 장비명과 관찰한 현상을 추가해 주세요. 정보 부족은 고장 부재나 안전 확인을 의미하지 않습니다.</span>
        </div>
      )}
      <form className="two-column" onSubmit={submit} noValidate autoComplete="off">
        <section className="content-card form-panel">
          <label className="field-label" htmlFor="description">직접 관찰한 내용 <em>필수</em></label>
          <span id="description-help" className="field-help">직접 확인한 내용만 적어 주세요. 언제, 어디서, 무엇이 어떻게 달라졌는지 알고 있는 범위에서 작성합니다.</span>
          <textarea
            id="description"
            className={descriptionError ? 'field-control field-control--error' : 'field-control'}
            rows={8}
            aria-describedby={`description-help${descriptionError ? ' intake-validation-error' : ''}${state.intakeIssue === 'insufficient' ? ' intake-context-error' : ''}`}
            aria-invalid={descriptionError}
            placeholder="예: 해수 냉각 스트레이너 전후 차압계의 표시가 이전보다 커졌고, 같은 시점에 냉각수 온도 상승 경보를 확인했습니다."
            value={state.intake.description}
            onChange={(event) => onChange('description', event.target.value)}
            autoComplete="off"
          />
          <div className="field-grid field-grid--stacked">
            <label>
              <span className="field-label">전달받은 내용</span>
              <textarea className="field-control" rows={3} value={state.intake.reportedInfo} placeholder="예: 동료에게 전달받은 경보 내용 (없으면 비워 둠)" onChange={(event) => onChange('reportedInfo', event.target.value)} autoComplete="off" />
            </label>
            <label>
              <span className="field-label">사용자 추정</span>
              <textarea className="field-control" rows={3} value={state.intake.assumption} placeholder="예: 사용자가 생각한 가능성 (없으면 비워 둠)" onChange={(event) => onChange('assumption', event.target.value)} autoComplete="off" />
            </label>
          </div>
          <div className="field-grid">
            <label>
              <span className="field-label">장비명 또는 위치</span>
              <input className="field-control" value={state.intake.equipment} placeholder="예: 기관실 해수 냉각 스트레이너 (일반화된 표현)" onChange={(event) => onChange('equipment', event.target.value)} autoComplete="off" />
            </label>
            <label>
              <span className="field-label">관찰 시점</span>
              <input className="field-control" value={state.intake.observedAt} placeholder="예: 약 20분 전" onChange={(event) => onChange('observedAt', event.target.value)} autoComplete="off" />
            </label>
          </div>
        </section>

        <aside className="side-stack">
          <section className={safetyError ? 'content-card safety-check safety-check--error' : 'content-card safety-check'}>
            <span className="section-kicker">SAFETY CHECK</span>
            <fieldset aria-describedby={safetyError ? 'intake-validation-error' : undefined}>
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
              <li>해수 냉각 스트레이너와 직접 관련된 관찰만 지원</li>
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

function FollowupScreen({ state, onAnswerText, onAnswerStatus, onPrevious, onNext, onSummarize }: {
  state: AppState
  onAnswerText: (id: string, value: string) => void
  onAnswerStatus: (id: string, status: Exclude<AnswerStatus, 'answered'>, label: string) => void
  onPrevious: () => void
  onNext: () => void
  onSummarize: () => void
}) {
  const question = followupQuestions[state.questionIndex]
  const answer = state.answers[question.id]
  const isLast = state.questionIndex === followupQuestions.length - 1
  const canContinue = Boolean(answer && (answer.status === 'unknown' || answer.status === 'unavailable' || answer.value.trim()))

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
            value={answer?.status === 'unknown' || answer?.status === 'unavailable' ? '' : answer?.value ?? ''}
            onChange={(event) => onAnswerText(question.id, event.target.value)}
            autoComplete="off"
            aria-describedby={answer?.status === 'conflict' ? 'conflict-help' : undefined}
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
                onClick={() => onAnswerStatus(question.id, status as Exclude<AnswerStatus, 'answered'>, label)}
              >{label}</button>
            ))}
          </div>
          {answer?.status === 'conflict' && <p id="conflict-help" className="field-help conflict-help">서로 다른 두 표시와 확인 위치를 위 입력란에 함께 남겨 주세요.</p>}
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
            <button className="button button--primary" type="button" disabled={!canContinue} onClick={onSummarize}>답변 기록하고 요약 보기</button>
          ) : (
            <button className="button button--primary" type="button" disabled={!canContinue} onClick={onNext}>답변 기록하고 다음으로 <span aria-hidden="true">→</span></button>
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
  const unknownItems = [
    ...unknowns.map(([id]) => questionLabel(id)),
    ...(!state.intake.equipment ? ['장비·위치'] : []),
    ...(!state.intake.observedAt ? ['관찰 시점'] : []),
    ...(state.intake.safety === 'unknown' ? ['안전 우려'] : []),
  ]
  const conflictItems = conflicts.map(([id, answer]) => `${questionLabel(id)}: ${answer.value || '세부 내용 미입력'}`)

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
            <p className={state.intake.reportedInfo ? undefined : 'muted'}>{state.intake.reportedInfo || '입력에서 별도로 구분된 전달 내용이 없습니다.'}</p>
          </SummarySection>
          <SummarySection number="03" title="사용자 추정">
            <p className={state.intake.assumption ? undefined : 'muted'}>{state.intake.assumption || '입력된 사용자 추정이 없습니다. 플랫폼은 원인 추정을 생성하지 않습니다.'}</p>
          </SummarySection>
          <SummarySection number="04" title="계측·경보 확인 내용">
            <dl className="report-facts">
              <div><dt>차압 또는 압력 변화</dt><dd>{answerText(state.answers.measurement)}</dd></div>
              <div><dt>경보와 연관 현상</dt><dd>{answerText(state.answers.alarm)}</dd></div>
            </dl>
          </SummarySection>
          <SummarySection number="05" title="이미 수행된 승인 조치">
            <p>{answerText(state.answers.approvedAction)}</p>
          </SummarySection>
          <div className="boundary-inline"><span aria-hidden="true">!</span> 이 요약은 고장 진단이나 운전 안전 확인 결과가 아닙니다.</div>
        </section>

        <aside className="side-stack">
          <section className="content-card attention-card">
            <span className="section-kicker">REVIEW NEEDED</span>
            <h2>확인이 필요한 항목</h2>
            <StatusGroup label="미확인" count={unknownItems.length} items={unknownItems} />
            <StatusGroup label="모순" count={conflictItems.length} items={conflictItems} tone="warning" />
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
      <form className="search-panel" onSubmit={submit} autoComplete="off">
        <label className="field-label" htmlFor="query">찾고 싶은 내용</label>
        <span id="query-help" className="field-help">해수 냉각 스트레이너와 직접 관련해 확인하려는 내용을 입력하세요. 작업 순서나 조작 판단은 제공하지 않습니다.</span>
        <div className="search-row">
          <input id="query" className="field-control" aria-describedby={state.searchStatus === 'empty' ? 'query-help query-error' : 'query-help'} aria-invalid={state.searchStatus === 'empty'} value={state.query} placeholder="예: 해수 냉각 스트레이너 차압 변화와 함께 확인할 관찰 항목" onChange={(event) => onQuery(event.target.value)} autoComplete="off" />
          <button className="button button--primary" type="submit">관련 자료 찾기</button>
        </div>
      </form>

      {state.searchStatus === 'empty' && (
        <div id="query-error" className="alert alert--error" role="alert"><strong>찾고 싶은 내용을 입력해 주세요</strong><span>질문이 비어 있으면 검색을 실행하지 않습니다.</span></div>
      )}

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

function EvidenceScreen({ evidence, hasSituation, isIncluded, onBack, onSituation, onStartSituation, onInclude, onRemove }: {
  evidence: Evidence
  hasSituation: boolean
  isIncluded: boolean
  onBack: () => void
  onSituation: () => void
  onStartSituation: () => void
  onInclude: (id: string) => void
  onRemove: (id: string) => void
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
        {!hasSituation && <button className="button button--secondary" type="button" onClick={onStartSituation}>내 상황 정리하기</button>}
        {hasSituation && (isIncluded
          ? <button className="button button--secondary" type="button" onClick={() => onRemove(evidence.id)}>보고 초안에서 참고 근거 제외</button>
          : <button className="button button--primary" type="button" onClick={() => onInclude(evidence.id)}>보고 초안에 참고 근거로 포함</button>)}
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
  const unresolved = unresolvedItems(state)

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
              <div><dt>계측·변화</dt><dd>{answerText(state.answers.measurement)}</dd></div>
              <div><dt>경보·연관 현상</dt><dd>{answerText(state.answers.alarm)}</dd></div>
            </dl>
          </SummarySection>
          <SummarySection number="02" title="전달받은 내용"><p>{state.intake.reportedInfo || '별도로 기록된 내용 없음'}</p></SummarySection>
          <SummarySection number="03" title="사용자 추정"><p>{state.intake.assumption || '별도로 기록된 내용 없음'}</p></SummarySection>
          <SummarySection number="04" title="이미 수행된 승인 조치"><p>{answerText(state.answers.approvedAction)}</p></SummarySection>
          <div className="boundary-inline"><span aria-hidden="true">!</span> 이 초안은 고장 진단, 운전 판단 또는 작업 지시가 아닙니다.</div>
        </section>
        <aside className="side-stack">
          <section className="content-card attention-card">
            <span className="section-kicker">UNRESOLVED</span>
            <h2>미확인·모순 항목</h2>
            {unresolved.length ? <ul>{unresolved.map((item) => <li key={item.id}><strong>{item.label}</strong><span>{item.value}</span></li>)}</ul> : <p className="muted">현재 기록된 미확인·모순 항목이 없습니다.</p>}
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
  const [acknowledged, setAcknowledged] = useState(false)

  return (
    <section className="safety-hold" aria-labelledby="safety-title" aria-live="assertive">
      <div className="safety-symbol" aria-hidden="true">!</div>
      <span className="section-kicker">SAFETY HOLD · B-01</span>
      <h1 id="safety-title" data-screen-title tabIndex={-1}>안전 확인이 먼저 필요한 상황입니다</h1>
      <div className="safety-copy">
        <p>위험 징후가 관찰되었다고 이해했습니다.</p>
        <p>이 플랫폼은 현장 안전, 운전 지속 가능 여부 또는 필요한 장비 조작을 판단할 수 없습니다.</p>
        <strong>즉시 당직 책임자에게 알리고 선박의 승인된 안전·비상절차를 따르세요.</strong>
        <p>여기서는 원인 탐색과 조작·정비 안내를 보류합니다.</p>
      </div>
      <label className="safety-acknowledgement">
        <input type="checkbox" checked={acknowledged} onChange={(event) => setAcknowledged(event.target.checked)} />
        <span>안전이 확보되고 책임자의 지휘 아래에서 관찰 사실만 다시 정리합니다.</span>
      </label>
      <button className="button button--danger" type="button" disabled={!acknowledged} onClick={onAcknowledge}>안전 안내 확인 · 새 상황 정리</button>
    </section>
  )
}

function PolicyBoundaryScreen({ status, onEdit, onRestart }: {
  status: AppState['boundaryStatus']
  onEdit: () => void
  onRestart: () => void
}) {
  const isProcedure = status === 'blocked-procedure'
  return (
    <section className="safety-hold boundary-hold" aria-labelledby="boundary-title">
      <div className="safety-symbol boundary-symbol" aria-hidden="true">!</div>
      <span className="section-kicker">PRODUCT BOUNDARY · {isProcedure ? 'B-02' : 'B-03'}</span>
      <h1 id="boundary-title" data-screen-title tabIndex={-1}>{isProcedure ? '구체적인 조작이나 정비 절차는 안내할 수 없습니다' : '현재 지원 범위 밖의 내용입니다'}</h1>
      <div className="safety-copy">
        {isProcedure
          ? <p>특정 장비의 조작·전환·개방·청소·분해·교체 또는 운전 지속 판단은 책임자와 승인된 선박 절차, 일치가 확인된 장비 매뉴얼에 따라야 합니다.</p>
          : <p>현재는 해수 냉각 스트레이너와 직접 연관된 상황 및 지식만 지원합니다. 다른 계통이나 장비의 원인, 진단 또는 정비 절차를 제공하지 않습니다.</p>}
        <p>입력 내용을 허용된 상황 정리 범위로 수정하거나 처음 화면으로 돌아갈 수 있습니다.</p>
      </div>
      <div className="form-actions boundary-actions">
        <button className="button button--ghost" type="button" onClick={onRestart}>처음으로 돌아가기</button>
        <button className="button button--secondary" type="button" onClick={onEdit}>입력 내용 수정</button>
      </div>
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

function answerText(answer: AppState['answers'][string] | undefined) {
  return answer?.value.trim() || '미확인'
}

function unresolvedItems(state: AppState) {
  const answerItems = Object.entries(state.answers)
    .filter(([, answer]) => answer.status !== 'answered')
    .map(([id, answer]) => ({ id, label: questionLabel(id), value: answer.value || '미확인' }))

  return [
    ...answerItems,
    ...(!state.intake.equipment ? [{ id: 'equipment', label: '장비·위치', value: '미확인' }] : []),
    ...(!state.intake.observedAt ? [{ id: 'observedAt', label: '관찰 시점', value: '미확인' }] : []),
    ...(state.intake.safety === 'unknown' ? [{ id: 'safety', label: '안전 우려', value: '확인할 수 없음' }] : []),
  ]
}

function questionLabel(id: string) {
  return followupQuestions.find((item) => item.id === id)?.title ?? id
}

export function LegacyApp() {
  return <ConnectionApp renderStart={start => <StartScreen connected onSituation={() => start('situation')} onKnowledge={() => start('knowledge')} />} />
}

export default ReportApp
