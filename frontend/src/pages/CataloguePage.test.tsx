import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { showOperator } from '@/test/catalogue'
import { chooseOption } from '@/test/chooseOption'

import { CataloguePage } from './CataloguePage'
import {
  B11,
  B21,
  B44,
  BERLIN,
  BERLIN_CATALOGUE,
  BERLIN_COMPARISON,
  CATALOGUE,
  CODE_A,
  CODE_B,
  CODE_F,
  COMPARISON,
  CONDITION,
  OTHER_CATALOGUE,
  OTHER_COMPARISON,
  S1,
  S35,
  SACHSEN,
} from './CataloguePage.fixtures'

// MKC-41 (feature 59), red tests (test agent): the catalogue and comparison page.
//
// Pinned page (`CataloguePage`, no props; data from GET /api/catalogue and
// GET /api/catalogue/comparison, see src/lib/catalogue.test.ts):
// - a level-1 heading "Catalogue" (or a name containing it);
// - a table named "LBS comparison": a column header per operator of the comparison's
//   `operators` (its id or a label naming it), in addition to the code column; one row per
//   LBS code, the code as the row header; each operator's cell lists its concepts, one list
//   item each, reading "Messkonzept <number>", the title, "page <page>", the condition if any,
//   and the marker "(stated)" or "(inferred)" of that concept's code. An inferred code is
//   never shown as stated: its item never contains "(stated)" (AGENTS.md safety rule).
// - a region named "No LBS code" listing the concepts without a code ("Messkonzept <number>"
//   and the title), apart from the table;
// - a region per operator of the catalogue, named by the operator, listing its concepts;
// - one operator alone: no other operator's column, no error;
// - a failed call: an alert, and no table.
// Columns and rows come from the data: no pairing and no operator is hard-coded.
// MKC-595: the Records view shows one operator at a time, chosen in a rail ("Operators").
// MKC-595.7: the regions per operator moved to the "Records" view (the page opens on "By LBS
// code"), so the tests that read them choose "Records" first. Each code's mark is an `LbsCode`
// (or its tag in a comparison cell) with `data-provenance`, as in Review and Advisor; the
// "(stated)"/"(inferred)" text stays for screen readers.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

function serve(catalogue: unknown, comparison: unknown) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/catalogue') return Response.json(catalogue)
    if (path === '/api/catalogue/comparison') return Response.json(comparison)
    throw new Error(`unexpected request ${path}`)
  })
}

async function table() {
  render(
    <MemoryRouter>
      <CataloguePage />
    </MemoryRouter>,
  )
  return screen.findByRole('table', { name: /lbs comparison/i })
}

/** The row whose row header is `code`. */
function row(grid: HTMLElement, code: string): HTMLElement {
  const header = within(grid).getByRole('rowheader', { name: new RegExp(code) })
  const tr = header.closest('tr')
  if (!tr) throw new Error(`no row for ${code}`)
  return tr
}

/** The cell of `tr` under the column header matching `operator`. */
function cell(grid: HTMLElement, tr: HTMLElement, operator: RegExp): HTMLElement {
  const headers = within(grid).getAllByRole('columnheader')
  const index = headers.findIndex((h) => operator.test(h.textContent ?? ''))
  if (index < 0) throw new Error(`no column for ${operator}`)
  return tr.children[index] as HTMLElement
}

/** The list item of `container` that names "Messkonzept <number>". */
function item(container: HTMLElement, number: string): HTMLElement {
  const items = within(container)
    .getAllByRole('listitem')
    .filter((li) => (li.textContent ?? '').includes(`Messkonzept ${number}`))
  expect(items).toHaveLength(1)
  return items[0]
}

/** MKC-595.7: the provenance of each code mark (`LbsCode` or its tag) inside `container`. */
function provenances(container: HTMLElement): string[] {
  return [...container.querySelectorAll('[data-provenance]')].map((el) => el.getAttribute('data-provenance') ?? '')
}

