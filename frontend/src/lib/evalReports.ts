// MKC-42 (feature 60): the committed eval reports (`eval/reports/*.json`), read at frontend
// build time through a Vite glob import, so Vercel's build carries them; no backend route
// (decision 173). The date is the file name's stamp `<ddMMyyyyHHmm[ss]>[-<n>]-<suite>.json`
// (decisions 55 and 171): the JSON has none. Decisions 234 to 236; MKC-536: 264 to 266.

/** One parsed report file: the runner's JSON plus the name's date. */
export type EvalReport = {
  /** The base name, e.g. `011220262233-e1.json`. */
  file: string
  suite: string
  split: string
  /** `dd.MM.yyyy HH:mm`, from the name's stamp. */
  date: string
  /** Sort key: year, month, day, hour, minute, second, then the `-<n>-` suffix. */
  order: number[]
  /** MKC-616: the runner's `<stem>.md` beside the JSON; null or missing: none. */
  markdown?: string | null
  /** MKC-616: whether git tracks the file; missing counts as committed. */
  committed?: boolean
} & Record<string, unknown>

const STAMP = /^(\d{2})(\d{2})(\d{4})(\d{2})(\d{2})(\d{2})?(?:-(\d+))?-/

function baseName(path: string): string {
  return path.split(/[/\\]/).pop() ?? path
}

/** One report file to a report; throws an `Error` naming the file when it does not parse. */
export function parseReport(path: string, content: unknown): EvalReport {
  const file = baseName(path)
  const fail = (why: string): never => {
    throw new Error(`eval report ${file}: ${why}`)
  }
  const stamp = STAMP.exec(file)
  if (!stamp) return fail('the name has no ddMMyyyyHHmm stamp')
  let value = content
  if (typeof content === 'string') {
    try {
      value = JSON.parse(content)
    } catch (error) {
      return fail(`not JSON (${error instanceof Error ? error.message : String(error)})`)
    }
  }
  if (typeof value !== 'object' || value === null || Array.isArray(value)) return fail('not a JSON object')
  const report = value as Record<string, unknown>
  for (const key of ['suite', 'split']) {
    if (typeof report[key] !== 'string') fail(`no "${key}"`)
  }
  const [, day, month, year, hour, minute, second, suffix] = stamp
  const order = [year, month, day, hour, minute, second ?? '0', suffix ?? '1'].map(Number)
  return {
    ...report,
    file,
    suite: report.suite as string,
    split: report.split as string,
    date: `${day}.${month}.${year} ${hour}:${minute}`,
    order,
  }
}

/** `{path: content}` to reports; fails as `parseReport` on the first bad file. */
export function loadReports(files: Record<string, unknown>): EvalReport[] {
  return Object.entries(files).map(([path, content]) => parseReport(path, content))
}

function newer(a: EvalReport, b: EvalReport): boolean {
  for (let i = 0; i < a.order.length; i++) {
    if (a.order[i] !== b.order[i]) return a.order[i] > b.order[i]
  }
  return false
}

/** Each suite's newest report, by date and time, then by the `-<n>-` suffix (none is 1). */
export function latestBySuite(reports: EvalReport[]): Record<string, EvalReport> {
  const latest: Record<string, EvalReport> = {}
  for (const report of reports) {
    const current = latest[report.suite]
    if (!current || newer(report, current)) latest[report.suite] = report
  }
  return latest
}

// Vite's JSON plugin fails the build (and vitest) on a file that is not JSON, naming it;
// `parseReport` fails on a bad shape, naming the file, when the page or CI's `npm test` reads them.
const COMMITTED = import.meta.glob('../../../eval/reports/*.json', { import: 'default', eager: true })

// MKC-616: each report's Markdown (`<stem>.md`, written beside the JSON by the runner).
const MARKDOWN = import.meta.glob<string>('../../../eval/reports/*.md', { query: '?raw', import: 'default', eager: true })

/** The reports with `markdown` set to the text of their `<stem>.md` among `files`, else null. */
export function withMarkdown(reports: EvalReport[], files: Record<string, string>): EvalReport[] {
  const byName = new Map(Object.entries(files).map(([path, text]) => [baseName(path), text]))
  return reports.map((report) => ({ ...report, markdown: byName.get(report.file.replace(/\.json$/, '.md')) ?? null }))
}

/**
 * The reports with `committed` set to whether git tracks their file (`tracked`: paths or base
 * names). `null` (no list at build time, e.g. no git) marks every report committed.
 */
export function withCommitted(reports: EvalReport[], tracked: string[] | null): EvalReport[] {
  const names = tracked === null ? null : new Set(tracked.map(baseName))
  return reports.map((report) => ({ ...report, committed: names === null || names.has(report.file) }))
}

/**
 * The reports of `eval/reports/*.json`, read at build time, with their Markdown and whether git
 * tracks them (MKC-616: the dev server also reads files not yet committed; `__EVAL_TRACKED__` is
 * `git ls-files eval/reports` at build time, see `vite.config.ts`).
 */
export function committedReports(): EvalReport[] {
  return withCommitted(withMarkdown(loadReports(COMMITTED), MARKDOWN), __EVAL_TRACKED__)
}

/** The spend as written by the runner: a string or number as is, `n/a` for null or missing. */
export function spendText(value: unknown): string {
  return typeof value === 'string' || typeof value === 'number' ? String(value) : 'n/a'
}

