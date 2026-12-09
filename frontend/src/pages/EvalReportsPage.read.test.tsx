import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { E1, E3 } from '@/test/evalReportFixtures'
import { extra, showReports } from '@/test/evalReportMeaning'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-616 red tests (test agent), issue #616 item 1: read the report.
// Pinned:
// - The selected report's detail region holds a region named "Report" (a `<section>` with that
//   heading or `aria-label`) that shows the runner's Markdown (`report.markdown`), rendered or as
//   text; every line's words are in it. With no Markdown (null or missing) it says
//   "No Markdown report" (never "No report yet" or "error", which the older tests forbid).
// - A button "View JSON" (`aria-expanded` false) shows the runner's JSON, formatted with two
//   spaces, only after a click (`aria-expanded` true); a second click hides it again. The JSON is
//   the file as the runner wrote it: none of the page's own keys (`file`, `date`, `order`,
//   `markdown`, `committed`).
// - A link "Download JSON" (`<a download="<report.file>">`) whose `href` is a `blob:` URL from
//   `URL.createObjectURL` or a `data:application/json` URL holding that same JSON.

const MARKDOWN = [
  '# Eval report: e1',
  '',
  'Exact match rose on stromnetz-berlin.',
  '',
  '| Field | Recall |',
  '| --- | --- |',
  '| footnotes | 0.567 |',
  '',
].join('\n')

function reportRegion(): HTMLElement {
  return within(suiteRegion('E1')).getByRole('region', { name: /^report$/i })
}

describe('EvalReportsPage: the Markdown report (MKC-616 item 1)', () => {
  it("shows the runner's Markdown of the selected report", () => {
    showReports(extra(E1, { markdown: MARKDOWN }))
    const report = reportRegion()
    expect(report).toHaveTextContent('Exact match rose on stromnetz-berlin.')
    expect(report).toHaveTextContent(/Eval report: e1/)
    expect(report).toHaveTextContent(/footnotes\s*\|?\s*0\.567/)
  })

  it('says so when a report has no Markdown file', () => {
    showReports(extra(E1, { markdown: null }))
    const report = reportRegion()
    expect(report).toHaveTextContent(/no markdown report/i)
    expect(suiteRegion('E1')).not.toHaveTextContent(/no report yet|error/i)
  })

  it('says so when the field is missing too', () => {
    showReports(extra(E1))
    expect(reportRegion()).toHaveTextContent(/no markdown report/i)
  })
})

describe('EvalReportsPage: View JSON and Download JSON (MKC-616 item 1)', () => {
  const runnerJson = JSON.stringify(E1.report, null, 2)

  afterEach(() => {
    vi.restoreAllMocks()
    Reflect.deleteProperty(URL, 'createObjectURL')
  })

  it('shows the formatted JSON only after "View JSON" is clicked, and hides it again', () => {
    showReports(extra(E1, { markdown: MARKDOWN }))
    const e1 = suiteRegion('E1')
    const view = within(e1).getByRole('button', { name: /view json/i })
    expect(view).toHaveAttribute('aria-expanded', 'false')
    expect(e1).not.toHaveTextContent('"suite": "e1"')
    fireEvent.click(view)
    expect(view).toHaveAttribute('aria-expanded', 'true')
    // The user (09.12.2026): the button says what it does next.
    expect(view).toHaveAccessibleName('Hide JSON')
    const shown = Array.from(e1.querySelectorAll('pre')).map((pre) => pre.textContent?.trim())
    expect(shown).toContain(runnerJson)
    fireEvent.click(view)
    expect(view).toHaveAttribute('aria-expanded', 'false')
    expect(view).toHaveAccessibleName('View JSON')
    expect(e1).not.toHaveTextContent('"suite": "e1"')
  })

  // The user (09.12.2026): the File row goes; Download JSON carries the file name.
  it('has no File row; the file name is the download name', () => {
    showReports(extra(E1, { markdown: MARKDOWN }))
    const e1 = suiteRegion('E1')
    expect(within(e1).queryByText('File', { exact: true })).not.toBeInTheDocument()
    expect(within(e1).getByRole('link', { name: /download json/i })).toHaveAttribute('download', E1.file)
  })

  it("keeps the page's own keys out of the JSON", () => {
    showReports(extra(E1, { markdown: MARKDOWN, committed: false }))
    const e1 = suiteRegion('E1')
    fireEvent.click(within(e1).getByRole('button', { name: /view json/i }))
    const json = Array.from(e1.querySelectorAll('pre')).map((pre) => pre.textContent ?? '').join('\n')
    for (const key of ['file', 'date', 'order', 'markdown', 'committed']) {
      expect(json, key).not.toContain(`"${key}":`)
    }
  })

  it('does not put a null of the JSON on the page before View JSON (E3 spends null)', () => {
    showReports(extra(E3))
    expect(suiteRegion('E3')).not.toHaveTextContent(/null/)
  })

  it('offers the JSON as a download named as the file', async () => {
    const blobs: Blob[] = []
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      writable: true,
      value: vi.fn((blob: Blob) => {
        blobs.push(blob)
        return 'blob:fake-e1'
      }),
    })
    showReports(extra(E1))
    const link = within(suiteRegion('E1')).getByRole('link', { name: /download json/i })
    expect(link).toHaveAttribute('download', '011220262233-e1.json')
    const href = link.getAttribute('href') ?? ''
    let body: string
    if (href.startsWith('blob:')) {
      expect(blobs.length).toBeGreaterThan(0)
      body = await blobs[blobs.length - 1].text()
    } else {
      expect(href).toMatch(/^data:application\/json/)
      body = decodeURIComponent(href.slice(href.indexOf(',') + 1))
    }
    expect(JSON.parse(body)).toEqual(E1.report)
    expect(screen.queryAllByRole('link', { name: /download json/i })).toHaveLength(1)
  })
})
