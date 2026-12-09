import { apiFetch } from '@/lib/api'
import type { Flagged } from '@/lib/advisor'
import { type Difference, LabelRefused } from '@/lib/messkonzept'

// MKC-29: the review queue API's JSON (backend `mkc.api.review`, decisions 99 to 101).

export interface LbsEntry {
  code: string
  condition: string | null
  provenance: 'stated' | 'inferred'
  rationale: string
}

export interface Meter {
  label: string
  purpose: string
  directions: string[]
  upstream: string | null
}

export interface DraftBody {
  operator: string
  number: string
  title: string
  applications: string[]
  meters: Meter[]
  components: Array<{ kind: string; attached_to: string }>
  lbs: LbsEntry[]
  footnotes: string[]
  source: { document: string; page: number }
}

/** A `validate_draft` finding (code-only rules): `code`, `message` and fields of its own. */
export interface Finding {
  code: string
  message: string
  [field: string]: unknown
}

/** The checks that did not run for an entry (decision 97 (3)). */
export type Check = 'priority' | 'injection' | 'validation'

export interface QueueEntry {
  draft_id: number
  item_id: number
  concept_key: string
  document_hash: string
  body: DraftBody
  body_hash?: string
  priority: number | null
  flagged: Flagged | null
  errors?: Finding[]
  warnings?: Finding[]
  unchecked?: Check[]
  /** MKC-617: the operator's PDF (the edition's URL, else the allow-list URL), or null. */
  source_url?: string | null
}

export interface BlindItem {
  key: string
  split: 'dev' | 'test'
  label: DraftBody | null
  /** MKC-30.9: the label skeleton (facts the harness knows, `TODO:` placeholders); no
   * `source` when the key has no document or concept. */
  template?: Record<string, unknown> | null
}

export type DecisionRequest =
  | { action: 'approve'; override?: true; override_reason?: string }
  | { action: 'edit'; edited: unknown; override?: true; override_reason?: string }
  | { action: 'reject'; reason: string }

export async function loadQueue(): Promise<QueueEntry[]> {
  const response = await apiFetch('/api/review/queue')
  if (!response.ok) throw new Error(`The review queue failed to load (status ${response.status})`)
  const data: unknown = await response.json()
  const items = Array.isArray(data) ? data : (data as { items?: unknown }).items
  return Array.isArray(items) ? (items as QueueEntry[]) : []
}

export async function loadBlind(): Promise<BlindItem[]> {
  const response = await apiFetch('/api/review/blind')
  if (!response.ok) throw new Error(`The blind items failed to load (status ${response.status})`)
  return (await response.json()) as BlindItem[]
}

/**
 * How many region images are in flight at once (MKC-30.8). The rest wait here, not in the
 * browser's connection queue, so each request reads its token when it goes out; a token read
 * early expired (60 s) while the request waited, and the API answered 401.
 */
export const MAX_PARALLEL_IMAGES = 4

let inFlight = 0
const waiting: Array<() => void> = []

async function inSlot<T>(work: () => Promise<T>): Promise<T> {
  if (inFlight >= MAX_PARALLEL_IMAGES) await new Promise<void>((resolve) => waiting.push(resolve))
  else inFlight += 1
  try {
    return await work()
  } finally {
    const next = waiting.shift()
    if (next) next()
    else inFlight -= 1
  }
}

/**
 * An image the API serves with the token (an `<img src>` can't carry it), as an object URL;
 * null when the API refuses it. A 401 is retried once with a fresh token (MKC-30.8).
 */
export function loadImage(path: string): Promise<string | null> {
  return inSlot(async () => {
    let response = await apiFetch(path)
    if (response.status === 401) response = await apiFetch(path, {}, { freshToken: true })
    if (!response.ok) return null
    return URL.createObjectURL(await response.blob())
  })
}

/**
 * MKC-617: the stored PDF a draft was read from (the exact edition), fetched with the token.
 * A 401 is retried once with a fresh token; any other refusal throws.
 */
