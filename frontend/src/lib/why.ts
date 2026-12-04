import { apiFetch } from '@/lib/api'
import type { RecordCitation } from '@/lib/advisor'

// MKC-51 (features 72 and 73, decisions 127-129): the legal reasons of a recommendation and
// "ask why" (backend `mkc.rag.answer`, `POST /api/advisor/why`). Lane B owns `@/lib/advisor`;
// these types sit beside it.

/** The injection guard's verdict on a passage; `not_checked` is never shown as checked. */
export type Guard = 'clean' | 'flagged' | 'not_checked'

/** A corpus passage, quoted as stored, with its source document's title and URL. */
export interface QuotedPassage {
  chunk_id: number
  source_id: string
  title: string
  url: string
  source_ref: string
  quote: string
  /** MKC-394 (decision 191): the sentences that best match the query; an older backend sends none. */
  excerpt?: string
  guard: Guard
}

/** `unavailable`: the search could not run (never shown as "not covered"). */
export interface LegalReasons {
  status: 'found' | 'not_covered' | 'unavailable'
  passages: QuotedPassage[]
}

/** The recommendation as sent; an older backend sends no `legal_reasons` (or null). */
export interface WithLegalReasons {
  legal_reasons?: LegalReasons | null
}

export interface GroundedAnswer {
  status: 'answered' | 'not_covered'
  text: string
  passages: QuotedPassage[]
  records: RecordCitation[]
}

/** Ask why about an approved record (a stateless request: recommendations have no id). */
export async function askWhy(recordKey: string, question: string): Promise<GroundedAnswer> {
  const response = await apiFetch('/api/advisor/why', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ record_key: recordKey, question }),
  })
  if (!response.ok) {
    throw new Error(`The "ask why" request failed with status ${response.status}`)
  }
  return (await response.json()) as GroundedAnswer
}
