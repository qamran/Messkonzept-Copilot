import { apiFetch } from '@/lib/api'

// MKC-36: the advisor API's JSON (backend `mkc.advisor.facts` and `mkc.advisor.questions`).

/** The longest site description the backend takes (`MAX_TEXT_CHARS`). */
export const MAX_TEXT_CHARS = 2000

export type FactKey =
  | 'pv.kwp'
  | 'pv.feed_in'
  | 'pv.generation_metered'
  | 'pv.several_plants'
  | 'pv.delimitation'
  | 'battery.present'
  | 'battery.inverter'
  | 'sve.modul14a'
  | 'extra_households'

export type FeedIn = 'surplus' | 'full'
export type Inverter = 'shared' | 'separate'
export type SveType = 'heat_pump' | 'wallbox' | 'other'
/** §14a Modul 3 is out of scope (design section 7). */
export type Modul14a = 1 | 2

export interface Pv {
  kwp: number | null
  feed_in: FeedIn | null
  generation_metered: boolean | null
  /** MKC-317: several generation plants, each measured; optional (older bodies lack it). */
  several_plants?: boolean | null
  /** MKC-317: a delimitation measurement (Abgrenzungsmessung) between the plants. */
  delimitation?: boolean | null
}

export interface Battery {
  present: boolean
  inverter: Inverter | null
}

export interface Sve {
  type: SveType
  modul14a: Modul14a | null
}

export interface ScopeNote {
  reason: 'modul3' | 'plug_in_pv' | 'commercial' | 'medium_voltage' | 'off_topic'
  message: string
}

/** MKC-47: text the injection guard flagged, with the text as sent (backend `Flagged`). */
export interface Flagged {
  text: string
  source: 'user_input' | 'retrieved' | 'extracted'
}

/** MKC-47: a decision that guards the advisor (backend `Guard`). */
export type Guard = 'scope' | 'stated' | 'injection'

export interface SiteFacts {
  operator_id: string
  pv: Pv | null
  battery: Battery | null
  sve: Sve[]
  extra_households: number | null
  unknown: FactKey[]
  out_of_scope: ScopeNote[]
  /** MKC-47: flagged input, shown in a notice, never dropped. */
  flagged?: Flagged[]
  /** MKC-47: the guards that could not run, shown in a notice. */
  unchecked?: Guard[]
}

export interface Question {
  field: FactKey
  text: string
  options: string[]
}

/** MKC-595.12 (item 10): a failed advisor request; the message names the status, as before. */
export class AdvisorRequestError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'AdvisorRequestError'
    this.status = status
  }
}

/** The friendly text the page shows for a failed request: a 503 means the model is not reachable. */
export function advisorErrorMessage(error: unknown): string {
  if (error instanceof AdvisorRequestError && error.status === 503) {
    return 'The model is not available right now. Pick an example site, or try again later.'
  }
  return error instanceof Error ? error.message : String(error)
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const response = await apiFetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!response.ok) {
    throw new AdvisorRequestError(`The advisor request failed with status ${response.status}`, response.status)
  }
  return (await response.json()) as T
}

/** Free text and an operator become site facts (one model call in the backend). */
export function extractFacts(text: string, operatorId: string): Promise<SiteFacts> {
  return postJson<SiteFacts>('/api/advisor/facts', { text, operator_id: operatorId })
}

/** The follow-up questions for confirmed facts (plain code in the backend). */
export function requiredQuestions(facts: SiteFacts): Promise<Question[]> {
  return postJson<Question[]>('/api/advisor/questions', facts)
}

// MKC-38: the recommendation (backend `mkc.advisor.explain`, decision 111).

export interface LbsMark {
  code: string
  provenance: 'stated' | 'inferred'
  /** MKC-365.2 (decision 329): the record's condition for the code (printed by the operator for
   * a stated code, written at extraction for an inferred one), or null. */
  condition?: string | null
}

export interface RecommendedConcept {
  concept_id: number
  record_key: string
  number: string
  title: string
  lbs: LbsMark[]
}

/** An approved record and its PDF page; `document` is the record's document hash. */
export interface RecordCitation {
  record_key: string
  concept_id: number
  number: string
  document: string
  page: number
  /** MKC-595: where the operator publishes the PDF (the exact edition, else the allow-list URL), or null. */
  source_url?: string | null
}

// MKC-315 (decision 112): concepts that fit only depending on the answer to an open question.

/** An open fact and the answer a conditional concept needs (the question's option). */
export interface Dependency {
  field: FactKey
  value: string
}

export interface ConditionalConcept extends RecommendedConcept {
  depends_on: Dependency[]
}

/** The conditional concepts one answer to an open question leads to. */
export interface AnswerOutcome {
  answer: string
  record_keys: string[]
}

export interface OpenQuestion {
  kind: 'ambiguous' | 'pending_review' | 'unknown_fact' | 'no_match' | 'out_of_scope'
  text: string
  record_keys: string[]
  field: FactKey | null
  /** MKC-315: on an `unknown_fact` question, the answers that lead to a conditional concept. */
  answers: AnswerOutcome[]
}

export interface Recommendation {
  operator_id: string
  status: 'match' | 'ambiguous' | 'conditional' | 'none'
  concepts: RecommendedConcept[]
  /** MKC-315: shown apart, never as the confirmed answer. */
  conditional: ConditionalConcept[]
  explanation: string
  citations: RecordCitation[]
  questions: OpenQuestion[]
}

/** The recommendation for confirmed facts, its citations checked in the backend. */
export function recommend(facts: SiteFacts): Promise<Recommendation> {
  return postJson<Recommendation>('/api/advisor/recommend', facts)
}

const NO_PV: Pv = { kwp: null, feed_in: null, generation_metered: null }

/** MKC-315: the facts after an answer to an open question; its key leaves `unknown`. */
export function applyAnswer(facts: SiteFacts, field: FactKey, answer: string): SiteFacts {
  const pv = facts.pv ?? NO_PV
  const next: SiteFacts = { ...facts, unknown: facts.unknown.filter((key) => key !== field) }
  switch (field) {
    case 'pv.kwp':
      return { ...next, pv: { ...pv, kwp: Number(answer) } }
    case 'pv.feed_in':
      return { ...next, pv: { ...pv, feed_in: answer as FeedIn } }
    case 'pv.generation_metered':
      return { ...next, pv: { ...pv, generation_metered: answer === 'yes' } }
    case 'pv.several_plants':
      return { ...next, pv: { ...pv, several_plants: answer === 'yes' } }
    case 'pv.delimitation':
      return { ...next, pv: { ...pv, delimitation: answer === 'yes' } }
    case 'battery.present':
      return { ...next, battery: { present: answer === 'yes', inverter: null } }
    case 'battery.inverter':
      return { ...next, battery: { present: true, inverter: answer as Inverter } }
    case 'sve.modul14a':
      return {
        ...next,
        sve: facts.sve.map((sve) => (sve.modul14a === null ? { ...sve, modul14a: Number(answer) as Modul14a } : sve)),
      }
    case 'extra_households':
      return { ...next, extra_households: Number(answer) }
  }
}
