import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { chooseOperator, openFamily } from '@/test/catalogue'
import { chooseOption } from '@/test/chooseOption'

import { CataloguePage } from './CataloguePage'
import { B21, B44, BERLIN, CATALOGUE, COMPARISON } from './CataloguePage.fixtures'

// MKC-595 (the user, 08.12.2026), red tests: "view the source document" in the record detail.
// - With `source_url` (the operator's PDF: the exact edition, else the allow-list URL), a link
//   "Open the operator's PDF, page N" to `<source_url>#page=N`, in a new tab
//   (target _blank, rel "noopener noreferrer").
// - Without it, a button "Open the stored PDF, page N": it fetches
//   GET /api/catalogue/documents/<hash> through `apiFetch` (a plain link would carry no token),
//   opens the PDF as a blob URL in a new tab at `#page=N`. A refused fetch shows an alert and
//   closes the tab it opened.
// - The bare document hash is no longer shown as text (the coordinator, 08.12.2026: it means
//   nothing to the user); it stays in the link's or button's title.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const OPERATOR_URL = 'https://www.stromnetz.berlin/files/synthetic.pdf'
const BLOB_URL = 'blob:http://localhost/synthetic-pdf'
const PDF = new Blob(['%PDF-1.4 synthetic'], { type: 'application/pdf' })

/** The catalogue with B44 carrying an operator URL and B21 none. */
function catalogue() {
  const copy = structuredClone(CATALOGUE) as typeof CATALOGUE
  for (const entry of copy.operators) {
    for (const concept of entry.concepts as { record_id: number; source_url?: string | null }[]) {
      concept.source_url = concept.record_id === B44.record_id ? OPERATOR_URL : null
    }
  }
  return copy
}

function serve(document: () => Response) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/catalogue') return Response.json(catalogue())
    if (path === '/api/catalogue/comparison') return Response.json(COMPARISON)
    if (path.startsWith('/api/catalogue/documents/')) return document()
    throw new Error(`unexpected request ${path}`)
  })
}

async function detailOf(number: string, document: () => Response = () => new Response(PDF)) {
  serve(document)
  render(
    <MemoryRouter>
      <CataloguePage />
    </MemoryRouter>,
  )
  await screen.findByRole('table', { name: /lbs comparison/i })
  await chooseOption('View', 'Records')
  // MKC-595: the record's operator in the rail, its family opened.
  await chooseOperator(BERLIN)
  await openFamily(number.split('.')[0])
  await userEvent.setup().click(screen.getByRole('button', { name: new RegExp(`Messkonzept ${number}`) }))
  return screen.getByRole('region', { name: 'Record' })
}

interface FakeTab {
  opener: unknown
  location: { href: string }
  close: ReturnType<typeof vi.fn>
}

let tab: FakeTab

beforeEach(() => {
  tab = { opener: {}, location: { href: '' }, close: vi.fn() }
  vi.spyOn(window, 'open').mockImplementation(() => tab as unknown as Window)
  URL.createObjectURL = vi.fn(() => BLOB_URL)
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

describe('the Catalogue record detail links its source document (MKC-595)', () => {
  it("links the operator's PDF at the record's page in a new tab", async () => {
    const detail = await detailOf(B44.number)

    const link = within(detail).getByRole('link', { name: `Open the operator's PDF, page ${B44.page}` })
    expect(link).toHaveAttribute('href', `${OPERATOR_URL}#page=${B44.page}`)
    expect(link).toHaveAttribute('target', '_blank')
    expect(link.getAttribute('rel')?.split(' ').sort()).toEqual(['noopener', 'noreferrer'])
    expect(within(detail).queryByRole('button', { name: /stored pdf/i })).not.toBeInTheDocument()
    expect(detail.textContent).not.toContain(B44.document.slice(0, 12))
    expect(link).toHaveAttribute('title', expect.stringContaining(B44.document))
  })

  it('without an operator URL, opens the stored copy through the API at the page', async () => {
    const detail = await detailOf(B21.number)

    expect(within(detail).queryByRole('link', { name: /operator's pdf/i })).not.toBeInTheDocument()
    expect(detail.textContent).not.toContain(B21.document.slice(0, 12))
    const button = within(detail).getByRole('button', { name: `Open the stored PDF, page ${B21.page}` })
    expect(button).toHaveAttribute('title', expect.stringContaining(B21.document))
    await userEvent.setup().click(button)

    expect(apiFetch).toHaveBeenCalledWith(`/api/catalogue/documents/${B21.document}`)
    expect(window.open).toHaveBeenCalledTimes(1)
    expect(tab.opener).toBeNull()
    await vi.waitFor(() => expect(tab.location.href).toBe(`${BLOB_URL}#page=${B21.page}`))
    expect(URL.createObjectURL).toHaveBeenCalledTimes(1)
    expect(tab.close).not.toHaveBeenCalled()
  })

  it('shows an alert and closes the opened tab when the stored copy is refused', async () => {
    const detail = await detailOf(B21.number, () => Response.json({ detail: 'not stored' }, { status: 404 }))

    await userEvent.setup().click(within(detail).getByRole('button', { name: `Open the stored PDF, page ${B21.page}` }))

    expect(await within(detail).findByRole('alert')).toHaveTextContent(/stored PDF could not be opened/i)
    expect(tab.close).toHaveBeenCalledTimes(1)
    expect(tab.location.href).toBe('')
    expect(URL.createObjectURL).not.toHaveBeenCalled()
  })
})
