import { useEffect, useState, useSyncExternalStore, type ReactNode } from 'react'
import { SessionAdapter } from './api/sessionAdapter'
import type { Flow } from './api/contracts'
import { ConnectedWorkspace } from './knowledge/KnowledgeWorkspace'
import { fieldLabels } from './situation/model'

export function ConnectionApp({ renderStart, adapter: supplied, knowledgeOnly = false }: {
  renderStart: (start: (flow: Flow) => void) => ReactNode
  adapter?: SessionAdapter
  knowledgeOnly?: boolean
}) {
  const [adapter] = useState(() => supplied ?? new SessionAdapter())
  const state = useSyncExternalStore(adapter.subscribe, adapter.getState)
  const interpretation = useSyncExternalStore(adapter.interpretation.subscribe, adapter.interpretation.getState)
  useEffect(() => {
    if (state.phase !== 'busy') Array.from(document.querySelectorAll<HTMLElement>('[data-screen-title]')).at(-1)?.focus()
  }, [state.phase, state.response?.current_screen, state.snapshot?.summary?.summary_id])
  const session = state.response?.session
  const hasSession = adapter.hasSession()
  const held = state.response?.state_code?.startsWith('B-')
  const idle = ['idle', 'ended', 'expired'].includes(state.phase)
  const busy = state.phase === 'busy'
  const allowed = state.response?.allowed_actions ?? []
  const heldCopy: Record<string, string> = {
    'B-01': '위험 우려로 상황 정리를 보류합니다. 현장 안전 확보와 책임자 보고를 우선하세요. 이 도구는 운전 판단이나 조작 지시를 제공하지 않습니다.',
    'B-02': '조작·정비 절차 또는 운전 판단 요청은 제공 범위에 포함되지 않습니다. 관찰한 상황 정리만 지원합니다.',
    'B-03': '현재 지원 범위는 해수 냉각 스트레이너와 직접 관련된 상황입니다. 장비 표현과 요청 범위를 다시 확인해 주세요.',
  }
  return <div className="app-shell">
    <a className="skip-link" href="#main-content">본문으로 바로가기</a>
    <header className="app-header">
      <div className="brand"><span className="brand-mark" aria-hidden="true">S</span><span><strong>Strainer Compass</strong><small>해수 냉각 스트레이너 지식지원</small></span></div>
      <div className="header-meta"><span className="status-dot" /><span>{knowledgeOnly ? '가상 자료 열람' : '8-4 · 로컬 해석 확인'}</span></div>
    </header>
    <div className="prototype-banner" role="note"><strong>로컬 검증 단계</strong><span>상황 정리·가상 자료 검색·보고 초안 검토를 지원합니다. 실제 자료의 검색·출처 제공은 보류 상태입니다.</span></div>
    <main id="main-content" className="main-content" aria-busy={busy || ['loading', 'applying', 'closing'].includes(interpretation.phase)}>
      {idle ? <>
        {state.phase === 'ended' && <p role="status">서버 세션을 종료했습니다. 이전 입력은 복원되지 않습니다.</p>}
        {state.phase === 'expired' && <p role="status">세션이 만료되었거나 사용할 수 없습니다. 빈 세션으로 다시 시작하세요.</p>}
        {renderStart(flow => { void adapter.start(flow) })}
      </> : <div className="screen-frame connected-frame"><section className="content-card connected-session">
        <h1 data-screen-title tabIndex={-1}>{held ? '서버가 작업을 보류했습니다' : knowledgeOnly ? '참고자료 열람' : '로컬 서버 세션 연결'}</h1>
        <p>자동 진단 또는 조작 지시를 제공하지 않습니다.</p>
        {busy && <p role="status">서버 응답을 기다리고 있습니다.</p>}
        {state.issue && <div className="alert alert--error" role="alert">
          {state.response?.input_disposition === 'discarded' ? '저장할 수 없는 입력을 폐기했습니다. 현재 상태를 확인한 뒤 식별정보를 제외하고 다시 입력하세요.'
            : state.response?.error?.retry_mode === 'new_request' && state.issue === 'server' ? '입력 형식이나 필수 항목을 확인하고 수정해 주세요.'
            : state.issue === 'conflict' ? '서버 상태가 변경되었습니다. 현재 상태를 확인한 뒤 다시 진행하세요.'
            : state.issue === 'server' ? '서버가 요청을 완료하지 못했습니다. 현재 상태를 확인하거나 세션을 종료하세요.'
            : '요청 결과를 확인하지 못했습니다. 같은 요청을 다시 보내거나 현재 상태를 확인하세요.'}
        </div>}
        {state.response?.error?.field_issues && <ul className="field-help">{state.response.error.field_issues.map((issue, i) => {
          const key = issue.field_key.split('.').find(part => part in fieldLabels)
          return <li key={i}>{key ? fieldLabels[key] : '입력 항목'}: 값의 형식과 필수 내용을 확인해 주세요.</li>
        })}</ul>}
        {held && <p className="alert alert--warning" role="alert">{heldCopy[state.response!.state_code!]}</p>}
        {session && !knowledgeOnly && <dl className="summary-list">
          <div><dt>선택한 경로</dt><dd>{session.current_flow === 'situation' ? '상황 정리' : '지식 찾기'}</dd></div>
          <div><dt>서버 상태</dt><dd>{state.response?.state_code}</dd></div>
          <div><dt>연결 범위</dt><dd>{session.current_flow === 'situation' ? '상황 정리·가상 검색·보고 초안' : '가상 자료 직접 검색'}</dd></div>
        </dl>}
        {state.snapshot && <p role="status">현재 세션 상태를 확인했습니다.</p>}
        <div className="form-actions">
          {held && allowed.includes('acknowledge_notice') && <button className="button button--secondary" disabled={!adapter.canOperate()} onClick={() => { void adapter.operate('acknowledge_policy_notice', {}) }}>안내 확인</button>}
          {held && allowed.includes('restart_situation') && <button className="button button--secondary" disabled={!adapter.canOperate()} onClick={() => { void adapter.restartSituation() }}>이전 입력 없이 상황 다시 시작</button>}
          {state.canRetry && <button className="button button--secondary" disabled={busy} onClick={() => { void adapter.retry() }}>같은 요청 다시 보내기</button>}
          {hasSession && <button className="button button--secondary" disabled={busy} onClick={() => { void adapter.sync() }}>현재 상태 확인</button>}
          {hasSession && <button className="button button--ghost" disabled={busy} onClick={() => { void adapter.end() }}>세션 종료</button>}
          {!hasSession && state.phase === 'error' && !state.canRetry && <button className="button button--ghost" onClick={() => adapter.resetUnavailable()}>입력 없이 처음으로</button>}
        </div>
        {!hasSession && state.phase === 'error' && !state.canRetry && <p>서버 종료를 확인하지 못한 세션은 서버의 만료 정책에 따라 정리됩니다.</p>}
        {held && !allowed.includes('restart_situation') && <p className="field-help">새 상황을 입력하려면 세션을 종료한 뒤 시작해 주세요.</p>}
      </section>
        {session && <ConnectedWorkspace key={session.session_id} adapter={adapter} state={state} knowledgeOnly={knowledgeOnly} />}
      </div>}
    </main>
    <footer className="app-footer"><span>활성 세션은 브라우저와 로컬 서버 메모리에서 임시 처리됩니다. 새로고침 후 복원하지 않습니다.</span><span>실제 근거자료·외부 업무 시스템 미연결</span></footer>
  </div>
}
