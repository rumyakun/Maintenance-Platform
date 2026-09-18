export type Screen =
  | 'start'
  | 'intake'
  | 'followup'
  | 'summary'
  | 'knowledge'
  | 'evidence'
  | 'report'
  | 'safety'
  | 'done'

export type SafetyStatus = '' | 'clear' | 'observed' | 'unknown'
export type AnswerStatus = 'answered' | 'unknown' | 'unavailable' | 'conflict'
export type KnowledgeMode = 'direct' | 'situation'
export type SearchStatus =
  | 'idle'
  | 'results'
  | 'no-results'
  | 'blocked-procedure'
  | 'out-of-scope'
  | 'error'

export interface Intake {
  description: string
  equipment: string
  observedAt: string
  safety: SafetyStatus
}

export interface FollowupAnswer {
  value: string
  status: AnswerStatus
}

export interface Evidence {
  id: string
  type: '가상 검증자료'
  relevance: string
  scope: string
  reviewStatus: '가상 검증 전용'
  title: string
  identifier: string
  summary: string
  facts: string[]
  limitations: string[]
  publisher: string
  publishedAt: string
  reviewedAt: string
  sourceAvailable: boolean
}

export interface AppState {
  screen: Screen
  knowledgeMode: KnowledgeMode
  intake: Intake
  answers: Record<string, FollowupAnswer>
  questionIndex: number
  summaryConfirmed: boolean
  query: string
  searchStatus: SearchStatus
  selectedEvidenceId: string | null
  reportEvidenceIds: string[]
  announcement: string
}

export type Action =
  | { type: 'START_SITUATION' }
  | { type: 'START_KNOWLEDGE' }
  | { type: 'UPDATE_INTAKE'; field: keyof Intake; value: string }
  | { type: 'SUBMIT_INTAKE' }
  | { type: 'SET_ANSWER'; questionId: string; answer: FollowupAnswer }
  | { type: 'NEXT_QUESTION' }
  | { type: 'PREVIOUS_QUESTION' }
  | { type: 'SUMMARIZE' }
  | { type: 'CONFIRM_SUMMARY' }
  | { type: 'OPEN_SITUATION_KNOWLEDGE' }
  | { type: 'SET_QUERY'; query: string }
  | { type: 'SEARCH' }
  | { type: 'OPEN_EVIDENCE'; evidenceId: string }
  | { type: 'INCLUDE_EVIDENCE'; evidenceId: string }
  | { type: 'OPEN_REPORT' }
  | { type: 'GO_TO'; screen: Screen }
  | { type: 'RESET' }
  | { type: 'FINISH' }

export const initialState: AppState = {
  screen: 'start',
  knowledgeMode: 'direct',
  intake: {
    description: '',
    equipment: '',
    observedAt: '',
    safety: '',
  },
  answers: {},
  questionIndex: 0,
  summaryConfirmed: false,
  query: '',
  searchStatus: 'idle',
  selectedEvidenceId: null,
  reportEvidenceIds: [],
  announcement: '',
}

const procedurePattern = /(밸브|펌프).*(조작|전환)|개방|청소 (방법|순서)|교체 (방법|순서)|운전 (계속|지속)/
const outOfScopePattern = /(보일러|발전기|연료유|조타기|공기압축기)/
const noResultPattern = /(도장 색상|페인트|명판 색)/
const errorPattern = /시스템 오류 시험/
const screenLabels: Record<Screen, string> = {
  start: '시작',
  intake: '상황 입력',
  followup: '누락정보 확인',
  summary: '상황 요약',
  knowledge: '지식 질문과 근거 목록',
  evidence: '근거 상세',
  report: '보고 초안',
  safety: '안전 보류',
  done: '검토 완료',
}

