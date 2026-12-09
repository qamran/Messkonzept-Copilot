import { within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { E1 } from '@/test/evalReportFixtures'
import { extra, showReports } from '@/test/evalReportMeaning'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-616 red tests (test agent), issue #616 item 5: the honest badge. Pinned: the detail
// header's badge reads exactly "local, not committed" for a report with `committed: false` (a
// file in `eval/reports` that git does not track; the dev server reads the folder) and exactly
// "Committed" otherwise (`committed: true`, or missing as in the older tests). Case is free (the
// badge may set it in CSS).

function badges(scope: HTMLElement, text: RegExp): HTMLElement[] {
  return within(scope).queryAllByText(text)
}

describe('EvalReportsPage: the committed badge (MKC-616 item 5)', () => {
  it('says "local, not committed" for a file git does not track', () => {
    showReports(extra(E1, { committed: false }))
    const e1 = suiteRegion('E1')
    expect(badges(e1, /^local, not committed$/i)).toHaveLength(1)
    expect(badges(e1, /^committed$/i)).toHaveLength(0)
  })

  it('says "Committed" for a tracked file', () => {
    showReports(extra(E1, { committed: true }))
    const e1 = suiteRegion('E1')
    expect(badges(e1, /^committed$/i)).toHaveLength(1)
    expect(e1).not.toHaveTextContent(/not committed/i)
  })

  it('says "Committed" when the field is missing', () => {
    showReports(extra(E1))
    expect(badges(suiteRegion('E1'), /^committed$/i)).toHaveLength(1)
  })
})
