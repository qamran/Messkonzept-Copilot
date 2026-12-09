import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { parseReport } from '@/lib/evalReports'
import { EvalReportsPage } from '@/pages/EvalReportsPage'
import { E1, E3, E4, E6, E7, E8, E9, text, type ReportFixture } from '@/test/evalReportFixtures'
import { E3_REAL, E7_EMBED } from '@/test/evalReportFollowupFixtures'
import { listedSuites, selectSuite, suiteRegion, suiteRow } from '@/test/evalReportsPage'

// MKC-536 (#536; PR #531 review notes 1 and 4, PR #533 review note 4; rulings F-16-1, F-16-2).
// Test agent, red first. The page only (`EvalReportsPage({ reports })`), no new export:
// 1. Each suite with a report compares it with the previous committed report of the same suite
//    (`mkc.eval.report.regressions`: a key that passed before and is present but failing now)
//    and links the improvement log `eval/iterations.md`. Without a previous report it says so.
// 2. A "Model mode" row: `model_mode` (E4, E6) or `mode` (E3, E8), as written; a report without
//    either never reads as a live run.
// 3. E3's metrics (nested per operator) and E6's rows (`cases`, no `metrics`) in their real shape.
// 4. A committed `e7_embed` report is shown, after E7 and before E8.
//
// A row is its label and its value in one parent element (like the page's `Row`): `row()` reads
// the parent's text of the element whose whole text is the label.

function show(...fixtures: ReportFixture[]) {
  render(<EvalReportsPage reports={fixtures.map((f) => parseReport(f.file, text(f)))} />)
}

// MKC-595.9: the suites are rows of a list and only the selected suite's report is shown;
// `region` and `bySuite` select the suite's row first (`bySuite` is null when it is not listed).
function region(label: string): HTMLElement {
  return suiteRegion(label)
}

function bySuite(suite: string): HTMLElement | null {
  if (!suiteRow(suite)) return null
  selectSuite(suite)
  return document.querySelector<HTMLElement>(`section[aria-labelledby="eval-${suite}"]`)
}

function row(scope: HTMLElement, label: string): string {
  const labels = within(scope).getAllByText(label, { exact: true })
  expect(labels, `one "${label}" row`).toHaveLength(1)
  return labels[0].parentElement?.textContent ?? ''
}

function variant(base: ReportFixture, file: string, report: Record<string, unknown>): ReportFixture {
  return { file, report: { ...base.report, ...report } }
}

const pass = (key: string) => ({ key, passed: true })
const fail = (key: string) => ({ key, passed: false })

