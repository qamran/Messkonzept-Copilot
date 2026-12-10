import { useState } from 'react'

import { MetricList, MetricVerdict } from '@/components/eval/MetricList'
import { ReportMarkdown } from '@/components/eval/ReportMarkdown'
import { KeyValueTable, type KeyValueRow } from '@/components/ui/key-value-table'
import { OptionGroup } from '@/components/ui/option-group'
import { Panel } from '@/components/ui/panel'
import { StatusBadge } from '@/components/ui/status-badge'

import {
  caseRows,
  committedReports,
  type EvalReport,
  incomplete,
  latestBySuite,
  modelMode,
  operatorMetrics,
  previousReport,
  regressions,
  scalarEntries,
  spendText,
} from '@/lib/evalReports'
import { cn } from '@/lib/utils'

/** The improvement log (decision 55) on `main` (ruling F-16-5). */
const IMPROVEMENT_LOG = 'https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/iterations.md'

/** The suites listed even without a report (ruling F2), with their design-doc names (section 13). */
const ALWAYS: [string, string][] = [
  ['e1', 'Extraction accuracy'],
  ['e2', 'LBS inference'],
  ['e3', 'Site advisor'],
  ['e4', 'Harness vs simple loop'],
  ['e5', 'Safeguards'],
  ['e6', 'Model comparison'],
]
/** Listed only with a report (rulings F2, F7 and F-16-7). */
const WHEN_PRESENT: [string, string][] = [
  ['e6-judge', "Model comparison: the judge's grades"],
  ['e7', 'RAG retrieval and grounding'],
  ['e7_embed', 'Embedding comparison'],
  ['e8', 'Decision layer'],
  ['e9', 'Agent trajectory'],
]
const GATE: [string, string] = ['gate', 'Regression gate']

function Pairs({ entries }: { entries: [string, string][] }) {
  if (entries.length === 0) return <span>none</span>
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1">
      {entries.map(([name, value]) => (
        <li key={name}>
          <span className="text-muted-foreground">{name}</span> {value}
        </li>
      ))}
    </ul>
  )
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/** One operator's E3 metrics with each nested score (the judge's) as `<name>.<score>`. */
function flatMetrics(value: unknown): Record<string, unknown> {
  if (!isObject(value)) return {}
  return Object.fromEntries(
    Object.entries(value).flatMap(([name, v]) =>
      isObject(v) ? Object.entries(v).map(([sub, w]) => [`${name}.${sub}`, w]) : [[name, v]],
    ),
  )
}

/**
 * E3's metrics per operator, E6's cases as rows, the other suites' scalar metrics (decision 266);
 * MKC-616: each with what it measures, its trend against `previous` and its verdict.
 */
/** MKC-620: a judge case's `gold` or `judge` object as text: `grades correct 20, partly 3; share_correct 0.83`. */
function summary(value: unknown): string {
  if (!isObject(value)) return value === null || value === undefined ? 'n/a' : String(value)
  return Object.entries(value)
    .map(([name, v]) =>
      isObject(v)
        ? `${name} ${Object.entries(v).map(([k, w]) => `${k} ${String(w)}`).join(', ')}`
        : `${name} ${v === null ? 'n/a' : String(v)}`,
    )
    .join('; ')
}

