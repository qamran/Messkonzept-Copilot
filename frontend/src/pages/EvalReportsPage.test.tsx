import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ComponentType } from 'react'
import { describe, expect, it } from 'vitest'

import { E1, E2, E3, E4, E5, E6, E9, text, type ReportFixture } from '@/test/evalReportFixtures'
import { listedSuites, selectSuite, suiteRegion, suiteRow } from '@/test/evalReportsPage'

// MKC-42 red tests (test agent), ruling F2. Pinned (handoff/lane-f.md, "Pinned interfaces
// (MKC-42)"): `EvalReportsPage` from `@/pages/EvalReportsPage` takes `reports` (the parsed
// reports of `@/lib/evalReports`; without the prop it shows `committedReports()`). Its
// level-1 heading reads "Eval reports". Each suite is a region (a `<section>` named by its
// heading) whose name starts with the suite's label: "E1" to "E6", "E9", "Gate". E1 to E6 and
// the gate are always listed; E9 only when it has a report. A suite's region shows
// its latest report: the split after "Split", each model id ("none" for no model), the spend
// as "EUR <value>" ("n/a" for null; MKC-616: rounded to cents, as written in a title), each
// set size as "<name> <n>" and the date "dd.MM.yyyy HH:mm". A suite without a report says "No report yet".

type Report = { file: string; suite: string; date: string }
type Page = ComponentType<{ reports?: Report[] }>

const pages = import.meta.glob('./EvalReportsPage.tsx')
const libs = import.meta.glob('../lib/evalReports.ts')

async function load(): Promise<{ Page: Page; parse: (path: string, text: string) => Report }> {
  const page = pages['./EvalReportsPage.tsx']
  expect(page, 'src/pages/EvalReportsPage.tsx exists').toBeDefined()
  const lib = libs['../lib/evalReports.ts']
  expect(lib, 'src/lib/evalReports.ts exists').toBeDefined()
  const Page = ((await page()) as Record<string, unknown>).EvalReportsPage as Page
  expect(Page, '`EvalReportsPage` is exported').toBeDefined()
  const parse = ((await lib()) as Record<string, unknown>).parseReport as (p: string, t: string) => Report
  return { Page, parse }
}

async function show(...fixtures: ReportFixture[]) {
  const { Page, parse } = await load()
  render(<Page reports={fixtures.map((f) => parse(f.file, text(f)))} />)
}

// MKC-595.9: the suites are rows of a list and only the selected suite's report is shown, in
// one detail region; `region` selects the suite's row first, then returns that region.
function region(label: string): HTMLElement {
  return suiteRegion(label)
}

// The suites ruling F2 names. E7 and E8 write reports too; whether the page lists them is a
// question for the coordinator, so no test here pins them either way.
const NAMED = [E1, E2, E3, E4, E5, E9]

