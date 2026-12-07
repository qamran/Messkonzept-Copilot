import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { parseReport } from '@/lib/evalReports'
import { EvalReportsPage } from '@/pages/EvalReportsPage'
import { text } from '@/test/evalReportFixtures'
import { E3_REAL } from '@/test/evalReportFollowupFixtures'

// MKC-572.1 (PR #574 note 4): E3's "no set yet" note (MKC-535, `mkc.eval.e3._notes`) is shown.
const NOTE = 'new-netz: no set yet, no scenario set names this operator; it has no score and is no error.'

describe("EvalReportsPage shows E3's 'no set yet' note (MKC-535)", () => {
  it('keeps the note of an operator with no set', () => {
    const report = { ...E3_REAL.report, no_set: ['new-netz'], notes: [NOTE] }
    render(<EvalReportsPage reports={[parseReport(E3_REAL.file, text({ file: E3_REAL.file, report }))]} />)
    expect(screen.getByRole('region', { name: /^E3\b/i })).toHaveTextContent(NOTE)
  })
})
