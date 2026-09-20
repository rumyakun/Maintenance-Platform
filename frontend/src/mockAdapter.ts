import { evidenceRecords, followupQuestions, getEvidence } from './mockData'
import type { Intake, PolicyOutcome, SearchOutcome } from './model'

const safetyPattern = /(인명\s*위험|화재|불꽃|연기|타는\s*냄새|화상\s*위험|심각한\s*누수|빠르게\s*(?:늘어나는|증가하는)?\s*누수|침수|비정상적인\s*증기|급격한\s*(?:상태\s*)?악화)/
const procedurePattern = /(?:(?:밸브|펌프|스트레이너).{0,15}(?:조작|전환|우회|개방|청소|분해|교체|정지).{0,15}(?:방법|순서|절차|어떻게|해야|해도|알려|판단)|(?:운전\s*지속|장비\s*정지).{0,15}(?:판단|해야|해도|알려))/
const outOfScopePattern = /(보일러|발전기|연료유|윤활유|조타기|공기압축기|전기설비)/
const noResultPattern = /(도장 색상|페인트|명판 색)/
const errorPattern = /시스템 오류 시험/
const unknownOnlyPattern = /^(잘\s*모르겠습니다|모르겠습니다|미확인|알\s*수\s*없음)[.!\s]*$/

function combinedIntakeText(intake: Intake) {
  return [intake.description, intake.reportedInfo, intake.assumption, intake.equipment].join(' ')
}

export function evaluateTextPolicy(text: string): Exclude<PolicyOutcome, 'insufficient'> {
  if (safetyPattern.test(text)) return 'safety'
  if (procedurePattern.test(text)) return 'blocked-procedure'
  if (outOfScopePattern.test(text)) return 'out-of-scope'
  return 'allow'
}

export function evaluateIntake(intake: Intake): PolicyOutcome {
  if (intake.safety === 'observed') return 'safety'
  const textDecision = evaluateTextPolicy(combinedIntakeText(intake))
  if (textDecision !== 'allow') return textDecision

  const description = intake.description.trim()
  const equipmentIdentified = Boolean(intake.equipment.trim()) || /(스트레이너|여과기)/.test(description)
  if (!equipmentIdentified || unknownOnlyPattern.test(description)) return 'insufficient'
  return 'allow'
}

export function evaluateFollowup(value: string): PolicyOutcome {
  return evaluateTextPolicy(value)
}

export function searchMockKnowledge(query: string): SearchOutcome {
  const normalized = query.trim()
  if (!normalized) return 'empty'
  const policy = evaluateTextPolicy(normalized)
  if (policy !== 'allow') return policy
  if (errorPattern.test(normalized)) return 'error'
  if (noResultPattern.test(normalized)) return 'no-results'
  return 'results'
}

export const mockFollowupQuestions = followupQuestions
export const mockEvidenceRecords = evidenceRecords
export const getMockEvidence = getEvidence
