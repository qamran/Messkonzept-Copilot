import { render } from '@testing-library/react'
import type { ComponentType } from 'react'
import { describe, expect, it } from 'vitest'

import { E1, E6, text, type ReportFixture } from '@/test/evalReportFixtures'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-595.14 red tests (test agent), issue #609 criterion 4: a report's region shows the
// prompt versions it used beside its models, in a row "Prompt versions" (each version id as
// written, `none` for an empty list), so a report made after a change on the "Models and
// prompts" page (`<id>.db<n>`) is told apart from one on the file default (`<id>.v<n>`).

type Report = { file: string; suite: string; date: string }
type Page = ComponentType<{ reports?: Report[] }>

const pages = import.meta.glob('./EvalReportsPage.tsx')
const libs = import.meta.glob('../lib/evalReports.ts')

async function show(...fixtures: ReportFixture[]) {
  const Page = ((await pages['./EvalReportsPage.tsx']()) as Record<string, unknown>).EvalReportsPage as Page
  const parse = ((await libs['../lib/evalReports.ts']()) as Record<string, unknown>).parseReport as (
    p: string,
    t: string,
  ) => Report
  render(<Page reports={fixtures.map((f) => parse(f.file, text(f)))} />)
}

const OVERRIDE: ReportFixture = {
  file: '081220261200-e6.json',
  report: { ...E6.report, prompt_versions: ['infer_lbs.db3'] },
}

describe('EvalReportsPage: prompt versions (MKC-595.14)', () => {
  it('shows the prompt versions of a report beside its models', async () => {
    await show(E1)
    const e1 = suiteRegion('E1')
    expect(e1).toHaveTextContent(/prompt versions?:?\s*read_diagram\.v1/i)
    expect(e1).toHaveTextContent('openrouter:google/gemini-3.8-flash')
  })

  it('shows an override version id as written', async () => {
    await show(OVERRIDE)
    expect(suiteRegion('E6')).toHaveTextContent(/prompt versions?:?\s*infer_lbs\.db3/i)
  })
})
