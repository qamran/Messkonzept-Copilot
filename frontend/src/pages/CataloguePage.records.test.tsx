import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import {
  chooseOperator,
  familyButton,
  familyButtons,
  openAllFamilies,
  openFamily,
  operatorRail,
  recordButton,
  recordButtons,
} from '@/test/catalogue'
import { chooseOption } from '@/test/chooseOption'

import { CataloguePage } from './CataloguePage'
import { B11, B21, B44, BERLIN, CATALOGUE, COMPARISON, S1, S35, SACHSEN } from './CataloguePage.fixtures'

// MKC-595 (the user, 08.12.2026), red tests: the Records view of /catalogue.
// - An operator rail, a navigation "Operators": one button per operator, named by the operator
//   and its count of approved records ("<operator>, <n> records"; under a search or provenance
//   filter "<k> of <n> records"). The chosen operator has aria-current="true"; the first is
//   chosen at the start. Only the chosen operator's records are listed. The Operator select is
//   gone.
// - When the chosen operator has no record left under the filters, the first operator that has
//   one is shown instead.
// - The records are grouped by Messkonzept family (the number before the first dot: 4.4 is in
//   family 4, 11.1 in family 11; a number without digits in front, in "Other"), the families in
//   natural order. Each family has a disclosure button "Family <n>, <k> records" with
//   aria-expanded. Families start closed; the family of the chosen record is open; under a
//   search or provenance filter every family is open.
// - MKC-595 (the user, 08.12.2026: "whats family 1, family 2 for a name"): a family of two or
//   more records is named after its base concept, the record whose number is the family's number
//   exactly: "Messkonzept 1 · <its title>", the count beside it ("Messkonzept 1 · <title>,
//   2 records"). Without such a record, just "Messkonzept 6"; a name is never invented. Under a
//   filter the base record may be hidden: the name still comes from the operator's full records.
//   "Other" stays "Other". A family of one record has no disclosure: its row is listed directly.
// - Each record row carries a page link beside the record button (not inside it): "p. N",
//   the operator's PDF at #page=N in a new tab, else a button opening the stored copy.
// - "By LBS code": each entry and each concept without a code carries the same page link.
// - Layout: the list scrolls inside its own panel from md, the detail stays sticky, the
//   comparison scrolls inside a bounded box.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const OPERATOR_URL = 'https://www.stromnetz.berlin/files/synthetic.pdf'

function serve(catalogue: unknown = CATALOGUE, comparison: unknown = COMPARISON) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/catalogue') return Response.json(catalogue)
    if (path === '/api/catalogue/comparison') return Response.json(comparison)
    if (path.startsWith('/api/catalogue/documents/')) return new Response(new Blob(['%PDF-1.4']))
    throw new Error(`unexpected request ${path}`)
  })
}

async function openRecords(catalogue: unknown = CATALOGUE, comparison: unknown = COMPARISON) {
  serve(catalogue, comparison)
  render(
    <MemoryRouter>
      <CataloguePage />
    </MemoryRouter>,
  )
  await screen.findByRole('radio', { name: 'Records' })
  await chooseOption('View', 'Records')
}

/** The record buttons shown, by number, in the order shown (group buttons are not records). */
function shownRecords(): string[] {
  return recordButtons().map((b) => /Messkonzept (\S+)/.exec(b.textContent ?? '')?.[1] ?? '')
}

function railButton(operator: string): HTMLElement {
  return within(operatorRail()).getByRole('button', { name: new RegExp(`^${operator}\\b`) })
}

async function search(text: string) {
  const box = screen.getByRole('searchbox', { name: 'Search' })
  await userEvent.setup().clear(box)
  if (text) await userEvent.setup().type(box, text)
}

function concept(record_id: number, number: string, page: number, source_url: string | null = null) {
  return {
    record_id, concept_key: number, number, title: `Synthetic ${number}`, document: 'e'.repeat(64), page, source_url,
    lbs: [],
  }
}

/** Berlin with families 1, 2, 10, 11 and one number without a family. */
const FAMILIES = {
  operators: [
    {
      operator_id: BERLIN,
      concepts: [
        concept(21, '11.1', 40, OPERATOR_URL),
        concept(22, '2', 8),
        concept(23, '11', 39),
        concept(24, '1.2', 4),
        concept(25, '1', 3),
        concept(26, '10', 30),
        concept(27, 'A-2', 50),
      ],
    },
  ],
}
const FAMILIES_COMPARISON = { operators: [BERLIN], rows: [], no_lbs: [] }