export async function fetchDraftDocument(draftId: number): Promise<Blob> {
  const path = `/api/review/${draftId}/document`
  let response = await apiFetch(path)
  if (response.status === 401) response = await apiFetch(path, {}, { freshToken: true })
  if (!response.ok) throw new Error(`the stored PDF was refused (${response.status})`)
  return response.blob()
}

export function newKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

export interface DecisionAnswer {
  ok: boolean
  status: number
  /** Retry with the same key: the server may not have seen the request (network, 5xx). */
  retry: boolean
  detail: unknown
}

export async function sendDecision(
  draftId: number,
  request: DecisionRequest,
  key: string,
  bodyHash?: string,
): Promise<DecisionAnswer> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json', 'Idempotency-Key': key }
  if (bodyHash) headers['If-Match'] = `"${bodyHash}"`
  let response: Response
  try {
    response = await apiFetch(`/api/review/${draftId}/decision`, {
      method: 'POST',
      headers,
      body: JSON.stringify(request),
    })
  } catch (error) {
    return { ok: false, status: 0, retry: true, detail: error instanceof Error ? error.message : String(error) }
  }
  const detail: unknown = await response
    .json()
    .then((data: { detail?: unknown }) => data?.detail ?? data)
    .catch(() => null)
  return { ok: response.ok, status: response.status, retry: response.status >= 500, detail }
}

export async function saveBlindLabel(key: string, label: unknown): Promise<void> {
  const response = await apiFetch(`/api/review/blind/${encodeURIComponent(key)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ label }),
  })
  if (!response.ok) {
    const detail: unknown = await response
      .json()
      .then((data: { detail?: unknown }) => data?.detail ?? data)
      .catch(() => null)
    throw new LabelRefused(response.status, detail)  // MKC-30.10: the form shows it per field
  }
}

/** The findings in a refusal's detail (`{message, errors}` from `validate_draft`). */
export function refusalFindings(detail: unknown): Finding[] {
  if (detail && typeof detail === 'object' && Array.isArray((detail as { errors?: unknown }).errors)) {
    return (detail as { errors: Finding[] }).errors
  }
  return []
}

export function refusalMessage(answer: DecisionAnswer): string {
  const { detail, status } = answer
  if (typeof detail === 'string') return detail
  if (detail && typeof detail === 'object' && typeof (detail as { message?: unknown }).message === 'string') {
    return (detail as { message: string }).message
  }
  return status === 0 ? 'The request did not reach the server; try again.' : `The server answered ${status}.`
}

/** MKC-30.11: a drafted gold item for the gold check (never an extractor draft). */
export interface GoldItem {
  key: string
  split: 'dev' | 'test'
  drafted_by: string | null
  verified_by: string | null
  payload: Record<string, unknown> | null
  /** The payload's hash; sent back as `If-Match`, so another tab's change is never overwritten. */
  version: string
  /** MKC-30.12: another gold drafter's reading, as hints; null without one. */
  second_opinion?: { drafted_by: string | null; differences: Difference[]; payload?: unknown } | null
}

export async function loadGold(): Promise<GoldItem[]> {
  const response = await apiFetch('/api/review/gold')
  if (!response.ok) throw new Error(`The gold items failed to load (status ${response.status})`)
  return (await response.json()) as GoldItem[]
}

/** Stores the checked payload and marks the item verified; `LabelRefused` when the API says no. */
export async function verifyGold(key: string, payload: unknown, version: string): Promise<GoldItem> {
  const response = await apiFetch(`/api/review/gold/${encodeURIComponent(key)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'If-Match': `"${version}"` },
    body: JSON.stringify({ payload }),
  })
  const data: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data && typeof data === 'object' && 'detail' in data ? (data as { detail: unknown }).detail : data
    throw new LabelRefused(response.status, detail)
  }
  return data as GoldItem
}
