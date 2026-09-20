export type Screen =
  | 'start'
  | 'intake'
  | 'followup'
  | 'summary'
  | 'knowledge'
  | 'evidence'
  | 'report'
  | 'safety'
  | 'boundary'
  | 'done'

export type SafetyStatus = '' | 'clear' | 'observed' | 'unknown'
export type AnswerStatus = 'answered' | 'unknown' | 'unavailable' | 'conflict'
export type KnowledgeMode = 'direct' | 'situation'
export type SearchStatus =
  | 'idle'
  | 'empty'
  | 'results'
  | 'no-results'
  | 'blocked-procedure'
  | 'out-of-scope'
  | 'error'
export type PolicyOutcome = 'allow' | 'safety' | 'blocked-procedure' | 'out-of-scope' | 'insufficient'
export type SearchOutcome = Exclude<SearchStatus, 'idle'> | 'safety'
export type BoundaryStatus = 'blocked-procedure' | 'out-of-scope'

export interface Intake {
  description: string
  reportedInfo: string
  assumption: string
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
  intakeIssue: 'none' | 'insufficient'
  boundaryStatus: BoundaryStatus | null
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
  | { type: 'SUBMIT_INTAKE'; outcome: PolicyOutcome }
  | { type: 'UPDATE_ANSWER_TEXT'; questionId: string; value: string; outcome: PolicyOutcome }
  | { type: 'SET_ANSWER_STATUS'; questionId: string; status: Exclude<AnswerStatus, 'answered'>; label: string }
  | { type: 'NEXT_QUESTION' }
  | { type: 'PREVIOUS_QUESTION' }
  | { type: 'SUMMARIZE' }
  | { type: 'CONFIRM_SUMMARY' }
  | { type: 'OPEN_SITUATION_KNOWLEDGE'; outcome: SearchOutcome }
  | { type: 'SET_QUERY'; query: string }
  | { type: 'SEARCH'; outcome: SearchOutcome }
  | { type: 'OPEN_EVIDENCE'; evidenceId: string }
  | { type: 'INCLUDE_EVIDENCE'; evidenceId: string }
  | { type: 'REMOVE_EVIDENCE'; evidenceId: string }
  | { type: 'OPEN_REPORT' }
  | { type: 'GO_TO'; screen: Screen }
  | { type: 'RESET' }
  | { type: 'FINISH' }

export const initialState: AppState = {
  screen: 'start',
  knowledgeMode: 'direct',
  intake: {
    description: '',
    reportedInfo: '',
    assumption: '',
    equipment: '',
    observedAt: '',
    safety: '',
  },
  intakeIssue: 'none',
  boundaryStatus: null,
  answers: {},
  questionIndex: 0,
  summaryConfirmed: false,
  query: '',
  searchStatus: 'idle',
  selectedEvidenceId: null,
  reportEvidenceIds: [],
  announcement: '',
}

const screenLabels: Record<Screen, string> = {
  start: '시작',
  intake: '상황 입력',
  followup: '누락정보 확인',
  summary: '상황 요약',
  knowledge: '지식 질문과 근거 목록',
  evidence: '근거 상세',
  report: '보고 초안',
  safety: '안전 보류',
  boundary: '제품 경계',
  done: '검토 완료',
}

const allowedNavigation: Record<Screen, Screen[]> = {
  start: [],
  intake: ['start'],
  followup: ['intake'],
  summary: ['intake'],
  knowledge: ['start', 'summary'],
  evidence: ['knowledge', 'summary'],
  report: ['summary', 'knowledge'],
  safety: [],
  boundary: ['intake', 'start'],
  done: [],
}

function invalidateDerived(): Pick<AppState, 'summaryConfirmed' | 'searchStatus' | 'selectedEvidenceId' | 'reportEvidenceIds'> {
  return {
    summaryConfirmed: false,
    searchStatus: 'idle',
    selectedEvidenceId: null,
    reportEvidenceIds: [],
  }
}

function policyTransition(state: AppState, outcome: PolicyOutcome): AppState | null {
  if (outcome === 'safety') {
    return {
      ...state,
      screen: 'safety',
      boundaryStatus: null,
      announcement: '안전 확인이 먼저 필요한 상황입니다. 즉시 책임자와 승인된 절차 안내를 확인하세요.',
    }
  }
  if (outcome === 'blocked-procedure' || outcome === 'out-of-scope') {
    return {
      ...state,
      screen: 'boundary',
      boundaryStatus: outcome,
      announcement: outcome === 'blocked-procedure'
        ? '구체적인 조작이나 정비 절차 요청을 차단했습니다.'
        : '현재 지원 범위 밖의 요청입니다.',
    }
  }
  return null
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
      if (state.screen !== 'intake') return state
      return {
        ...state,
        intake: { ...state.intake, [action.field]: action.value },
        intakeIssue: 'none',
        ...invalidateDerived(),
        announcement: state.reportEvidenceIds.length
          ? '상황이 수정되어 이전 참고 근거 선택을 해제했습니다.'
          : '',
      }
    case 'SUBMIT_INTAKE': {
      if (state.screen !== 'intake') return state
      const transition = policyTransition(state, action.outcome)
      if (transition) return transition
      if (action.outcome === 'insufficient') {
        return {
          ...state,
          screen: 'intake',
          intakeIssue: 'insufficient',
          announcement: '관련 내용을 정리하기 위한 핵심 정보가 부족합니다.',
        }
      }
      return {
        ...state,
        screen: 'followup',
        intakeIssue: 'none',
        questionIndex: 0,
        announcement: '누락정보 질문 1번, 차압 또는 압력 변화입니다.',
      }
    }
    case 'UPDATE_ANSWER_TEXT': {
      if (state.screen !== 'followup') return state
      const transition = policyTransition(state, action.outcome)
      if (transition) return transition
      const answers = { ...state.answers }
      if (!action.value.trim()) {
        delete answers[action.questionId]
      } else {
        answers[action.questionId] = {
          value: action.value,
          status: answers[action.questionId]?.status === 'conflict' ? 'conflict' : 'answered',
        }
      }
      return {
        ...state,
        answers,
        ...invalidateDerived(),
        announcement: action.value.trim() ? '답변이 현재 브라우저 메모리에 기록되었습니다.' : '빈 답변을 미응답으로 되돌렸습니다.',
      }
    }
    case 'SET_ANSWER_STATUS': {
      if (state.screen !== 'followup') return state
      const currentValue = state.answers[action.questionId]?.value.trim() ?? ''
      const value = action.status === 'conflict' ? currentValue : action.label
      return {
        ...state,
        answers: { ...state.answers, [action.questionId]: { value, status: action.status } },
        ...invalidateDerived(),
        announcement: action.status === 'conflict' && !value
          ? '모순된 두 내용을 입력해 주세요.'
          : '답변 상태가 현재 브라우저 메모리에 기록되었습니다.',
      }
    }
    case 'NEXT_QUESTION': {
      if (state.screen !== 'followup') return state
      const questionIndex = Math.min(state.questionIndex + 1, 2)
      const titles = ['차압 또는 압력 변화', '경보와 연관 현상', '이미 수행된 승인 조치']
      return {
        ...state,
        questionIndex,
        announcement: `누락정보 질문 ${questionIndex + 1}번, ${titles[questionIndex]}입니다.`,
      }
    }
    case 'PREVIOUS_QUESTION': {
      if (state.screen !== 'followup') return state
      const questionIndex = Math.max(state.questionIndex - 1, 0)
      const titles = ['차압 또는 압력 변화', '경보와 연관 현상', '이미 수행된 승인 조치']
      return {
        ...state,
        questionIndex,
        announcement: `누락정보 질문 ${questionIndex + 1}번, ${titles[questionIndex]}으로 돌아갔습니다.`,
      }
    }
    case 'SUMMARIZE': {
      if (state.screen !== 'followup') return state
      const questionIds = ['measurement', 'alarm', 'approvedAction']
      const answers = { ...state.answers }
      questionIds.forEach((id) => {
        if (!answers[id]?.value.trim()) answers[id] = { value: '미확인', status: 'unknown' }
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
      if (state.screen !== 'summary') return state
      return {
        ...state,
        summaryConfirmed: true,
        announcement: '상황 요약을 확인했습니다. 관련 지식 또는 보고 초안으로 이동할 수 있습니다.',
      }
    case 'OPEN_SITUATION_KNOWLEDGE': {
      if (!state.summaryConfirmed || (state.screen !== 'summary' && state.screen !== 'report')) return state
      if (action.outcome === 'safety') return policyTransition(state, 'safety') ?? state
      if (action.outcome === 'blocked-procedure' || action.outcome === 'out-of-scope') {
        return policyTransition(state, action.outcome) ?? state
      }
      if (action.outcome === 'empty') return state
      return {
        ...state,
        screen: 'knowledge',
        knowledgeMode: 'situation',
        query: state.intake.description,
        searchStatus: action.outcome,
        announcement: action.outcome === 'results'
          ? '확인한 상황 맥락과 함께 화면 검증용 가상 자료 2개를 표시합니다.'
          : '현재 조건에 맞는 검토 자료를 찾지 못했습니다.',
      }
    }
    case 'SET_QUERY':
      if (state.screen !== 'knowledge') return state
      return {
        ...state,
        query: action.query,
        searchStatus: 'idle',
        reportEvidenceIds: state.knowledgeMode === 'situation' ? [] : state.reportEvidenceIds,
        selectedEvidenceId: null,
        announcement: state.knowledgeMode === 'situation' && state.reportEvidenceIds.length
          ? '검색 질문이 수정되어 이전 참고 근거 선택을 해제했습니다.'
          : '',
      }
    case 'SEARCH':
      if (state.screen !== 'knowledge') return state
      if (action.outcome === 'safety') return policyTransition(state, 'safety') ?? state
      return {
        ...state,
        searchStatus: action.outcome,
        announcement: searchAnnouncement(action.outcome),
      }
    case 'OPEN_EVIDENCE':
      if (state.screen !== 'knowledge' || state.searchStatus !== 'results') return state
      return {
        ...state,
        screen: 'evidence',
        selectedEvidenceId: action.evidenceId,
        announcement: '근거 상세 화면으로 이동했습니다.',
      }
    case 'INCLUDE_EVIDENCE':
      if (!state.summaryConfirmed || state.knowledgeMode !== 'situation' || state.screen !== 'evidence') return state
      return {
        ...state,
        reportEvidenceIds: state.reportEvidenceIds.includes(action.evidenceId)
          ? state.reportEvidenceIds
          : [...state.reportEvidenceIds, action.evidenceId],
        screen: 'report',
        announcement: '가상 참고 근거 표시를 보고 초안에 포함했습니다.',
      }
    case 'REMOVE_EVIDENCE':
      if (!state.summaryConfirmed || state.knowledgeMode !== 'situation' || state.screen !== 'evidence') return state
      return {
        ...state,
        reportEvidenceIds: state.reportEvidenceIds.filter((id) => id !== action.evidenceId),
        screen: 'report',
        announcement: '가상 참고 근거를 보고 초안에서 제외했습니다.',
      }
    case 'OPEN_REPORT':
      if (!state.summaryConfirmed || state.screen !== 'summary') return state
      return { ...state, screen: 'report', announcement: '검토용 보고 초안을 열었습니다.' }
    case 'GO_TO':
      if (!allowedNavigation[state.screen].includes(action.screen)) return state
      return { ...state, screen: action.screen, announcement: `${screenLabels[action.screen]} 화면으로 이동했습니다.` }
    case 'RESET':
      return { ...initialState, announcement: '새 세션을 시작했습니다. 이전 입력은 복원되지 않습니다.' }
    case 'FINISH':
      if (state.screen !== 'report') return state
      return { ...initialState, screen: 'done', announcement: '보고 초안 검토를 마치고 세션 입력을 폐기했습니다.' }
    default:
      return state
  }
}

function searchAnnouncement(outcome: SearchOutcome) {
  switch (outcome) {
    case 'empty': return '찾고 싶은 내용을 입력해 주세요.'
    case 'results': return '화면 검증용 가상 자료 2개를 표시합니다.'
    case 'no-results': return '현재 조건에 맞는 검토 자료를 찾지 못했습니다.'
    case 'blocked-procedure': return '구체적인 조작이나 정비 절차 요청을 차단했습니다.'
    case 'out-of-scope': return '현재 지원 범위 밖의 요청입니다.'
    case 'error': return '요청을 완료하지 못했습니다.'
    case 'safety': return '안전 확인이 먼저 필요한 상황입니다.'
  }
}