function Metrics({ report, previous }: { report: EvalReport; previous?: EvalReport }) {
  if (report.suite === 'e6-judge') {
    const cases = Array.isArray(report.cases) ? report.cases.filter(isObject) : []
    if (cases.length === 0) return <span>none</span>
    return (
      <ul className="space-y-1">
        {cases.map((c) => (
          <li key={String(c.key)} className="flex flex-wrap gap-x-4">
            <code>{String(c.key)}</code>{' '}
            <span>
              <span className="text-muted-foreground">status</span> {String(c.status)}
            </span>{' '}
            <span>
              <span className="text-muted-foreground">gold</span> {summary(c.gold)}
            </span>{' '}
            <span>
              <span className="text-muted-foreground">judge</span> {summary(c.judge)}
            </span>
          </li>
        ))}
      </ul>
    )
  }
  if (report.suite === 'e6') {
    const rows = caseRows(report)
    if (rows.length === 0) return <span>none</span>
    return (
      <ul className="space-y-1">
        {rows.map((row) => (
          <li key={row.key} className="flex flex-wrap gap-x-4">
            <code>{row.key}</code>{' '}
            <span>
              <span className="text-muted-foreground">status</span> {row.status}
            </span>{' '}
            <span>
              <span className="text-muted-foreground">accuracy</span> {row.accuracy}
            </span>
            <MetricVerdict suite="e6" metric="accuracy" value={row.accuracy === 'n/a' ? null : Number(row.accuracy)} />
          </li>
        ))}
      </ul>
    )
  }
  const metrics = isObject(report.metrics) ? report.metrics : {}
  const before = previous && isObject(previous.metrics) ? previous.metrics : undefined
  const groups = metricGroups(report.suite, metrics)
  if (groups.length === 0) {
    return <MetricList suite={report.suite} metrics={metrics} previous={before} previousFile={previous?.file} />
  }
  return (
    <ul className="space-y-3">
      {groups.map(([label, path]) => (
        <li key={label} data-metric-group={label}>
          <span className="font-medium">{label}</span>
          <MetricList
            suite={report.suite}
            metrics={flatMetrics(at(metrics, path))}
            previous={before && flatMetrics(at(before, path))}
            previousFile={previous?.file}
          />
        </li>
      ))}
    </ul>
  )
}

/**
 * The nested metrics as groups `[label, path]`: E3's per operator (decision 266), E8's per set
 * and backend (`e8_report`, MKC-616); none for a suite whose metrics are flat.
 */
function metricGroups(suite: string, metrics: Record<string, unknown>): [string, string[]][] {
  if (suite === 'e3') return operatorMetrics(metrics).map(([operator]) => [operator, [operator]])
  if (suite !== 'e8') return []
  return Object.entries(metrics).flatMap(([set, backends]) =>
    isObject(backends)
      ? Object.keys(backends)
          .filter((backend) => isObject(backends[backend]))
          .map((backend): [string, string[]] => [`${set} · ${backend}`, [set, backend]])
      : [],
  )
}

function at(value: unknown, path: string[]): unknown {
  return path.reduce<unknown>((found, key) => (isObject(found) ? found[key] : undefined), value)
}

/** The keys that regressed against the previous run of the same split (decision 264). */
function Regressions({ report, previous }: { report: EvalReport; previous?: EvalReport }) {
  if (!previous) {
    const split = report.split && report.split !== 'n/a' ? ` of the ${report.split} split` : ''
    return <span>No previous report{split}.</span>
  }
  const keys = regressions(previous, report)
  // MKC-616 (item 4): in plain words.
  const said =
    keys.length === 0
      ? 'none'
      : `${keys.length} ${keys.length === 1 ? 'case that passed before fails now' : 'cases that passed before fail now'}: ${keys.join(', ')}`
  return (
    <span>
      against <code>{previous.file}</code>: {said}
    </span>
  )
}

/** The Models page's prompt id of a version: `extract_system.v1` and `infer_lbs.db3` to the id. */
function promptId(version: string): string {
  return version.replace(/\.(v|db)\d+$/, '')
}

/** MKC-616 (item 2): each version opens its prompt on the Models page (a plain link). */
function PromptVersions({ versions }: { versions: string[] }) {
  if (versions.length === 0) return <span className="font-mono">none</span>
  return (
    <span className="font-mono">
      {versions.map((version, i) => (
        <span key={version}>
          {i > 0 ? ', ' : null}
          <a
            href={`/admin/models?tab=prompts&prompt=${encodeURIComponent(promptId(version))}`}
            className="underline underline-offset-4 hover:text-signal-ink"
          >
            {version}
          </a>
        </span>
      ))}
    </span>
  )
}

/**
 * MKC-616 (item 4): the spend to cents ("EUR < 0.01" for a spend that rounds to zero but is not),
 * the value as written in the title.
 */