beforeEach(() => {
  vi.spyOn(window, 'open').mockImplementation(
    () => ({ opener: {}, location: { href: '' }, close: vi.fn() }) as unknown as Window,
  )
  URL.createObjectURL = vi.fn(() => 'blob:http://localhost/x')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

describe('the Catalogue operator rail (MKC-595)', () => {
  it('lists each operator with its record count, replacing the Operator select', async () => {
    await openRecords()

    expect(screen.queryByRole('combobox', { name: 'Operator' })).not.toBeInTheDocument()
    const rail = operatorRail()
    const names = within(rail).getAllByRole('button').map((b) => b.textContent?.replace(/\s+/g, ' ').trim())
    expect(names).toHaveLength(2)
    expect(railButton(SACHSEN)).toHaveAccessibleName(`${SACHSEN}, 2 records`)
    expect(railButton(BERLIN)).toHaveAccessibleName(`${BERLIN}, 3 records`)
    expect(railButton(SACHSEN)).toHaveAttribute('aria-current', 'true')
    expect(railButton(BERLIN)).not.toHaveAttribute('aria-current')
  })

  it('shows only the chosen operator\'s records', async () => {
    await openRecords()

    expect(screen.getByRole('region', { name: SACHSEN })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: BERLIN })).not.toBeInTheDocument()

    await chooseOperator(BERLIN)
    expect(railButton(BERLIN)).toHaveAttribute('aria-current', 'true')
    expect(railButton(SACHSEN)).not.toHaveAttribute('aria-current')
    expect(screen.queryByRole('region', { name: SACHSEN })).not.toBeInTheDocument()
    await openAllFamilies()
    expect([...shownRecords()].sort()).toEqual([B11.number, B21.number, B44.number].sort())
  })

  it('counts the matches under a filter and shows an operator that has one', async () => {
    await openRecords()

    await search('battery')
    expect(railButton(SACHSEN)).toHaveAccessibleName(`${SACHSEN}, 0 of 2 records`)
    expect(railButton(BERLIN)).toHaveAccessibleName(`${BERLIN}, 1 of 3 records`)
    // an operator with nothing left cannot be chosen while the filter is set
    expect(railButton(SACHSEN)).toBeDisabled()
    expect(railButton(BERLIN)).toBeEnabled()
    expect(screen.getByRole('region', { name: BERLIN })).toBeInTheDocument()
    expect(shownRecords()).toEqual([B44.number])

    await search('')
    expect(screen.getByRole('region', { name: SACHSEN })).toBeInTheDocument()
  })

  it('shows no detail of a record of another operator', async () => {
    await openRecords()
    await chooseOperator(BERLIN)
    await openFamily('4')
    await userEvent.setup().click(screen.getByRole('button', { name: new RegExp(`Messkonzept ${B44.number}`) }))
    expect(screen.getByRole('region', { name: 'Record' })).toHaveTextContent(B44.title)

    await chooseOperator(SACHSEN)
    expect(screen.queryByRole('region', { name: 'Record' })).not.toBeInTheDocument()
    await chooseOperator(BERLIN)
    expect(screen.getByRole('region', { name: 'Record' })).toHaveTextContent(B44.title)
  })
})

