import { apiFetch } from '@/lib/api'

// MKC-37 (decisions 108 to 110): the advisor's rule table, backend `mkc.advisor.rules`.
// The user reviews only `needs_review` rows; a `machine_verified` row can be sent to review.

export type RuleStatus = 'derived' | 'machine_verified' | 'needs_review' | 'human_verified'

/** A meter purpose and a component kind, as in `messkonzept-enums.json` (`PURPOSES`, `COMPONENT_KINDS`). */
export type Purpose = string
export type ComponentKind = string

/** Site conditions; `null` means any value. */
export interface RuleWhen {
  pv: boolean | null
  feed_in: 'surplus' | 'full' | null
  generation_metered: boolean | null
  /** MKC-317: optional, so rows and fixtures without the condition stay as they are. */
  several_plants?: boolean | null
  delimitation?: boolean | null
  battery: boolean | null
  battery_inverter: 'shared' | 'separate' | null
  sve: boolean | null
  sve_modul14a: 1 | 2 | null
  extra_households: boolean | null
}

export interface ConceptNeeds {
  meter_purposes: Purpose[]
  no_meter_purposes: Purpose[]
  components: ComponentKind[]
  no_components: ComponentKind[]
}

/** What the review form sends: never status, provenance or verifier. */
export interface RuleBody {
  title: string
  when: RuleWhen
  lbs: string[]
  concept: ConceptNeeds
}

export interface Citation {
  document: string
  page: number
  quote: string
}

export interface Provenance {
  sources: string[]
  drafted_by: string | null
  checked_by: string | null
  citation: Citation | null
}

export interface RuleRow extends RuleBody {
  id: string
  status: RuleStatus
  provenance: Provenance
  /** The concept a derived or drafted row belongs to (decision 108). */
  concept_key?: string | null
  verified_by: string | null
  verified_at: string | null
  edited: boolean
  /** Who sent a machine-verified row back to review, and when (decision 110). */
  review_requested_by?: string | null
  review_requested_at?: string | null
  /** Why a drafted row needs review: the checker's reason, a failed citation or a contradiction. */
  review_reason?: string | null
}

export interface LbsOption {
  code: string
  bezeichnung: string
}

async function json<T>(response: Response): Promise<T> {
  if (!response.ok) {
    throw new Error(`The rule table request failed with status ${response.status}`)
  }
  return (await response.json()) as T
}

function rulePath(ruleId: string): string {
  return `/api/advisor/rules/${encodeURIComponent(ruleId)}`
}

/** Every rule row, ordered by id (admin). */
export async function listRules(): Promise<RuleRow[]> {
  return json<RuleRow[]>(await apiFetch('/api/advisor/rules'))
}

/** The Codeliste structures for the form's checkboxes. */
export async function listLbs(): Promise<LbsOption[]> {
  return json<LbsOption[]>(await apiFetch('/api/advisor/lbs'))
}

/** Verify a `needs_review` row, as drafted or corrected; returns the verified row. */
export async function verifyRule(ruleId: string, body: RuleBody): Promise<RuleRow> {
  const response = await apiFetch(rulePath(ruleId), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  return json<RuleRow>(response)
}

/** Send a `machine_verified` row back to review; returns the row, now `needs_review`. */
export async function sendToReview(ruleId: string): Promise<RuleRow> {
  return json<RuleRow>(await apiFetch(`${rulePath(ruleId)}/review`, { method: 'POST' }))
}

// MKC-307: the read view writes the drafted rule as sentences, never as JSON.

function yesNoWord(value: boolean): string {
  return value ? 'yes' : 'no'
}

/** The set conditions in form order, then the LBS codes, as one sentence. */
export function conditionSentence(rule: Pick<RuleBody, 'when' | 'lbs'>): string {
  const w = rule.when
  const parts: string[] = []
  if (w.pv !== null) parts.push(`PV: ${yesNoWord(w.pv)}`)
  if (w.feed_in !== null) parts.push(`feed-in: ${w.feed_in}`)
  if (w.generation_metered !== null) parts.push(`generation metered: ${yesNoWord(w.generation_metered)}`)
  if (w.several_plants != null) parts.push(`several generation plants: ${yesNoWord(w.several_plants)}`)
  if (w.delimitation != null) parts.push(`delimitation measurement: ${yesNoWord(w.delimitation)}`)
  if (w.battery !== null) parts.push(`battery: ${yesNoWord(w.battery)}`)
  if (w.battery_inverter !== null) {
    parts.push(`battery inverter: ${w.battery_inverter === 'separate' ? 'its own' : 'shared with the PV'}`)
  }
  if (w.sve !== null) parts.push(`controllable consumer: ${yesNoWord(w.sve)}`)
  if (w.sve_modul14a !== null) parts.push(`§14a module: ${w.sve_modul14a}`)
  if (w.extra_households !== null) parts.push(`extra households: ${yesNoWord(w.extra_households)}`)
  if (parts.length === 0) parts.push('any site')
  parts.push(rule.lbs.length > 0 ? `LBS ${rule.lbs.join(', ')}` : 'no LBS code')
  const sentence = parts.join('; ')
  return sentence.charAt(0).toUpperCase() + sentence.slice(1)
}

/** The required and excluded meters and components, as one sentence; empty when none is set. */
export function needsSentence(concept: ConceptNeeds): string {
  const parts: Array<[string, string[]]> = [
    ['meters', concept.meter_purposes],
    ['no meter', concept.no_meter_purposes],
    ['components', concept.components],
    ['no component', concept.no_components],
  ]
  const sentence = parts
    .filter(([, values]) => values.length > 0)
    .map(([label, values]) => `${label}: ${values.join(', ')}`)
    .join('; ')
  return sentence.charAt(0).toUpperCase() + sentence.slice(1)
}
