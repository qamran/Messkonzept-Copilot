import { apiFetch } from '@/lib/api'

// MKC-40: the runs page's API calls (admin only; the backend checks the role on every request).

export type RunSummary = {
  id: number
  operator: string | null
  mode: string
  state: string
  stop_reason: string | null
  cost_eur: string
  steps: number
  items: Record<string, number>
  created_at?: string | null
  started_at: string | null
  updated_at: string
  trace_id: string | null
  langfuse_url: string | null
}

export type TraceEvent = {
  kind: string
  name: string
  ok: boolean
  cost_eur: string | null
  at: string
  /** MKC-618: the item the row belongs to (null: the run's own), its error code and marks. */
  item_id?: number | null
  step?: number | null
  error?: string | null
  latency_ms?: number | null
  cached?: boolean
  refused?: boolean
}

/** MKC-618: one item of a run, summed up from its run-log rows. */
export type TraceItem = {
  item_id: number
  concept_key: string
  state: string
  failure_reason: string | null
  model_calls: number
  tool_calls: number
  failed_calls: number
  cost_eur: string | null
  latency_ms: number
  stop: string | null
}

export type RunTrace = {
  run_id: number
  trace_id: string | null
  langfuse_url: string | null
  events: TraceEvent[]
  items?: TraceItem[]
}

export type BackupStatus = {
  state: string
  last_success: { finished_at: string | null; started_at: string } | null
  stale: boolean
}

export type Usage = { database_bytes: number | null; storage_bytes: number | null }

async function detail(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') return body.detail
  } catch {
    // not JSON: fall through to the status
  }
  return `The backend answered ${response.status}`
}

async function json<T>(path: string): Promise<T> {
  const response = await apiFetch(path)
  if (!response.ok) throw new Error(await detail(response))
  return (await response.json()) as T
}

export async function loadRuns(): Promise<RunSummary[]> {
  const body = await json<RunSummary[] | { runs: RunSummary[] }>('/api/runs')
  return Array.isArray(body) ? body : body.runs
}

export function loadTrace(runId: number): Promise<RunTrace> {
  return json<RunTrace>(`/api/runs/${runId}/trace`)
}

/** The backup status, or null when it can't be read (the page shows "unknown"). */
export async function loadBackup(): Promise<BackupStatus | null> {
  try {
    return await json<BackupStatus>('/api/admin/backup-status')
  } catch {
    return null
  }
}

/** Database and stored-blob bytes; a value that can't be read is null. */
export async function loadUsage(): Promise<Usage> {
  try {
    const body = await json<Partial<Usage>>('/api/admin/usage')
    return { database_bytes: body.database_bytes ?? null, storage_bytes: body.storage_bytes ?? null }
  } catch {
    return { database_bytes: null, storage_bytes: null }
  }
}

/** POST and return null, or the backend's reason when it refused. */
async function post(path: string, body?: unknown): Promise<string | null> {
  const init: RequestInit = { method: 'POST' }
  if (body !== undefined) {
    init.headers = { 'Content-Type': 'application/json' }
    init.body = JSON.stringify(body)
  }
  const response = await apiFetch(path, init)
  return response.ok ? null : detail(response)
}

export function resumeRun(runId: number): Promise<string | null> {
  return post(`/api/runs/${runId}/resume`)
}

export function startRun(operator: string): Promise<string | null> {
  return post('/api/runs', { operator })
}

/** Bytes in MB (10^6), one decimal; "unknown" for null, never a made-up number. */
export function megabytes(bytes: number | null): string {
  return bytes === null ? 'unknown' : `${(bytes / 1_000_000).toFixed(1)} MB`
}

/** EUR with four decimals (a model call often costs well under a cent). */
export function euros(value: string | null): string {
  return value === null ? '–' : `${Number(value).toFixed(4)} EUR`
}

export function when(iso: string): string {
  return new Date(iso).toLocaleString('en-GB', { timeZone: 'Europe/Berlin' })
}

/** An http(s) link from the backend, or undefined: never a `javascript:` URL in an href. */
export function linkTarget(url: string | null): string | undefined {
  return url && /^https?:\/\//i.test(url) ? url : undefined
}

/** The configured run cost limit in EUR (`GET /api/runs/limits`), or null when unreadable. */
export async function loadCostLimit(): Promise<string | null> {
  try {
    const body = await json<{ max_cost_eur?: unknown }>('/api/runs/limits')
    return typeof body.max_cost_eur === 'string' || typeof body.max_cost_eur === 'number'
      ? String(body.max_cost_eur)
      : null
  } catch {
    return null
  }
}

/** MKC-618, decision 292: one checkpoint of an item, as `GET .../items/{item}/steps` gives it. */
export type StepContent = {
  step: number
  text: string
  calls: { id: string | null; name: string | null; args: unknown }[]
  results: {
    tool_call_id: string | null
    name: string | null
    ok: boolean | null
    result: unknown
    result_ref: { ref: string; bytes: number | null } | null
  }[]
  cost_eur: string | null
}

export type ItemSteps = {
  item_id: number
  concept_key: string
  task: string
  prompt_version: string | null
  prompt_id: string | null
  steps: StepContent[]
}

const digest = (ref: string) => ref.replace(/^blob:sha256:/, '')

export function loadSteps(runId: number, itemId: number): Promise<ItemSteps> {
  return json<ItemSteps>(`/api/runs/${runId}/items/${itemId}/steps`)
}

/** A large tool result the checkpoint kept by ref. */
export function loadKeptResult(runId: number, itemId: number, ref: string): Promise<unknown> {
  return json<unknown>(`/api/runs/${runId}/items/${itemId}/results/${digest(ref)}`)
}

/** A rendered image as an object URL (an <img src> sends no token, so it is fetched first). */
export async function loadStepImage(runId: number, itemId: number, ref: string): Promise<string> {
  const response = await apiFetch(`/api/runs/${runId}/items/${itemId}/images/${digest(ref)}`)
  if (!response.ok) throw new Error(await detail(response))
  return URL.createObjectURL(await response.blob())
}