describe('the Catalogue record families (MKC-595)', () => {
  it('groups the records by family in natural order, closed at the start', async () => {
    await openRecords(FAMILIES, FAMILIES_COMPARISON)

    // only the families of two or more records have a disclosure, named after the base concept
    expect(familyButtons().map((b) => b.getAttribute('aria-label'))).toEqual([
      'Messkonzept 1 · Synthetic 1, 2 records',
      'Messkonzept 11 · Synthetic 11, 2 records',
    ])
    expect(familyButton('11')).toHaveAccessibleName('Messkonzept 11 · Synthetic 11, 2 records')
    expect(familyButton('11')).toHaveTextContent(/^.?\s*Messkonzept 11 · Synthetic 11\s*2 records$/)
    for (const button of familyButtons()) expect(button).toHaveAttribute('aria-expanded', 'false')
    // the families of one record (2, 10, A-2) are rows of their own, in their place
    expect(shownRecords()).toEqual(['2', '10', 'A-2'])

    await openFamily('11')
    expect(familyButton('11')).toHaveAttribute('aria-expanded', 'true')
    expect(shownRecords()).toEqual(['2', '10', '11', '11.1', 'A-2'])

    await openAllFamilies()
    expect(shownRecords()).toEqual(['1', '1.2', '2', '10', '11', '11.1', 'A-2'])

    await userEvent.setup().click(familyButton('1') as HTMLElement)
    expect(familyButton('1')).toHaveAttribute('aria-expanded', 'false')
    expect(shownRecords()).toEqual(['2', '10', '11', '11.1', 'A-2'])
  })

  it('names a family without a base record by its number only, and keeps "Other"', async () => {
    const named = {
      operators: [
        {
          operator_id: BERLIN,
          concepts: [
            { ...concept(31, '6.1', 20), title: 'PV mit Speicher' },
            { ...concept(32, '6.2', 21), title: 'PV mit Speicher und Wallbox' },
            { ...concept(33, 'A-2', 50), title: 'Sonder A' },
            { ...concept(34, 'B-1', 51), title: 'Sonder B' },
          ],
        },
      ],
    }
    await openRecords(named, FAMILIES_COMPARISON)

    expect(familyButtons().map((b) => b.getAttribute('aria-label'))).toEqual([
      'Messkonzept 6, 2 records',
      'Other, 2 records',
    ])
    expect(familyButton('6')).toHaveTextContent(/^.?\s*Messkonzept 6\s*2 records$/)
    expect(familyButton('Other')).toHaveTextContent(/^.?\s*Other\s*2 records$/)
  })

  it('names a family after its base record also when a filter hides that record', async () => {
    const based = {
      operators: [
        {
          operator_id: BERLIN,
          concepts: [
            { ...concept(41, '6', 19), title: 'Überschusseinspeisung' },
            { ...concept(42, '6.1', 20), title: 'PV mit Speicher' },
            { ...concept(43, '6.2', 21), title: 'PV mit Speicher und Wallbox' },
          ],
        },
      ],
    }
    await openRecords(based, FAMILIES_COMPARISON)
    expect(familyButton('6')).toHaveAccessibleName('Messkonzept 6 · Überschusseinspeisung, 3 records')

    await search('speicher')
    expect(shownRecords()).toEqual(['6.1', '6.2'])
    expect(familyButton('6')).toHaveAccessibleName('Messkonzept 6 · Überschusseinspeisung, 2 records')
    expect(familyButton('6')).toHaveAttribute('aria-expanded', 'true')
  })

  it('keeps the chosen record\'s family open', async () => {
    await openRecords(FAMILIES, FAMILIES_COMPARISON)
    await openFamily('1')
    await userEvent.setup().click(recordButton(/Messkonzept 1\.2\b/))

    // switching views remounts the list: the chosen record's family opens again
    await chooseOption('View', 'By LBS code')
    await chooseOption('View', 'Records')
    expect(familyButton('1')).toHaveAttribute('aria-expanded', 'true')
    expect(familyButton('11')).toHaveAttribute('aria-expanded', 'false')
    expect(shownRecords()).toEqual(['1', '1.2', '2', '10', 'A-2'])
  })

  it('opens every family under a search or provenance filter', async () => {
    // FAMILIES with an inferred code on 1, 1.2 and 11.1, a stated one on 11
    const inferred = { code: '9991000000017', provenance: 'inferred', condition: null }
    const marked = {
      operators: [
        {
          operator_id: BERLIN,
          concepts: FAMILIES.operators[0].concepts.map((c) => ({
            ...c,
            lbs: ['1', '1.2', '11.1'].includes(c.number)
              ? [inferred]
              : c.number === '11'
                ? [{ ...inferred, provenance: 'stated' }]
                : [],
          })),
        },
      ],
    }
    await openRecords(marked, FAMILIES_COMPARISON)
    expect(shownRecords()).toEqual(['2', '10', 'A-2'])

    await search('synthetic')
    expect(familyButtons()).toHaveLength(2)
    for (const button of familyButtons()) expect(button).toHaveAttribute('aria-expanded', 'true')
    expect(shownRecords()).toEqual(['1', '1.2', '2', '10', '11', '11.1', 'A-2'])

    await search('')
    await userEvent.setup().selectOptions(screen.getByRole('combobox', { name: 'Provenance' }), 'Inferred')
    // family 1 keeps two records (open); family 11 keeps one, listed directly
    expect(familyButtons().map((b) => b.getAttribute('aria-label'))).toEqual(['Messkonzept 1 · Synthetic 1, 2 records'])
    expect(familyButton('1')).toHaveAttribute('aria-expanded', 'true')
    expect(shownRecords()).toEqual(['1', '1.2', '11.1'])
  })
})

