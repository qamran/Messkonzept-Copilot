import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { Recommendation } from '@/lib/advisor'

import { RecommendationCard } from './RecommendationCard'

// MKC-595 (the coordinator, 08.12.2026), red tests: the Advisor's citations open the source
// document, as the Catalogue's record detail does (CataloguePage.source.test.tsx).
// - A citation with `source_url`: a link "Open the operator's PDF, page N" to
//   `<source_url>#page=N` in a new tab (rel "noopener noreferrer").
// - Without it: a button "Open the stored PDF, page N" that fetches
//   GET /api/catalogue/documents/<hash> through `apiFetch` and opens the blob at `#page=N`.
// - The bare hash "(document 4e12c90faeb3…)" is gone from the text; it stays in the title.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const HASH = 'c'.repeat(64)
const OPERATOR_URL = 'https://www.musterstadt-netz.example/synthetic.pdf'
const BLOB_URL = 'blob:http://localhost/synthetic-pdf'

const concept = (id: number, number: string) => ({
  concept_id: id,
  record_key: `musterstadt-netz:${number}`,
  number,
  title: `Synthetic concept ${number}`,
  lbs: [{ code: '9992000000042', provenance: 'stated' }],
})

function rec(sourceUrl: string | null): Recommendation {
  return {
    operator_id: 'musterstadt-netz',
    status: 'match',
    concepts: [concept(103, '3')],
    conditional: [],
    explanation: 'Synthetic explanation.',
    citations: [{ record_key: 'musterstadt-netz:3', concept_id: 103, number: '3', document: HASH, page: 7, source_url: sourceUrl }],
    questions: [],
  } as unknown as Recommendation
}

function citations(): HTMLElement {
  return screen.getByRole('list', { name: 'Citations' })
}

let tab: { opener: unknown; location: { href: string }; close: ReturnType<typeof vi.fn> }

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

describe('RecommendationCard citations open the source document (MKC-595)', () => {
  it("links the operator's PDF at the cited page", () => {
    render(<RecommendationCard recommendation={rec(OPERATOR_URL)} />)

    const link = within(citations()).getByRole('link', { name: "Open the operator's PDF, page 7" })
    expect(link).toHaveAttribute('href', `${OPERATOR_URL}#page=7`)
    expect(link).toHaveAttribute('target', '_blank')
    expect(link.getAttribute('rel')?.split(' ').sort()).toEqual(['noopener', 'noreferrer'])
    expect(link).toHaveAttribute('title', expect.stringContaining(HASH))
    expect(citations().textContent).not.toContain('(document')
    expect(citations().textContent).not.toContain(HASH.slice(0, 12))
  })

  it('without an operator URL, opens the stored copy through the API', async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response(new Blob(['%PDF-1.4 synthetic'])))
    render(<RecommendationCard recommendation={rec(null)} />)

    expect(within(citations()).queryByRole('link', { name: /operator's pdf/i })).not.toBeInTheDocument()
    expect(citations().textContent).not.toContain(HASH.slice(0, 12))
    await userEvent.setup().click(within(citations()).getByRole('button', { name: 'Open the stored PDF, page 7' }))

    expect(apiFetch).toHaveBeenCalledWith(`/api/catalogue/documents/${HASH}`)
    await vi.waitFor(() => expect(tab.location.href).toBe(`${BLOB_URL}#page=7`))
    expect(tab.opener).toBeNull()
  })
})
