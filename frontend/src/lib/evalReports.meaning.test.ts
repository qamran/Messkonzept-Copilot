import { describe, expect, it } from 'vitest'

import * as lib from '@/lib/evalReports'
import { E1, E4, text } from '@/test/evalReportFixtures'

// MKC-616 red tests (test agent), issue #616 items 1 and 5: the loader adds each report's
// Markdown and whether git tracks its file. Pinned in `@/lib/evalReports`:
// - `withMarkdown(reports, files: Record<path, string>): EvalReport[]` sets `markdown` to the
//   text of `<stem>.md` (matched by base name, any folder), else `null`.
// - `withCommitted(reports, tracked: string[] | null): EvalReport[]` sets `committed` to whether
//   the report's base name is among `tracked` (paths or base names, `/` or `\`); `null` (no list
//   available at build time) marks every report committed.
// - `committedReports()` returns reports with both set: the Markdown from an eager raw glob of
//   `eval/reports/*.md`, `committed` from a build-time list of git-tracked files (proposed: a
//   Vite `define` filled by `git ls-files eval/reports`, null when git is missing).
// Neither function changes the reports it is given.

type Fn = (...args: unknown[]) => lib.EvalReport[]

function fn(name: string): Fn {
  const value = (lib as Record<string, unknown>)[name]
  expect(typeof value, `\`${name}\` is exported`).toBe('function')
  return value as Fn
}

const reports = () => [lib.parseReport(E1.file, text(E1)), lib.parseReport(E4.file, text(E4))]

describe('withMarkdown (MKC-616 item 1)', () => {
  it("adds each report's own .md by its stem, and null when there is none", () => {
    const given = reports()
    const out = fn('withMarkdown')(given, {
      '../../../eval/reports/011220262233-e1.md': '# Eval report: e1\n',
      '../../../eval/reports/011220262233-e9.md': '# Eval report: e9\n',
    })
    expect(out.map((r) => [r.file, r.markdown])).toEqual([
      ['011220262233-e1.json', '# Eval report: e1\n'],
      ['031220262028-e4.json', null],
    ])
    expect(given[0].markdown).toBeUndefined()
  })
})

describe('withCommitted (MKC-616 item 5)', () => {
  it('marks the reports whose file git tracks', () => {
    const out = fn('withCommitted')(reports(), ['eval/reports/011220262233-e1.json', 'eval/reports/011220262233-e1.md'])
    expect(out.map((r) => [r.file, r.committed])).toEqual([
      ['011220262233-e1.json', true],
      ['031220262028-e4.json', false],
    ])
  })

  it('accepts base names and Windows paths', () => {
    const out = fn('withCommitted')(reports(), ['031220262028-e4.json', 'eval\\reports\\011220262233-e1.json'])
    expect(out.map((r) => r.committed)).toEqual([true, true])
  })

  it('marks every report committed when no list is available', () => {
    expect(fn('withCommitted')(reports(), null).map((r) => r.committed)).toEqual([true, true])
  })
})

describe('committedReports carries the Markdown and the badge (MKC-616 items 1 and 5)', () => {
  it('gives the committed E1 report its .md and marks it committed', () => {
    const all = lib.committedReports()
    const e1 = all.find((r) => r.file === '011220262233-e1.json')
    expect(e1, 'the committed 011220262233-e1.json').toBeDefined()
    expect(e1!.committed).toBe(true)
    expect(String(e1!.markdown)).toMatch(/^# Eval report: e1/)
    for (const report of all) {
      expect(typeof report.committed, report.file).toBe('boolean')
      expect(report.markdown === null || typeof report.markdown === 'string', report.file).toBe(true)
    }
  })
})