describe('CataloguePage (MKC-41)', () => {
  it('shows a heading and the comparison table with a column per operator', async () => {
    serve(CATALOGUE, COMPARISON)
    const grid = await table()

    expect(screen.getByRole('heading', { level: 1, name: /catalogue/i })).toBeInTheDocument()
    const headers = within(grid).getAllByRole('columnheader').map((h) => h.textContent ?? '')
    expect(headers.filter((h) => /berlin/i.test(h))).toHaveLength(1)
    expect(headers.filter((h) => /sachsen/i.test(h))).toHaveLength(1)
    expect(within(grid).getAllByRole('rowheader').map((h) => h.textContent)).toEqual([
      expect.stringContaining(CODE_A),
      expect.stringContaining(CODE_B),
    ])
  })

  it('puts Berlin 4.4 and SachsenNetze 3-5 side by side in the row of their shared code', async () => {
    serve(CATALOGUE, COMPARISON)
    const grid = await table()
    const tr = row(grid, CODE_A)

    const berlin = item(cell(grid, tr, /berlin/i), B44.number)
    const sachsen = item(cell(grid, tr, /sachsen/i), S35.number)
    expect(berlin).toHaveTextContent(B44.title)
    // MKC-595: the page is a "p. N ↗" link to the source document (the user, 08.12.2026).
    expect(within(berlin).getByRole('button', { name: `p. ${B44.page}, stored PDF` })).toBeInTheDocument()
    expect(sachsen).toHaveTextContent(S35.title)
    expect(within(sachsen).getByRole('button', { name: `p. ${S35.page}, stored PDF` })).toBeInTheDocument()
  })

  it('marks each concept stated or inferred, never an inferred code as stated', async () => {
    serve(CATALOGUE, COMPARISON)
    const grid = await table()
    const rowA = row(grid, CODE_A)
    const rowB = row(grid, CODE_B)

    const stated = [item(cell(grid, rowA, /berlin/i), B44.number), item(rowB, B11.number)]
    const inferred = [item(cell(grid, rowA, /sachsen/i), S35.number), item(rowB, B21.number)]
    for (const li of stated) {
      expect(li).toHaveTextContent('(stated)')
      expect(li.textContent).not.toContain('(inferred)')
      expect(provenances(li)).toEqual(['stated'])
    }
    for (const li of inferred) {
      expect(li).toHaveTextContent('(inferred)')
      expect(li.textContent).not.toContain('(stated)')
      expect(provenances(li)).toEqual(['inferred'])
    }
  })

  it('never marks an inferred code as stated anywhere on the page, the per-operator lists included', async () => {
    serve(CATALOGUE, COMPARISON)
    await table()

    // 3-5 and 2.1 carry only inferred codes; Berlin's list also holds 1.1, stated on 2.1's code.
    // MKC-595.7: both views, the comparison first, then the records per operator.
    // MKC-595: the Records view shows one operator at a time (the rail), its families closed, so
    // each operator is shown with every family open.
    const shows = [
      async () => chooseOption('View', 'By LBS code'),
      async () => {
        await chooseOption('View', 'Records')
        await showOperator(SACHSEN)
      },
      async () => showOperator(BERLIN),
    ]
    const seen = new Set<string>()
    for (const show of shows) {
      await show()
      const inferredOnly = screen
        .getAllByRole('listitem')
        .filter((li) => [S35, B21].some((c) => (li.textContent ?? '').includes(`Messkonzept ${c.number}`)))
      for (const li of inferredOnly) {
        const text = li.textContent ?? ''
        if (show !== shows[0]) seen.add(/Messkonzept (\S+)/.exec(text)?.[1] ?? '')
        expect(text).not.toContain('(stated)')
        expect(provenances(li)).not.toContain('stated')
        if (/\d{13}/.test(text)) expect(text).toContain('(inferred)')
        if (/\d{13}/.test(text)) expect(provenances(li)).toContain('inferred')
      }
      if (show !== shows[0]) expect(inferredOnly.length).toBeGreaterThanOrEqual(1)
      else expect(inferredOnly.length).toBeGreaterThanOrEqual(2)
    }
    // the records lists of both operators held both inferred-only records
    expect([...seen].sort()).toEqual([B21.number, S35.number].sort())
  })

  it('lists two concepts of one operator that share a code in one cell, with the condition', async () => {
    serve(CATALOGUE, COMPARISON)
    const grid = await table()
    const berlin = cell(grid, row(grid, CODE_B), /berlin/i)

    expect(item(berlin, B11.number)).toHaveTextContent(CONDITION)
    expect(item(berlin, B21.number)).toHaveTextContent(B21.title)
    expect(within(cell(grid, row(grid, CODE_B), /sachsen/i)).queryAllByRole('listitem')).toHaveLength(0)
  })

  it('lists the concepts without an LBS code apart', async () => {
    serve(CATALOGUE, COMPARISON)
    const grid = await table()

    const apart = screen.getByRole('region', { name: /no lbs code/i })
    expect(item(apart, S1.number)).toHaveTextContent(S1.title)
    expect(grid).not.toHaveTextContent(S1.title)
  })

  it('shows the approved concepts per operator', async () => {
    serve(CATALOGUE, COMPARISON)
    await table()
    await chooseOption('View', 'Records')

    // MKC-595: one operator at a time, chosen in the rail, with its families opened.
    await showOperator(SACHSEN)
    const sachsen = screen.getByRole('region', { name: /sachsen/i })
    for (const c of [S35, S1]) expect(sachsen).toHaveTextContent(`Messkonzept ${c.number}`)
    await showOperator(BERLIN)
    const berlin = screen.getByRole('region', { name: /berlin/i })
    for (const c of [B44, B11, B21]) expect(berlin).toHaveTextContent(`Messkonzept ${c.number}`)
    expect(berlin).not.toHaveTextContent(S35.title)
  })

  it('builds rows and columns from the data, never from a fixed pairing', async () => {
    serve(OTHER_CATALOGUE, OTHER_COMPARISON)
    const grid = await table()

    const headers = within(grid).getAllByRole('columnheader').map((h) => h.textContent ?? '')
    expect(headers.some((h) => /musterstadt/i.test(h))).toBe(true)
    expect(headers.some((h) => /sachsen/i.test(h))).toBe(false)
    const tr = row(grid, CODE_F)
    expect(item(cell(grid, tr, /berlin/i), '2.1')).toHaveTextContent('(stated)')
    expect(item(cell(grid, tr, /musterstadt/i), 'A-2')).toHaveTextContent('(inferred)')
    expect(within(grid).getAllByRole('rowheader')).toHaveLength(1)
    expect(screen.queryByText(/3-5/)).not.toBeInTheDocument()
    expect(screen.queryByText(new RegExp(CODE_A))).not.toBeInTheDocument()
  })

  it('handles one operator alone: no partner column and no error', async () => {
    serve(BERLIN_CATALOGUE, BERLIN_COMPARISON)
    const grid = await table()

    const headers = within(grid).getAllByRole('columnheader').map((h) => h.textContent ?? '')
    expect(headers.some((h) => /sachsen/i.test(h))).toBe(false)
    expect(item(cell(grid, row(grid, CODE_A), /berlin/i), B44.number)).toHaveTextContent('(stated)')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('shows an alert and no table when the catalogue cannot be read', async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response('', { status: 500 }))
    render(
      <MemoryRouter>
        <CataloguePage />
      </MemoryRouter>,
    )

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})
