import { useState } from 'react'
import type { Category, SearchConditions } from '../report/searchContracts'
import './references.css'

type PublicReference = {
  title: string
  source: string
  kind: string
  locator: string
  summary: string
  limitation: string
  href: string
  category: Category
  keywords: string[]
  linkLabel?: string
  linkHint?: string
  attribution?: string
}

const references: PublicReference[] = [
  {
    title: '스트레이너 이물질과 냉각수 흐름 감소',
    source: 'MAIB Safety Digest 1/2023',
    kind: '공식 안전사례집',
    locator: '인쇄 4쪽, 사례 1',
    summary: '소형 연안 여객선에서 추진기관 과열이 기록됐다. 사례집은 해수 스트레이너에 쌓인 이물질 때문에 엔진으로 가는 냉각수가 줄었다고 설명한다.',
    limitation: '이 사건에는 차압 수치나 정상 범위가 제시되지 않는다. 발표 사례의 차압 표시 변화만으로 같은 원인을 판단할 수 없다.',
    href: 'https://assets.publishing.service.gov.uk/media/642aa9107de82b0012313468/2023-SD1-SafetyDigest.pdf#page=6',
    category: 'fault_knowledge',
    keywords: ['차압', '압력', '스트레이너', '막힘', '이물질', '부유물', '유량', '냉각수', '온도', '과열'],
    attribution: '© Crown copyright 2023 · Marine Accident Investigation Branch',
  },
  {
    title: '조사에서 스트레이너 막힘 가설을 배제한 사례',
    source: 'MAIB 사고조사 보고서 5/2009',
    kind: '공식 사고조사 보고서',
    locator: '§2.3.3, 인쇄 41–42쪽 · §1.10.2, 표 1',
    summary: '조사기관은 흡입 스트레이너의 막힘 가능성을 검토했다. 취수부 검사, 펌프 성능 시험과 주기관 해수 저압 경보 기록을 대조해 이 가설을 배제했다.',
    limitation: '가설을 배제한 근거는 해당 사고의 계통과 시험에 적용된다. 현재 스트레이너의 상태나 정상 차압을 판정할 수 없다.',
    href: 'https://www.gov.uk/maib-reports',
    linkLabel: 'MAIB 공식 보고서 검색 열기',
    linkHint: '사고일 2008년 6월 29일로 좁혀 Warrenpoint Harbour의 보고서 5/2009를 찾을 수 있습니다.',
    category: 'fault_knowledge',
    keywords: ['차압', '압력', '스트레이너', '막힘', '냉각수', '유량', '경보', '펌프', '과열'],
  },
  {
    title: '해수 스트레이너 덮개 이탈과 기관실 침수',
    source: 'MAIB Safety Digest 3/1995',
    kind: '공식 안전사례집',
    locator: '인쇄 12쪽, 사례 6 · Narrative',
    summary: '기관실 침수 후 조사에서 해수 스트레이너 덮개를 고정하는 부재가 파손되고 덮개가 제 위치에서 벗어난 상태가 확인됐다.',
    limitation: '체결부 손상과 침수 사례에 해당한다. 막힘이나 차압 표시 변화의 근거로 적용할 수 없다.',
    href: 'https://assets.publishing.service.gov.uk/media/5e81dcd5e90e0706f38966fe/1995-SD3-MAIBSafetyDigest.pdf#page=12',
    category: 'fault_knowledge',
    keywords: ['스트레이너', '덮개', '이탈', '침수', '누수', '체결', '파손'],
  },
  {
    title: 'PERKO 0594 복식 취수 스트레이너의 구성',
    source: 'PERKO 0594 · Duplex Intake Water Strainer',
    kind: '제조사 제품 설명',
    locator: 'Product Description',
    summary: '제조사는 0594 모델이 여과 바스켓 두 개와 제품에 내장된 밸브로 구성된다고 설명한다.',
    limitation: '0594 모델에 한정된 구조 설명이다. 발표 사례의 설치 모델·배관이나 다른 제품의 차압 기준을 확인해 주지 않는다.',
    href: 'https://www.perko.com/catalog/underwater_hardware/41/duplex_intake_water_strainer/',
    category: 'maintenance_knowledge',
    keywords: ['스트레이너', '복식', '구조', '제조사', '바스켓', '0594', 'perko'],
  },
  {
    title: 'GROCO 932 복식 스트레이너의 구성',
    source: 'GROCO · 932 Series Duplex',
    kind: '제조사 제품 설명',
    locator: 'The Concept',
    summary: '제조사는 932 시리즈를 계통의 흡입 측에 설치하는 복식 스트레이너로 소개하며 제품 중앙에 밸브가 배치된 구성을 설명한다.',
    limitation: '932 시리즈의 제품 설명이다. 실제 설치 모델과 배관이 확인되어야 현장에서 참고할 수 있다.',
    href: 'https://www.groco.net/products/raw-water-strainers/basket-strainer/932-duplex-series',
    category: 'maintenance_knowledge',
    keywords: ['스트레이너', '복식', '구조', '제조사', '흡입', '932', 'groco'],
  },
]

function ReferenceCard({ reference }: { reference: PublicReference }) {
  return <details className="presentation-reference">
    <summary><span>{reference.kind} · {reference.source}</span><strong>{reference.title}</strong></summary>
    <div className="presentation-reference-details">
      <p>{reference.summary}</p>
      <dl><dt>원문 위치</dt><dd>{reference.locator}</dd><dt>적용 제한</dt><dd>{reference.limitation}</dd></dl>
      {reference.attribution && <p className="rf-hint">{reference.attribution}</p>}
      <a href={reference.href} target="_blank" rel="noopener noreferrer">{reference.linkLabel ?? '공식 원문 열기'} (새 탭)</a>
      {reference.linkHint && <p className="rf-hint">{reference.linkHint}</p>}
    </div>
  </details>
}

export function PublicReferences({ conditions }: { conditions?: SearchConditions }) {
  const [showAll, setShowAll] = useState(false)
  const terms = conditions?.terms.map(term => term.normalize('NFKC').toLowerCase()) ?? []
  const results = conditions && !showAll
    ? references.filter(reference => reference.category === conditions.category &&
        terms.some(term => reference.keywords.some(keyword => term.includes(keyword))))
    : references
  return <section className="rf-card presentation-references" aria-label="공개 참고자료">
    <h2>공개 참고자료 · {results.length}건</h2>
    <p>발표용으로 정리한 공개 원문 요약입니다. 기관 분야 전문가 검토 전이며, 원문 위치와 적용 제한을 함께 표시합니다.</p>
    {conditions && <p className="rf-hint">보고 초안의 자료 연결은 가상 검증자료에서 시연할 수 있습니다.</p>}
    {!results.length && <p>현재 검색어에 연결된 공개 참고자료가 없습니다.</p>}
    <div className="presentation-reference-list">{results.map(reference => <ReferenceCard key={reference.source} reference={reference} />)}</div>
    {conditions && <button type="button" className="button button--secondary" onClick={() => setShowAll(!showAll)}>
      {showAll ? '검색어 관련 자료만 보기' : `공개 참고자료 전체 ${references.length}건 보기`}
    </button>}
  </section>
}