describe('EvalReportsPage (MKC-42)', () => {
  it('has the heading "Eval reports"', async () => {
    await show(E1)
    expect(screen.getByRole('heading', { level: 1, name: /^eval reports$/i })).toBeInTheDocument()
  })

  it('shows the E1 report: split, model, spend, set sizes and date', async () => {
    await show(E1)
    const e1 = region('E1')
    expect(e1).toHaveTextContent(/split:?\s*test/i)
    expect(e1).toHaveTextContent('openrouter:google/gemini-3.8-flash')
    expect(e1).toHaveTextContent(/EUR\s*0\.77(?!\d)/)
    expect(e1).toHaveTextContent(/gold\s*13/)
    expect(e1).toHaveTextContent(/drafted\s*9/)
    expect(e1).toHaveTextContent(/edited\s*0/)
    expect(e1).toHaveTextContent(/01\.12\.2026\s*22:33/)
    expect(e1).not.toHaveTextContent(/no report yet/i)
  })

  it('shows a spend written as a number (E4) and the split "n/a"', async () => {
    await show(E4)
    const e4 = region('E4')
    expect(e4).toHaveTextContent(/split:?\s*n\/a/i)
    expect(e4).toHaveTextContent(/EUR\s*0\.00(?!\d)/)
    expect(e4).toHaveTextContent(/items\s*3/)
    expect(e4).toHaveTextContent(/plans\s*6/)
    expect(e4).toHaveTextContent(/runs\s*12/)
    expect(e4).toHaveTextContent(/03\.12\.2026\s*20:28/)
  })

  it('shows "n/a" for a null spend and set sizes per operator (E3)', async () => {
    await show(E3)
    const e3 = region('E3')
    expect(e3).toHaveTextContent(/EUR\s*n\/a/)
    expect(e3).not.toHaveTextContent(/null|undefined|NaN/)
    expect(e3).toHaveTextContent(/stromnetz-berlin\s*12/)
    expect(e3).toHaveTextContent(/sachsennetze\s*5/)
    expect(e3).toHaveTextContent(/02\.12\.2026\s*11:00/)
  })

  it('says "none" for a report without a model (E5)', async () => {
    await show(E5)
    const e5 = region('E5')
    expect(e5).toHaveTextContent(/models?:?\s*none/i)
    expect(e5).toHaveTextContent(/split:?\s*synthetic/i)
    expect(e5).toHaveTextContent(/EUR\s*0\.00(?!\d)/)
  })

  it('shows an E6 report (from MKC-365) with both model ids, while the gate has none', async () => {
    await show(E6)
    const e6 = region('E6')
    expect(e6).toHaveTextContent('openrouter:vendor/model-cheap')
    expect(e6).toHaveTextContent('openrouter:vendor/model-strong')
    expect(e6).toHaveTextContent(/EUR\s*< 0\.01/)
    expect(e6).toHaveTextContent(/keys\s*13/)
    expect(e6).toHaveTextContent(/e2_cases\s*11/)
    expect(e6).toHaveTextContent(/candidates\s*4/)
    expect(e6).toHaveTextContent(/06\.12\.2026\s*18:45/)
    expect(e6).not.toHaveTextContent(/no report yet/i)
    expect(region('Gate')).toHaveTextContent(/no report yet/i)
  })

  it('renders every report shape without "undefined" or "[object Object]"', async () => {
    await show(...NAMED)
    for (const f of NAMED) {
      const r = region(String(f.report.suite))
      expect(r, f.file).not.toHaveTextContent(/undefined|\[object Object\]|NaN/)
      expect(r, f.file).not.toHaveTextContent(/no report yet/i)
    }
  })

  it('says so for E6 and the gate, which have no report', async () => {
    await show(...NAMED)
    for (const label of ['E6', 'Gate']) {
      expect(region(label), label).toHaveTextContent(/no report yet/i)
      expect(region(label), label).not.toHaveTextContent(/EUR/)
    }
  })

  it('always lists E1 to E6 and the gate; E9 only with a report', async () => {
    await show(E9)
    for (const label of ['E1', 'E2', 'E3', 'E4', 'E5', 'E6']) {
      expect(region(label), label).toHaveTextContent(/no report yet/i)
    }
    expect(region('Gate')).toHaveTextContent(/no report yet/i)
    expect(region('E9')).toHaveTextContent(/items\s*13/)
  })

  it('leaves E9 out when it has no report', async () => {
    await show(E1)
    // MKC-595.9: a suite is a row now; only the selected one has a region, so check the rows.
    expect(suiteRow('e1')).not.toBeNull()
    expect(suiteRow('e9')).toBeNull()
  })

  it('shows only the latest report of a suite', async () => {
    const older: ReportFixture = {
      file: '301120262359-e1.json',
      report: { ...E1.report, split: 'dev', set_sizes: { gold: 7, drafted: 4, edited: 1 }, spend_eur: '0.111111' },
    }
    await show(E1, older)
    const e1 = region('E1')
    expect(e1).toHaveTextContent(/gold\s*13/)
    expect(e1).not.toHaveTextContent(/gold\s*7/)
    expect(e1).not.toHaveTextContent('0.111111')
    expect(e1).not.toHaveTextContent(/30\.11\.2026/)
    expect(within(e1).getAllByText(/01\.12\.2026/).length).toBeGreaterThan(0)
  })
})

