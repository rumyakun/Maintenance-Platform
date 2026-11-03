import { describe, expect, it, vi } from 'vitest'
import { ReportAdapter, createSender } from './adapter'
import { expectedSections, parseResponse, type RecordData } from './contracts'
import { editRecord, emptyRecord, prepareRecord } from './model'

function record(): RecordData {
  return { observer_role: '당직 기관사', equipment_context: { system_scope: 'sea_water_cooling', equipment_type: 'strainer', functional_label: '해수 스트레이너', operating_state: { resolution: 'unavailable' } }, original_description: '가상 관찰 기록', observation_time: { resolution: 'unknown' }, safety: { safety_concern: 'clear', immediate_risk_concern: false }, measurement_status: { resolution: 'missing' }, alarm_status: { resolution: 'unknown' }, reporting_status: { resolution: 'answered', value: 'not_reported' }, action_status: { resolution: 'answered', value: 'none' }, entries: [{ entry_id: 'd', field_key: 'description', content: { resolution: 'answered', value: '가상 관찰 기록' }, quality_state: 'estimated', source_span: { start: 0, end: 8 } }, ...(['phenomenon', 'onset_time', 'trend', 'operating_context', 'recent_change'] as const).map(field_key => ({ entry_id: field_key, field_key, content: { resolution: 'unknown' as const } }))] }
}
function wire(id = 'id', version = 0, data?: RecordData) {
  return { contract_version: 'report-v1', request_id: id, outcome: 'completed', state_code: 'N-01', version, allowed_operations: ['update_report', 'sync_session_state', 'end_session'], input_disposition: 'accepted', replayed: false, field_issues: [], session: { session_id: 's', state_code: 'N-01', current_screen: 'SC-02', current_flow: 'situation', policy_version: 'p', copy_version: 'c', knowledge_catalog_version: 'k', created_at: '2026-11-03T00:00:00Z', last_activity_at: '2026-11-03T00:00:00Z', idle_expires_at: '2026-11-03T01:00:00Z', absolute_expires_at: '2026-11-04T00:00:00Z' }, snapshot: { record_version: data ? 1 : 0, issues: [], evidence_selection_refs: [], ...(data ? { record: data } : {}) } }
}
describe('report-v1 입력과 현재 참조', () => {
  it('최초 성격·안전·역할을 기본 확정하지 않는다', () => { const draft = emptyRecord(); expect(draft.safety.safety_concern).toBe(''); expect(draft.entries[0].quality_state).toBeUndefined(); expect(() => prepareRecord(draft)).toThrow() })
  it('원문 공백과 코드 포인트 범위를 보존한다', () => { const draft = editRecord(record()); draft.original_description = '  가상 관찰 기록  '; const data = prepareRecord(draft); expect(data.original_description).toBe(draft.original_description); expect(data.entries[0].source_span).toEqual({ start: 2, end: 10 }) })
  it('반복된 원문 구절을 임의 선택하지 않는다', () => { const draft = editRecord(record()); draft.original_description = '가상 관찰 기록 가상 관찰 기록'; expect(() => prepareRecord(draft)).toThrow(/REPORT_INPUT_REQUIRED/) })
  it('불완전 수치를 임의 숫자로 변환하지 않는다', () => { const draft = editRecord(record()); draft.measurement_status = { resolution: 'answered', value: 'recorded' }; draft.entries.push({ entry_id: 'm', field_key: 'measurement', content: { resolution: 'answered', value: '0.18 표시, 단위 미확인' }, quality_state: 'received', received: { role: { resolution: 'unknown' }, time: { resolution: 'unknown' } }, measurement: { unit: { resolution: 'unknown' }, measurement_point: { resolution: 'unknown' }, instrument_source: { resolution: 'unknown' }, time: { resolution: 'unknown' } }, numeric_text: '0.18' }); expect(() => prepareRecord(draft)).toThrow(); draft.entries.at(-1)!.numeric_text = ''; expect(prepareRecord(draft).entries.at(-1)!.measurement?.numeric_value).toBeUndefined() })
  it('미확인과 확인 불가를 구분하고 자료 없음 구역을 구성한다', () => { const r = parseResponse(wire('id', 1, record())); expect(r.snapshot?.record?.equipment_context.operating_state.resolution).toBe('unavailable'); expect(expectedSections(record()).at(-1)?.empty_message_key).toBe('report.no_selected_materials_no_actual_evidence') })
  it.each(['reference', 'review', 'version'])('잘못된 %s 응답을 거부한다', kind => {
    const data = record(), value = wire('id', 4, data)
    const snapshot = { ...value.snapshot, summary: { summary_id: 'summary', summary_version: 1, record_version: 1, entry_refs: data.entries.map(e => e.entry_id), confirmed: true }, draft: { draft_id: 'draft', draft_version: 1, record_version: 1, summary_id: 'summary', summary_version: 1, sections: expectedSections(data) }, ...(kind === 'review' ? { review: { draft_id: 'foreign', draft_version: 1 } } : {}) }
    if (kind === 'reference') snapshot.draft.sections[1].entry_refs.push('foreign')
    if (kind === 'version') snapshot.draft.summary_version = 2
    expect(() => parseResponse({ ...value, snapshot })).toThrow()
  })
  it('응답 유실 때 동일 직렬화 요청으로만 다시 전송한다', async () => {
    const bodies: string[] = []; let first = true
    const sender = vi.fn(async (_op, body: string) => { bodies.push(body); if (first) { first = false; throw new Error() } return { status: 200, response: parseResponse(wire(JSON.parse(body).request_id)) } })
    const adapter = new ReportAdapter(sender, () => 'same'); await adapter.start(); expect(adapter.getState().phase).toBe('uncertain'); await adapter.retry(); expect(bodies[0]).toBe(bodies[1]); expect(adapter.getState().phase).toBe('ready')
  })
  it('폐기된 어댑터의 늦은 응답을 적용하지 않는다', async () => { let resolve!: (v: { status: number; response: ReturnType<typeof parseResponse> }) => void; const adapter = new ReportAdapter(() => new Promise(r => { resolve = r }), () => 'id'); const pending = adapter.start(); adapter.dispose(); resolve({ status: 200, response: parseResponse(wire()) }); await pending; expect(adapter.hasSession()).toBe(false) })
  it('POST 본문·no-store·자격정보 제외를 사용한다', async () => { const fetcher = vi.fn<typeof fetch>(async (...args) => { void args; return new Response(JSON.stringify(wire()), { headers: { 'Content-Type': 'application/json' } }) }); await createSender(fetcher)('start_session', '{}'); expect(fetcher.mock.calls[0][0]).toBe('/api/report-v1/sessions/start'); expect(fetcher.mock.calls[0][1]).toMatchObject({ method: 'POST', cache: 'no-store', credentials: 'omit', redirect: 'error', body: '{}' }) })
})
