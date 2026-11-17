import { parseResponse, type RequestEnvelope, type WireObject } from '../api/contracts'
import { createSender } from '../api/client'
import { SessionAdapter } from '../api/sessionAdapter'
import { parseInterpretation, type InterpretationRequest, type InterpretationResponse, type InterpretationSender, type Target } from './contracts'

export const source = '  해수 스트레이너 차압은 모릅니다.  '
export function business(req: Partial<RequestEnvelope>, changes: WireObject = {}) {
  return parseResponse({ contract_version: 'v1', request_id: req.request_id, outcome: 'completed', state_code: 'N-01', current_screen: 'SC-02',
    allowed_actions: ['enter_situation', 'end_session', 'sync_state', 'search_knowledge'],
    session: { session_id: req.session_id ?? 'session-test', state_code: 'N-01', current_screen: 'SC-02', current_flow: 'situation',
      created_at: '2026-10-07T00:00:00Z', last_activity_at: '2026-10-07T00:00:00Z', idle_expires_at: '2026-10-07T01:00:00Z', absolute_expires_at: '2026-10-07T02:00:00Z',
      policy_version: 'policy-v1', copy_version: 'copy-v1', knowledge_catalog_version: 'catalog-v1' },
    data: { current_versions: { summary_version: null, knowledge_version: null, selection_version: null, draft_version: null, policy_version: 'policy-v1', catalog_version: 'catalog-v1' },
      ...(req.operation === 'sync_session_state' ? { snapshot: { intake: null, observations: [], current_observation_ids: {}, followups: [], summary: null, knowledge_query: null, matches: [], selections: [], report_draft: null } } : {}) },
    effects: [], input_disposition: 'accepted', replayed: false, ...changes })
}
export function draftValue(raw = source, target: Target = 'situation_intake') {
  return { draft_id: 'draft-test', source_id: 'source-test', source_revision: 'revision-test', target, generation: 1, status: 'review_ready', raw_text: raw,
    candidates: [{ candidate_id: 'candidate-test', field_key: 'measurement_context', status: 'proposed', value_kind: 'unknown', quality_hint: 'unassigned', missing_context: [],
      origin: 'source_rule_omission', evidence: { segment_id: 'SEG_0', start: 0, end: Array.from(raw).length, quote: raw } }],
    warnings: ['MODEL_OMITTED_EXPLICIT_RESOLUTION'], model_version: 'exaone-3.5-2.4b-q4_k_m-142acae', prompt_version: 'selection-8-3-v2', rules_version: 'source-rules-8-3-v2' }
}
export function interpretation(req: InterpretationRequest, changes: object = {}): InterpretationResponse {
  return parseInterpretation({ contract_version: 'interpretation-v1', request_id: req.request_id, generation: 1, status: 'empty', replayed: false, ...changes })
}
export function harness(handler?: (req: InterpretationRequest, index: number) => ReturnType<InterpretationSender>) {
  const bodies: string[] = [], businessBodies: string[] = []
  const sender: InterpretationSender = async body => {
    bodies.push(body)
    const req = JSON.parse(body) as InterpretationRequest
    if (handler) return handler(req, bodies.length)
    return { status: 200, response: interpretation(req, req.operation === 'request_interpretation' ? { status: 'review_ready', draft: draftValue(req.raw_text, req.target) } : {}) }
  }
  let id = 0
  const businessSender = createSender(async (_url, init) => {
    const req = JSON.parse(init!.body as string) as RequestEnvelope
    businessBodies.push(init!.body as string)
    return Response.json(business(req, req.operation === 'end_session' ? { outcome: 'ended', session: null, state_code: null, current_screen: null, allowed_actions: [], data: null } : {}))
  })
  return { adapter: new SessionAdapter(businessSender, () => `request-test-${++id}`, sender), bodies, businessBodies }
}