describe('EvalReportsPage: regressions against the previous run (MKC-536 item 1)', () => {
  it('lists the keys that passed in the previous report and fail now, naming that report', () => {
    const previous = variant(E1, '011220262233-e1.json', {
      cases: [pass('stromnetz-berlin:1'), pass('stromnetz-berlin:2'), fail('stromnetz-berlin:3'), pass('stromnetz-berlin:4')],
    })
    const current = variant(E1, '041220261000-e1.json', {
      cases: [pass('stromnetz-berlin:1'), fail('stromnetz-berlin:2'), fail('stromnetz-berlin:3'), fail('stromnetz-berlin:5')],
    })
    show(previous, current)
    const regressions = row(region('E1'), 'Regressions')
    expect(regressions).toContain('stromnetz-berlin:2')
    expect(regressions).toContain('011220262233-e1.json')
    // failing before too (3), gone now (4), new and failing (5), still passing (1): none regressed
    for (const key of ['stromnetz-berlin:1', 'stromnetz-berlin:3', 'stromnetz-berlin:4', 'stromnetz-berlin:5']) {
      expect(regressions).not.toContain(key)
    }
  })

  it('compares with the report just before the latest, not an older one', () => {
    const oldest = variant(E1, '011220262233-e1.json', { cases: [pass('stromnetz-berlin:7')] })
    const middle = variant(E1, '031220260900-e1.json', { cases: [fail('stromnetz-berlin:7'), pass('stromnetz-berlin:8')] })
    const newest = variant(E1, '041220261000-e1.json', { cases: [fail('stromnetz-berlin:7'), fail('stromnetz-berlin:8')] })
    show(newest, oldest, middle)
    const regressions = row(region('E1'), 'Regressions')
    expect(regressions).toContain('031220260900-e1.json')
    expect(regressions).toContain('stromnetz-berlin:8')
    expect(regressions).not.toContain('stromnetz-berlin:7')
    expect(regressions).not.toContain('011220262233-e1.json')
  })

  it('says "none" when a previous report exists and nothing regressed', () => {
    const previous = variant(E1, '011220262233-e1.json', { cases: [pass('stromnetz-berlin:1'), fail('stromnetz-berlin:2')] })
    const current = variant(E1, '041220261000-e1.json', { cases: [pass('stromnetz-berlin:1'), pass('stromnetz-berlin:2')] })
    show(previous, current)
    const regressions = row(region('E1'), 'Regressions')
    expect(regressions).toContain('011220262233-e1.json')
    expect(regressions).toMatch(/\bnone\b/)
    expect(regressions).not.toContain('stromnetz-berlin:')
  })

  it('says there is no previous report when a suite has only one, without an error', () => {
    show(E1)
    const e1 = region('E1')
    expect(e1).toHaveTextContent(/no previous report/i)
    expect(e1).not.toHaveTextContent(/undefined|\[object Object\]|NaN|error/i)
  })

  it('counts a case a limit stopped as a regression when it passed before (standing rule 13)', () => {
    const previous = variant(E9, '011220262123-e9.json', { cases: [{ key: 'stromnetz-berlin:1.1', passed: true, steps: 8, failure: null }] })
    const current = variant(E9, '051220262000-e9.json', { cases: [{ key: 'stromnetz-berlin:1.1', passed: false, steps: 12, failure: 'step_limit' }] })
    show(previous, current)
    const e9 = region('E9')
    expect(row(e9, 'Regressions')).toContain('stromnetz-berlin:1.1')
    expect(e9).toHaveTextContent(/stopped by a limit\s*1/i)
  })

  it('finds no regression in cases without a passed field (E6)', () => {
    const previous = variant(E6, '051220261845-e6.json', {})
    show(previous, E6)
    const regressions = row(region('E6'), 'Regressions')
    expect(regressions).toContain('051220261845-e6.json')
    expect(regressions).toMatch(/\bnone\b/)
    expect(regressions).not.toContain('infer_lbs:')
  })

  it('links the improvement log eval/iterations.md', () => {
    show(E1)
    const link = screen.getByRole('link', { name: /improvement log/i })
    expect(link.getAttribute('href') ?? '').toMatch(/eval\/iterations\.md$/)
  })
})

describe('EvalReportsPage: the model mode (MKC-536 item 2, ruling F-16-2)', () => {
  it('shows E4 as scripted (model_mode)', () => {
    show(E4)
    expect(row(region('E4'), 'Model mode')).toMatch(/Model mode\s*scripted/)
  })

  it("shows E6's model_mode as written, joined modes included", () => {
    for (const mode of ['replay', 'live+replay', 'none']) {
      const { unmount } = render(<EvalReportsPage reports={[parseReport(E6.file, text(variant(E6, E6.file, { model_mode: mode })))]} />)
      const escaped = mode.replace(/[+]/g, '\\+')
      expect(row(region('E6'), 'Model mode')).toMatch(new RegExp(`^Model mode\\s*${escaped}(?![+\\w])`))
      unmount()
    }
  })

  it('reads the mode of E3 and E8 from their `mode` key', () => {
    show(E3_REAL, variant(E8, E8.file, { mode: 'live' }))
    expect(row(region('E3'), 'Model mode')).toMatch(/Model mode\s*replay/)
    expect(row(region('E8'), 'Model mode')).toMatch(/Model mode\s*live/)
  })

  it('never shows a report without a mode as a live run', () => {
    show(E1, E9, E7)
    for (const label of ['E1', 'E9', 'E7']) {
      expect(region(label)).not.toHaveTextContent(/Model mode\s*live/i)
    }
  })
})

