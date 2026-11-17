import { describe, expect, it, vi } from 'vitest'
import { ReportAdapter } from './adapter'
import { parseResponse, type RecordData, type ReportResponse } from './contracts'

function wire(id = 'id', version = 0, snapshot: object = { browse: true }) {
  const browse = 'browse' in snapshot && snapshot.browse === true
  return { contract_version: 'report-v1', request_id: id, outcome: 'completed', state_code: 'N-01', version,
    allowed_operations: ['search_materials', 'request_search_assistance', 'discard_search_assistance', 'sync_session_state', 'end_session'],
    input_disposition: 'accepted', replayed: false, field_issues: [],
    session: { session_id: 'session', state_code: 'N-01', current_screen: browse ? 'SC-05' : 'SC-02', current_flow: browse ? 'knowledge' : 'situation', policy_version: 'p', copy_version: 'c', knowledge_catalog_version: 'catalog', created_at: '2026-11-04T00:00:00Z', last_activity_at: '2026-11-04T00:00:00Z', idle_expires_at: '2026-11-04T01:00:00Z', absolute_expires_at: '2026-11-05T00:00:00Z' },
    snapshot: { record_version: 0, issues: [], evidence_selection_refs: [], ...snapshot } }
}
function search() {
  return { query_id: 'query', catalog_version: 'catalog', conditions: { question: '가상 질문: 차압 자료', category: 'fault_knowledge', terms: ['차압'], safety: { safety_concern: 'clear', immediate_risk_concern: false } },
    cards: [{ match_id: 'match', knowledge_id: 'fixture', knowledge_version: 1, title: '가상 카드', summary_text: '가상 검증 전용', material_kind: 'synthetic_validation', review_state: 'synthetic_only', source_status: 'not_applicable', applicability_conditions: ['가상 조건'], limitations: ['실제 근거 아님'] }] }
}
function report() {
  const record: RecordData = { observer_role: '당직 기관사', equipment_context: { system_scope: 'sea_water_cooling', equipment_type: 'strainer', functional_label: '해수 스트레이너', operating_state: { resolution: 'unknown' } }, original_description: '가상 관찰 기록', observation_time: { resolution: 'unavailable' }, safety: { safety_concern: 'clear', immediate_risk_concern: false }, measurement_status: { resolution: 'unknown' }, alarm_status: { resolution: 'unknown' }, reporting_status: { resolution: 'unknown' }, action_status: { resolution: 'unknown' },
    entries: [{ entry_id: 'description', field_key: 'description', content: { resolution: 'answered', value: '가상 관찰 기록' }, quality_state: 'estimated', source_span: { start: 0, end: 8 } }, ...(['phenomenon', 'onset_time', 'trend', 'operating_context', 'recent_change'] as const).map(field_key => ({ entry_id: field_key, field_key, content: { resolution: 'unknown' as const } }))] }
  return { record_version: 1, record, summary: { summary_id: 'summary', summary_version: 1, record_version: 1, confirmed: true, entry_refs: record.entries.map(e => e.entry_id) },
    search: { ...search(), summary_id: 'summary', summary_version: 1 },
    selections: [{ selection_id: 'selection', match_id: 'match', knowledge_version: 1, summary_id: 'summary', summary_version: 1, limitation_acknowledged: true }], evidence_selection_refs: ['selection'] }
}

