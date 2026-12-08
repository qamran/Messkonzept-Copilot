import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { chooseOperator, familyButtons, openFamily, recordButton } from '@/test/catalogue'
import { chooseOption } from '@/test/chooseOption'

import { CataloguePage } from './CataloguePage'
import { B44, BERLIN, CATALOGUE, COMPARISON } from './CataloguePage.fixtures'

// MKC-595 (the user, 08.12.2026: "can we make styling not be looking so damn different in each
// view"), red tests: the two Catalogue views are one system.
// - Monospace uppercase only for panel headers and column headers: the family rows are sans,
//   sentence case.
// - One compact page link in both views: the same classes on the link, no underline across the
//   spaces (only "p. N" is underlined), the arrow hidden.
// - The same frame: no free-standing title in either view; every h2 and h3 is
//   a panel header's (or hidden from sight). The families' h4 headings are rows, not titles.
// - MKC-595 (the user, 08.12.2026): a family of two or more records is named after its base
//   concept ("Messkonzept 4 · <title>"); a family of one record has no disclosure. The records
//   here add a Berlin "4" to 4.4, so family 4 has a disclosure.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

/** CATALOGUE with a Berlin "4" beside 4.4: family 4 has two records. */
const WITH_FAMILY = {
  operators: CATALOGUE.operators.map((entry) =>
    entry.operator_id === BERLIN
      ? {
          ...entry,
          concepts: [
            ...entry.concepts,
            { record_id: 6, concept_key: '4', number: '4', title: 'Synthetic PV surplus', document: B44.document, page: 11, lbs: [] },
          ],
        }
      : entry,
  ),
}

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/catalogue') return Response.json(WITH_FAMILY)
    if (path === '/api/catalogue/comparison') return Response.json(COMPARISON)
    throw new Error(`unexpected request ${path}`)
  })
}

async function open() {
  serve()
  render(
    <MemoryRouter>
      <CataloguePage />
    </MemoryRouter>,
  )
  await screen.findByRole('table', { name: /lbs comparison/i })
}

async function openRecords() {
  await open()
  await chooseOption('View', 'Records')
  await chooseOperator(BERLIN)
  await openFamily('4')
}

/** Every title (h2, h3) sits in a panel header or is hidden from sight; h4 heads a family row. */
function expectOnlyPanelTitles() {
  const headings = screen.getAllByRole('heading').filter((h) => h.tagName === 'H2' || h.tagName === 'H3')
  expect(headings.length).toBeGreaterThan(0)
  for (const heading of headings) {
    const framed = heading.closest('.panel-header') !== null || heading.classList.contains('sr-only')
    expect(framed, `${heading.tagName} "${heading.textContent}"`).toBe(true)
  }
}

afterEach(() => {
  vi.resetAllMocks()
})

describe('the Catalogue views share one style (MKC-595)', () => {
  it('sets the family rows in sans, sentence case', async () => {
    await openRecords()
    const buttons = familyButtons()
    expect(buttons.length).toBeGreaterThan(0)
    for (const button of buttons) {
      expect(button.className).not.toMatch(/\buppercase\b/)
      expect(button.className).not.toMatch(/\bfont-mono\b/)
      expect(button).toHaveTextContent(/^.?\s*Messkonzept \d+ · /)
    }
  })

  it('gives the page link the same classes in both views', async () => {
    await open()
    const table = screen.getByRole('table', { name: /lbs comparison/i })
    const inTable = within(table).getByRole('button', { name: `p. ${B44.page}, stored PDF` })
    const tableClass = inTable.className

    await chooseOption('View', 'Records')
    await chooseOperator(BERLIN)
    await openFamily('4')
    const row = recordButton(new RegExp(`Messkonzept ${B44.number}`)).closest('li') as HTMLElement
    const inRow = within(row).getByRole('button', { name: `p. ${B44.page}, stored PDF` })
    expect(inRow.className).toBe(tableClass)
  })

  it('underlines only "p. N", never the spaces around it', async () => {
    await open()
    const table = screen.getByRole('table', { name: /lbs comparison/i })
    const link = within(table).getByRole('button', { name: `p. ${B44.page}, stored PDF` })
    expect(link.className).not.toMatch(/(^|\s)underline(\s|$)/)
    expect(link.className).not.toMatch(/\bfont-mono\b/)
    const underlined = link.querySelector('.underline') as HTMLElement
    expect(underlined).not.toBeNull()
    expect(underlined.textContent).toBe(`p. ${B44.page}`)
    const arrow = Array.from(link.querySelectorAll('[aria-hidden="true"]')).find((el) => el.textContent?.includes('↗'))
    expect(arrow).toBeDefined()
    expect(arrow?.closest('.underline')).toBeNull()
  })

  it('titles both views only with panel headers', async () => {
    await open()
    expectOnlyPanelTitles()
    await chooseOption('View', 'Records')
    expectOnlyPanelTitles()
  })
})