describe("EvalReportsPage: E3's and E6's real shape (MKC-536 item 3)", () => {
  it("shows E3's metrics per operator, not 'none'", () => {
    show(E3_REAL)
    const e3 = region('E3')
    const metrics = row(e3, 'Metrics')
    expect(metrics).not.toMatch(/^Metrics\s*none$/)
    expect(metrics).toMatch(/stromnetz-berlin[\s\S]*top1_concept\s*0\.75[\s\S]*sachsennetze[\s\S]*top1_concept\s*0\.4/)
    expect(metrics).toMatch(/question_recall\s*0\.125/)
    expect(metrics).toMatch(/lbs\s*0\.917/)
    expect(metrics).toMatch(/4\.2/) // sachsennetze's judge faithfulness
    expect(e3).not.toHaveTextContent(/undefined|\[object Object\]|NaN/)
  })

  it('still shows the MKC-42 E3 fixture (empty metrics) without an error', () => {
    show(E3)
    expect(region('E3')).not.toHaveTextContent(/undefined|\[object Object\]|NaN/)
  })

  it("shows E6's rows from its cases: key, status and accuracy, not 'Metrics none'", () => {
    show(E6)
    const e6 = region('E6')
    expect(e6).not.toHaveTextContent(/Metrics\s*none/)
    const cheap = within(e6).getByText('infer_lbs:cheap')
    const cheapRow = cheap.closest('tr, li, [role="row"]')?.textContent ?? ''
    expect(cheapRow).toMatch(/\bran\b/)
    expect(cheapRow).toMatch(/0\.8/)
    const strong = within(e6).getByText('infer_lbs:strong')
    const strongRow = strong.closest('tr, li, [role="row"]')?.textContent ?? ''
    expect(strongRow).toMatch(/max_eur/)
    expect(strongRow).toMatch(/n\/a/)
    expect(e6).not.toHaveTextContent(/undefined|\[object Object\]|NaN|null/)
  })
})

describe('EvalReportsPage: the e7_embed report (MKC-536, PR #533 review note 4)', () => {
  it('shows a committed e7_embed report with its models and metrics', () => {
    show(E7_EMBED)
    const embed = bySuite('e7_embed')
    expect(embed, 'an e7_embed region').not.toBeNull()
    const name = embed!.getAttribute('aria-labelledby')!
    expect(document.getElementById(name)?.textContent ?? '').toMatch(/embed/i)
    expect(embed).toHaveTextContent('openrouter:vendor/embed-a')
    expect(embed).toHaveTextContent('openrouter:vendor/embed-b')
    expect(embed).toHaveTextContent(/openrouter:vendor\/embed-a\.recall@5\s*0\.813/)
    expect(embed).toHaveTextContent(/06\.12\.2026\s*09:30/)
    expect(embed).not.toHaveTextContent(/undefined|\[object Object\]|NaN|null/)
  })

  it('lists e7_embed after E7 and before E8, next to an E7 report', () => {
    show(E9, E8, E7_EMBED, E7)
    // MKC-595.9: the order of the rows in the suite list (one detail region only).
    const ids = listedSuites()
    expect(ids).toEqual([
      'eval-e1', 'eval-e2', 'eval-e3', 'eval-e4', 'eval-e5', 'eval-e6',
      'eval-e7', 'eval-e7_embed', 'eval-e8', 'eval-e9', 'eval-gate',
    ])
  })

  it('leaves e7_embed out without a report, and still leaves an unknown suite out (F11)', () => {
    show(E1, variant(E1, '051220261000-e99.json', { suite: 'e99' }))
    expect(suiteRow('e1')).not.toBeNull()
    expect(bySuite('e7_embed')).toBeNull()
    expect(bySuite('e99')).toBeNull()
  })
})
