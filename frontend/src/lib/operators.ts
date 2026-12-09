import { apiFetch } from '@/lib/api'

// MKC-595.15 (issue #610, decision 288): `GET /api/operators`, any signed-in user. One entry per
// operator of `operators.yaml`, in file order: the file's fields and edition facts (each may be
// null), whether a segmenter exists, the approved records in the catalogue, the latest fetched
// document and the last run.

export interface OperatorEntry {
  id: string
  name: string
  voltage_level: string
  source_url: string
  allowed_hosts: string[]
  edition: string | null
  pages: number | null
  concepts: number | null
  checked_by: string | null
  note: string | null
  segmenter: boolean
  records: number
  latest_document: { document_hash: string; fetched_at: string } | null
  last_run: { id: number; state: string; started_at: string | null } | null
}

/** An option of the Runs page's and the Advisor's operator select. */
export interface OperatorOption {
  id: string
  label: string
}

/** The operators, or an error naming the HTTP status (the page shows it). */
export async function loadOperators(): Promise<OperatorEntry[]> {
  const response = await apiFetch('/api/operators')
  if (!response.ok) throw new Error(`The operators could not be read (HTTP ${response.status}).`)
  const data: unknown = await response.json()
  if (!Array.isArray(data)) throw new Error('The operators answer is not a list.')
  return data as OperatorEntry[]
}

/**
 * The operators for a select, filtered (`keep`) and labelled by their name, in the API's order.
 * Never throws: a failed, missing or unexpected answer gives an empty list, so the page still
 * renders.
 */
export async function operatorOptions(keep: (entry: OperatorEntry) => boolean): Promise<OperatorOption[]> {
  try {
    const entries = await loadOperators()
    return entries
      .filter((entry) => entry != null && typeof entry.id === 'string' && keep(entry))
      .map((entry) => ({ id: entry.id, label: entry.name }))
  } catch {
    return []
  }
}