/** A value of `set_sizes` or `metrics` as text; null for an object or list (not shown). */
export function scalarText(value: unknown): string | null {
  if (value === null || value === undefined) return 'n/a'
  if (typeof value === 'number') {
    return Number.isInteger(value) ? String(value) : String(Math.round(value * 1000) / 1000)
  }
  if (typeof value === 'string' || typeof value === 'boolean') return String(value)
  return null
}

/** `[name, text]` for each scalar entry of an object field (`set_sizes`, `metrics`). */
export function scalarEntries(value: unknown): [string, string][] {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) return []
  return Object.entries(value).flatMap(([name, v]) => {
    const text = scalarText(v)
    return text === null ? [] : [[name, text] as [string, string]]
  })
}

/** The harness's stop reasons that are limits (`mkc.harness.limits.StopReason`). */
const LIMITS = new Set(['step_limit', 'resume_limit', 'run_step_limit', 'wall_time', 'cost_limit', 'model_unavailable'])

/** What a report did not run (standing rule 13, ruling F9): a partial report never looks complete. */
export type Incomplete = {
  /** The entries of `not_run` (E3, E4, E6). */
  notRun: number
  /** Cases a limit stopped, or a stopped run never finished (E9's `failure`). */
  stopped: number
  /** The notes on a spend cap, on what was not run (E4's and E6's `max_eur` notes) and on an
   * operator with no set yet (E3, MKC-535; MKC-572.1). */
  notes: string[]
}

export function incomplete(report: Record<string, unknown>): Incomplete {
  const notRun = Array.isArray(report.not_run) ? report.not_run.length : 0
  const cases = Array.isArray(report.cases) ? report.cases : []
  const stopped = cases.filter((c: unknown) => {
    if (typeof c !== 'object' || c === null || !('failure' in c)) return false
    const { failure, passed } = c as { failure: unknown; passed?: unknown }
    if (typeof failure === 'string') return LIMITS.has(failure.split(':')[0].trim())
    return failure === null && passed === false
  }).length
  const notes = (Array.isArray(report.notes) ? report.notes : []).filter(
    (note: unknown): note is string =>
      typeof note === 'string' && (note.startsWith('max_eur ') || /not run|no set yet/i.test(note)),
  )
  return { notRun, stopped, notes }
}

// MKC-536 (#536): regressions against the previous run (decision 264), the model mode (decision
// 265), and E3's and E6's results in their real shape (decision 266).

/**
 * The report just before `latest` of the same suite AND the same split (ruling F-16-6): the
 * newest report strictly older than `latest`; none gives `undefined`.
 */
export function previousReport(reports: EvalReport[], latest: EvalReport): EvalReport | undefined {
  let previous: EvalReport | undefined
  for (const report of reports) {
    if (report.suite !== latest.suite || report.split !== latest.split) continue
    if (!newer(latest, report)) continue
    if (!previous || newer(report, previous)) previous = report
  }
  return previous
}

type Case = { key: string } & Record<string, unknown>

function keyedCases(report: Record<string, unknown>): Case[] {
  const cases = Array.isArray(report.cases) ? report.cases : []
  return cases.filter(
    (c: unknown): c is Case => typeof c === 'object' && c !== null && typeof (c as Case).key === 'string',
  )
}

/**
 * The keys that passed in `previous` and are present but not passing in `current`, in the order
 * of `current` (`mkc.eval.report.regressions`). A case a limit stopped is not passing.
 */
export function regressions(previous: Record<string, unknown>, current: Record<string, unknown>): string[] {
  const passedBefore = new Set(keyedCases(previous).filter((c) => Boolean(c.passed)).map((c) => c.key))
  return keyedCases(current)
    .filter((c) => passedBefore.has(c.key) && !c.passed)
    .map((c) => c.key)
}

/**
 * The run's model mode as written (ruling F-16-4): `model_mode` (E4, E6), else `mode` (E3, E8);
 * `null` when neither is text, so the page says "not recorded" and never `live`.
 */
export function modelMode(report: Record<string, unknown>): string | null {
  for (const key of ['model_mode', 'mode']) {
    const value = report[key]
    if (typeof value === 'string' && value !== '') return value
  }
  return null
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/**
 * E3's `metrics` (`e3._metrics`): per operator, its scalars, then each value of a nested object
 * (the judge's scores) as `<name>.<score>`; a null judge is `n/a`. Lists are left out.
 */
export function operatorMetrics(value: unknown): [string, [string, string][]][] {
  if (!isObject(value)) return []
  return Object.entries(value).flatMap(([operator, metrics]) => {
    if (!isObject(metrics)) return []
    const entries = Object.entries(metrics).flatMap(([name, v]) => {
      const text = scalarText(v)
      if (text !== null) return [[name, text] as [string, string]]
      return scalarEntries(v).map(([sub, t]) => [`${name}.${sub}`, t] as [string, string])
    })
    return [[operator, entries] as [string, [string, string][]]]
  })
}

/** One of E6's `cases` (`e6.py`, no `metrics`): its key, status and accuracy (`n/a` for null;
 * an object of scores lists each one, MKC-641). */
export type CaseRow = { key: string; status: string; accuracy: string }

function accuracyText(value: unknown): string {
  const scores = scalarEntries(value).map(([name, text]) => `${name} ${text}`)
  return scalarText(value) ?? (scores.join('; ') || 'n/a')
}

export function caseRows(report: Record<string, unknown>): CaseRow[] {
  return keyedCases(report).map((c) => ({
    key: c.key,
    status: typeof c.status === 'string' ? c.status : 'n/a',
    accuracy: accuracyText(c.accuracy),
  }))
}