// MKC-595.9: the list and detail layout of canvas B. The suites are rows on the left (the id,
// the name, and the date and split or "No report yet"); the selected row is pressed and its
// report shows in the detail region; a filter narrows the rows.
describe('EvalReportsPage: list and detail (MKC-595.9)', () => {
  it('opens on the first suite with a report and shows only that report', async () => {
    await show(E4, E9)
    expect(suiteRow('e4')).toHaveAttribute('aria-pressed', 'true')
    expect(suiteRow('e1')).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByRole('region', { name: /^E4\b/i })).toHaveTextContent(/items\s*3/)
    expect(screen.queryByRole('region', { name: /^E9\b/i })).not.toBeInTheDocument()
  })

  it("shows a suite's report in the detail region when its row is selected", async () => {
    await show(E1, E4)
    const user = userEvent.setup()
    await user.click(suiteRow('e4')!)
    expect(suiteRow('e4')).toHaveAttribute('aria-pressed', 'true')
    expect(suiteRow('e1')).toHaveAttribute('aria-pressed', 'false')
    const e4 = screen.getByRole('region', { name: 'E4 · Harness vs simple loop' })
    expect(e4).toHaveTextContent(/03\.12\.2026\s*20:28/)
    expect(screen.queryByRole('region', { name: /^E1\b/i })).not.toBeInTheDocument()
    // a second click keeps the selection
    await user.click(suiteRow('e4')!)
    expect(suiteRow('e4')).toHaveAttribute('aria-pressed', 'true')
  })

  it('shows the date and split of a suite with a report in its row, else "No report yet"', async () => {
    await show(E1)
    expect(suiteRow('e1')).toHaveTextContent(/E1\s*Extraction accuracy/)
    expect(suiteRow('e1')).toHaveTextContent(/01\.12\.2026\s*22:33/)
    expect(suiteRow('e1')).toHaveTextContent(/split test/)
    expect(suiteRow('e2')).toHaveTextContent(/no report yet/i)
    expect(suiteRow('gate')).toHaveTextContent(/Gate\s*Regression gate/)
  })

  it('shows an empty state for a suite without a report', async () => {
    await show(E1)
    selectSuite('e2')
    const e2 = screen.getByRole('region', { name: /^E2\b/i })
    expect(within(e2).getByRole('heading', { name: /no report yet/i })).toBeInTheDocument()
    expect(e2).not.toHaveTextContent(/EUR|Split/)
  })

  it('narrows the rows with the filter and moves the selection to a shown row', async () => {
    await show(E1, E4)
    const user = userEvent.setup()
    const filter = screen.getByRole('group', { name: /filter suites/i })
    await user.click(within(filter).getByRole('radio', { name: 'With a report' }))
    expect(listedSuites()).toEqual(['eval-e1', 'eval-e4'])
    await user.click(within(filter).getByRole('radio', { name: 'No report yet' }))
    expect(listedSuites()).toEqual(['eval-e2', 'eval-e3', 'eval-e5', 'eval-e6', 'eval-gate'])
    // the selected suite left the list: the first row shown is selected
    expect(suiteRow('e2')).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('region', { name: /^E2\b/i })).toHaveTextContent(/no report yet/i)
    await user.click(within(filter).getByRole('radio', { name: 'All' }))
    expect(listedSuites()).toHaveLength(7)
  })

  it('says so when the filter leaves no suite', async () => {
    const { Page } = await load()
    render(<Page reports={[]} />)
    const filter = screen.getByRole('group', { name: /filter suites/i })
    await userEvent.setup().click(within(filter).getByRole('radio', { name: 'With a report' }))
    expect(screen.getByText('No suite matches this filter.')).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: /^(E\d|Gate)\b/i })).not.toBeInTheDocument()
  })

  it('says how many suites have a committed report', async () => {
    await show(E1, E4)
    expect(screen.getByText('2 of 7 with a committed report')).toBeInTheDocument()
  })
})
