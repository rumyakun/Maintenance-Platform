import { useState } from 'react'
import type { PublicReference } from './contracts'
import '../presentation/references.css'

const sourceKinds = {
  safety_digest: '유사 사례 · 공식 안전사례집',
  accident_report: '유사 사례 · 공식 사고조사 보고서',
  manufacturer_description: '일반 참고 · 제조사 제품 설명',
}

function CitationDetails({ source }: { source: PublicReference['source'] }) {
  return <div className="presentation-reference-details">
    <p>{source.summary}</p>
    <dl>
      <dt>원문 위치</dt><dd>{source.locator}</dd>
      <dt>적용 제한</dt><dd>{source.limitation}</dd>
      <dt>검토 상태</dt><dd>기관 분야 전문가 검토 전 · 자료 버전 {source.reference_version}</dd>
    </dl>
    {source.attribution && <p className="rf-hint">{source.attribution}</p>}
    <a href={source.url} target="_blank" rel="noopener noreferrer">{source.link_label} (새 탭)</a>
    {source.link_hint && <p className="rf-hint">{source.link_hint}</p>}
  </div>
}

export function AdoptedPublicReference({ reference }: { reference: PublicReference }) {
  const { source } = reference
  return <li>
    <strong>{source.title}</strong>
    <p className="rf-compact-data">공개 참고자료 · {sourceKinds[source.source_kind]} · {source.publisher_document}</p>
    <CitationDetails source={source} />
  </li>
}

export function PublicReferences({ references, selection }: {
  references: PublicReference[]
  selection?: { accepted: ReadonlySet<string>; disabled: boolean; toggle: (id: string) => void }
}) {
  const [showAll, setShowAll] = useState(false)
  const matches = references.filter(reference => reference.matches_query)
  const results = showAll ? references : matches
  return <section className="rf-compact-card presentation-references" aria-label="공개 참고자료">
    <h2>공개 참고자료 · {results.length}건</h2>
    {selection && <p>원문 위치와 적용 제한을 확인한 뒤 보고에 참고할 자료를 선택하세요. 채택 {selection.accepted.size}건</p>}
    {!results.length && <p>현재 검색어에 연결된 공개 참고자료가 없습니다.</p>}
    <div className="presentation-reference-list">{results.map(({ match_id, source }) => {
      const accepted = selection?.accepted.has(match_id)
      return <details className="presentation-reference" key={match_id}>
        <summary><span>{sourceKinds[source.source_kind]} · {source.publisher_document}{accepted && ' · 채택됨'}</span><strong>{source.title}</strong></summary>
        <CitationDetails source={source} />
        {selection && <div className="rf-compact-actions presentation-reference-actions">
          <button type="button" className="button button--secondary" disabled={selection.disabled} aria-pressed={accepted}
            onClick={() => selection.toggle(match_id)}>제한 확인 후 채택</button>
        </div>}
      </details>
    })}</div>
    {matches.length < references.length && <button type="button" className="button button--secondary" onClick={() => setShowAll(!showAll)}>
      {showAll ? '검색어 관련 자료만 보기' : `공개 참고자료 전체 ${references.length}건 보기`}
    </button>}
  </section>
}
