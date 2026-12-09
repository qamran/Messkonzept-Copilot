import { useState } from 'react'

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

/** E3's metrics per operator, E6's cases as rows, the other suites' scalar metrics (decision 266). */
function Metrics({ report }: { report: EvalReport }) {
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
          </li>
        ))}
      </ul>
    )
  }
  const operators = report.suite === 'e3' ? operatorMetrics(report.metrics) : []
  if (operators.length === 0) return <Pairs entries={scalarEntries(report.metrics)} />
  return (
    <ul className="space-y-1">
      {operators.map(([operator, entries]) => (
        <li key={operator}>
          <span className="font-medium">{operator}</span>
          <Pairs entries={entries} />
        </li>
      ))}
    </ul>
  )
}

/** The keys that regressed against the previous run of the same split (decision 264). */
function Regressions({ report, previous }: { report: EvalReport; previous?: EvalReport }) {
  if (!previous) {
    const split = report.split && report.split !== 'n/a' ? ` of the ${report.split} split` : ''
    return <span>No previous report{split}.</span>
  }
  const keys = regressions(previous, report)
  return (
    <span>
      against <code>{previous.file}</code>: {keys.length === 0 ? 'none' : keys.join(', ')}
    </span>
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
  const mono = (value: string) => <span className="font-mono">{value}</span>
  const rows: (KeyValueRow | false)[] = [
    { key: 'Date', value: mono(report.date) },
    { key: 'Split', value: mono(report.split) },
    { key: models.length === 1 ? 'Model' : 'Models', value: mono(models.length === 0 ? 'none' : models.join(', ')) },
    { key: 'Prompt versions', value: mono(versions.length === 0 ? 'none' : versions.join(', ')) },
    { key: 'Model mode', value: modelMode(report) ?? 'not recorded' },
    { key: 'Spend', value: mono(`EUR ${spendText(report.spend_eur)}`) },
    { key: 'Set sizes', value: <Pairs entries={scalarEntries(report.set_sizes)} /> },
    { key: 'Metrics', value: <Metrics report={report} /> },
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
    { key: 'File', value: <code className="font-mono">{report.file}</code> },
  ]
  // MKC-595.12 (item 23): the panel's inner padding, so the keys do not touch its edge.
  return <KeyValueTable rows={rows.filter((row): row is KeyValueRow => row !== false)} className="border-y-0 px-4" />
}

/** The big id of a suite: "E1", "Gate"; a suite without a number (`e7_embed`) has none. */
function code(suite: string): string | null {
  if (suite === 'gate') return 'Gate'
  return /^e\d+$/.test(suite) ? suite.toUpperCase() : null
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
        {report ? <StatusBadge variant="done">Committed</StatusBadge> : null}
      </div>
      {report ? (
        <ReportFacts report={report} previous={previous} />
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
 * report.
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
  const withReport = suites.filter(([suite]) => latest[suite]).length
  return (
    <div className="space-y-4">
      <div className="max-w-[75ch] space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Eval reports</h1>
        <p className="text-sm text-muted-foreground">
          The latest committed report of each suite. Spend is as the runner wrote it. Changes made because
          of a result are in the{' '}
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
