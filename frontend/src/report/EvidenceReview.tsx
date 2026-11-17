import { useState } from 'react'
import type { MaterialDecision } from './contracts'
import { MaterialCard } from './MaterialCard'
import { Field } from './ReportFields'
import type { Material } from './searchContracts'

export function EvidenceReview({ cards, disabled, onSubmit, onEdit }: {
  cards: Material[]
  disabled: boolean
  onSubmit: (decisions: MaterialDecision[]) => void
  onEdit: () => void
}) {
  const [choices, setChoices] = useState<Record<string, MaterialDecision['decision']>>({})
  return <form className="rf-editor" onSubmit={event => {
    event.preventDefault()
    if (!cards.every(card => choices[card.match_id])) return
    onSubmit(cards.map(({ match_id }) => choices[match_id] === 'accept'
      ? { match_id, decision: 'accept', limitation_acknowledged: true } : { match_id, decision: 'omit' }))
  }}>
    <div className="rf-page-heading"><div><h1 data-report-title tabIndex={-1}>AI가 제안한 근거 후보</h1>
      <p>첫 관찰 내용을 바탕으로 찾은 가상 검증자료입니다. 적용 조건과 제한을 확인하고 각 후보를 채택하거나 폐기하세요.</p></div></div>
    <fieldset className="rf-fieldset" disabled={disabled}>
      {!cards.length && <p className="rf-empty">현재 가상 자료에서 제안된 후보가 없습니다.</p>}
      {cards.map((card, index) => <section className="rf-card" key={card.match_id}>
        <MaterialCard card={card} />
        <Field label={`${card.title} 검토`} path={`materials.${index}`}>{id => <select id={id} value={choices[card.match_id] ?? ''}
          onChange={event => setChoices({ ...choices, [card.match_id]: event.target.value as MaterialDecision['decision'] })}>
          <option value="" disabled hidden>채택 또는 폐기를 선택해 주세요</option>
          <option value="accept">적용 제한을 확인하고 채택</option>
          <option value="omit">폐기</option>
        </select>}</Field>
      </section>)}
      <div className="rf-form-actions">
        <button className="button button--primary" type="submit" disabled={!cards.every(card => choices[card.match_id])}>초안 완성</button>
        <button className="button button--secondary" type="button" onClick={onEdit}>기록 수정</button>
      </div>
    </fieldset>
  </form>
}
