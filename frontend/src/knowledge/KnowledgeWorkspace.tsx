import { useEffect, useId, useState, useSyncExternalStore, type ReactNode } from 'react'
import { InterpretationPanel } from '../interpretation/InterpretationPanel'
import type { Target } from '../interpretation/contracts'
import { reportSections, type Snapshot, type WireObject } from '../api/contracts'
import type { ConnectionState, SessionAdapter } from '../api/sessionAdapter'
import { Observation, SituationWorkspace } from '../situation/SituationWorkspace'
import { displayValue, DraftError, fieldLabels, qualityLabels } from '../situation/model'
import { applicabilityLabels, emptySearch, reasonLabels, relevanceLabels, searchPayload, workspaceKey, type SearchDraft } from './model'

function Field({ label, children }: { label: string; children: (id: string) => ReactNode }) {
  const id = useId()
  return <div className="connected-field"><label htmlFor={id} className="field-label">{label}</label>{children(id)}</div>
}
function CardContent({ card }: { card: WireObject }) {
  return <>
    <span className="quality-tag">가상 검증자료·실제 근거 아님</span>
    <h3>{card.title as string}</h3><p className="preserve-lines">{card.summary_text as string}</p>
    <dl className="summary-list">
      <div><dt>검토 상태</dt><dd>가상 검증 전용 · 전문가 검토 자료 아님</dd></div>
      <div><dt>관련성</dt><dd>{relevanceLabels[card.relevance_level as string]}</dd></div>
      <div><dt>적용 범위</dt><dd>{applicabilityLabels[card.applicability_display as string]}</dd></div>
      <div><dt>일치 이유</dt><dd>{(card.match_reason_codes as string[]).map(code => reasonLabels[code] ?? '지원하지 않는 일치 이유').join(' · ')}</dd></div>
    </dl>
    <p className="field-help">이 일치는 실제 장비 적합성이나 고장 원인을 뜻하지 않습니다.</p>
    <h4>적용 제한</h4><ul>{(card.limitations as string[]).map((text, i) => <li key={i}>{text}</li>)}</ul>
    <p className="source-note">가상 자료에는 실제 원문이 없습니다.</p>
  </>
}
function Search({ snapshot, mode, disabled, allowed, onSubmit, onOpen }: {
  snapshot: Snapshot | null; mode: 'direct' | 'from_summary'; disabled: boolean; allowed: string[]
  onSubmit: (payload: WireObject) => void; onOpen: (card: WireObject) => void
}) {
  const [draft, setDraft] = useState<SearchDraft>(() => {
    const query = snapshot?.knowledge_query
    return query ? { question: query.question_text as string ?? '', terms: (query.query_terms as string[]).join(' '),
      category: query.knowledge_category as SearchDraft['category'], contextIds: query.context_observation_refs as string[] ?? [] } : emptySearch()
  })
  const [hint, setHint] = useState('')
  const matches = snapshot?.matches ?? []
  const context = snapshot?.observations.filter(o => ['observed', 'received', 'estimated'].includes(o.quality_state as string)) ?? []
  return <>
    <section className="content-card">
      <h2 data-screen-title tabIndex={-1}>지식 검색</h2>
      <p className="field-help">현재는 완전 가상 카탈로그 2건에서 입력한 범주·단어로 검색합니다. 실제 사고자료나 제조사 근거는 제공하지 않습니다.</p>
      <form noValidate onSubmit={e => { e.preventDefault(); try { const payload = searchPayload(draft, mode, snapshot); setHint(''); onSubmit(payload) } catch (error) { setHint(error instanceof DraftError ? error.hint : '현재 요약과 참조를 확인하지 못했습니다. 현재 상태를 다시 확인해 주세요.') } }}>
        <fieldset className="connected-fieldset" disabled={disabled || !allowed.includes('search_knowledge')}>
          <Field label={mode === 'direct' ? '찾고 싶은 내용' : '찾고 싶은 내용 (선택)'}>{id => <textarea id={id} className="field-control" rows={2} value={draft.question} onChange={e => setDraft(prev => ({ ...prev, question: e.target.value }))} />}</Field>
          <div className="field-grid">
            <Field label="찾을 정보 종류">{id => <select id={id} className="field-control" value={draft.category} onChange={e => setDraft(prev => ({ ...prev, category: e.target.value as SearchDraft['category'] }))}>
              <option value="">선택해 주세요</option><option value="fault_knowledge">관찰·고장 관련 정보</option><option value="maintenance_knowledge">정비·보고 관련 정보</option>
            </select>}</Field>
            <Field label="검색에 사용할 단어">{id => <input id={id} className="field-control" value={draft.terms} onChange={e => setDraft(prev => ({ ...prev, terms: e.target.value }))} placeholder="예: 차압 압력 또는 보고 미확인" />}</Field>
          </div>
          <p className="field-help">단어는 공백으로 구분합니다. 질문·요약에서 검색어를 자동 생성하지 않습니다. 지원 예시: 차압·압력·계측·경보·온도 / 보고·미확인·승인·조치·반복.</p>
          {mode === 'from_summary' && <details className="search-context"><summary>검색 맥락으로 참고할 현재 기록 선택</summary>
            <p className="field-help">품질 구분을 유지하는 상황 참조입니다. 선택한 기록을 검색 순위에 자동 반영하지 않습니다.</p>
            {context.map(o => <label className="context-choice" key={o.observation_id as string}>
              <input type="checkbox" checked={draft.contextIds.includes(o.observation_id as string)} onChange={e => setDraft(prev => ({ ...prev, contextIds: e.target.checked ? [...prev.contextIds, o.observation_id as string] : prev.contextIds.filter(id => id !== o.observation_id) }))} />
              <span>{fieldLabels[o.field_key as string]} · {qualityLabels[o.quality_state as string]} · {displayValue(o.value)}</span>
            </label>)}
          </details>}
          {hint && <p className="alert alert--error" role="alert">{hint}</p>}
          <div className="form-actions"><button className="button button--primary" type="submit">가상 자료 검색</button></div>
        </fieldset>
      </form>
    </section>
    {snapshot?.knowledge_query && <section className="content-card">
      <h2>검색 결과</h2><p role="status">가상 검증자료 {matches.length}건</p>
      <p className="field-help">{snapshot.knowledge_query.knowledge_category === 'fault_knowledge' ? '관찰·고장 관련 정보' : '정비·보고 관련 정보'} · 검색어: {(snapshot.knowledge_query.query_terms as string[]).join(' · ')} · 실제 근거 검색 결과가 아닙니다.</p>
      {!matches.length && <p className="alert alert--warning">현재 가상 검증 카탈로그에서 일치 자료가 없습니다. 실제 분야의 근거 부재나 안전 확인을 뜻하지 않습니다.</p>}
      <div className="knowledge-cards">{matches.map(card => <article className="knowledge-card" key={card.match_id as string}>
        <CardContent card={card} />
        {allowed.includes('review_evidence') && <button className="button button--secondary" disabled={disabled} onClick={() => onOpen(card)}>근거 상세 보기</button>}
      </article>)}</div>
    </section>}
  </>
}
function Evidence({ snapshot, card, adapter, disabled, allowed, onBack }: {
  snapshot: Snapshot; card: WireObject; adapter: SessionAdapter; disabled: boolean; allowed: string[]; onBack: () => void
}) {
  const [acknowledged, setAcknowledged] = useState(false)
  const selection = snapshot.selections.find(s => s.match_id === card.match_id)
  return <section className="content-card evidence-detail">
    <h2 data-screen-title tabIndex={-1}>근거 상세</h2><CardContent card={card} />
    <div className="form-actions"><button className="button button--ghost" disabled={disabled} onClick={onBack}>검색 결과로 돌아가기</button></div>
    {allowed.includes('select_evidence') && !selection && <div className="evidence-selection">
      <label className="context-choice"><input type="checkbox" disabled={disabled} checked={acknowledged} onChange={e => setAcknowledged(e.target.checked)} /><span>적용 제한을 읽었으며 가상 검증자료임을 확인했습니다.</span></label>
      <button className="button button--primary" disabled={disabled || !acknowledged} onClick={() => { void adapter.operate('select_evidence', { match_id: card.match_id, limitation_acknowledged: acknowledged }, 'SC-06') }}>보고 초안에 가상 자료 선택</button>
    </div>}
    {selection && <p role="status">이 가상 자료를 초안의 검증자료 구역에 선택했습니다.</p>}
    {selection && allowed.includes('remove_evidence') && <button className="button button--secondary" disabled={disabled} onClick={() => { void adapter.operate('remove_evidence', { selection_id: selection.selection_id }, 'SC-06') }}>선택에서 제외</button>}
    {snapshot.knowledge_query?.entry_mode === 'direct' && <p className="field-help">직접 검색에서는 자료 선택·보고 생성을 제공하지 않습니다. 내 상황을 정리하려면 현재 세션을 종료하고 새로 시작합니다.</p>}
  </section>
}
function SelectionList({ snapshot, adapter, disabled, allowed }: { snapshot: Snapshot; adapter: SessionAdapter; disabled: boolean; allowed: string[] }) {
  return <section className="content-card selected-list"><h2>초안에 선택한 가상 자료</h2>
    {!snapshot.selections.length && <p>선택한 자료 없음 · 실제 근거 없음</p>}
    {snapshot.selections.map(s => <div className="selected-row" key={s.selection_id as string}>
      <span>{snapshot.matches.find(m => m.match_id === s.match_id)!.title as string} · 가상 검증자료</span>
      {allowed.includes('remove_evidence') && <button className="button button--ghost" disabled={disabled} onClick={() => { void adapter.operate('remove_evidence', { selection_id: s.selection_id }) }}>선택에서 제외</button>}
    </div>)}
  </section>
}
function Report({ snapshot, adapter, disabled, allowed }: { snapshot: Snapshot; adapter: SessionAdapter; disabled: boolean; allowed: string[] }) {
  const [reviewed, setReviewed] = useState(false)
  const draft = snapshot.report_draft
  if (!draft) return <section className="content-card"><h2 data-screen-title tabIndex={-1}>보고 초안 준비</h2><p>현재 보고 초안이 없습니다. 자료 선택·제외·재검색·상황 수정 후에는 새로 생성하고 검토해야 합니다.</p></section>
  const sections = reportSections(snapshot)
  return <section className="content-card report-preview">
    <h2 data-screen-title tabIndex={-1}>보고 초안</h2><p role="status">세션 내 규칙 기반 검토 초안 · 버전 {String(draft.draft_version)}</p>
    <p className="field-help">현재 요약·관찰·선택 참조를 구분해 표시합니다. 자동 진단 또는 조작 지시를 제공하지 않습니다. 제출·외부 전송 기능은 없습니다.</p>
    {sections.map(section => <section className="summary-group" key={section.key}><h3>{section.title}</h3>
      {section.observations.length ? <dl className="connected-observations">{section.observations.map(o => <Observation key={o.observation_id as string} snapshot={snapshot} observation={o} />)}</dl>
        : section.cards.length ? section.cards.map(card => <article className="knowledge-card" key={card.match_id as string}><CardContent card={card} /></article>)
          : <p className="field-help">{section.key === 'report.reviewed_evidence_refs' ? '실제 근거 없음' : section.key === 'report.synthetic_validation_refs' ? '선택한 가상 자료 없음' : '기록 없음'}</p>}
    </section>)}
    <label className="context-choice"><input type="checkbox" disabled={disabled} checked={reviewed} onChange={e => setReviewed(e.target.checked)} /><span>현재 초안의 품질 구분·미확인 정보·가상 자료 제한을 검토했습니다.</span></label>
    {allowed.includes('review_draft') && <button className="button button--primary" disabled={disabled || !reviewed} onClick={() => { void adapter.finishReport() }}>검토 마치고 세션 종료</button>}
  </section>
}

