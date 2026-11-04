import type { Material } from './searchContracts'

export function MaterialCard({ card }: { card: Material }) {
  return <div className="rf-material">
    <p className="rf-badge">가상 검증자료 · 실제 근거 아님</p>
    <h3>{card.title}</h3><p>{card.summary_text}</p>
    <p className="rf-hint">자료 버전 {card.knowledge_version} · 검토 상태: 가상 검증 전용</p>
    <p>실제 출처·원문 위치: 해당 없음 · 실제 출처 원문을 제공하지 않습니다.</p>
    <h4>적용 조건</h4><ul>{card.applicability_conditions.map(value => <li key={value}>{value}</li>)}</ul>
    <h4>적용 제한</h4><ul>{card.limitations.map(value => <li key={value}>{value}</li>)}</ul>
  </div>
}
