import { useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from 'react'
import { ReportAdapter } from './adapter'
import { expectedSections } from './contracts'
import { RecordEditor } from './RecordEditor'
import { DraftOverview, RecordSections, ReportPreview } from './ReportPreview'
import { SearchWorkspace } from './SearchWorkspace'
import { UrgentHandoff } from './UrgentHandoff'
import type { RecordDraft } from './model'
import type { SearchConditions } from './searchContracts'
import './report.css'

type Presentation = {
  createRecord: () => RecordDraft
  question: string
  simulated: boolean
  renderPublicReferences: (conditions?: SearchConditions) => ReactNode
}

export function ReportApp({ adapter: supplied, presentation }: { adapter?: ReportAdapter; presentation?: Presentation }) {
  const [adapter] = useState(() => supplied ?? new ReportAdapter())
  const state = useSyncExternalStore(adapter.subscribe, adapter.getState)
  const [browse, setBrowse] = useState(false)
  const [navigation, setNavigation] = useState<{ version: number; mode: 'edit' | 'search' } | null>(null)
  const [dirtyEpoch, setDirtyEpoch] = useState<number | null>(null)
  const previewInFlight = useRef(false)
  const summaryDetails = useRef<HTMLDetailsElement>(null)
  const lifetime = useRef({ generation: 0 })
  useEffect(() => { const marker = lifetime.current, token = ++marker.generation; return () => { queueMicrotask(() => { if (marker.generation === token) adapter.dispose() }) } }, [adapter])
  const response = state.response, snapshot = response?.snapshot
  const busy = state.phase === 'busy', held = response?.state_code?.startsWith('B-')
  const home = ['idle', 'ended', 'expired'].includes(state.phase)
  const hasSession = adapter.hasSession()
  const heldFromSearch = browse || navigation?.mode === 'search'
  const view = navigation?.mode === 'search' && (snapshot?.browse || snapshot?.summary?.confirmed) ? 'search' : navigation?.version === response?.version ? navigation?.mode : null
  const editing = view === 'edit' || !snapshot?.record || snapshot.issues.length > 0
  const dirty = editing && !held && dirtyEpoch === state.epoch
  useEffect(() => { if (state.phase !== 'busy') document.querySelector<HTMLElement>('[data-report-title]')?.focus() }, [state.epoch, state.phase, view])
  const edit = () => setNavigation({ version: response!.version!, mode: 'edit' })
  const search = () => setNavigation({ version: response!.version!, mode: 'search' })
  const buildLabel = !snapshot?.summary?.confirmed ? '확인하고 초안 보기'
    : snapshot.selections?.length ? '선택한 자료로 초안 구성' : '초안 보기'
  const canBuild = !!response?.allowed_operations.some(operation =>
    operation === 'prepare_summary' || operation === 'confirm_summary' || operation === 'build_report_draft')
  const displayedSections = snapshot?.record && expectedSections(snapshot.record, snapshot.selections)

  async function openDraft() {
    if (previewInFlight.current) return
    previewInFlight.current = true
    try {
      for (const operation of ['prepare_summary', 'confirm_summary', 'build_report_draft'] as const) {
        if (operation === 'prepare_summary' && adapter.getState().response?.snapshot?.summary) continue
        if (adapter.can(operation)) {
          await adapter.operate(operation)
          if (adapter.getState().phase !== 'ready' || adapter.getState().issue) return
        }
      }
    } finally { previewInFlight.current = false }
  }
  function afterDiscardConfirmation(message: string, action: () => void) {
    if (!dirty || window.confirm(message)) action()
  }
  function startSession(mode?: 'browse') {
    setBrowse(mode === 'browse')
    setNavigation(null)
    setDirtyEpoch(null)
    void adapter.start(mode)
  }
  function endSession() {
    afterDiscardConfirmation('반영하지 않은 수정과 현재 세션의 모든 입력을 폐기하고 종료할까요?',
      () => { void adapter.operate('end_session') })
  }
  const heldCopy: Record<string, string> = {
    'B-01': '위험 응답이나 위험을 나타내는 표현이 확인됐습니다. 현장 위험이 있다면 안전 확보와 책임자 보고를 우선하세요.',
    'B-02': '조작·정비 절차, 운전 판단 또는 정상 기준에 관한 요청은 제공 범위에 포함되지 않습니다.',
    'B-03': '해수 냉각 스트레이너와 직접 관련된 상황과 자료를 지원합니다.',
  }
  const sessionStatus = held ? '세션 보류 중' : home ? '진행 중인 세션 없음'
    : !response ? busy ? '세션 요청 처리 중' : '세션 상태 확인 필요'
      : browse ? '자료 열람 세션 진행 중' : '상황보고 세션 진행 중'
  const progress = home ? 0 : view === 'edit' ? 0 : snapshot?.draft ? 3 : snapshot?.issues.length ? 1 : snapshot?.record ? 2 : 0
  return <div className="report-shell">
    <a className="skip-link" href="#report-main">본문으로 바로가기</a>
    <header className="rf-header"><div className="rf-brand"><span aria-hidden="true">S</span><div><strong>Strainer Compass</strong><small>해수 냉각 스트레이너 상황보고</small></div></div>{presentation && <span className="rf-header-status">발표용 데모 · {presentation.simulated ? '모의 추론' : '로컬 EXAONE'}</span>}</header>
    <div className="rf-scope"><span>자료 상태</span> {presentation ? '공개 참고자료 및 가상 검증자료' : '가상 검증자료 2건 · 실제 자료 제공 보류'} <span className="rf-scope-boundary">자동 진단 또는 조작 지시를 제공하지 않습니다.</span></div>
    <div className="rf-layout"><aside className="rf-sidebar">
      <div className="rf-session-panel"><p className="rf-session-state" role="status" aria-label="세션 상태" data-state={held ? 'held' : hasSession ? 'active' : undefined}>{sessionStatus}</p>
        {!held && adapter.can('end_session') && <button className="button button--secondary" onClick={endSession}>종료하고 입력 폐기</button>}
      </div>
      <p className="rf-eyebrow">보고 작성 흐름</p><ol>{['상황 기록', '누락·상충 확인', '요약 검토', '초안 검토'].map((label, index) => <li key={label} aria-current={!home && !held && !browse && index === progress ? 'step' : undefined}><span>{String(index + 1).padStart(2, '0')}</span><div><strong>{label}</strong><small>{['아는 내용과 정보 성격', '필수 항목과 명시 상태', '현재 기록의 사용자 확인', '자료 없이도 검토 가능'][index]}</small></div></li>)}</ol>
      <div className="rf-sidebar-note"><h2>기록을 돕는 도구</h2><p>고장 원인이나 새로운 조치를 만들지 않습니다. 미확인 사항과 정보의 성격을 그대로 남깁니다.</p><p>실제 선박명·장비 태그·개인 이름은 입력하지 마세요.</p><p>종료·만료·새로고침 후 입력은 복원되지 않습니다.</p></div>
    </aside><main id="report-main" className="rf-main" aria-busy={busy}>
      {home ? <>
        {state.phase === 'ended' && <p className="rf-success" role="status">세션을 종료하고 입력을 폐기했습니다.</p>}
        {state.phase === 'expired' && <p className="rf-alert" role="status">세션이 만료되었거나 종료되었습니다. 새로 시작해 주세요.</p>}
          <section className="rf-hero"><p className="rf-eyebrow">{presentation ? '가상 사례' : '관찰에서 보고까지'}</p>
            <h1 data-report-title tabIndex={-1}>{presentation ? '차압 표시 변화 상황보고' : <>스트레이너 상황보고를<br />작성합니다</>}</h1>
            {presentation ? <p>당직 순찰 중 해수 냉각 스트레이너의 차압 표시가 흔들렸습니다.<br />입력된 가상 기록을 살펴보고, 확인할 정보에서 참고자료를 찾기까지 진행합니다.</p>
              : <p>관찰 내용을 항목별로 기록하고,<br />미확인 사항을 구분한 초안을 검토하세요.</p>}
            <div className="rf-hero-steps"><span>기록의 성격 구분</span><span>누락·상충 확인</span><span>초안 검토</span>{presentation && <span>검색 후보 확인</span>}</div>
            <button className="button button--primary" onClick={() => startSession()}>{presentation ? '가상 사례로 시작' : '상황보고 작성 시작'}</button>
            <p className="rf-hint">자연어 해석이나 자료 검색 없이 작성할 수 있습니다.</p></section>
          {presentation ? presentation.renderPublicReferences() : <section className="rf-card rf-auxiliary"><div><h2>자료만 찾아보고 싶다면</h2><p>별도 열람에서 가상 자료와 적용 제한을 확인합니다.<br />보고에 포함하려면 보고 작성 중 자료를 선택합니다.</p></div><button className="button button--secondary" onClick={() => startSession('browse')}>자료만 찾아보기</button></section>}
      </> : <>
        {busy && <p className="rf-status" role="status">요청을 처리하고 있습니다.</p>}
        {state.issue && <section className="rf-alert" role="alert"><h2>현재 결과를 확인해 주세요</h2><p>{state.issue === 'discarded' ? '입력할 수 없는 정보를 폐기했습니다. 현재 상태를 확인한 후 식별정보를 제외하고 다시 기록해 주세요.' : state.issue === 'format' ? '입력 형식과 필수 항목을 확인하고 수정해 주세요.' : state.issue === 'conflict' ? '기록 상태가 바뀌었습니다. 현재 상태를 확인한 후 다시 진행해 주세요.' : '요청 결과를 확인하지 못했습니다. 같은 요청을 다시 보내거나 현재 상태를 확인해 주세요.'}</p></section>}
        {held ? <section className="rf-card rf-hold" role="alert"><h1 data-report-title tabIndex={-1}>{heldFromSearch ? '자료 검색을 보류했습니다' : '상황보고 작성을 보류합니다'}</h1><p>{heldCopy[response!.state_code!]}</p>
          {response?.state_code === 'B-01' && <UrgentHandoff lines={state.handoff ?? []} />}
          {adapter.can('end_session') && <><p>종료하면 현재 세션을 닫고 시작 화면으로 돌아갑니다.</p><button className="button button--secondary" onClick={endSession}>입력을 폐기하고 시작 화면으로</button></>}</section>
          : snapshot && ['ready', 'busy'].includes(state.phase) && (snapshot.browse || view === 'search'
            ? <SearchWorkspace adapter={adapter} snapshot={snapshot} busy={busy} presentation={presentation} onBack={() => setNavigation(null)} />
            : editing
            ? <RecordEditor key={state.epoch} record={snapshot.record} initialDraft={presentation?.createRecord} issues={snapshot.issues} disabled={!adapter.can('update_report')}
              onDirty={() => setDirtyEpoch(state.epoch)} onSubmit={record => { void adapter.operate('update_report', record) }}
              onCancel={snapshot.record && !snapshot.issues.length
                ? () => afterDiscardConfirmation('작성 중인 수정 내용을 버리고 돌아갈까요?', () => { setNavigation(null); setDirtyEpoch(null) })
                : undefined} />
            : snapshot.draft ? <ReportPreview key={`${snapshot.draft.draft_id}:${snapshot.draft.draft_version}`} snapshot={snapshot} disabled={busy || state.phase !== 'ready'} onReview={() => { void adapter.operate('acknowledge_draft_review') }} onEdit={edit} onSearch={search} />
              : <>
                <div className="rf-page-heading"><div><p className="rf-eyebrow">요약 검토</p><h1 data-report-title tabIndex={-1}>현재 상황 요약을 검토해 주세요</h1><p>관찰·전달·추정과 미확인 상태를 확인해 주세요.</p></div></div>
                {displayedSections && <DraftOverview record={snapshot.record!} sections={displayedSections} summary
                  onOpenDetails={() => { if (summaryDetails.current) summaryDetails.current.open = true }} />}
                <div className="rf-action-bar">{canBuild && <button className="button button--primary" disabled={busy} onClick={() => { void openDraft() }}>{buildLabel}</button>}
                  {adapter.can('search_materials') && <button className="button button--secondary" onClick={search}>참고자료 찾아보기</button>}
                  <button className="button button--secondary" disabled={busy} onClick={edit}>기록 수정</button></div>
                {displayedSections && <details ref={summaryDetails} className="rf-question-group rf-summary-details"><summary>입력한 내용 전체 보기</summary>
                  <RecordSections record={snapshot.record!} sections={displayedSections} selections={snapshot.selections} cards={snapshot.search?.cards} />
                </details>}
              </>)}
        <div className="rf-recovery-actions">
          {state.canRetry && <button className="button button--secondary" disabled={busy} onClick={() => { void adapter.retry() }}>같은 요청 다시 보내기</button>}
          {hasSession && !held && <button className="button button--ghost" disabled={!adapter.canSync()} onClick={() => afterDiscardConfirmation('아직 반영하지 않은 입력이 사라집니다. 현재 기록을 다시 불러올까요?', () => { void adapter.sync() })}>현재 기록 다시 불러오기</button>}
          {!hasSession && !state.canRetry && !busy && <button className="button button--ghost" onClick={() => adapter.reset()}>입력 없이 처음으로</button>}
        </div>
        {dirty && <p className="rf-hint">아직 반영하지 않은 입력이 있습니다.</p>}
      </>}
    </main></div><footer className="rf-footer">화면에서 검토하는 상황보고 초안 · 저장·실제 제출·외부 전송 기능 없음</footer>
  </div>
}