type View = 'situation' | 'knowledge' | 'evidence' | 'report'
export function ConnectedWorkspace({ adapter, state, knowledgeOnly = false }: { adapter: SessionAdapter; state: ConnectionState; knowledgeOnly?: boolean }) {
  const interpretation = useSyncExternalStore(adapter.interpretation.subscribe, adapter.interpretation.getState)
  const [navigation, setNavigation] = useState<{ key: string; view: View; matchId?: string } | null>(null)
  const session = state.response?.session, snapshot = state.snapshot, key = workspaceKey(snapshot)
  useEffect(() => {
    if (state.phase !== 'busy') Array.from(document.querySelectorAll<HTMLElement>('[data-screen-title]')).at(-1)?.focus()
  }, [state.phase, navigation, snapshot?.report_draft?.draft_id, snapshot?.knowledge_query?.query_id])
  const allowed = state.response?.allowed_actions ?? [], disabled = !adapter.canOperate()
  if (!session || state.response?.state_code?.startsWith('B-') || state.response?.input_disposition === 'discarded' || ['uncertain', 'conflict'].includes(state.phase)) return null
  if (!snapshot && session.state_code !== 'N-01') return <p role="status">현재 객체를 확인하고 있습니다. 결과가 불명확하면 현재 상태를 다시 확인하세요.</p>
  const mode = session.current_flow === 'knowledge' ? 'direct' : 'from_summary'
  const confirmed = snapshot?.summary?.confirmation_state === 'confirmed'
  const fallback: View = session.current_screen === 'SC-07' && confirmed ? 'report'
    : mode === 'direct' || (confirmed && ['SC-05', 'SC-06'].includes(session.current_screen)) ? 'knowledge' : 'situation'
  const view = navigation?.key === key ? navigation.view : fallback
  const navigate = (view: View, matchId?: string) => setNavigation({ key, view, matchId })
  const openEvidence = async (card: WireObject) => {
    await adapter.operate('open_evidence', { match_id: card.match_id }, 'SC-05')
    const next = adapter.getState()
    if (next.phase === 'ready' && next.snapshot?.matches.some(m => m.match_id === card.match_id)) setNavigation({ key: workspaceKey(next.snapshot), view: 'evidence', matchId: card.match_id as string })
  }
  const selectedCard = snapshot?.matches.find(m => m.match_id === navigation?.matchId)
  const target: Target | null = view === 'situation' && !snapshot?.intake && session.state_code === 'N-01' && session.current_flow === 'situation'
    ? 'situation_intake' : view === 'knowledge' && mode === 'direct' && ['N-01', 'E-03', 'E-04', 'E-05'].includes(session.state_code)
      ? 'direct_search' : view === 'knowledge' && confirmed && ['N-03', 'N-04', 'E-03', 'E-04', 'E-05'].includes(session.state_code) ? 'summary_search' : null
  return <>
    {confirmed && <nav className="workspace-nav" aria-label="현재 상황의 화면 이동">
      <button className="button button--ghost" disabled={disabled} onClick={() => navigate('situation')}>상황 요약 보기</button>
      {allowed.includes('search_knowledge') && <button className="button button--ghost" disabled={disabled} onClick={() => navigate('knowledge')}>상황 기반 지식 검색</button>}
      {allowed.includes('build_report') && <button className="button button--secondary" disabled={disabled} onClick={() => { void adapter.operate('build_report_draft', {}, 'SC-07').then(() => { const next = adapter.getState(); if (next.phase === 'ready' && next.snapshot?.report_draft) setNavigation({ key: workspaceKey(next.snapshot), view: 'report' }) }) }}>보고 초안 생성</button>}
      {snapshot.report_draft && allowed.includes('review_draft') && <button className="button button--ghost" disabled={disabled} onClick={() => navigate('report')}>현재 초안 보기</button>}
      {allowed.includes('edit_situation') && view !== 'situation' && <button className="button button--ghost" disabled={disabled} onClick={() => { void adapter.operate('revise_situation', {}, 'SC-04') }}>상황 수정</button>}
    </nav>}
    <InterpretationPanel adapter={adapter} target={knowledgeOnly ? null : target} snapshot={snapshot} />
    {interpretation.phase === 'closed' && view === 'situation' && <SituationWorkspace adapter={adapter} state={state} />}
    {interpretation.phase === 'closed' && view === 'knowledge' && <Search key={snapshot?.knowledge_query?.query_id as string ?? 'empty-search'} snapshot={snapshot} mode={mode} disabled={disabled} allowed={allowed}
      onSubmit={payload => { void adapter.operate('search_knowledge', payload, 'SC-05') }} onOpen={card => { void openEvidence(card) }} />}
    {view === 'evidence' && snapshot && selectedCard && <Evidence key={selectedCard.match_id as string} snapshot={snapshot} card={selectedCard} adapter={adapter} disabled={disabled} allowed={allowed} onBack={() => navigate('knowledge')} />}
    {view === 'report' && snapshot && <Report key={snapshot.report_draft?.draft_id as string ?? 'no-draft'} snapshot={snapshot} adapter={adapter} disabled={disabled} allowed={allowed} />}
    {confirmed && snapshot && <SelectionList snapshot={snapshot} adapter={adapter} disabled={disabled} allowed={allowed} />}
    {mode === 'direct' && !knowledgeOnly && <div className="form-actions"><button className="button button--secondary" disabled={disabled} onClick={() => { void adapter.changeToSituation() }}>현재 세션 종료 후 내 상황 정리</button></div>}
  </>
}