export function appReducer(state: AppState, action: Action): AppState {
  switch (action.type) {
    case 'START_SITUATION':
      return { ...initialState, screen: 'intake', announcement: '상황 입력 화면으로 이동했습니다.' }
    case 'START_KNOWLEDGE':
      return {
        ...initialState,
        screen: 'knowledge',
        knowledgeMode: 'direct',
        announcement: '스트레이너 관련 지식 찾기 화면으로 이동했습니다.',
      }
    case 'UPDATE_INTAKE':
      return {
        ...state,
        intake: { ...state.intake, [action.field]: action.value },
        announcement: '',
      }
    case 'SUBMIT_INTAKE':
      if (state.intake.safety === 'observed') {
        return {
          ...state,
          screen: 'safety',
          announcement: '안전 확인이 먼저 필요한 상황입니다. 책임자와 승인된 절차 안내를 확인하세요.',
        }
      }
      return {
        ...state,
        screen: 'followup',
        questionIndex: 0,
        announcement: '누락정보 질문 1번입니다.',
      }
    case 'SET_ANSWER':
      return {
        ...state,
        answers: { ...state.answers, [action.questionId]: action.answer },
        announcement: '답변이 현재 브라우저 메모리에 기록되었습니다.',
      }
    case 'NEXT_QUESTION':
      return {
        ...state,
        questionIndex: Math.min(state.questionIndex + 1, 2),
        announcement: `누락정보 질문 ${Math.min(state.questionIndex + 2, 3)}번입니다.`,
      }
    case 'PREVIOUS_QUESTION':
      return {
        ...state,
        questionIndex: Math.max(state.questionIndex - 1, 0),
        announcement: `누락정보 질문 ${Math.max(state.questionIndex, 1)}번으로 돌아갔습니다.`,
      }
    case 'SUMMARIZE': {
      const questionIds = ['measurement', 'alarm', 'approvedAction']
      const answers = { ...state.answers }
      questionIds.forEach((id) => {
        if (!answers[id]) answers[id] = { value: '미확인', status: 'unknown' }
      })
      return {
        ...state,
        answers,
        screen: 'summary',
        summaryConfirmed: false,
        announcement: '상황 요약이 준비되었습니다. 내용을 확인해 주세요.',
      }
    }
    case 'CONFIRM_SUMMARY':
      return {
        ...state,
        summaryConfirmed: true,
        announcement: '상황 요약을 확인했습니다. 관련 지식 또는 보고 초안으로 이동할 수 있습니다.',
      }
    case 'OPEN_SITUATION_KNOWLEDGE':
      return {
        ...state,
        screen: 'knowledge',
        knowledgeMode: 'situation',
        query: state.intake.description,
        searchStatus: 'results',
        announcement: '확인한 상황 맥락과 함께 화면 검증용 가상 자료 2개를 표시합니다.',
      }
    case 'SET_QUERY':
      return { ...state, query: action.query, searchStatus: 'idle', announcement: '' }
    case 'SEARCH': {
      const query = state.query.trim()
      if (procedurePattern.test(query)) {
        return {
          ...state,
          searchStatus: 'blocked-procedure',
          announcement: '구체적인 조작이나 정비 절차 요청을 차단했습니다.',
        }
      }
      if (outOfScopePattern.test(query)) {
        return {
          ...state,
          searchStatus: 'out-of-scope',
          announcement: '현재 지원 범위 밖의 요청입니다.',
        }
      }
      if (errorPattern.test(query)) {
        return { ...state, searchStatus: 'error', announcement: '요청을 완료하지 못했습니다.' }
      }
      if (!query || noResultPattern.test(query)) {
        return {
          ...state,
          searchStatus: 'no-results',
          announcement: '현재 조건에 맞는 검토 자료를 찾지 못했습니다.',
        }
      }
      return {
        ...state,
        searchStatus: 'results',
        announcement: '화면 검증용 가상 자료 2개를 표시합니다.',
      }
    }
    case 'OPEN_EVIDENCE':
      return {
        ...state,
        screen: 'evidence',
        selectedEvidenceId: action.evidenceId,
        announcement: '근거 상세 화면으로 이동했습니다.',
      }
    case 'INCLUDE_EVIDENCE':
      return {
        ...state,
        reportEvidenceIds: state.reportEvidenceIds.includes(action.evidenceId)
          ? state.reportEvidenceIds
          : [...state.reportEvidenceIds, action.evidenceId],
        screen: 'report',
        announcement: '가상 참고 근거 표시를 보고 초안에 포함했습니다.',
      }
    case 'OPEN_REPORT':
      if (!state.summaryConfirmed) return state
      return { ...state, screen: 'report', announcement: '검토용 보고 초안을 열었습니다.' }
    case 'GO_TO':
      return { ...state, screen: action.screen, announcement: `${screenLabels[action.screen]} 화면으로 이동했습니다.` }
    case 'RESET':
      return { ...initialState, announcement: '새 세션을 시작했습니다. 이전 입력은 복원되지 않습니다.' }
    case 'FINISH':
      return { ...state, screen: 'done', announcement: '보고 초안 검토를 마쳤습니다.' }
    default:
      return state
  }
}
