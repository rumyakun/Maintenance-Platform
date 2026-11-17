import { InvalidResponse } from '../api/contracts'

export type Category = 'fault_knowledge' | 'maintenance_knowledge'
export interface SearchConditions { question: string; category: Category; terms: string[]; safety: { safety_concern: 'clear' | 'observed' | 'unknown'; immediate_risk_concern: boolean } }
export interface Material { match_id: string; knowledge_id: string; knowledge_version: number; title: string; summary_text: string; material_kind: 'synthetic_validation'; review_state: 'synthetic_only'; source_status: 'not_applicable'; applicability_conditions: string[]; limitations: string[] }
export interface MaterialSearch { query_id: string; catalog_version: string; conditions?: SearchConditions; summary_id?: string; summary_version?: number; cards: Material[] }
export interface Selection { selection_id: string; match_id: string; knowledge_version: number; summary_id: string; summary_version: number; limitation_acknowledged: true }
export interface Candidate { candidate_id: string; field: 'category' | 'search_term'; value: string; start: number; end: number; quote: string }
export interface Assistance { assistance_id: string; status: 'pending' | 'review_ready' | 'unavailable'; question?: string; candidates: Candidate[]; error_code?: string }
export interface Review { candidate_id: string; decision: 'accept' | 'edit' | 'omit'; value?: string }
export interface SearchFields { search?: MaterialSearch; selections?: Selection[]; assistance?: Assistance; browse?: true }
export const categoryLabels = { fault_knowledge: '관찰·고장 관련 정보', maintenance_knowledge: '정비·보고 관련 정보' }

type Obj = Record<string, unknown>
function object(v: unknown): Obj { if (!v || typeof v !== 'object' || Array.isArray(v)) throw new InvalidResponse(); return v as Obj }
function keys(o: Obj, names: string[]) { if (Object.keys(o).some(k => !names.includes(k))) throw new InvalidResponse() }
function text(v: unknown): asserts v is string { if (typeof v !== 'string' || !v.trim()) throw new InvalidResponse() }
function list(v: unknown): unknown[] { if (!Array.isArray(v)) throw new InvalidResponse(); return v }
function texts(v: unknown) { const values = list(v); values.forEach(text); return values as string[] }
function positive(v: unknown) { if (!Number.isSafeInteger(v) || Number(v) < 1) throw new InvalidResponse() }
function category(v: unknown) { if (v !== 'fault_knowledge' && v !== 'maintenance_knowledge') throw new InvalidResponse() }
function unique(values: unknown[]) { if (new Set(values).size !== values.length) throw new InvalidResponse() }

export function validateMaterials(value: unknown) {
  const cards = list(value).map(object)
  unique(cards.map(c => c.match_id)); unique(cards.map(c => c.knowledge_id))
  for (const c of cards) {
    keys(c, ['match_id', 'knowledge_id', 'knowledge_version', 'title', 'summary_text', 'material_kind', 'review_state', 'source_status', 'applicability_conditions', 'limitations'])
    for (const k of ['match_id', 'knowledge_id', 'title', 'summary_text']) text(c[k])
    positive(c.knowledge_version); texts(c.applicability_conditions)
    if (!texts(c.limitations).length || c.material_kind !== 'synthetic_validation' || c.review_state !== 'synthetic_only' || c.source_status !== 'not_applicable') throw new InvalidResponse()
  }
  return cards
}

