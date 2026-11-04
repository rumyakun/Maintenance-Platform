import { useState } from 'react'
import { known, type Answer, type Fact, type RecordData, type Section, type Snapshot, type TimeValue } from './contracts'
import { fieldLabels, pathLabel, qualityLabels, resolutionLabels, resolveField, valueLabels } from './model'
import { MaterialCard } from './MaterialCard'
import type { Material, Selection } from './searchContracts'

function AnswerView({ answer, enumValue = false }: { answer: Answer<unknown>; enumValue?: boolean }) {
  const value = answer.value
  return <span className="rf-answer-view"><span className={`rf-tag rf-tag--${answer.resolution}`}>{resolutionLabels[answer.resolution]}</span>{known(answer) && <span className="rf-preserve">{typeof value === 'object' && value ? ((value as TimeValue).display_text ?? (value as TimeValue).timestamp) : enumValue ? valueLabels[String(value)] ?? String(value) : String(value)}</span>}
    {known(answer) && typeof value === 'object' && value && (value as TimeValue).reference_time && <small>기준 시각: {(value as TimeValue).reference_time}</small>}
  </span>
}
function FieldValue({ value, label }: { value: unknown; label: string }) {
  if (value && typeof value === 'object' && 'resolution' in value) return <AnswerView answer={value as Answer<unknown>} enumValue={['장비 운전 상태', '계측 기록 여부', '경보 여부', '책임자 보고 상태', '기수행 조치 여부', '승인 상태'].some(name => label.endsWith(name))} />
  if (value && typeof value === 'object' && 'safety_concern' in value) {
    const safety = value as RecordData['safety']
    return <span>{valueLabels[safety.safety_concern]} · 즉각 위험 우려 {safety.immediate_risk_concern ? '있음' : '없음'}<small>사용자의 직접 응답이며 안전 판정이 아닙니다.</small></span>
  }
  return <span className="rf-preserve">{typeof value === 'string' || typeof value === 'number' ? String(value) : '기록되지 않음'}</span>
}
function FactView({ entry, record }: { entry: Fact; record: RecordData }) {
  return <article className="rf-preview-fact"><div className="rf-fact-heading"><h3>{fieldLabels[entry.field_key]}</h3>{entry.quality_state && <span className="rf-tag rf-tag--quality">{qualityLabels[entry.quality_state]}</span>}</div><AnswerView answer={entry.content} />
    {entry.context_key && <p className="rf-hint">맥락 묶음: {entry.context_key}</p>}
    {entry.occurrence_time && entry.occurrence_time.resolution !== 'missing' && <dl className="rf-read-fields"><div><dt>발생 시각</dt><dd><AnswerView answer={entry.occurrence_time} /></dd></div></dl>}
    {(['received', 'measurement', 'reporting', 'performed_action', 'comparison'] as const).map(key => entry[key] && <div className="rf-read-context" key={key}><h4>{fieldLabels[key]}</h4><dl className="rf-read-fields">{Object.entries(entry[key]!).map(([name, value]) => <div key={name}><dt>{fieldLabels[name] ?? '완성 계측값'}</dt><dd><FieldValue value={value} label={fieldLabels[name] ?? ''} /></dd></div>)}</dl></div>)}
    {entry.source_span && <details className="rf-help"><summary>연결된 원문 구절</summary><p className="rf-preserve">{Array.from(record.original_description).slice(entry.source_span.start, entry.source_span.end).join('')}</p></details>}
  </article>
}
const emptyCopy: Record<string, string> = { 'report.no_selected_materials_no_actual_evidence': '선택한 참고자료 없음 · 실제 근거 없음', 'report.rp_03.no_entries': '계측 기록 없음', 'report.rp_03.not_included': '계측 기록을 포함하지 않음', 'report.rp_06.no_entries': '전달받은 정보로 구분한 기록 없음', 'report.rp_07.no_entries': '사용자 추정으로 구분한 기록 없음', 'report.rp_11.no_entries': '현재 기록에서 표시한 미확인·확인 불가·상충 항목 없음' }
export function RecordSections({ record, sections, selections = [], cards = [] }: { record: RecordData; sections: Section[]; selections?: Selection[]; cards?: Material[] }) {
  const visibleFields = (section: Section) => section.field_refs.filter(path => !path.startsWith('record.entries.') || !section.entry_refs.includes(record.entries[Number(path.split('.')[2])]?.entry_id))
  return <div className="rf-preview-sections">{sections.map(section => <section className="rf-card" key={section.section_id} aria-label={section.title}><div className="rf-section-heading"><span className="rf-section-number">{section.section_id.slice(3)}</span><h2>{section.title}</h2></div>
    {['RP-06', 'RP-07', 'RP-11'].includes(section.section_id) && section.entry_refs.length > 0 && <p className="rf-hint">앞 구역과 같은 기록을 정보 성격·상태별로 다시 표시합니다.</p>}
    {visibleFields(section).length > 0 && <dl className="rf-read-fields">{visibleFields(section).map(path => <div key={path}><dt>{pathLabel(path, record)}</dt><dd><FieldValue value={resolveField(record, path)} label={pathLabel(path, record)} /></dd></div>)}</dl>}
    {section.entry_refs.map(id => <FactView key={id} entry={record.entries.find(e => e.entry_id === id)!} record={record} />)}
    {section.empty_message_key && (!section.field_refs.length || section.section_id === 'RP-03' || section.section_id === 'RP-12') && <p className="rf-empty">{emptyCopy[section.empty_message_key]}</p>}
    {section.selection_refs?.map(id => { const selection = selections.find(s => s.selection_id === id)!; return <MaterialCard key={id} card={cards.find(c => c.match_id === selection.match_id)!} /> })}
    {section.section_id === 'RP-12' && <p className="rf-hint">실제 자료 제공은 보류 중입니다.{selections.length > 0 ? ' 실제 근거 없음 · 선택한 자료는 가상 검증자료입니다.' : ' 가상 자료는 실제 근거가 아닙니다.'}</p>}
  </section>)}</div>
}
export function ReportPreview({ snapshot, disabled, onReview, onEdit, onSearch }: { snapshot: Snapshot; disabled: boolean; onReview: () => void; onEdit: () => void; onSearch: () => void }) {
  // The component is keyed by draft ID/version, so edits cannot reuse this check.
  return <ReportReview snapshot={snapshot} disabled={disabled} onReview={onReview} onEdit={onEdit} onSearch={onSearch} />
}
function ReportReview({ snapshot, disabled, onReview, onEdit, onSearch }: { snapshot: Snapshot; disabled: boolean; onReview: () => void; onEdit: () => void; onSearch: () => void }) {
  const [checked, setChecked] = useState(false)
  if (!snapshot.record || !snapshot.draft) return null
  return <>
    <div className="rf-page-heading"><div><p className="rf-eyebrow">초안 검토</p><h1 data-report-title tabIndex={-1}>현재 보고 초안을 검토해 주세요</h1><p>세션 내 초안 · 실제 보고가 전송된 상태는 아닙니다.</p></div><span className="rf-badge">{snapshot.review ? '검토 완료' : '검토 전'}</span></div>
    {snapshot.review && <p className="rf-success" role="status">현재 초안 검토를 마쳤습니다. 내용 변경 시 다시 검토해야 합니다.</p>}
    <RecordSections record={snapshot.record} sections={snapshot.draft.sections} selections={snapshot.selections} cards={snapshot.search?.cards} />
    <section className="rf-card rf-review-actions"><label className="rf-toggle"><input type="checkbox" checked={snapshot.review ? true : checked} disabled={disabled || Boolean(snapshot.review)} onChange={e => setChecked(e.target.checked)} />현재 초안의 정보 성격·미확인 사항·자료 제한을 검토했습니다.</label>
      <div className="rf-form-actions"><button className="button button--primary" disabled={disabled || !checked || Boolean(snapshot.review)} onClick={onReview}>현재 초안 검토 완료</button><button className="button button--secondary" disabled={disabled} onClick={onEdit}>기록 수정</button><button className="button button--secondary" disabled={disabled} onClick={onSearch}>참고자료 찾아보기</button></div>
      <p className="rf-hint">실제 보고 전달·책임자 승인·고장 판단·안전 확인을 뜻하지 않습니다. 종료는 별도 행동입니다.</p>
    </section>
  </>
}
