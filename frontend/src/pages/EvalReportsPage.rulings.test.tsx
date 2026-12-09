import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { parseReport } from '@/lib/evalReports'
import { EvalReportsPage } from '@/pages/EvalReportsPage'
import { E1, E2, E4, E5, E6, E7, E8, E9, text, type ReportFixture } from '@/test/evalReportFixtures'
import { listedSuites, suiteRegion, suiteRow } from '@/test/evalReportsPage'

// MKC-42, the coordinator's rulings F7 and F9 (06.12.2026; development agent, red first).
// F7: E7 and E8 are listed like E9, only with a report.
// F9 (standing rule 13): a report that did not run everything says so next to its metrics:
// "Not run <n>" for the entries of `not_run`, "Stopped by a limit <n>" for the cases a harness
// limit stopped (or a stopped run never finished), and the cap note (`max_eur ...`). A report
// that ran everything shows neither line.

function show(...fixtures: ReportFixture[]) {
  render(<EvalReportsPage reports={fixtures.map((f) => parseReport(f.file, text(f)))} />)
}

// MKC-595.9: the suites are rows of a list and only the selected suite's report is shown, in
// one detail region; `region` selects the suite's row first, then returns that region.
function region(label: string): HTMLElement {
  return suiteRegion(label)
}

function variant(base: ReportFixture, report: Record<string, unknown>): ReportFixture {
  return { file: base.file, report: { ...base.report, ...report } }
}

describe('EvalReportsPage lists E7 and E8 with a report (MKC-42, ruling F7)', () => {
  it('shows E7 and E8 when they have a report', () => {
    show(E7, E8)
    const e7 = region('E7')
    expect(e7).toHaveTextContent('openrouter:vendor/embed-model')
    expect(e7).toHaveTextContent(/EUR\s*< 0\.01/) // MKC-616: to cents
    expect(e7).toHaveTextContent(/questions\s*30/)
    expect(e7).toHaveTextContent(/05\.12\.2026\s*12:00/)
    const e8 = region('E8')
    expect(e8).toHaveTextContent('openrouter:vendor/model-a')
    expect(e8).toHaveTextContent('openrouter:vendor/model-b')
    expect(e8).toHaveTextContent(/EUR\s*n\/a/)
    expect(e8).toHaveTextContent(/triage\s*10/)
    for (const r of [e7, e8]) expect(r).not.toHaveTextContent(/undefined|\[object Object\]|NaN|null/)
  })

  it('leaves E7 and E8 out without a report', () => {
    show(E1)
    // MKC-595.9: a suite is a row now; only the selected one has a region, so check the rows.
    expect(suiteRow('e1')).not.toBeNull()
    expect(suiteRow('e7')).toBeNull()
    expect(suiteRow('e8')).toBeNull()
  })

  it('lists the suites in order: E1 to E6, E7, E8, E9, then the gate', () => {
    show(E9, E8, E7)
    // MKC-595.9: the order of the rows in the suite list (one detail region only).
    const ids = listedSuites()
    expect(ids).toEqual(['eval-e1', 'eval-e2', 'eval-e3', 'eval-e4', 'eval-e5', 'eval-e6', 'eval-e7', 'eval-e8', 'eval-e9', 'eval-gate'])
  })
})

describe('EvalReportsPage says what a report did not run (MKC-42, ruling F9)', () => {
  it('shows the metrics (scalars only, null as n/a)', () => {
    show(variant(E9, { metrics: { completion_rate: 0.6923076923076923, refused: 0, mean_steps: null, nested: { a: 1 } } }))
    const e9 = region('E9')
    expect(e9).toHaveTextContent(/completion_rate\s*0\.692/)
    expect(e9).toHaveTextContent(/refused\s*0/)
    expect(e9).toHaveTextContent(/mean_steps\s*n\/a/)
    expect(e9).not.toHaveTextContent(/nested|\[object Object\]|null/)
  })

  it('counts the entries of not_run (E4)', () => {
    show(variant(E4, { not_run: ['faults:full', 'faults:baseline'] }))
    expect(region('E4')).toHaveTextContent(/not run\s*2/i)
  })

  it('counts the not_run entry of the E6 fixture and shows its cap note', () => {
    const note = 'max_eur 0.5: spent EUR 0.004321; stopped before a call could pass it; not run: infer_lbs:strong.'
    show(variant(E6, { notes: ['A general note.', note] }))
    const e6 = region('E6')
    expect(e6).toHaveTextContent(/not run\s*1/i)
    expect(e6).toHaveTextContent(note)
    expect(e6).not.toHaveTextContent('A general note.')
  })

  it("shows E6's cap note when every candidate ran, without a not-run count", () => {
    const note = 'max_eur 0.5: spent EUR 0.004321; every candidate ran.'
    show(variant(E6, { not_run: [], notes: [note] }))
    const e6 = region('E6')
    expect(e6).toHaveTextContent(note)
    expect(e6).not.toHaveTextContent(/not run\s*\d/i)
  })

  it('counts the E9 cases a limit stopped (the committed E9 shape)', () => {
    show(E9)
    expect(region('E9')).toHaveTextContent(/stopped by a limit\s*1/i)
  })

  it('counts every limit reason, with or without detail, and a case a stopped run never finished', () => {
    const cases = [
      { key: 'a', passed: false, failure: 'step_limit' },
      { key: 'b', passed: false, failure: 'resume_limit' },
      { key: 'c', passed: false, failure: 'run_step_limit' },
      { key: 'd', passed: false, failure: 'wall_time' },
      { key: 'e', passed: false, failure: 'cost_limit: EUR 1.00' },
      { key: 'f', passed: false, failure: 'model_unavailable' },
      { key: 'g', passed: false, failure: null },
      // Not counted: a model or tool error, malformed output, a finished item.
      { key: 'h', passed: false, failure: 'model_error: TimeoutError' },
      { key: 'i', passed: false, failure: 'tool_error: ValueError' },
      { key: 'j', passed: false, failure: 'malformed_output' },
      { key: 'k', passed: true, failure: null },
    ]
    show(variant(E9, { cases }))
    expect(region('E9')).toHaveTextContent(/stopped by a limit\s*7(?!\d)/i)
  })

  it('does not count a failed case of a suite without a failure field (E1)', () => {
    show(variant(E1, { cases: [{ key: 'x', drafted: true, passed: false }] }))
    expect(region('E1')).not.toHaveTextContent(/stopped by a limit/i)
  })

  it('shows neither line for a report that ran everything', () => {
    const complete = variant(E9, { cases: [{ key: 'k', passed: true, failure: null }] })
    show(E1, E2, variant(E4, { not_run: [] }), E5, complete)
    for (const label of ['E1', 'E2', 'E4', 'E5', 'E9']) {
      expect(region(label), label).not.toHaveTextContent(/not run|stopped by a limit/i)
    }
  })
})