export function validateSearch(snapshot: Obj, summary: Obj | undefined, catalog: unknown) {
  const browse = snapshot.browse === true
  if ('browse' in snapshot && !browse) throw new InvalidResponse()
  if (browse && (snapshot.record || summary || snapshot.draft || snapshot.review)) throw new InvalidResponse()
  const search = snapshot.search === undefined ? undefined : object(snapshot.search)
  let cards: Obj[] = []
  if (search) {
    keys(search, ['query_id', 'catalog_version', 'conditions', 'summary_id', 'summary_version', 'cards'])
    text(search.query_id); text(search.catalog_version)
    if (search.catalog_version !== catalog) throw new InvalidResponse()
    if (browse ? search.summary_id !== undefined || search.summary_version !== undefined : !summary?.confirmed || search.summary_id !== summary.summary_id || search.summary_version !== summary.summary_version) throw new InvalidResponse()
    if (search.conditions !== undefined) {
      const input = object(search.conditions); keys(input, ['question', 'category', 'terms', 'safety'])
      text(input.question); if (Array.from(input.question).length > 1000) throw new InvalidResponse(); category(input.category)
      const terms = texts(input.terms); unique(terms); if (!terms.length || terms.length > 6) throw new InvalidResponse()
      const safety = object(input.safety); keys(safety, ['safety_concern', 'immediate_risk_concern'])
      if (!['clear', 'observed', 'unknown'].includes(String(safety.safety_concern)) || typeof safety.immediate_risk_concern !== 'boolean') throw new InvalidResponse()
    } else if (browse) throw new InvalidResponse()
    cards = validateMaterials(search.cards)
  }
  const selections = snapshot.selections === undefined ? [] : list(snapshot.selections).map(object)
  if (browse && selections.length) throw new InvalidResponse()
  unique(selections.map(s => s.selection_id)); unique(selections.map(s => s.match_id))
  for (const s of selections) {
    keys(s, ['selection_id', 'match_id', 'knowledge_version', 'summary_id', 'summary_version', 'limitation_acknowledged'])
    text(s.selection_id); text(s.match_id); positive(s.knowledge_version)
    const card = cards.find(c => c.match_id === s.match_id)
    if (!card || s.knowledge_version !== card.knowledge_version || !summary?.confirmed || s.summary_id !== summary.summary_id || s.summary_version !== summary.summary_version || s.limitation_acknowledged !== true) throw new InvalidResponse()
  }
  if (JSON.stringify(texts(snapshot.evidence_selection_refs)) !== JSON.stringify(selections.map(s => s.selection_id))) throw new InvalidResponse()
  if (snapshot.assistance !== undefined) {
    if (!browse && !summary?.confirmed) throw new InvalidResponse()
    const a = object(snapshot.assistance); keys(a, ['assistance_id', 'status', 'question', 'candidates', 'error_code']); text(a.assistance_id)
    if (!['pending', 'review_ready', 'unavailable'].includes(String(a.status))) throw new InvalidResponse()
    const candidates = list(a.candidates).map(object); if (candidates.length > 16) throw new InvalidResponse()
    unique(candidates.map(c => c.candidate_id))
    if (a.status === 'unavailable') {
      text(a.error_code); if (a.question !== undefined || candidates.length) throw new InvalidResponse()
    } else {
      text(a.question); if (a.error_code !== undefined || a.status === 'pending' && candidates.length) throw new InvalidResponse()
      const chars = Array.from(a.question); if (chars.length > 1000) throw new InvalidResponse()
      for (const c of candidates) {
        keys(c, ['candidate_id', 'field', 'value', 'start', 'end', 'quote']); text(c.candidate_id); text(c.value); text(c.quote)
        if (!Number.isSafeInteger(c.start) || !Number.isSafeInteger(c.end) || Number(c.start) < 0 || Number(c.end) <= Number(c.start) || Number(c.end) > chars.length || chars.slice(Number(c.start), Number(c.end)).join('') !== c.quote) throw new InvalidResponse()
        if (c.field === 'category') {
          category(c.value)
          const pattern = c.value === 'fault_knowledge' ? /^(관찰[·ㆍ/]고장|고장 관련|관찰 관련|이상 현상)$/ : /^(정비[·ㆍ/]보고|보고 항목|보고 자료|정비 관련)$/
          if (!pattern.test(c.quote)) throw new InvalidResponse()
        } else if (c.field !== 'search_term' || c.value !== c.quote || !/^(스트레이너|차압|압력|온도|경보|알람|진동|소음|누설|막힘|청소|정비|원인)$/.test(c.value)) throw new InvalidResponse()
      }
    }
  }
}
