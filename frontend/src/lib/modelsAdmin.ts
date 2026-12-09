import { apiFetch } from '@/lib/api'

// MKC-595.14 (issue #609, decision 287): the "Models and prompts" page's API
// (`backend/src/mkc/api/models_admin.py`). Money may come as a number or a decimal string.

export type Money = number | string

export interface Price {
  input: Money
  output: Money
  source?: string
}

export interface Change {
  by: string
  at: string
  reason: string
}

export interface RoleEntry {
  role: string
  provider: string
  model: string
  version: string
  price: Price | null
  prompt_ids: string[]
  last_change: Change | null
}

export interface PromptPart {
  name: string
  text: string
  editable: boolean
}

export interface PromptEntry {
  id: string
  version: string
  source: string
  parts: PromptPart[]
  full_text: string
  last_change: Change | null
}

export interface Judge {
  role: string
  judged_roles: string[]
  provider: string
  model: string
}

export interface Candidate {
  role: string
  provider: string
  model: string
  price: Price | null
}

export interface Spend {
  runs_eur: Money
  evals_eur: Money
  total_eur: Money
  budget_eur: Money
  evals_note?: string | null
}

export interface ModelsView {
  roles: RoleEntry[]
  prompts: PromptEntry[]
  judges: Judge[]
  e6_candidates: Candidate[]
  prices: Record<string, Record<string, Price>>
  spend: Spend
}

export interface HistoryEntry {
  version: string
  by: string
  at: string
  reason: string
  reset: boolean
  provider?: string | null
  model?: string | null
  text?: string | null
}

export const PROVIDERS = ['openrouter', 'gemini', 'anthropic', 'meta'] as const

/** A refused change: the server's reason (`detail`) as text. */
export class Refused extends Error {}

const BASE = '/api/admin/models'

async function detailOf(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown }
    const { detail } = body
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail.map((d) => (d && typeof d === 'object' && 'msg' in d ? String(d.msg) : String(d))).join('; ')
    }
  } catch {
    // not JSON: the status below
  }
  return `The server answered ${response.status}.`
}

async function send<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(path, init)
  if (!response.ok) throw new Refused(await detailOf(response))
  return (await response.json()) as T
}

function body(method: string, value: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(value) }
}

export const loadModels = () => send<ModelsView>(BASE)

export function changeRole(
  role: string,
  change: { provider: string; model: string; reason: string; price?: { input: number; output: number; source: string } },
) {
  return send<RoleEntry>(`${BASE}/roles/${encodeURIComponent(role)}`, body('PUT', change))
}

export const resetRole = (role: string, reason: string) =>
  send<RoleEntry>(`${BASE}/roles/${encodeURIComponent(role)}/reset`, body('POST', { reason }))

export const roleHistory = (role: string) =>
  send<HistoryEntry[]>(`${BASE}/roles/${encodeURIComponent(role)}/history`)

export const changePrompt = (id: string, text: string, reason: string) =>
  send<PromptEntry>(`${BASE}/prompts/${encodeURIComponent(id)}`, body('PUT', { text, reason }))

export const resetPrompt = (id: string, reason: string) =>
  send<PromptEntry>(`${BASE}/prompts/${encodeURIComponent(id)}/reset`, body('POST', { reason }))

export const promptHistory = (id: string) =>
  send<HistoryEntry[]>(`${BASE}/prompts/${encodeURIComponent(id)}/history`)

/** Money as a fixed decimal; '–' when missing. */
export function money(value: Money | null | undefined, digits = 2): string {
  if (value == null || value === '') return '–'
  const n = Number(value)
  return Number.isFinite(n) ? n.toFixed(digits) : String(value)
}

/** The estimate's call size: a typical extraction step (tokens). */
export const ESTIMATE_CALLS = 100
export const ESTIMATE_INPUT_TOKENS = 10_000
export const ESTIMATE_OUTPUT_TOKENS = 1_000

/** USD for `ESTIMATE_CALLS` calls of the estimate's size at `price` (USD per million tokens). */
export function costEstimate(price: { input: Money; output: Money }): number {
  const perCall = (ESTIMATE_INPUT_TOKENS * Number(price.input) + ESTIMATE_OUTPUT_TOKENS * Number(price.output)) / 1_000_000
  return perCall * ESTIMATE_CALLS
}
