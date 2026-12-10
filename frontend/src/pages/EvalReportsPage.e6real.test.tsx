import { describe, expect, it } from 'vitest'

import { caseRows, committedReports, latestBySuite } from '@/lib/evalReports'
import { showReports } from '@/test/evalReportMeaning'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-641: the page shows the latest report of each suite, so the day's production E6 runs
// are one merged E6 report and one merged judge report. The latest of each names every
// candidate that ran, and the E6 page shows the scores beyond exact match.

const EXTRACT = [
  'google/gemini-3.8-flash',
  'openai/gpt-6-luna',
  'meta:muse-spark-1.3',
  'meta:muse-wonder-1.0',
  'mistralai/mistral-large-4-0-20261006',
  'deepseek/deepseek-v4.1-flash-20260910',
]
const INFER = ['openai/gpt-6-sol', 'deepseek/deepseek-v4-pro-20260423', 'deepseek/deepseek-v4.1-flash-20260910']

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
