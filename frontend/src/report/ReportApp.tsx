import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { ReportAdapter } from './adapter'
import { expectedSections } from './contracts'
import { RecordEditor } from './RecordEditor'
import { RecordSections, ReportPreview } from './ReportPreview'
import { SearchWorkspace } from './SearchWorkspace'
import './report.css'

export function ReportApp({ adapter: supplied }: { adapter?: ReportAdapter }) {
  const [adapter] = useState(() => supplied ?? new ReportAdapter())
  const state = useSyncExternalStore(adapter.subscribe, adapter.getState)
  const [knowledge, setKnowledge] = useState(false)
  const [navigation, setNavigation] = useState<{ version: number; mode: 'edit' | 'summary' | 'search' } | null>(null)
  const lifetime = useRef({ generation: 0 })
  useEffect(() => { const marker = lifetime.current, token = ++marker.generation; return () => { queueMicrotask(() => { if (marker.generation === token) adapter.dispose() }) } }, [adapter])
  const response = state.response, snapshot = response?.snapshot
  const busy = state.phase === 'busy', held = response?.state_code?.startsWith('B-')
  const home = ['idle', 'ended', 'expired'].includes(state.phase)
  const view = navigation?.mode === 'search' && (snapshot?.browse || snapshot?.summary?.confirmed) ? 'search' : navigation?.version === response?.version ? navigation?.mode : null
  const editing = view === 'edit' || !snapshot?.record || snapshot.issues.length > 0
  useEffect(() => { if (state.phase !== 'busy') document.querySelector<HTMLElement>('[data-report-title]')?.focus() }, [state.epoch, state.phase, view])
  const edit = () => setNavigation({ version: response!.version!, mode: 'edit' })
  const search = () => setNavigation({ version: response!.version!, mode: 'search' })
  const buildLabel = snapshot?.selections?.length ? '선택한 자료로 초안 구성' : '자료 선택 없이 초안 구성'
  const heldCopy: Record<string, string> = {
    'B-01': '위험 우려로 상황보고 작성을 보류합니다. 현장 안전 확보와 책임자 보고를 우선하세요. 이 도구는 운전 판단이나 조작 지시를 제공하지 않습니다.',
    'B-02': '조작·정비 절차 또는 운전 판단 요청은 제공 범위에 포함되지 않습니다. 관찰한 상황의 기록만 지원합니다.',
    'B-03': '해수 냉각 스트레이너와 직접 관련된 상황만 지원합니다. 범위 내의 새 상황을 기록해 주세요.',
  }
  const progress = home ? 0 : snapshot?.draft ? 3 : snapshot?.summary ? 2 : snapshot?.issues.length ? 1 : 0
  return <div className="report-shell">
    <a className="skip-link" href="#report-main">본문으로 바로가기</a>
    <header className="rf-header"><div className="rf-brand"><span aria-hidden="true">S</span><div><strong>Strainer Compass</strong><small>해수 냉각 스트레이너 상황보고</small></div></div><span className="rf-header-status">세션 내 검토 초안</span></header>
    <div className="rf-scope"><span>자료 상태</span> 가상 검증자료 2건 · 실제 자료 제공 보류 <span className="rf-scope-boundary">자동 진단 또는 조작 지시를 제공하지 않습니다.</span></div>
    <div className="rf-layout"><aside className="rf-sidebar"><p className="rf-eyebrow">보고 작성 흐름</p><ol>{['상황 기록', '누락·상충 확인', '요약 검토', '초안 검토'].map((label, index) => <li key={label} aria-current={!home && index === progress ? 'step' : undefined}><span>{String(index + 1).padStart(2, '0')}</span><div><strong>{label}</strong><small>{['아는 내용과 정보 성격', '필수 항목과 명시 상태', '현재 기록의 사용자 확인', '자료 없이도 검토 가능'][index]}</small></div></li>)}</ol>
      <div className="rf-sidebar-note"><h2>기록을 돕는 도구</h2><p>고장 원인이나 새로운 조치를 만들지 않습니다. 미확인 사항과 정보의 성격을 그대로 남깁니다.</p><p>실제 선박명·장비 태그·개인 이름은 입력하지 마세요.</p><p>종료·만료·새로고침 후 입력은 복원되지 않습니다.</p></div>
    </aside><main id="report-main" className="rf-main" aria-busy={busy}>
      {home ? <>
        {state.phase === 'ended' && <p className="rf-success" role="status">작성을 종료하고 입력을 폐기했습니다. 이전 입력은 복원되지 않습니다.</p>}
        {state.phase === 'expired' && <p className="rf-alert" role="status">작성이 만료되었거나 종료되었습니다. 이전 입력 없이 새로 시작해 주세요.</p>}
        {knowledge ? <section className="rf-card"><h1 data-report-title tabIndex={-1}>가상 자료 열람을 마쳤습니다</h1><button className="button button--primary" onClick={() => { setKnowledge(false); setNavigation(null); adapter.reset() }}>보고 시작 화면으로</button></section> : <>
          <section className="rf-hero"><p className="rf-eyebrow">관찰에서 보고까지</p><h1 data-report-title tabIndex={-1}>스트레이너 상황보고를<br />작성합니다</h1><p>관찰 내용을 항목별로 기록하고,<br />미확인 사항을 구분한 초안을 검토하세요.</p><div className="rf-hero-steps"><span>기록의 성격 구분</span><span>누락·상충 확인</span><span>초안 검토</span></div><button className="button button--primary" onClick={() => { setNavigation(null); void adapter.start() }}>상황보고 작성 시작</button><p className="rf-hint">자연어 해석이나 자료 검색 없이 작성할 수 있습니다.</p></section>
          <section className="rf-card rf-auxiliary"><div><h2>자료만 찾아보고 싶다면</h2><p>별도 열람에서 가상 자료와 적용 제한을 확인합니다.<br />보고에 포함하려면 보고 작성 중 자료를 선택합니다.</p></div><button className="button button--secondary" onClick={() => { setKnowledge(true); setNavigation(null); void adapter.start('browse') }}>자료만 찾아보기</button></section>
        </>}
      </> : <>
        {busy && <p className="rf-status" role="status">요청을 처리하고 있습니다.</p>}
        {state.issue && <section className="rf-alert" role="alert"><h2>현재 결과를 확인해 주세요</h2><p>{state.issue === 'discarded' ? '입력할 수 없는 정보를 폐기했습니다. 현재 상태를 확인한 후 식별정보를 제외하고 다시 기록해 주세요.' : state.issue === 'format' ? '입력 형식과 필수 항목을 확인하고 수정해 주세요.' : state.issue === 'conflict' ? '기록 상태가 바뀌었습니다. 현재 상태를 확인한 후 다시 진행해 주세요.' : '요청 결과를 확인하지 못했습니다. 같은 요청을 다시 보내거나 현재 상태를 확인해 주세요.'}</p></section>}
        {held ? <section className="rf-card rf-hold" role="alert"><p className="rf-eyebrow">작성 보류</p><h1 data-report-title tabIndex={-1}>상황보고 작성을 보류합니다</h1><p>{heldCopy[response!.state_code!]}</p>{adapter.can('restart_after_hold') && <button className="button button--secondary" onClick={() => { void adapter.operate('restart_after_hold') }}>이전 입력 없이 새 상황 기록</button>}</section>
          : snapshot && ['ready', 'busy'].includes(state.phase) && (snapshot.browse || view === 'search'
            ? <SearchWorkspace adapter={adapter} snapshot={snapshot} busy={busy} onBack={() => setNavigation(null)} />
            : editing
            ? <RecordEditor key={state.epoch} record={snapshot.record} issues={snapshot.issues} disabled={!adapter.can('update_report')} onSubmit={record => { void adapter.operate('update_report', record) }} onCancel={snapshot.record && !snapshot.issues.length ? () => setNavigation(null) : undefined} />
            : snapshot.draft && view !== 'summary' ? <ReportPreview key={`${snapshot.draft.draft_id}:${snapshot.draft.draft_version}`} snapshot={snapshot} disabled={busy || state.phase !== 'ready'} onReview={() => { void adapter.operate('acknowledge_draft_review') }} onEdit={edit} onSearch={search} />
              : <>
                <div className="rf-page-heading"><div><p className="rf-eyebrow">요약 검토</p><h1 data-report-title tabIndex={-1}>{snapshot.summary ? '현재 상황 요약을 검토해 주세요' : '보고에 필요한 항목이 기록되었습니다'}</h1><p>관찰·전달·추정과 미확인 상태를 확인해 주세요.</p></div>{snapshot.summary?.confirmed && <span className="rf-badge">현재 요약 확인됨</span>}</div>
                <div className="rf-action-bar">{adapter.can('prepare_summary') && !snapshot.summary && <button className="button button--primary" onClick={() => { void adapter.operate('prepare_summary') }}>상황 요약 검토</button>}
                  {adapter.can('confirm_summary') && <button className="button button--primary" onClick={() => { void adapter.operate('confirm_summary') }}>현재 요약 확인</button>}
                  {adapter.can('build_report_draft') && <button className="button button--primary" onClick={() => { void adapter.operate('build_report_draft') }}>{buildLabel}</button>}
                  {adapter.can('search_materials') && <button className="button button--secondary" onClick={search}>참고자료 찾아보기</button>}
                  <button className="button button--secondary" disabled={busy} onClick={edit}>기록 수정</button></div>
                <RecordSections record={snapshot.record!} sections={expectedSections(snapshot.record!, snapshot.selections)} selections={snapshot.selections} cards={snapshot.search?.cards} />
              </>)}
        <div className="rf-recovery-actions">
          {state.canRetry && <button className="button button--secondary" disabled={busy} onClick={() => { void adapter.retry() }}>같은 요청 다시 보내기</button>}
          {adapter.hasSession() && <button className="button button--ghost" disabled={!adapter.canSync()} onClick={() => { void adapter.sync() }}>현재 상태 확인</button>}
          {adapter.can('end_session') && <button className="button button--ghost" onClick={() => { void adapter.operate('end_session') }}>{knowledge ? '세션 종료' : '종료하고 입력 폐기'}</button>}
          {!adapter.hasSession() && !state.canRetry && !busy && <button className="button button--ghost" onClick={() => adapter.reset()}>입력 없이 처음으로</button>}
        </div>
        {adapter.hasSession() && <p className="rf-hint">현재 상태를 확인하면 반영하지 않은 편집 내용은 폐기하고 현재 기록을 다시 불러옵니다.</p>}
      </>}
    </main></div><footer className="rf-footer">화면에서 검토하는 상황보고 초안 · 저장·실제 제출·외부 전송 기능 없음</footer>
  </div>
}
