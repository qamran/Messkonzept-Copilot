import { scalarText } from '@/lib/evalReports'
import { EVAL_TARGETS, type MetricTarget, targetKey, type Verdict, verdict } from '@/lib/evalTargets'
import { cn } from '@/lib/utils'

// MKC-616 (#616 item 3): each metric says what it measures, which way is better, how it moved
// since the suite's previous report and, against the targets (`@/lib/evalTargets`, decision
// 291), whether it is good. The verdict is always written out; its colour only repeats it.

/** The target of `metric` in `suite`: by its own name, else by its pattern (`targetKey`). */
function targetOf(suite: string, metric: string): MetricTarget | undefined {
  const targets = EVAL_TARGETS[suite]
  if (!targets) return undefined
  if (targets[metric]) return targets[metric]
  const key = targetKey(metric)
  return key === null ? undefined : targets[key]
}

/** Success, amber ink and destructive (DESIGN.md), each with its own mark shape too. */
const TONE: Record<Verdict, string> = {
  good: 'border-success text-success',
  'needs work': 'border-signal-ink text-signal-ink',
  poor: 'border-destructive text-destructive',
}
const MARK: Record<Verdict, string> = { good: '●', 'needs work': '◐', poor: '○' }

function VerdictBadge({ value }: { value: Verdict }) {
  return (
    <span
      data-verdict={value}
      className={cn('inline-flex items-center gap-1 border px-1.5 font-mono text-[11px] leading-5 uppercase', TONE[value])}
    >
      <span aria-hidden="true">{MARK[value]}</span> {value}
    </span>
  )
}

/** The verdict of one value against its target (E6's per-case accuracy); nothing without one. */
export function MetricVerdict({ suite, metric, value }: { suite: string; metric: string; value: unknown }) {
  const judged = typeof value === 'number' ? verdict(value, targetOf(suite, metric)) : null
  return judged ? <VerdictBadge value={judged} /> : null
}

/** "▲ +0.154" or "▼ −0.070" against the previous value; "no change" when equal to 3 decimals. */
function Trend({ now, before, file }: { now: number; before: number; file: string }) {
  const delta = Math.round((now - before) * 1000) / 1000
  const title = `${scalarText(before)} in ${file}`
  if (delta === 0) {
    return (
      <span className="text-xs text-muted-foreground" title={title}>
        no change
      </span>
    )
  }
  return (
    <span className="font-mono text-xs" title={title}>
      {delta > 0 ? `▲ +${delta.toFixed(3)}` : `▼ −${Math.abs(delta).toFixed(3)}`}
    </span>
  )
}

export type MetricListProps = {
  suite: string
  /** The scalar metrics of one report (or of one operator, E3). */
  metrics: Record<string, unknown>
  /** The same metrics of the suite's previous report, if there is one. */
  previous?: Record<string, unknown>
  previousFile?: string
}

/** One item per scalar metric: `[data-metric=<name>]` with value, trend, verdict and meaning. */
export function MetricList({ suite, metrics, previous, previousFile }: MetricListProps) {
  const entries = Object.entries(metrics).filter(([, value]) => scalarText(value) !== null)
  if (entries.length === 0) return <span>none</span>
  return (
    <ul className="space-y-2">
      {entries.map(([name, value]) => {
        const target = targetOf(suite, name)
        const before = previous?.[name]
        const judged = typeof value === 'number' ? verdict(value, target) : null
        return (
          <li key={name} data-metric={name}>
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span>
                <span className="text-muted-foreground">{name}</span> <span className="font-mono">{scalarText(value)}</span>
              </span>
              {typeof value === 'number' && typeof before === 'number' && previousFile ? (
                <Trend now={value} before={before} file={previousFile} />
              ) : null}{' '}
              {judged ? <VerdictBadge value={judged} /> : null}
            </span>{' '}
            {target ? (
              <span className="block text-xs text-muted-foreground">
                {target.measures}
                {target.isCount ? null : target.higherIsBetter ? ' Higher is better.' : ' Lower is better.'}
              </span>
            ) : null}
          </li>
        )
      })}
    </ul>
  )
}
