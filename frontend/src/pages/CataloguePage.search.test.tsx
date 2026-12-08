import { useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { chooseOperator, openFamily, operatorRail, showOperator } from '@/test/catalogue'
import { chooseOption, expectChosen } from '@/test/chooseOption'

import { CataloguePage, CatalogueRoute } from './CataloguePage'
import { B11, B21, B44, BERLIN, CATALOGUE, CODE_A, CODE_B, COMPARISON, S1, S35, SACHSEN } from './CataloguePage.fixtures'

// MKC-595.7 (#602), red tests: the Catalogue in direction B.
// - A view switch, an option group "View" with "Records" and "By LBS code". "By LBS code" is
//   chosen first: the "LBS comparison" table and the "No LBS code" list. "Records" shows the
//   approved records per operator (a region per operator) and no comparison table.
// - A search box "Search", a native select "Operator" ("All operators" and each operator) and a
//   native select "Provenance" ("All", "Stated", "Inferred"). (MKC-595: the Operator select is
//   gone, replaced by the operator rail of the Records view; see below.) All filter the loaded data client
//   side, in both views; no new request is made.
//   - Search matches the number, the title, the operator and the LBS codes, case-insensitive.
//   - A provenance filter keeps a record when any of its codes has that provenance; a record
//     without a code is left out. In the comparison, only entries with that provenance stay.
//   - Nothing left: "Nothing matches the filters."
// - Records view: each record is a button; choosing one opens a detail panel "Record" with
//   its title, page and codes (as `LbsCode`). Admins get a link "Revise record" to the record
//   in Review (`/review?mode=records&key=<record_id>`); other users get no link.
// MKC-595 (the user, 08.12.2026): the Operator select is replaced by an operator rail in the
// Records view (one operator at a time, its records in families that start closed; see
// CataloguePage.records.test.tsx). The tests below choose the operator in the rail and open the
// record's family where they used the select or read every operator at once.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
vi.mock('@clerk/react', () => ({ useUser: vi.fn() }))

afterEach(() => vi.resetAllMocks())

function serve(catalogue: unknown = CATALOGUE, comparison: unknown = COMPARISON) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/catalogue') return Response.json(catalogue)
    if (path === '/api/catalogue/comparison') return Response.json(comparison)
    throw new Error(`unexpected request ${path}`)
  })
}

async function open(admin = false) {
  serve()
  render(
    <MemoryRouter>
      <CataloguePage admin={admin} />
    </MemoryRouter>,
  )
  await screen.findByRole('table', { name: /lbs comparison/i })
}

/** The record buttons shown in the Records view, by "Messkonzept <number>". */
function shownRecords(): string[] {
  return screen
    .getAllByRole('button', { name: /messkonzept/i })
    .map((b) => /Messkonzept (\S+)/.exec(b.textContent ?? '')?.[1] ?? '')
    .sort()
}

function rowCodes(): string[] {
  const grid = screen.getByRole('table', { name: /lbs comparison/i })
  return within(grid)
    .getAllByRole('rowheader')
    .map((h) => /\d{13}/.exec(h.textContent ?? '')?.[0] ?? '')
}

async function search(text: string) {
  const box = screen.getByRole('searchbox', { name: 'Search' })
  await userEvent.setup().clear(box)
  if (text) await userEvent.setup().type(box, text)
}

describe('the Catalogue view switch (MKC-595.7)', () => {
  it('opens on "By LBS code" and switches to the records per operator and back', async () => {
    await open()

    expectChosen('View', 'By LBS code')
    expect(screen.getByRole('region', { name: /no lbs code/i })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: /berlin/i })).not.toBeInTheDocument()

    await chooseOption('View', 'Records')
    expectChosen('View', 'Records')
    expect(screen.queryByRole('table', { name: /lbs comparison/i })).not.toBeInTheDocument()
    expect(within(operatorRail()).getAllByRole('button')).toHaveLength(2)
    await showOperator(SACHSEN)
    expect(screen.getByRole('region', { name: /sachsen/i })).toBeInTheDocument()
    expect(shownRecords()).toEqual([S1.number, S35.number].sort())
    await showOperator(BERLIN)
    expect(screen.getByRole('region', { name: /berlin/i })).toBeInTheDocument()
    expect(shownRecords()).toEqual([B11.number, B21.number, B44.number].sort())

    await chooseOption('View', 'By LBS code')
    expect(screen.getByRole('table', { name: /lbs comparison/i })).toBeInTheDocument()
    expect(vi.mocked(apiFetch)).toHaveBeenCalledTimes(2)
  })
})

