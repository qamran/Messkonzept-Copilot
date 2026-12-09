import { render, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { parseReport } from '@/lib/evalReports'
import { EvalReportsPage } from '@/pages/EvalReportsPage'
import { E1, E4, E6, text, type ReportFixture } from '@/test/evalReportFixtures'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-536 (#536): the coordinator's rulings that go further than the test agent's red tests
// (development agent, red first). F-16-4: a report with no mode, or a null one, shows "Model mode
// not recorded"; MKC-616 (item 4) leaves that row out instead. F-16-6: the previous run is of
// the same suite AND the same split; with none the page says "No previous report", naming the
// split when the report has one (not `n/a`).

function show(...fixtures: ReportFixture[]) {
  render(<EvalReportsPage reports={fixtures.map((f) => parseReport(f.file, text(f)))} />)
}

// MKC-595.9: the suites are rows of a list and only the selected suite's report is shown, in
// one detail region; `region` selects the suite's row first, then returns that region.
function region(label: string): HTMLElement {
  return suiteRegion(label)
}

function row(scope: HTMLElement, label: string): string {
  const labels = within(scope).getAllByText(label, { exact: true })
  expect(labels, `one "${label}" row`).toHaveLength(1)
  return labels[0].parentElement?.textContent ?? ''
}

function variant(base: ReportFixture, file: string, report: Record<string, unknown>): ReportFixture {
  return { file, report: { ...base.report, ...report } }
}

describe('EvalReportsPage: a mode that is not recorded (ruling F-16-4)', () => {
  // MKC-616 (item 4): a mode that is not recorded has no row, never "live".
  it('has no Model mode row for a report with no mode field', () => {
    show(E1)
    expect(region('E1')).not.toHaveTextContent(/model mode|not recorded|\blive\b/i)
  })

  it('has no Model mode row when the mode fields are null', () => {
    show(variant(E6, E6.file, { model_mode: null, mode: null }))
    expect(region('E6')).not.toHaveTextContent(/model mode|not recorded|\blive\b/i)
  })

  it('falls back to `mode` when `model_mode` is null', () => {
    show(variant(E6, E6.file, { model_mode: null, mode: 'replay' }))
    expect(row(region('E6'), 'Model mode')).toMatch(/^Model mode\s*replay$/)
  })

  it('shows `record` as written (a recorded provider run is a real run)', () => {
    show(variant(E6, E6.file, { model_mode: 'record' }))
    expect(row(region('E6'), 'Model mode')).toMatch(/^Model mode\s*record$/)
  })

  it('has no Model mode row for a mode that is not text', () => {
    show(variant(E6, E6.file, { model_mode: 1, mode: ['live'] }))
    expect(region('E6')).not.toHaveTextContent(/model mode|not recorded|\blive\b/i)
  })
})

describe('EvalReportsPage: the previous run is of the same split (ruling F-16-6)', () => {
  const pass = (key: string) => ({ key, passed: true })
  const fail = (key: string) => ({ key, passed: false })

  it('says "No previous report", naming the split, when only another split has one', () => {
    const dev = variant(E1, '011220262233-e1.json', { split: 'dev', cases: [pass('stromnetz-berlin:1')] })
    const test = variant(E1, '041220261000-e1.json', { split: 'test', cases: [fail('stromnetz-berlin:1')] })
    show(dev, test)
    const regressions = row(region('E1'), 'Regressions')
    expect(regressions).toMatch(/no previous report/i)
    expect(regressions).toMatch(/\btest\b/)
    expect(regressions).not.toContain('011220262233-e1.json')
    expect(regressions).not.toContain('stromnetz-berlin:1')
  })

  it('compares with the last report of the same split, skipping another split in between', () => {
    const dev1 = variant(E1, '011220262233-e1.json', { split: 'dev', cases: [pass('stromnetz-berlin:1')] })
    const test = variant(E1, '031220260900-e1.json', { split: 'test', cases: [pass('stromnetz-berlin:2')] })
    const dev2 = variant(E1, '041220261000-e1.json', { split: 'dev', cases: [fail('stromnetz-berlin:1')] })
    show(dev2, test, dev1)
    const regressions = row(region('E1'), 'Regressions')
    expect(regressions).toContain('011220262233-e1.json')
    expect(regressions).toContain('stromnetz-berlin:1')
    expect(regressions).not.toContain('031220260900-e1.json')
  })

  it('lists a key that passed before and now has no passed field (no result is not a pass)', () => {
    const previous = variant(E1, '011220262233-e1.json', { cases: [pass('stromnetz-berlin:1'), pass('stromnetz-berlin:2')] })
    const current = variant(E1, '041220261000-e1.json', { cases: [{ key: 'stromnetz-berlin:1' }, pass('stromnetz-berlin:2')] })
    show(previous, current)
    const regressions = row(region('E1'), 'Regressions')
    expect(regressions).toContain('stromnetz-berlin:1')
    expect(regressions).not.toContain('stromnetz-berlin:2')
  })

  it('names no split for a report whose split is n/a (E4)', () => {
    show(E4)
    expect(row(region('E4'), 'Regressions')).toMatch(/^Regressions\s*No previous report\.?$/)
  })
})
