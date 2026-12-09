import { describe, expect, it, vi } from 'vitest'

import { E4 } from '@/test/evalReportFixtures'
import { E1_BEFORE, E1_NOW, extra, showReports, variant } from '@/test/evalReportMeaning'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-616 red tests (test agent), issue #616 item 3: good or bad per metric.
// Pinned:
// - `@/lib/evalTargets` exports `EVAL_TARGETS: Record<suite, Record<metric, MetricTarget>>` with
//   `MetricTarget = { measures: string; higherIsBetter: boolean; good?: number; ok?: number }`
//   (the coordinator's targets, the user's choice; see `evalTargets.test.ts`) and
//   `verdict(value, target)`. The page reads both; this file mocks only `EVAL_TARGETS`.
// - Each scalar metric of `report.metrics` is an element `[data-metric="<name>"]` in the
//   selected report's region. It holds the value (3 decimals, as today), and, when the suite's
//   targets list the metric, its `measures` line and "higher is better" or "lower is better".
// - Against `previousReport()` (same suite and split) it shows "▲ +<delta>" when the value rose
//   and "▼ -<delta>" (ASCII or Unicode minus) when it fell, 3 decimals; no arrow without a
//   previous report.
// - The verdict is text: "good", "needs work" or "poor" (colour alone is not enough); a metric
//   with no `good`/`ok` target, or no entry, shows none.

vi.mock('@/lib/evalTargets', async (importOriginal) => ({
  ...((await importOriginal()) as Record<string, unknown>),
  EVAL_TARGETS: {
    e1: {
      exact_match: { measures: 'Share of gold concepts drafted with every field right.', higherIsBetter: true, good: 0.8, ok: 0.5 },
      count: { measures: 'Gold concepts scored.', higherIsBetter: true },
    },
    e4: {
      overhead_time_s: { measures: 'Extra seconds the harness adds to a run.', higherIsBetter: false, good: 0.5, ok: 1.0 },
    },
  },
}))

const VERDICT = /\b(good|needs work|poor)\b/i

function metric(scope: HTMLElement, name: string): HTMLElement {
  const found = scope.querySelector<HTMLElement>(`[data-metric="${name}"]`)
  expect(found, `a [data-metric="${name}"] element`).not.toBeNull()
  return found!
}

describe('EvalReportsPage: what a metric measures (MKC-616 item 3)', () => {
  it('says what each listed metric measures and which way is better', () => {
    showReports(extra(E1_NOW), extra(E4))
    const exact = metric(suiteRegion('E1'), 'exact_match')
    expect(exact).toHaveTextContent('0.385')
    expect(exact).toHaveTextContent('Share of gold concepts drafted with every field right.')
    expect(exact).toHaveTextContent(/higher is better/i)
    const overhead = metric(suiteRegion('E4'), 'overhead_time_s')
    expect(overhead).toHaveTextContent('Extra seconds the harness adds to a run.')
    expect(overhead).toHaveTextContent(/lower is better/i)
  })
})

describe('EvalReportsPage: the change since the previous report (MKC-616 item 3)', () => {
  it('shows ▲ and the delta when a metric rose (exact_match 0.231 to 0.385)', () => {
    showReports(extra(E1_BEFORE), extra(E1_NOW))
    expect(metric(suiteRegion('E1'), 'exact_match')).toHaveTextContent(/▲\s*\+0\.154/)
  })

  it('shows ▼ and the delta when a metric fell, also for a lower-is-better metric', () => {
    const before = variant(E4, '021220262028-e4.json', { metrics: { overhead_time_s: 0.3 } })
    showReports(extra(before), extra(E4))
    const overhead = metric(suiteRegion('E4'), 'overhead_time_s')
    expect(overhead).toHaveTextContent(/▼\s*[-−]0\.070?(?!\d)/)
    expect(overhead).not.toHaveTextContent('▲')
  })

  it('shows no arrow without a previous report of the same split', () => {
    const otherSplit = variant(E1_BEFORE, E1_BEFORE.file, { split: 'dev' })
    showReports(extra(otherSplit), extra(E1_NOW))
    const exact = metric(suiteRegion('E1'), 'exact_match')
    expect(exact).not.toHaveTextContent(/[▲▼]/)
  })
})

describe('EvalReportsPage: a verdict against the targets (MKC-616 item 3)', () => {
  const at = (value: number) => extra(variant(E1_NOW, E1_NOW.file, { metrics: { exact_match: value, count: 13 } }))

  it('says "good" at or above the good target', () => {
    showReports(at(0.9))
    expect(metric(suiteRegion('E1'), 'exact_match')).toHaveTextContent(/\bgood\b/i)
  })

  it('says "needs work" between ok and good', () => {
    showReports(at(0.6))
    expect(metric(suiteRegion('E1'), 'exact_match')).toHaveTextContent(/needs work/i)
  })

  it('says "poor" below ok (the user\'s 0.385)', () => {
    showReports(extra(E1_NOW))
    expect(metric(suiteRegion('E1'), 'exact_match')).toHaveTextContent(/\bpoor\b/i)
  })

  it('judges a lower-is-better metric the other way round', () => {
    showReports(extra(E4))
    expect(metric(suiteRegion('E4'), 'overhead_time_s')).toHaveTextContent(/\bgood\b/i)
  })

  it('shows no verdict for a metric without a target or without an entry', () => {
    showReports(extra(variant(E1_NOW, E1_NOW.file, { metrics: { exact_match: 0.9, count: 13, stray: 0.5 } })))
    const e1 = suiteRegion('E1')
    expect(metric(e1, 'count')).not.toHaveTextContent(VERDICT)
    expect(metric(e1, 'stray')).not.toHaveTextContent(VERDICT)
    expect(metric(e1, 'stray')).not.toHaveTextContent(/is better/i)
  })
})
