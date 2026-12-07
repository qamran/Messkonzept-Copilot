import type { ReactNode } from 'react'

import {
  caseRows,
  committedReports,
  type EvalReport,
  incomplete,
  latestBySuite,
  modelMode,
  operatorMetrics,
  scalarEntries,
  spendText,
} from '@/lib/evalReports'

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

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[8rem_1fr] gap-2">
      <dt className="font-medium">{label}</dt>
      <dd>{children}</dd>
    </div>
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

/** One report's header facts, its metrics and what it did not run (ruling F9). */
function ReportFacts({ report }: { report: EvalReport }) {
  const models = Array.isArray(report.models) ? report.models.filter((m) => typeof m === 'string') : []
  const gaps = incomplete(report)
  return (
    <dl className="space-y-1 text-sm">
      <Row label="Date">{report.date}</Row>
      <Row label="Split">{report.split}</Row>
      <Row label={models.length === 1 ? 'Model' : 'Models'}>
        {models.length === 0 ? 'none' : models.join(', ')}
      </Row>
      <Row label="Model mode">{modelMode(report) ?? 'not recorded'}</Row>
      <Row label="Spend">EUR {spendText(report.spend_eur)}</Row>
      <Row label="Set sizes">
        <Pairs entries={scalarEntries(report.set_sizes)} />
      </Row>
      <Row label="Metrics">
        <Metrics report={report} />
      </Row>
      {gaps.notRun > 0 && <Row label="Not run">{gaps.notRun}</Row>}
      {gaps.stopped > 0 && <Row label="Stopped by a limit">{gaps.stopped}</Row>}
      {gaps.notes.map((note) => (
        <Row key={note} label="Note">
          {note}
        </Row>
      ))}
      <Row label="File">
        <code>{report.file}</code>
      </Row>
    </dl>
  )
}

/** "E1 · Extraction accuracy", "Gate · Regression gate"; a suite without a number (`e7_embed`) by its name. */
function heading(suite: string, name: string): string {
  if (suite === 'gate') return `Gate · ${name}`
  return /^e\d+$/.test(suite) ? `${suite.toUpperCase()} · ${name}` : name
}

function Suite({ suite, name, report }: { suite: string; name: string; report?: EvalReport }) {
  const id = `eval-${suite}`
  return (
    <section aria-labelledby={id} className="space-y-2 rounded-lg border p-4">
      <h2 id={id} className="font-heading text-lg font-semibold">
        {heading(suite, name)}
      </h2>
      {report ? <ReportFacts report={report} /> : <p className="text-sm text-muted-foreground">No report yet.</p>}
    </section>
  )
}

/**
 * The eval report page (MKC-42, feature 60; admin only): each suite's latest committed report
 * from `eval/reports/*.json`, read at build time (decisions 234 to 236).
 */
export function EvalReportsPage({ reports }: { reports?: EvalReport[] }) {
  const latest = latestBySuite(reports ?? committedReports())
  const present = WHEN_PRESENT.filter(([suite]) => latest[suite])
  const suites = [...ALWAYS, ...present, GATE]
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Eval reports</h1>
        <p className="text-sm text-muted-foreground">
          The latest committed report of each suite. Spend is as the runner wrote it.
        </p>
      </div>
      {suites.map(([suite, name]) => (
        <Suite key={suite} suite={suite} name={name} report={latest[suite]} />
      ))}
    </div>
  )
}