describe('the Catalogue search (MKC-595.7)', () => {
  it('narrows the records by title, number or code', async () => {
    await open()
    await chooseOption('View', 'Records')

    await search('BATTERY')
    expect(shownRecords()).toEqual([B44.number])

    await search(CODE_B)
    expect(shownRecords()).toEqual([B11.number, B21.number].sort())

    await search('3-5')
    expect(shownRecords()).toEqual([S35.number])
    expect(screen.queryByRole('region', { name: /berlin/i })).not.toBeInTheDocument()
  })

  it('narrows the comparison rows', async () => {
    await open()

    await search(CODE_B)
    expect(rowCodes()).toEqual([CODE_B])

    await search('surplus with battery')
    expect(rowCodes()).toEqual([CODE_A])
    const grid = screen.getByRole('table', { name: /lbs comparison/i })
    expect(grid).toHaveTextContent(`Messkonzept ${B44.number}`)
    expect(grid).not.toHaveTextContent(`Messkonzept ${S35.number}`)
  })

  it('says so when nothing matches', async () => {
    await open()

    await search('no such concept')
    expect(screen.getByText('Nothing matches the filters.')).toBeInTheDocument()
    expect(screen.queryByRole('table', { name: /lbs comparison/i })).not.toBeInTheDocument()

    await chooseOption('View', 'Records')
    expect(screen.getByText('Nothing matches the filters.')).toBeInTheDocument()
    expect(screen.queryAllByRole('button', { name: /messkonzept/i })).toHaveLength(0)
  })
})

describe('the Catalogue filters (MKC-595.7)', () => {
  it('filters the records by provenance: under "Stated" no record with only inferred codes', async () => {
    await open()
    await chooseOption('View', 'Records')
    const user = userEvent.setup()

    // MKC-595: one operator at a time (the rail); a filter opens every family.
    await user.selectOptions(screen.getByRole('combobox', { name: 'Provenance' }), 'Inferred')
    expect(shownRecords()).toEqual([S35.number])
    await chooseOperator(BERLIN)
    expect(shownRecords()).toEqual([B21.number])

    await user.selectOptions(screen.getByRole('combobox', { name: 'Provenance' }), 'Stated')
    expect(shownRecords()).toEqual([B11.number, B44.number].sort())
    for (const button of screen.getAllByRole('button', { name: /messkonzept/i })) {
      expect(button.textContent).not.toContain('(inferred)')
    }
    // Sachsen's only coded record is inferred: no stated one
    expect(within(operatorRail()).getByRole('button', { name: /^sachsennetze\b/ })).toHaveAccessibleName(
      'sachsennetze, 0 of 2 records',
    )

    await user.selectOptions(screen.getByRole('combobox', { name: 'Provenance' }), 'All')
    await showOperator(BERLIN)
    expect(shownRecords()).toHaveLength(3)
    await showOperator(SACHSEN)
    expect(shownRecords()).toHaveLength(2)
  })

  it('filters the comparison entries by provenance', async () => {
    await open()
    const user = userEvent.setup()

    await user.selectOptions(screen.getByRole('combobox', { name: 'Provenance' }), 'Inferred')
    const grid = screen.getByRole('table', { name: /lbs comparison/i })
    expect(rowCodes()).toEqual([CODE_A, CODE_B])
    expect(grid).toHaveTextContent(`Messkonzept ${S35.number}`)
    expect(grid).toHaveTextContent(`Messkonzept ${B21.number}`)
    expect(grid).not.toHaveTextContent(`Messkonzept ${B44.number}`)
    expect(grid).not.toHaveTextContent(`Messkonzept ${B11.number}`)
    expect(grid.textContent).not.toContain('(stated)')
    // the concepts without a code carry no provenance, so they are left out
    expect(screen.queryByRole('region', { name: /no lbs code/i })).not.toBeInTheDocument()
  })

  it('chooses the operator in the Records rail; the comparison keeps every operator', async () => {
    // MKC-595: the Operator select is gone. "By LBS code" compares the operators side by side,
    // so it keeps every operator's column; the Records view shows the rail's operator.
    await open()

    expect(screen.queryByRole('combobox', { name: 'Operator' })).not.toBeInTheDocument()
    const grid = screen.getByRole('table', { name: /lbs comparison/i })
    const headers = within(grid).getAllByRole('columnheader').map((h) => h.textContent ?? '')
    expect(headers.some((h) => /berlin/i.test(h))).toBe(true)
    expect(headers.some((h) => /sachsen/i.test(h))).toBe(true)
    expect(rowCodes()).toEqual([CODE_A, CODE_B])

    await chooseOption('View', 'Records')
    await showOperator(SACHSEN)
    expect(screen.queryByRole('region', { name: /berlin/i })).not.toBeInTheDocument()
    expect(shownRecords()).toEqual([S1.number, S35.number].sort())

    await showOperator(BERLIN)
    expect(screen.queryByRole('region', { name: /sachsen/i })).not.toBeInTheDocument()
    expect(shownRecords()).toEqual([B11.number, B21.number, B44.number].sort())
  })
})

