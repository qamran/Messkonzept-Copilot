import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { parseReport } from '@/lib/evalReports'
import { EvalReportsPage } from '@/pages/EvalReportsPage'
import { E1, E6, text, type ReportFixture } from '@/test/evalReportFixtures'
import { E7_EMBED } from '@/test/evalReportFollowupFixtures'
import { selectSuite } from '@/test/evalReportsPage'

// MKC-536 mutation pass (test agent, decision 162, F-16-3): gap tests for the page's mutants
// that the red tests let survive (headings, the log link, E6 without cases).

function show(...fixtures: ReportFixture[]) {
  render(<EvalReportsPage reports={fixtures.map((f) => parseReport(f.file, text(f)))} />)
}

// MKC-595.9: only the selected suite's heading is shown; select its row first.
function heading(suite: string): string {
  selectSuite(suite)
  return document.getElementById(`eval-${suite}`)?.textContent ?? ''
}

describe('EvalReportsPage: headings (F-16-7)', () => {
  it('heads e7_embed with its name only', () => {
    show(E7_EMBED)
    expect(heading('e7_embed')).toBe('Embedding comparison')
  })

  it('heads a numbered suite and the gate as "<label> · <name>"', () => {
    show(E1)
    expect(heading('e1')).toBe('E1 · Extraction accuracy')
    expect(heading('gate')).toMatch(/^Gate · /)
  })
})

describe('EvalReportsPage: the improvement log (F-16-5)', () => {
  it('links eval/iterations.md on main', () => {
    show(E1)
    const link = screen.getByRole('link', { name: /improvement log/i })
    expect(link.getAttribute('href')).toBe('https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/iterations.md')
  })
})

describe('EvalReportsPage: E6 without cases (decision 266)', () => {
  it('shows "none" as its metrics, not other fields', () => {
    show({ file: E6.file, report: { ...E6.report, cases: [], metrics: { stray: 1 } } })
    const section = document.querySelector<HTMLElement>('section[aria-labelledby="eval-e6"]')!
    const label = within(section).getByText('Metrics', { exact: true })
    expect(label.parentElement?.textContent).toMatch(/^Metrics\s*none$/)
  })
})
