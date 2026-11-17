import { useState } from 'react'
import type { Quality, RecordData } from './contracts'
import { Field } from './ReportFields'
import type { IntakeContext } from './intakeModel'

export function ReportIntake({ busy, pendingSource, onAnalyze, onManual, onDirty }: {
  busy: boolean
  pendingSource?: string
  onAnalyze: (source: string, context: IntakeContext) => void
  onManual: (source: string, context: IntakeContext) => void
  onDirty: () => void
}) {
  const [source, setSource] = useState('')
  const [quality, setQuality] = useState<Quality | ''>('')
  const [safety, setSafety] = useState<RecordData['safety']['safety_concern'] | ''>('')
  const [immediate, setImmediate] = useState('')
  const [error, setError] = useState('')
  const context: IntakeContext = {
    quality: quality || undefined,
    safety: safety && immediate ? { safety_concern: safety, immediate_risk_concern: immediate === 'yes' } : undefined,
  }
  return <form className="rf-card rf-editor" onSubmit={event => {
    event.preventDefault()
    if (!source.trim()) { setError('관찰한 상황을 입력해 주세요.'); return }
    if (Boolean(safety) !== Boolean(immediate)) { setError('안전 응답 두 항목을 함께 선택해 주세요.'); return }
    setError('')
    onAnalyze(source, context)
  }}>
    <h1 data-report-title tabIndex={-1}>어떤 상황이 있었나요?</h1>
    <p>관찰한 내용을 적으면 AI가 정리하고, 추가로 필요한 정보를 한 번에 묻습니다.</p>
    {error && <p className="rf-alert" role="alert">{error}</p>}
    <fieldset className="rf-fieldset" disabled={busy}>
      <Field label="관찰한 상황" path="intake.narrative">{id => <textarea id={id} maxLength={1000} rows={5} value={pendingSource ?? source}
        placeholder="예: 약 20분 전 차압 표시계가 흔들리는 사항 발견" onChange={event => { setSource(event.target.value); onDirty() }} />}</Field>
      <details className="rf-help"><summary>안전 응답 및 정보 성격 미리 입력</summary>
        <div className="rf-grid">
          <Field label="현장 위험 징후" path="intake.safety">{id => <select id={id} value={safety} onChange={event => setSafety(event.target.value as typeof safety)}>
            <option value="">나중에 답하기</option><option value="clear">위험 징후를 관찰하지 않음</option><option value="observed">위험 징후를 봄</option><option value="unknown">확인하지 못함</option>
          </select>}</Field>
          <Field label="즉각 위험 우려" path="intake.immediate">{id => <select id={id} value={immediate} onChange={event => setImmediate(event.target.value)}>
            <option value="">나중에 답하기</option><option value="no">지금 위험할 우려가 없음</option><option value="yes">지금 위험할 우려가 있음</option>
          </select>}</Field>
        </div>
        <Field label="원문 전체의 정보 성격" path="intake.quality">{id => <select id={id} value={quality} onChange={event => setQuality(event.target.value as typeof quality)}>
          <option value="">나중에 항목별로 확인</option><option value="observed">직접 관찰</option><option value="received">전달받은 정보</option><option value="estimated">사용자 추정</option>
        </select>}</Field>
      </details>
      <div className="rf-form-actions">
        <button className="button button--primary" type="submit">AI로 상황 검토</button>
        <button className="button button--secondary" type="button" onClick={() => onManual(source, context)}>항목별로 직접 입력</button>
      </div>
    </fieldset>
  </form>
}
