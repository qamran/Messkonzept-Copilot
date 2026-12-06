import { describe, expect, it } from 'vitest'

import { ALL, E1, E2, E3, E4, text } from '@/test/evalReportFixtures'

// MKC-42 red tests (test agent), rulings F1 to F3. Pinned (handoff/lane-f.md, "Pinned
// interfaces (MKC-42)"): `@/lib/evalReports` exports
// - `parseReport(path, content)`: one report file (a path or a bare name; only the base name
//   counts; `content` is the file's text or its parsed JSON) to a report with at least `file`
//   (the base name), `suite` and `date` ("dd.MM.yyyy HH:mm", from the name's stamp: the JSON
//   has no date). It throws an `Error` whose message names the file when the text is not
//   JSON, the value is not an object, it lacks `suite` or `split` (the two fields
//   `mkc.eval.report.markdown` indexes), or the name has no stamp.
// - `loadReports(files)`: `{path: content}` to reports, failing as `parseReport` on the first
//   bad file.
// Note for the build: an eager JSON glob (`import.meta.glob('<...>/eval/reports/*.json',
// { import: 'default', eager: true })`) works in vitest, and Vite itself fails on a file that
// is not JSON, naming it; a `?raw` glob of the same folder is refused in vitest ("Denied ID",
// outside the frontend root) unless `vite.config.ts` allows the folder.
// - `latestBySuite(reports)`: suite -> its newest report by stamp, then by `-<n>-` suffix.
// - `committedReports()`: the reports of `eval/reports/*.json`, read at build time (a Vite
//   glob import), so Vercel's build carries them; no backend route (decision 173).

type Report = { file: string; suite: string; date: string } & Record<string, unknown>
type Module = {
  parseReport: (path: string, content: unknown) => Report
  loadReports: (files: Record<string, unknown>) => Report[]
  latestBySuite: (reports: Report[]) => Record<string, Report>
  committedReports: () => Report[]
}

// Loaded through `import.meta.glob`, so a missing file fails each test, not the whole file.
const modules = import.meta.glob('./evalReports.ts')

async function lib(): Promise<Module> {
  const load = modules['./evalReports.ts']
  expect(load, 'src/lib/evalReports.ts exists').toBeDefined()
  const module = (await load()) as Record<string, unknown>
  for (const name of ['parseReport', 'loadReports', 'latestBySuite', 'committedReports']) {
    expect(typeof module[name], `\`${name}\` is exported from @/lib/evalReports`).toBe('function')
  }
  return module as unknown as Module
}

const REPORTS = '../../../eval/reports/'

function named(file: string, suite = 'e1', extra: Record<string, unknown> = {}): [string, string] {
  return [REPORTS + file, JSON.stringify({ ...E1.report, suite, ...extra })]
}

describe('parseReport (MKC-42)', () => {
  it('reads the suite and takes the date from a 12-digit stamp', async () => {
    const report = (await lib()).parseReport(REPORTS + E1.file, text(E1))
    expect(report).toMatchObject({ file: '011220262233-e1.json', suite: 'e1', date: '01.12.2026 22:33' })
  })

  it('takes the parsed JSON as well as the text', async () => {
    const report = (await lib()).parseReport(REPORTS + E1.file, E1.report)
    expect(report).toMatchObject({ file: '011220262233-e1.json', suite: 'e1', date: '01.12.2026 22:33' })
  })

  it('takes the date from a 14-digit stamp with seconds', async () => {
    expect((await lib()).parseReport(E2.file, text(E2))).toMatchObject({ suite: 'e2', date: '02.12.2026 10:15' })
  })

  it('takes the date from a name with a -2- suffix', async () => {
    expect((await lib()).parseReport(E3.file, text(E3))).toMatchObject({ suite: 'e3', date: '02.12.2026 11:00' })
  })

  it('parses every report shape the runners write', async () => {
    const { parseReport } = await lib()
    for (const fixture of ALL) {
      expect(parseReport(fixture.file, text(fixture)).suite, fixture.file).toBe(fixture.report.suite)
    }
  })

  it.each([
    ['text that is not JSON', '{"suite": "e1", '],
    ['JSON that is not an object', '[]'],
    ['a parsed value that is not an object', null],
    ['a report without suite', JSON.stringify({ ...E4.report, suite: undefined })],
    ['a report without split', JSON.stringify({ ...E4.report, split: undefined })],
  ])('fails naming the file on %s', async (_, body) => {
    const { parseReport } = await lib()
    expect(() => parseReport(REPORTS + '031220262028-e4.json', body)).toThrow(/031220262028-e4\.json/)
  })

  it('fails naming the file when the name has no stamp', async () => {
    const { parseReport } = await lib()
    expect(() => parseReport(REPORTS + 'latest-e1.json', text(E1))).toThrow(/latest-e1\.json/)
  })
})

describe('loadReports (MKC-42)', () => {
  it('parses every file', async () => {
    const files = Object.fromEntries(ALL.map((f) => [REPORTS + f.file, text(f)]))
    const suites = (await lib()).loadReports(files).map((r) => r.suite)
    expect(suites.sort()).toEqual(['e1', 'e2', 'e3', 'e4', 'e5', 'e6', 'e7', 'e8', 'e9'])
  })

  it('fails naming the one file that does not parse', async () => {
    const files = { [REPORTS + E1.file]: text(E1), [REPORTS + '031220262028-e4.json']: '{oops' }
    const { loadReports } = await lib()
    expect(() => loadReports(files)).toThrow(/031220262028-e4\.json/)
  })
})

describe('latestBySuite (MKC-42)', () => {
  async function latest(...entries: [string, string][]) {
    const { loadReports, latestBySuite } = await lib()
    return latestBySuite(loadReports(Object.fromEntries(entries)))
  }

  it('compares dates, not the text of the stamp (ddMMyyyy does not sort as text)', async () => {
    const got = await latest(named('301120262359-e1.json'), named('011220260001-e1.json'))
    expect(got.e1.file).toBe('011220260001-e1.json')
  })

  it('compares years first', async () => {
    const got = await latest(named('010120270000-e1.json'), named('311220262359-e1.json'))
    expect(got.e1.file).toBe('010120270000-e1.json')
  })

  it('takes the -<n>- suffix of the same minute as later, by number', async () => {
    const got = await latest(
      named('011220262233-e1.json'),
      named('011220262233-10-e1.json'),
      named('011220262233-9-e1.json'),
    )
    expect(got.e1.file).toBe('011220262233-10-e1.json')
  })

  it('keeps one report per suite', async () => {
    const got = await latest(named('011220262233-e1.json'), named('011220262123-e9.json', 'e9'))
    expect(Object.keys(got).sort()).toEqual(['e1', 'e9'])
    expect(got.e9.file).toBe('011220262123-e9.json')
  })
})

describe('committedReports (MKC-42, ruling F1)', () => {
  // The test's own glob over the same folder: the loader must read every committed report.
  const committed = import.meta.glob('../../../eval/reports/*.json')

  it('reads every committed report from eval/reports at build time, and each parses', async () => {
    const reports = (await lib()).committedReports()
    expect(Object.keys(committed).length).toBeGreaterThan(0)
    expect(reports).toHaveLength(Object.keys(committed).length)
    const suites = new Set(reports.map((r) => r.suite))
    for (const suite of ['e1', 'e4', 'e9']) expect(suites, suite).toContain(suite)
    for (const r of reports) expect(r.date, r.file).toMatch(/^\d\d\.\d\d\.\d{4} \d\d:\d\d$/)
  })
})
