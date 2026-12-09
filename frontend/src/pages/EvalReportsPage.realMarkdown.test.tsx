import { describe, expect, it } from 'vitest'

import { committedReports, latestBySuite } from '@/lib/evalReports'
import { rowText, showReports } from '@/test/evalReportMeaning'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-616 (development agent): the runner's Markdown is shown inside the report's region, and
// its headings ("## Metrics", "## Notes") must not read as a second row label, so the older
// tests' row lookups (`row()`, `rowText()`) still find one element per label with real reports.

const LABELS = ['Date', 'Split', 'Prompt versions', 'Spend', 'Set sizes', 'Metrics', 'Regressions', 'File']

describe('EvalReportsPage with the real Markdown reports (MKC-616 item 1)', () => {
  const latest = Object.values(latestBySuite(committedReports())).filter((r) => typeof r.markdown === 'string')

  it('has real reports with Markdown to check', () => {
    expect(latest.length).toBeGreaterThan(0)
  })

  for (const report of latest) {
    it(`keeps each row label unique beside ${report.file}'s Markdown`, () => {
      showReports(report)
      const region = suiteRegion(report.suite.toUpperCase())
      for (const label of LABELS) expect(() => rowText(region, label), label).not.toThrow()
    })
  }
})