describe('the Catalogue page links (MKC-595)', () => {
  it('gives each record row a page link beside its button', async () => {
    await openRecords(FAMILIES, FAMILIES_COMPARISON)
    await openFamily('11')

    const row = recordButton(/Messkonzept 11\.1/).closest('li') as HTMLElement
    const link = within(row).getByRole('link', { name: /^p\. 40\b/ })
    expect(link).toHaveAccessibleName("p. 40, operator's PDF")
    expect(link).toHaveTextContent('↗')
    expect(link).toHaveAttribute('href', `${OPERATOR_URL}#page=40`)
    expect(link).toHaveAttribute('target', '_blank')
    expect(link.closest('button')).toBeNull()

    // without an operator URL: the stored copy, through the API, at the page
    const other = recordButton(/Messkonzept 11 /).closest('li') as HTMLElement
    const stored = within(other).getByRole('button', { name: "p. 39, stored PDF" })
    expect(stored.closest('button[aria-pressed]')).toBeNull()
    await userEvent.setup().click(stored)
    expect(apiFetch).toHaveBeenCalledWith(`/api/catalogue/documents/${'e'.repeat(64)}`)
    // the page link does not choose the record
    expect(screen.queryByRole('region', { name: 'Record' })).not.toBeInTheDocument()
  })

  it('gives each "By LBS code" entry and each concept without a code a page link', async () => {
    serve()
    render(
      <MemoryRouter>
        <CataloguePage />
      </MemoryRouter>,
    )
    const grid = await screen.findByRole('table', { name: /lbs comparison/i })

    const items = within(grid).getAllByRole('listitem')
    expect(items).toHaveLength(4)
    for (const [number, page] of [[B44.number, B44.page], [S35.number, S35.page], [B11.number, B11.page], [B21.number, B21.page]]) {
      const li = items.find((item) => (item.textContent ?? '').includes(`Messkonzept ${number}`)) as HTMLElement
      expect(within(li).getByRole('button', { name: `p. ${page}, stored PDF` })).toBeInTheDocument()
    }
    const apart = screen.getByRole('region', { name: /no lbs code/i })
    expect(within(apart).getByRole('button', { name: `p. ${S1.page}, stored PDF` })).toBeInTheDocument()
  })
})

describe('the Catalogue layout (MKC-595)', () => {
  it('scrolls the records inside their own panel and keeps the detail sticky', async () => {
    await openRecords()
    await chooseOperator(BERLIN)
    await openFamily('4')
    await userEvent.setup().click(screen.getByRole('button', { name: new RegExp(`Messkonzept ${B44.number}`) }))

    const scroller = screen.getByRole('region', { name: BERLIN }).querySelector('[data-scroll="records"]') as HTMLElement
    expect(scroller).not.toBeNull()
    expect(scroller).toContainElement(screen.getByRole('button', { name: new RegExp(`Messkonzept ${B44.number}`) }))
    expect(scroller.className).toMatch(/md:max-h-/)
    expect(scroller.className).toMatch(/md:overflow-y-auto/)
    const detail = screen.getByRole('region', { name: 'Record' }).parentElement as HTMLElement
    expect(detail.className).toMatch(/md:sticky/)
  })

  it('scrolls the comparison inside a bounded box', async () => {
    serve()
    render(
      <MemoryRouter>
        <CataloguePage />
      </MemoryRouter>,
    )
    const grid = await screen.findByRole('table', { name: /lbs comparison/i })
    const scroller = grid.closest('[data-scroll="comparison"]') as HTMLElement
    expect(scroller.className).toMatch(/md:max-h-/)
    expect(scroller.className).toMatch(/overflow-auto/)
  })
})
