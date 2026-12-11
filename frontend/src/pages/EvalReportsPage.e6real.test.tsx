import { describe, expect, it } from 'vitest'

import { caseRows, committedReports, latestBySuite } from '@/lib/evalReports'
import { showReports } from '@/test/evalReportMeaning'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-641: the page shows the latest report of each suite, so the day's production E6 runs
// are one merged E6 report and one merged judge report. The latest of each names every
// candidate that ran, and the E6 page shows the scores beyond exact match.
// MKC-365: since the bake-off of 11.12.2026 (decision 339) the latest E6 report is
// `11122026130509-e6` and the latest judge report `11122026130715-e6-judge`, so the lists
// name the bake-off's candidates; the assertions are unchanged.

const EXTRACT = ['openai/gpt-6-luna', 'openai/gpt-6.1-terra', 'x-ai/grok-4.5', 'openai/gpt-6.1-sol']
const INFER = [
  'deepseek/deepseek-v4-pro-0813',
  'mistralai/mistral-large-4-0',
  'x-ai/grok-4.5',
  'openai/gpt-6-sol',
  'openai/gpt-6.1-sol',
]

describe('the committed E6 reports (MKC-641)', () => {
  const latest = latestBySuite(committedReports())

  it('has one E6 report that names every extract and LBS candidate that ran', () => {
    const keys = caseRows(latest.e6).map((r) => r.key)
    for (const model of EXTRACT) expect(keys.some((k) => k.startsWith('extract_vision:') && k.endsWith(model)), model).toBe(true)
    for (const model of INFER) expect(keys.some((k) => k.startsWith('infer_lbs:') && k.endsWith(model)), model).toBe(true)
  })

  it('gives every extract candidate that ran the scores beyond exact match', () => {
    const ran = caseRows(latest.e6).filter((r) => r.key.startsWith('extract_vision:') && r.status === 'ran')
    expect(ran.length).toBe(EXTRACT.length)
    for (const row of ran) expect(row.accuracy, row.key).toContain('exact_match_no_footnotes')
  })

  it('shows the scores on the E6 page', () => {
    showReports(latest.e6)
    expect(suiteRegion('E6').textContent).toContain('fields_f1')
  })

  it('has one judge report with a row for every extract candidate', () => {
    const rows = (latest['e6-judge'].rows ?? []) as { role: string; model: string; status: string }[]
    for (const model of EXTRACT) {
      const row = rows.find((r) => r.role === 'extract_vision' && r.model.endsWith(model))
      expect(row?.status, model).toBe('judged')
    }
  })
})
