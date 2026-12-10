import { describe, expect, it } from 'vitest'

import { caseRows } from '@/lib/evalReports'

// MKC-641: an E6 case's accuracy is an object of scores (e6.py); the row lists each score,
// so the extract_vision scores beyond exact match show on the page instead of `n/a`.
describe('caseRows: E6 accuracy objects', () => {
  it('lists every scalar score of an accuracy object', () => {
    const report = {
      cases: [
        {
          key: 'extract_vision:openrouter:a/x',
          status: 'ran',
          accuracy: { exact_match: 0, exact_match_no_footnotes: 1, fields_f1: 0.91234 },
        },
      ],
    }
    expect(caseRows(report)[0].accuracy).toBe(
      'exact_match 0; exact_match_no_footnotes 1; fields_f1 0.912',
    )
  })

  it('keeps n/a for a case that did not run', () => {
    const report = { cases: [{ key: 'k', status: 'model_error', accuracy: null }] }
    expect(caseRows(report)[0].accuracy).toBe('n/a')
  })
})
