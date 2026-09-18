import type { Evidence } from './model'

export const followupQuestions = [
  {
    id: 'measurement',
    title: '차압 또는 압력 변화',
    question: '차압이나 압력 값은 어느 계기나 화면에서, 어떻게 달라졌다고 확인했나요?',
    reason: '계측 위치, 단위와 변화 방향을 관찰 사실과 구분하기 위해 필요합니다.',
    placeholder: '예: 기관실 현장 차압계에서 평소보다 상승한 것으로 관찰',
  },
  {
    id: 'alarm',
    title: '경보와 연관 현상',
    question: '같은 시점에 확인한 경보 또는 냉각수 온도 변화가 있나요?',
    reason: '동시에 관찰된 현상과 전달받은 내용을 나누기 위해 필요합니다.',
    placeholder: '예: 중앙냉각기 출구온도 상승 경보를 화면에서 확인',
  },
  {
    id: 'approvedAction',
    title: '이미 수행된 승인 조치',
    question: '책임자의 지시로 이미 수행된 조치가 있다면 결과만 적어 주세요.',
    reason: '새 조치를 권하지 않고 이미 수행된 승인 조치만 보고 내용에 구분합니다.',
    placeholder: '예: 당직 책임자에게 보고함 (없거나 모르면 미확인 선택)',
  },
] as const

export const evidenceRecords: Evidence[] = [
  {
    id: 'fixture-01',
    type: '가상 검증자료',
    relevance: '직접 관련 — 같은 장비 유형과 현상을 직접 다룸',
    scope: '일부 구성만 일치',
    reviewStatus: '가상 검증 전용',
    title: '해수 스트레이너 차압 변화 관찰 기록 예시',
    identifier: 'FIXTURE-STR-001',
    summary: '차압 변화, 계측 위치, 관찰 시점과 동반 현상을 함께 기록하는 화면 흐름을 검증하기 위한 가상 자료입니다.',
    facts: [
      '차압 변화는 계측 위치와 단위를 함께 기록해야 한다는 예시를 포함합니다.',
      '경보와 온도 변화는 원인 결론이 아니라 같은 시점의 관찰 항목으로 분리합니다.',
    ],
    limitations: [
      '실제 사고자료나 제조사 문서가 아닙니다.',
      '정상 범위, 고장 원인 또는 정비 필요 여부를 판단하는 데 사용할 수 없습니다.',
    ],
    publisher: '프로젝트 화면 검증팀',
    publishedAt: '2026-09-18',
    reviewedAt: '검증 전',
    sourceAvailable: true,
  },
  {
    id: 'fixture-02',
    type: '가상 검증자료',
    relevance: '유사 사례 — 일부 조건이나 결과만 유사함',
    scope: '장비 형식 미확인',
    reviewStatus: '가상 검증 전용',
    title: '스트레이너 관련 보고 항목 구성 예시',
    identifier: 'FIXTURE-STR-002',
    summary: '관찰 사실, 미확인 항목과 이미 수행된 승인 조치를 나누어 표시하는 보고 화면 검증용 자료입니다.',
    facts: [
      '관찰 시각, 장비 표현, 계측값과 동반 경보를 별도 항목으로 나눕니다.',
      '미확인 값과 모순 값은 보고 초안에서도 삭제하지 않습니다.',
    ],
    limitations: [
      '실제 선박 또는 장비 형식과 일치하지 않습니다.',
      '일반 참고 흐름만 검증하며 현장 작업 순서를 포함하지 않습니다.',
    ],
    publisher: '프로젝트 화면 검증팀',
    publishedAt: '2026-09-18',
    reviewedAt: '검증 전',
    sourceAvailable: false,
  },
]

export function getEvidence(id: string | null) {
  return evidenceRecords.find((record) => record.id === id) ?? evidenceRecords[0]
}