describe('검색 자료·후보의 엄격한 표시 경계', () => {
  it('독립 자료와 현재 요약에 연결한 선택을 각각 허용한다', () => {
    expect(parseResponse(wire('id', 1, { browse: true, search: search() })).snapshot?.search?.cards).toHaveLength(1)
    expect(parseResponse(wire('id', 1, report())).snapshot?.selections).toHaveLength(1)
  })
  it.each(['classification', 'source', 'catalog', 'duplicate'])('잘못된 카드 %s를 표시하지 않는다', kind => {
    const snapshot = { browse: true, search: search() }, data = wire('id', 1, snapshot)
    if (kind === 'classification') snapshot.search.cards[0].material_kind = 'reviewed_source'
    if (kind === 'source') Object.assign(snapshot.search.cards[0], { public_url: 'https://invalid.example/source' })
    if (kind === 'catalog') snapshot.search.catalog_version = 'stale'
    if (kind === 'duplicate') snapshot.search.cards.push(snapshot.search.cards[0])
    expect(() => parseResponse(data)).toThrow()
  })
  it.each(['match', 'summary', 'version', 'ack', 'refs'])('잘못된 선택 %s를 거부한다', kind => {
    const snapshot = report()
    if (kind === 'match') snapshot.selections[0].match_id = 'foreign'
    if (kind === 'summary') snapshot.selections[0].summary_version = 2
    if (kind === 'version') snapshot.selections[0].knowledge_version = 2
    if (kind === 'ack') snapshot.selections[0].limitation_acknowledged = false
    if (kind === 'refs') snapshot.evidence_selection_refs = []
    expect(() => parseResponse(wire('id', 1, snapshot))).toThrow()
  })
  it.each(['quote', 'category', 'fact', 'failed-source'])('원문과 맞지 않는 후보 %s를 거부한다', kind => {
    const assistance = { assistance_id: 'assist', status: 'review_ready', question: '차압', candidates: [{ candidate_id: 'c', field: 'search_term', value: '차압', quote: '차압', start: 0, end: 2 }] }
    if (kind === 'quote') assistance.candidates[0].quote = '압력'
    if (kind === 'category') { assistance.candidates[0].field = 'category'; assistance.candidates[0].value = 'fault_knowledge' }
    if (kind === 'fact') assistance.candidates[0].field = 'phenomenon'
    if (kind === 'failed-source') assistance.status = 'unavailable'
    expect(() => parseResponse(wire('id', 1, { browse: true, assistance }))).toThrow()
  })
})

describe('후보 요청 취소의 현재성과 응답 경합', () => {
  it.each(['reserved', 'queued', 'sync-loss', 'conflict'])('%s 중 취소를 확정하고 늦은 결과·이중 실행을 폐기한다', async mode => {
    let sequence = 0, syncCount = 0, discardCount = 0, version = mode === 'queued' || mode === 'conflict' ? 0 : 1
    let resolve!: (v: { status: number; response: ReportResponse }) => void
    let assistId = ''
    const pending = { assistance_id: 'assist', status: 'pending', question: '차압', candidates: [] }
    const bodies: string[] = []
    const sender = vi.fn(async (operation: string, raw: string) => {
      const request = JSON.parse(raw)
      bodies.push(raw)
      if (operation === 'start_session') return { status: 200, response: parseResponse(wire(request.request_id)) }
      if (operation === 'request_search_assistance') { assistId = request.request_id; return new Promise<{ status: number; response: ReportResponse }>(r => { resolve = r }) }
      if (operation === 'sync_session_state') {
        syncCount++
        if (mode === 'sync-loss' && syncCount === 1) throw new Error('simulated-loss')
        return { status: 200, response: parseResponse(wire(request.request_id, version, { browse: true, ...(version === 1 ? { assistance: pending } : {}) })) }
      }
      if (operation === 'discard_search_assistance') {
        discardCount++
        if (mode === 'conflict' && discardCount === 1) {
          version = 1
          return { status: 409, response: { contract_version: 'report-v1', request_id: request.request_id, outcome: 'conflict', error_code: 'STALE_VERSION', version, allowed_operations: ['sync_session_state'], field_issues: [], input_disposition: 'not_committed', replayed: false } as ReportResponse }
        }
        expect(request.expected_version).toBe(version)
        version++
        return { status: 200, response: parseResponse(wire(request.request_id, version)) }
      }
      throw new Error('unexpected operation')
    })
    const adapter = new ReportAdapter(sender, () => `id-${++sequence}`)
    await adapter.start('browse')
    const inFlight = adapter.perform('request_search_assistance', { assistance_input: { question: '차압', safety: { safety_concern: 'clear', immediate_risk_concern: false } } })
    await adapter.cancelAssistance()
    if (mode === 'sync-loss') {
      expect(adapter.getState().phase).toBe('uncertain')
      expect(adapter.can('search_materials')).toBe(false)
      await adapter.retry()
      const syncBodies = bodies.filter(b => JSON.parse(b).operation === 'sync_session_state')
      expect(syncBodies[0]).toBe(syncBodies[1])
    }
    const stable = adapter.getState()
    expect(stable.phase).toBe('ready')
    expect(stable.response?.snapshot?.assistance).toBeUndefined()
    expect(adapter.can('search_materials')).toBe(true)
    resolve({ status: 200, response: parseResponse(wire(assistId, 1, { browse: true, assistance: pending })) })
    await inFlight
    expect(adapter.getState()).toBe(stable)
    expect(sender.mock.calls.filter(c => c[0] === 'request_search_assistance')).toHaveLength(1)
  })
})
