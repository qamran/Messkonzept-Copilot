import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { parseReport } from '@/lib/evalReports'
import { EvalReportsPage } from '@/pages/EvalReportsPage'
import { E6, text } from '@/test/evalReportFixtures'

// MKC-42 mutation pass (test agent, ruling F5): the gap test for survivor P18. E6 writes a
// note for each candidate that was not run (`e6.py`: "<role>:<id>: model_error (...); not run.",
// "run_stopped", "replay_miss"); the page shows such a note next to the not-run count, not
// only the cap note that starts with `max_eur ` (ruling F9, decision 236).

describe('EvalReportsPage shows why a candidate was not run (MKC-42, mutation gap)', () => {
  it("shows E6's not-run notes that are not the cap note", () => {
    const error = 'infer_lbs:strong: model_error (2 failed calls, last timeout); not run.'
    const stopped = 'infer_lbs:cheap: run_stopped (wall_time); not run.'
    const report = { ...E6.report, max_eur: null, notes: ['A general note.', error, stopped] }
    render(<EvalReportsPage reports={[parseReport(E6.file, text({ file: E6.file, report }))]} />)
    const e6 = screen.getByRole('region', { name: /^E6\b/i })
    expect(e6).toHaveTextContent(error)
    expect(e6).toHaveTextContent(stopped)
    expect(e6).not.toHaveTextContent('A general note.')
  })
})
