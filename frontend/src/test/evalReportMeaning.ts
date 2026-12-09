import { render } from '@testing-library/react'
import { createElement } from 'react'

import { parseReport, type EvalReport } from '@/lib/evalReports'
import { EvalReportsPage } from '@/pages/EvalReportsPage'
import { E1, text, type ReportFixture } from '@/test/evalReportFixtures'

// MKC-616 (#616) test helpers: the eval reports page says what a result means.
//
// Pinned for the development agent (each MKC-616 test file names the items it proves):
// - `EvalReport` (`@/lib/evalReports`) gains two optional fields, set by `committedReports()`:
//   `markdown?: string | null` (the runner's `<stem>.md` beside the JSON; null or missing: none)
//   and `committed?: boolean` (the file is tracked by git; missing counts as committed, so the
//   existing tests, which pass parsed reports without it, keep their meaning).
// - The page reads both from the report objects it gets in `reports`; tests add them with
//   `extra()` below. The page still renders without a Router (every existing test does so):
//   links are plain `<a href>`.

/** A parsed fixture with the MKC-616 fields added. */
export function extra(
  fixture: ReportFixture,
  fields: { markdown?: string | null; committed?: boolean } = {},
): EvalReport {
  return { ...parseReport(fixture.file, text(fixture)), ...fields }
}

/** Renders the page with the given reports. */
export function showReports(...reports: EvalReport[]) {
  return render(createElement(EvalReportsPage, { reports }))
}

export function variant(base: ReportFixture, file: string, report: Record<string, unknown>): ReportFixture {
  return { file, report: { ...base.report, ...report } }
}

/** E1 of 01.12.2026 as committed: exact_match 3 of 13. */
export const E1_BEFORE = variant(E1, '011220262233-e1.json', {
  metrics: { exact_match: 3 / 13, count: 13 },
  cases: [
    { key: 'stromnetz-berlin:1', passed: true },
    { key: 'stromnetz-berlin:2', passed: true },
    { key: 'stromnetz-berlin:3', passed: false },
  ],
})

/** E1 of 09.12.2026 (the user's screenshot): exact_match 5 of 13, spend 9.805938, 10 of 13 drafted. */
export const E1_NOW = variant(E1, '09122026120905-e1.json', {
  models: ['meta:muse-wonder-1.0'],
  prompt_versions: ['extract_system.v1', 'read_diagram.v1'],
  spend_eur: '9.805938',
  set_sizes: { gold: 13, drafted: 10, edited: 0 },
  metrics: { exact_match: 5 / 13, count: 13 },
  cases: [
    { key: 'stromnetz-berlin:1', passed: false },
    { key: 'stromnetz-berlin:2', passed: false },
    { key: 'stromnetz-berlin:3', passed: true },
  ],
})

/** The text of the row whose label is `label` (label and value share one parent, as `row()` in the older tests). */
export function rowText(scope: HTMLElement, label: string): string {
  const labels = Array.from(scope.querySelectorAll('*')).filter((el) => el.textContent === label && el.children.length === 0)
  if (labels.length !== 1) throw new Error(`expected one "${label}" row, found ${labels.length}`)
  return labels[0].parentElement?.textContent ?? ''
}