function Spend({ value }: { value: unknown }) {
  const written = spendText(value)
  const number = Number(written)
  if (written === 'n/a' || !Number.isFinite(number)) return <span className="font-mono">EUR {written}</span>
  const cents = number > 0 && number < 0.005 ? '< 0.01' : number.toFixed(2)
  return (
    <span className="font-mono" title={`EUR ${written} as the runner wrote it`}>
      EUR {cents}
    </span>
  )
}

/** The set sizes; for E1, how many gold concepts got no draft (MKC-616 item 4). */
function SetSizes({ report }: { report: EvalReport }) {
  const sizes = isObject(report.set_sizes) ? report.set_sizes : {}
  const { gold, drafted } = sizes
  const missing =
    report.suite === 'e1' && typeof gold === 'number' && typeof drafted === 'number' && gold > drafted
      ? `${gold - drafted} of ${gold} gold concepts got no draft.`
      : null
  return (
    <>
      <Pairs entries={scalarEntries(report.set_sizes)} />
      {missing ? <span className="mt-1 block text-xs text-muted-foreground">{missing}</span> : null}
    </>
  )
}

/** One report's header facts, its metrics, what it did not run (ruling F9) and its regressions. */
function ReportFacts({ report, previous }: { report: EvalReport; previous?: EvalReport }) {
  const models = Array.isArray(report.models) ? report.models.filter((m) => typeof m === 'string') : []
  // MKC-595.14 (decision 287): the prompt versions as written, so a report made after a change on
  // the "Models and prompts" page (`<id>.db<n>`) is told apart from one on the file (`<id>.v<n>`).
  const versions = Array.isArray(report.prompt_versions)
    ? report.prompt_versions.filter((v) => typeof v === 'string')
    : []
  const gaps = incomplete(report)
  const mode = modelMode(report)
  const mono = (value: string) => <span className="font-mono">{value}</span>
  const rows: (KeyValueRow | false)[] = [
    { key: 'Date', value: mono(report.date) },
    { key: 'Split', value: mono(report.split) },
    { key: models.length === 1 ? 'Model' : 'Models', value: mono(models.length === 0 ? 'none' : models.join(', ')) },
    { key: 'Prompt versions', value: <PromptVersions versions={versions} /> },
    // MKC-616 (item 4): no row when no mode is recorded.
    mode !== null && { key: 'Model mode', value: mode },
    { key: 'Spend', value: <Spend value={report.spend_eur} /> },
    { key: 'Set sizes', value: <SetSizes report={report} /> },
    { key: 'Metrics', value: <Metrics report={report} previous={previous} /> },
    gaps.notRun > 0 && { key: 'Not run', value: mono(String(gaps.notRun)) },
    gaps.stopped > 0 && { key: 'Stopped by a limit', value: mono(String(gaps.stopped)) },
    // One "Note" row holds every note, so the table's row keys stay unique.
    gaps.notes.length > 0 && {
      key: 'Note',
      value: (
        <ul className="space-y-1">
          {gaps.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      ),
    },
    { key: 'Regressions', value: <Regressions report={report} previous={previous} /> },
    // MKC-616 (the user, 09.12.2026): no File row; Download JSON carries the file name.
  ]
  // MKC-595.12 (item 23): the panel's inner padding, so the keys do not touch its edge.
  return <KeyValueTable rows={rows.filter((row): row is KeyValueRow => row !== false)} className="border-y-0 px-4" />
}

/** The page's own keys (`parseReport`, MKC-616): left out of the runner's JSON. */
const PAGE_KEYS = new Set(['file', 'date', 'order', 'markdown', 'committed'])

/** The report as the runner wrote it, formatted with two spaces. */
function runnerJson(report: EvalReport): string {
  return JSON.stringify(Object.fromEntries(Object.entries(report).filter(([key]) => !PAGE_KEYS.has(key))), null, 2)
}

/**
 * MKC-616 (item 1): the runner's Markdown report, then View JSON (shown only when asked) and
 * Download JSON (a data URL, named as the file).
 */
function ReportReading({ report }: { report: EvalReport }) {
  const [open, setOpen] = useState(false)
  const json = runnerJson(report)
  const id = `eval-report-${report.suite}`
  const action =
    'inline-flex h-8 items-center border border-control px-3 font-mono text-xs hover:bg-raise focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring'
  return (
    <section aria-labelledby={id} className="space-y-3 border-t border-line px-4 py-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id={id} className="text-base font-semibold">
          Report
        </h3>
        <div className="flex flex-wrap gap-2">
          <button type="button" aria-expanded={open} onClick={() => setOpen((shown) => !shown)} className={action}>
            {open ? 'Hide JSON' : 'View JSON'}
          </button>
          <a
            href={`data:application/json;charset=utf-8,${encodeURIComponent(json)}`}
            download={report.file}
            className={action}
          >
            Download JSON
          </a>
        </div>
      </div>
      {open ? <pre className="max-h-[60vh] overflow-auto border border-line bg-raise p-3 font-mono text-xs">{json}</pre> : null}
      {typeof report.markdown === 'string' && report.markdown.trim() !== '' ? (
        <ReportMarkdown markdown={report.markdown} />
      ) : (
        <p className="text-sm text-muted-foreground">No Markdown report beside this file.</p>
      )}
    </section>
  )
}

/** The big id of a suite: "E1", "Gate"; a suite without a number (`e7_embed`) has none. */
function code(suite: string): string | null {
  if (suite === 'gate') return 'Gate'
  return /^e\d+(-judge)?$/.test(suite) ? suite.toUpperCase() : null
}

/** The suite list's filter (canvas B). */
const FILTERS = [
  { value: 'all', label: 'All' },
  { value: 'with', label: 'With a report' },
  { value: 'without', label: 'No report yet' },
]

/**
 * The selected suite's detail (MKC-595.9): the 80 px id and the name, then the report facts or
 * an empty state. The heading reads "E1 · Extraction accuracy" ("Gate · Regression gate"; a
 * suite without a number by its name), so the region is named by it.
 */
function SuiteDetail({
  suite,
  name,
  report,
  previous,
}: {
  suite: string
  name: string
  report?: EvalReport
  previous?: EvalReport
}) {
  const id = `eval-${suite}`
  const big = code(suite)
  return (
    <section aria-labelledby={id} className="min-w-0 flex-[2.2_1_520px] border border-line bg-card text-card-foreground">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 border-t-2 border-b border-t-signal-edge border-b-line bg-raise px-4 py-5">
        <h2 id={id} className="flex min-w-0 flex-wrap items-center gap-x-6 gap-y-2">
          {big && (
            <>
              <span className="font-mono text-[80px] leading-none font-semibold">{big}</span>{' '}
              <span className="sr-only">·</span>{' '}
            </>
          )}
          <span className="text-[22px] leading-tight font-semibold">{name}</span>
        </h2>
        {/* MKC-616 (item 5): the dev server also reads files git does not track. */}
        {report ? (
          report.committed === false ? (
            <StatusBadge variant="awaiting">local, not committed</StatusBadge>
          ) : (
            <StatusBadge variant="done">Committed</StatusBadge>
          )
        ) : null}
      </div>
      {report ? (
        <>
          <ReportFacts report={report} previous={previous} />
          <ReportReading report={report} />
        </>
      ) : (
        <div className="space-y-2 px-4 py-6">
          <h3 className="text-base font-semibold">No report yet</h3>
          <p className="max-w-[60ch] text-sm text-muted-foreground">
            Once a report is committed, this panel shows its date, split, model, set sizes, spend, metrics and
            regressions.
          </p>
        </div>
      )}
    </section>
  )
}

/**
 * The eval report page (MKC-42, feature 60; admin only): each suite's latest committed report
 * from `eval/reports/*.json`, read at build time (decisions 234 to 236), with its regressions
 * against the previous run, its model mode and each suite's results in their shape (MKC-536,
 * decisions 264 to 266). MKC-595.9: the suites are a list on the left (filterable) and the
 * selected suite's report is the detail panel on the right; it opens on the first suite with a
 * report. MKC-616 (decision 291): the report says what a result means (meaning, trend, verdict),
 * shows the runner's Markdown and JSON, and marks a file git does not track as local.
 */
export function EvalReportsPage({ reports }: { reports?: EvalReport[] }) {
  const all = reports ?? committedReports()
  const latest = latestBySuite(all)
  const present = WHEN_PRESENT.filter(([suite]) => latest[suite])
  const suites = [...ALWAYS, ...present, GATE]
  const [filter, setFilter] = useState('all')
  const [selected, setSelected] = useState(() => (suites.find(([suite]) => latest[suite]) ?? suites[0])[0])
  const shown = suites.filter(([suite]) => filter === 'all' || (filter === 'with') === Boolean(latest[suite]))
  const current = shown.find(([suite]) => suite === selected) ?? shown[0]
  // MKC-616 (item 5): a suite whose latest report git does not track is counted as local.
  const withReport = suites.filter(([suite]) => latest[suite] && latest[suite].committed !== false).length
  const local = suites.filter(([suite]) => latest[suite]?.committed === false).length
  return (
    <div className="space-y-4">
      <div className="max-w-[75ch] space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Eval reports</h1>
        <p className="text-sm text-muted-foreground">
          The latest report of each suite: what each metric measures, how it moved since the previous
          report and a verdict against the targets in <code className="font-mono text-xs">frontend/src/lib/evalTargets.ts</code>.
          Spend is rounded to cents; point at it for the value as written. Changes made because of a result
          are in the{' '}
          <a href={IMPROVEMENT_LOG} className="font-medium underline underline-offset-4">
            Improvement log
          </a>
          .
        </p>
      </div>
      <div className="flex flex-wrap items-start gap-4">
        <Panel
          label="Suites"
          right={
            <span className="font-mono text-xs text-muted-foreground">
              {withReport} of {suites.length} with a committed report
              {local > 0 ? ` · ${local} local` : null}
            </span>
          }
          className="min-w-0 flex-[1_1_340px]"
          bodyClassName="p-0"
        >
          <div className="border-b border-line p-3">
            <OptionGroup label="Filter suites" name="eval-suite-filter" options={FILTERS} value={filter} onChange={setFilter} />
          </div>
          {shown.length === 0 ? (
            <p className="px-3 py-4 text-sm text-muted-foreground">No suite matches this filter.</p>
          ) : (
            <ol aria-label="Suites">
              {shown.map(([suite, name]) => {
                const report = latest[suite]
                const pressed = current?.[0] === suite
                return (
                  <li key={suite} className="border-b border-line last:border-b-0">
                    <button
                      type="button"
                      data-suite={suite}
                      aria-pressed={pressed}
                      onClick={() => setSelected(suite)}
                      className={cn(
                        'grid min-h-15 w-full grid-cols-[64px_minmax(0,1fr)] items-center gap-x-3 border-l-2 px-3 py-2 text-left',
                        'focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring',
                        // MKC-595.12 (item 22): selected as in the advisor rules list (amber edge, raised fill).
                        pressed ? 'border-signal-edge bg-selected' : 'border-transparent hover:bg-raise',
                      )}
                    >
                      <span className="font-mono text-[22px] leading-tight font-semibold">{code(suite) ?? '–'}</span>
                      <span className="flex min-w-0 flex-col gap-0.5">
                        <span className="font-semibold">{name}</span>
                        <span className="text-xs text-muted-foreground">
                          {report ? `${report.date} · split ${report.split}` : 'No report yet'}
                        </span>
                      </span>
                    </button>
                  </li>
                )
              })}
            </ol>
          )}
        </Panel>
        {current ? (
          <SuiteDetail
            key={current[0]}
            suite={current[0]}
            name={current[1]}
            report={latest[current[0]]}
            previous={latest[current[0]] && previousReport(all, latest[current[0]])}
          />
        ) : null}
      </div>
    </div>
  )
}
