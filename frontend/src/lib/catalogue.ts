import { apiFetch } from '@/lib/api'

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
}

export interface LbsMark {
  code: string
  provenance: Provenance
  condition: string | null
}

export interface CatalogueConcept extends Cited {
  lbs: LbsMark[]
}

export interface Catalogue {
  operators: { operator_id: string; concepts: CatalogueConcept[] }[]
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
}

async function read<T>(path: string): Promise<T> {
  const response = await apiFetch(path)
  if (!response.ok) {
    throw new Error(`The catalogue request failed with status ${response.status}`)
  }
  return (await response.json()) as T
}

/** The approved records per operator. */
export function fetchCatalogue(): Promise<Catalogue> {
  return read<Catalogue>('/api/catalogue')
}

/** The approved records side by side by LBS code. */
export function fetchComparison(): Promise<Comparison> {
  return read<Comparison>('/api/catalogue/comparison')
}

/**
 * The marker of one code. Only a code the operator printed reads "(stated)"; anything else
 * reads "(inferred)", so an inferred code is never shown as stated (AGENTS.md safety rule).
 */
export function marker(provenance: string): '(stated)' | '(inferred)' {
  return provenance === 'stated' ? '(stated)' : '(inferred)'
}
