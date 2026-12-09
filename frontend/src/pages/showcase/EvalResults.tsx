import { Panel } from '@/components/ui'
import {
  committedReports,
  incomplete,
  latestBySuite,
  modelMode,
  operatorMetrics,
  scalarEntries,
  scalarText,
  type EvalReport,
} from '@/lib/evalReports'
import { EVAL_CHANGES, SUITES } from '@/pages/showcase/content'

/**
 * MKC-615 (decision 290): the eval results on the showcase page, read from the committed reports
 * (`committedReports()`, the eval report page's source; decision 173), never written by hand.
 * Each suite's newest report shows its key metric as given, a weak one too, with one line on
 * what it measures, the model mode as written and what the report did not run. The suites with
 * no report are listed as such.
 */
export function EvalResults() {
  let reports: EvalReport[] = []
  let error: string | null = null
  try {
    reports = committedReports()
  } catch (e) {
    error = e instanceof Error ? e.message : String(e)
  }
  const latest = latestBySuite(reports)
  const shown = Object.keys(latest).sort((a, b) => a.localeCompare(b, 'en', { numeric: true }))
  const missing = Object.keys(SUITES).filter((suite) => !(suite in latest))
  return (
    <Panel label="Eval results" bodyClassName="space-y-4 p-4 sm:p-6">
      <p className="max-w-prose text-sm text-muted-foreground">
        The newest committed report of each suite, as the runner wrote it. A low score is shown as it is.
      </p>
      {error && <p className="text-sm text-destructive">The reports could not be read: {error}</p>}
      {shown.length > 0 && (
        <ul aria-label="Reports" className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {shown.map((suite) => (
            <ReportCard key={suite} report={latest[suite]} />
          ))}
        </ul>
      )}
      {missing.length > 0 && (
        <p className="text-sm text-ink-2">
          No committed report yet: {missing.map((s) => s.toUpperCase()).join(', ')}. Their runners are tested on
          fixtures and replay; the live runs come with the final evaluation (MKC-365).
        </p>
      )}
      <div className="space-y-1 border-t border-line pt-3">
        <p className="text-sm text-ink-2">
          <span className="font-medium text-foreground">What the results changed: </span>
          {EVAL_CHANGES.text}
        </p>
        <p className="font-mono text-xs text-muted-foreground">{EVAL_CHANGES.source.join(' · ')}</p>
      </div>
    </Panel>
  )
}

function ReportCard({ report }: { report: EvalReport }) {
  const suite = SUITES[report.suite]
  const metrics = (report.metrics ?? {}) as Record<string, unknown>
  const key = suite?.key
  const headline = key && key in metrics ? scalarText(metrics[key]) : null
  const scalars = scalarEntries(metrics).filter(([name]) => name !== key)
  const operators = report.suite === 'e3' ? operatorMetrics(metrics) : []
  const models = Array.isArray(report.models) ? report.models.filter((m) => typeof m === 'string').join(', ') : ''
  const mode = modelMode(report)
  const gaps = incomplete(report)
  return (
    <li className="flex flex-col gap-3 border border-line bg-card p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3">
        <h3 className="text-base font-semibold text-foreground">
          <span className="mr-2 font-mono text-sm text-muted-foreground">{report.suite.toUpperCase()}</span>
          {suite?.name ?? 'Eval report'}
        </h3>
        <span className="font-mono text-xs text-muted-foreground">{report.date}</span>
      </div>
      {suite && <p className="text-sm text-ink-2">{suite.measures}</p>}
      {headline !== null && (
        <p className="flex items-baseline gap-2">
          <span className="font-mono text-2xl font-semibold text-foreground tabular-nums">{headline}</span>
          <span className="font-mono text-xs text-muted-foreground">{key}</span>
        </p>
      )}
      <Values rows={scalars} />
      {operators.map(([operator, rows]) => (
        <div key={operator} className="space-y-1">
          <p className="font-mono text-xs text-foreground">{operator}</p>
          <Values rows={rows} />
        </div>
      ))}
      {report.suite === 'e1' && <FieldRecall fields={metrics.fields} />}
      <dl className="mt-auto space-y-0.5 border-t border-line pt-3 font-mono text-xs text-muted-foreground">
        <div>
          <dt className="inline">Model mode: </dt>
          <dd className="inline">{mode ?? 'not recorded'}</dd>
        </div>
        {models && (
          <div>
            <dt className="inline">Models: </dt>
            <dd className="inline break-all">{models}</dd>
          </div>
        )}
        <div>
          <dt className="inline">Split: </dt>
          <dd className="inline">{report.split}</dd>
        </div>
      </dl>
      {mode === 'scripted' && (
        <p className="text-xs text-ink-2">A scripted fake model: these numbers show the harness, not a real model.</p>
      )}
      {(gaps.notRun > 0 || gaps.stopped > 0 || gaps.notes.length > 0) && (
        <p className="text-xs text-signal-ink">
          Incomplete: {gaps.notRun} not run, {gaps.stopped} stopped
          {gaps.notes.length > 0 ? `; ${gaps.notes.join(' ')}` : ''}
        </p>
      )}
    </li>
  )
}

function Values({ rows }: { rows: [string, string][] }) {
  if (rows.length === 0) return null
  return (
    <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-0.5 text-sm">
      {rows.map(([name, value]) => (
        <div key={name} className="contents">
          <dt className="truncate font-mono text-xs text-muted-foreground">{name}</dt>
          <dd className="text-right font-mono text-xs text-foreground tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

/** E1's per-field recall and precision (`metrics.fields`), each as written. */
function FieldRecall({ fields }: { fields: unknown }) {
  if (typeof fields !== 'object' || fields === null || Array.isArray(fields)) return null
  const rows = Object.entries(fields).flatMap(([field, value]) => {
    if (typeof value !== 'object' || value === null) return []
    const { precision, recall } = value as Record<string, unknown>
    return [[`${field} P / R`, `${scalarText(precision) ?? 'n/a'} / ${scalarText(recall) ?? 'n/a'}`] as [string, string]]
  })
  return <Values rows={rows} />
}
