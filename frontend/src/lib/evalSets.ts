import { apiFetch } from '@/lib/api'

// MKC-355: the eval sets form's API calls (admin only; the backend checks the role on every
// request). The set files are the source of truth (decisions 149 to 151).

/** A label of a set: yes/no for the yes/no sets, a scope label for `scope`. */
export type Label = boolean | string

export type Disagreement = {
  suite: string
  set: string
  id: string
  text: string
  label: Label
  check: Label
  question: string
  choices: Label[]
  /** The set file's version; sent back in `If-Match`. */
  version: string
}

export type Answered = { set: string; id: string; verified: Label; version: string; answered_at: string }

/** A refused request: the backend's status and its plain-words detail. */
export class EvalSetsError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function detail(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') return body.detail
  } catch {
    // not JSON: fall through to the status
  }
  return `The backend answered ${response.status}`
}

/** How a label reads on the page. */
export function labelText(label: Label): string {
  if (typeof label === 'boolean') return label ? 'yes' : 'no'
  return label
}

export async function loadDisagreements(): Promise<Disagreement[]> {
  const response = await apiFetch('/api/eval/disagreements')
  if (!response.ok) throw new EvalSetsError(response.status, await detail(response))
  return (await response.json()) as Disagreement[]
}

/** Write the user's label for one item; `openedAt` is when the page was opened. */
export async function saveAnswer(item: Disagreement, verified: Label, openedAt: string): Promise<Answered> {
  const path = `/api/eval/disagreements/${encodeURIComponent(item.set)}/${encodeURIComponent(item.id)}`
  const response = await apiFetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'If-Match': `"${item.version}"` },
    body: JSON.stringify({ verified, opened_at: openedAt }),
  })
  if (!response.ok) throw new EvalSetsError(response.status, await detail(response))
  return (await response.json()) as Answered
}

/** MKC-616: one set summed up (`GET /api/eval/sets`). */
export type SetSummary = { set: string; items: number; derived: number; drafted: number; answered: number; open: number }

/** The sets summed up, or null when that can't be read (the form works without it). */
export async function loadSetSummary(): Promise<SetSummary[] | null> {
  try {
    const response = await apiFetch('/api/eval/sets')
    return response.ok ? ((await response.json()) as SetSummary[]) : null
  } catch {
    return null
  }
}

/** MKC-616: one item of a set (`GET /api/eval/sets/{set}/items`). */
export type SetItem = {
  id: string
  split: string
  text: string
  label: Label
  fact: string | null
  origin: string
  check: Label | null
  verified: Label | null
  question: string
}

export async function loadSetItems(set: string): Promise<SetItem[]> {
  const response = await apiFetch(`/api/eval/sets/${encodeURIComponent(set)}/items`)
  if (!response.ok) throw new EvalSetsError(response.status, await detail(response))
  return (await response.json()) as SetItem[]
}
