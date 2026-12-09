import { apiFetch } from '@/lib/api'
import { LabelRefused } from '@/lib/messkonzept'

// MKC-41 (feature 59, decisions 118 and 119): the approved catalogue, read-only, backend
// `mkc.api.catalogue`. Any signed-in user may read it.

export type Provenance = 'stated' | 'inferred'

/** One approved record and where it is printed (`document` is the record's document hash). */
export interface Cited {
  record_id: number
  concept_key: string
  number: string
  title: string
  document: string
  page: number
  /** MKC-595: where the operator publishes the PDF (the exact edition, else the allow-list URL), or null. */
  source_url?: string | null
}

export interface LbsMark {
  code: string
  provenance: Provenance
  condition: string | null
}

export interface CatalogueConcept extends Cited {
  lbs: LbsMark[]
}

/** MKC-288 (decision 141): a record whose stored body is invalid, left out of the lists. */
export interface InvalidRecord {
  record_id: number
  concept_key: string
  document: string
}

export interface Catalogue {
  operators: { operator_id: string; concepts: CatalogueConcept[] }[]
  invalid?: InvalidRecord[]
}

/** One concept in a comparison row: the provenance and condition of this row's code. */
export interface RowEntry extends Cited {
  provenance: Provenance
  condition: string | null
}

export interface ComparisonRow {
  code: string
  by_operator: Record<string, RowEntry[]>
}

export interface Comparison {
  operators: string[]
  rows: ComparisonRow[]
  no_lbs: (Cited & { operator_id: string })[]
  invalid?: InvalidRecord[]
}

/** MKC-393: a refused catalogue request, with its status and the answer's `detail` (or null). */
export class CatalogueRefused extends Error {
  readonly status: number
  readonly detail: unknown

  constructor(status: number, detail: unknown) {
    super(`The catalogue request failed with status ${status}`)
    this.status = status
    this.detail = detail
  }
}

async function read<T>(path: string): Promise<T> {
  const response = await apiFetch(path)
  if (!response.ok) {
    const data: unknown = await response.json().catch(() => null)
    throw new CatalogueRefused(response.status, data && typeof data === 'object' && 'detail' in data ? data.detail : null)
  }
  return (await response.json()) as T
}

/** MKC-393 item 5: the admin-only 409 of an invalid stored body (decision 141, decision 188). */
export interface InvalidBody {
  record_id: number
  body_hash: string
  body: unknown
}

/** The 409's detail when a record's stored body is invalid; null for any other refusal. */
export function invalidBodyOf(error: unknown): InvalidBody | null {
  if (!(error instanceof CatalogueRefused) || error.status !== 409) return null
  const detail = error.detail
  if (!detail || typeof detail !== 'object' || !('body_hash' in detail) || typeof detail.body_hash !== 'string') return null
  return { record_id: Number((detail as { record_id?: unknown }).record_id), body_hash: detail.body_hash, body: (detail as { body?: unknown }).body ?? null }
}

/** The approved records per operator. */
export function fetchCatalogue(): Promise<Catalogue> {
  return read<Catalogue>('/api/catalogue')
}

/**
 * MKC-595: the stored copy of a catalogue document (GET /api/catalogue/documents/<hash>, any
 * signed-in user). Fetched through `apiFetch`, since a plain link would carry no token.
 */
export async function fetchStoredDocument(document: string): Promise<Blob> {
  const response = await apiFetch(`/api/catalogue/documents/${encodeURIComponent(document)}`)
  if (!response.ok) {
    const data: unknown = await response.json().catch(() => null)
    throw new CatalogueRefused(response.status, data && typeof data === 'object' && 'detail' in data ? data.detail : null)
  }
  return response.blob()
}

/** The approved records side by side by LBS code. */
export function fetchComparison(): Promise<Comparison> {
  return read<Comparison>('/api/catalogue/comparison')
}

/**
 * The marker of one code. Only a code the operator printed reads "(stated)", so an inferred
 * code is never shown as stated (AGENTS.md safety rule); only `inferred` reads "(inferred)".
 * Anything else (missing, empty, mis-cased, unknown) reads "(provenance missing)", like
 * `LbsCodes` on the review page (MKC-488 item 2, decision 209).
 */
export function marker(provenance: unknown): '(stated)' | '(inferred)' | '(provenance missing)' {
  if (provenance === 'stated') return '(stated)'
  return provenance === 'inferred' ? '(inferred)' : '(provenance missing)'
}

// --- MKC-288: one record and its revision (admin only, decisions 139 to 141) -------------------

/** One earlier body of a record: who approved it, and who replaced it when. */
export interface RecordHistoryEntry {
  body: unknown
  body_hash: string
  approved_by: string
  approved_at: string
  revised_by: string
  revised_at: string
}

/** `GET /api/catalogue/{record_id}`: the record, its approval and its earlier bodies, newest first. */
export interface RecordDetail {
  record_id: number
  document_hash: string
  concept_key: string
  body: { title?: string; number?: string; operator?: string; source?: { page?: number } } & Record<string, unknown>
  body_hash: string
  approved_by: string
  approved_at: string
  history: RecordHistoryEntry[]
}

/** One record with its history. */
export function fetchRecord(recordId: number): Promise<RecordDetail> {
  return read<RecordDetail>(`/api/catalogue/${recordId}`)
}

/**
 * Revise the record: the whole body, with `If-Match` on the hash that was read. A refusal throws
 * `LabelRefused` with the status and the answer's `detail` (412: changed elsewhere; 422: the
 * schema at its field, or `validate_draft`'s findings).
 */
export async function reviseRecord(recordId: number, body: unknown, bodyHash: string): Promise<RecordDetail> {
  const response = await apiFetch(`/api/catalogue/${recordId}/revision`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'If-Match': `"${bodyHash}"` },
    body: JSON.stringify({ body }),
  })
  const data: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data && typeof data === 'object' && 'detail' in data ? (data as { detail: unknown }).detail : data
    throw new LabelRefused(response.status, detail)
  }
  return data as RecordDetail
}