describe('the Catalogue record detail (MKC-595.7)', () => {
  it('opens the chosen record in a detail panel, its inferred code marked as in Review', async () => {
    await open()
    await chooseOption('View', 'Records')

    expect(screen.queryByRole('region', { name: 'Record' })).not.toBeInTheDocument()
    await chooseOperator(BERLIN)
    await openFamily('2')
    await userEvent.setup().click(screen.getByRole('button', { name: new RegExp(`Messkonzept ${B21.number}`) }))

    const detail = screen.getByRole('region', { name: 'Record' })
    expect(detail).toHaveTextContent(B21.title)
    expect(detail).toHaveTextContent(`page ${B21.page}`)
    expect(detail).toHaveTextContent('(inferred)')
    expect(detail.textContent).not.toContain('(stated)')
    const mark = detail.querySelector('[data-slot="lbs-code"]')
    expect(mark).toHaveAttribute('data-provenance', 'inferred')
    expect(mark).toHaveTextContent(CODE_B)
    expect(screen.getByRole('button', { name: new RegExp(`Messkonzept ${B21.number}`) })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    expect(within(detail).queryByRole('link', { name: 'Revise record' })).not.toBeInTheDocument()
  })

  it('links an admin to the record in Review to revise it', async () => {
    await open(true)
    await chooseOption('View', 'Records')
    await chooseOperator(BERLIN)
    await openFamily('4')
    await userEvent.setup().click(screen.getByRole('button', { name: new RegExp(`Messkonzept ${B44.number}`) }))

    const detail = screen.getByRole('region', { name: 'Record' })
    expect(within(detail).getByRole('link', { name: 'Revise record' })).toHaveAttribute(
      'href',
      `/review?mode=records&key=${B44.record_id}`,
    )
  })
})

describe('a record with a stated and an inferred code (MKC-595.7)', () => {
  const MIXED = {
    record_id: 9, concept_key: '9.9', number: '9.9', title: 'Synthetic two marks', document: 'c'.repeat(64), page: 2,
    lbs: [
      { code: CODE_A, provenance: 'stated', condition: null },
      { code: CODE_B, provenance: 'inferred', condition: null },
    ],
  }
  const catalogue = { operators: [{ operator_id: BERLIN, concepts: [MIXED] }] }
  const entry = { ...MIXED, lbs: undefined }
  const comparison = {
    operators: [BERLIN],
    rows: [
      { code: CODE_A, by_operator: { [BERLIN]: [{ ...entry, provenance: 'stated', condition: null }] } },
      { code: CODE_B, by_operator: { [BERLIN]: [{ ...entry, provenance: 'inferred', condition: null }] } },
    ],
    no_lbs: [],
  }

  it('stays under both provenance filters, and the comparison keeps only the matching code', async () => {
    serve(catalogue, comparison)
    render(
      <MemoryRouter>
        <CataloguePage />
      </MemoryRouter>,
    )
    await screen.findByRole('table', { name: /lbs comparison/i })
    const user = userEvent.setup()

    await user.selectOptions(screen.getByRole('combobox', { name: 'Provenance' }), 'Stated')
    expect(rowCodes()).toEqual([CODE_A])
    await user.selectOptions(screen.getByRole('combobox', { name: 'Provenance' }), 'Inferred')
    expect(rowCodes()).toEqual([CODE_B])

    await chooseOption('View', 'Records')
    expect(shownRecords()).toEqual(['9.9'])
    await user.selectOptions(screen.getByRole('combobox', { name: 'Provenance' }), 'Stated')
    expect(shownRecords()).toEqual(['9.9'])
  })
})

describe('the /catalogue route element (MKC-595.7)', () => {
  type UserState = ReturnType<typeof useUser>

  async function openRecord(publicMetadata: Record<string, unknown>) {
    vi.mocked(useUser).mockReturnValue({ isSignedIn: true, user: { publicMetadata } } as unknown as UserState)
    serve()
    render(
      <MemoryRouter>
        <CatalogueRoute />
      </MemoryRouter>,
    )
    await screen.findByRole('table', { name: /lbs comparison/i })
    await chooseOption('View', 'Records')
    await chooseOperator(BERLIN)
    await openFamily('4')
    await userEvent.setup().click(screen.getByRole('button', { name: new RegExp(`Messkonzept ${B44.number}`) }))
    return screen.getByRole('region', { name: 'Record' })
  }

  it('offers "Revise record" to a user with the admin role', async () => {
    const detail = await openRecord({ role: 'admin' })
    expect(within(detail).getByRole('link', { name: 'Revise record' })).toBeInTheDocument()
  })

  it('offers no "Revise record" without the admin role', async () => {
    const detail = await openRecord({})
    expect(within(detail).queryByRole('link', { name: 'Revise record' })).not.toBeInTheDocument()
  })
})
