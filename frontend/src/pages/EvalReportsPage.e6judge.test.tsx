import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { parseReport } from '@/lib/evalReports'
import { EvalReportsPage } from '@/pages/EvalReportsPage'
import { E1, E6, text } from '@/test/evalReportFixtures'
import { listedSuites, suiteRegion, suiteRow } from '@/test/evalReportsPage'

// MKC-620: the E6 judge's report (`mkc eval e6-judge`, suite `e6-judge`) is listed after E6
// when one is committed, as "E6-JUDGE"; its cases (gold beside the judge's grades) show as
// rows. Without a report it is not listed.

const JUDGE = {
  suite: 'e6-judge',
  split: 'dev',
  models: ['anthropic:claude-fable-5-2'],
  prompt_versions: ['e6_judge.v1'],
  spend_eur: 0.42,
  max_eur: 5,
  set_sizes: { concepts: 6, rows: 3 },
  cases: [
    {
      key: 'extract_vision:openrouter:openai/gpt-6-luna',
      status: 'judged',
      gold: { exact_match: 0.6 },
      judge: { grades: { correct: 20, partly: 3, wrong: 1, invented: 0 }, share_correct: 0.83 },
    },
  ],
  calibration: { status: 'pending', labelled: 0 },
}

function show(...reports: ReturnType<typeof parseReport>[]) {
  render(<EvalReportsPage reports={reports} />)
}

describe('EvalReportsPage: the E6 judge report (MKC-620)', () => {
  it('lists the judge after E6 and shows its cases', () => {
    show(parseReport(E1.file, text(E1)), parseReport(E6.file, text(E6)),
      parseReport('10122026030000-e6-judge.json', JSON.stringify(JUDGE)))
    const ids = listedSuites()
    expect(ids.indexOf('eval-e6-judge')).toBe(ids.indexOf('eval-e6') + 1)
    const region = suiteRegion('E6-JUDGE')
    expect(region).toHaveTextContent('openai/gpt-6-luna')
    expect(region).toHaveTextContent('anthropic:claude-fable-5-2')
    expect(region).not.toHaveTextContent(/undefined|\[object Object\]|NaN/)
  })

  it('leaves the judge out without a report', () => {
    show(parseReport(E1.file, text(E1)))
    expect(suiteRow('e6-judge')).toBeNull()
  })
})
