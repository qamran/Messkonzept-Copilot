import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-657, red tests (test agent): the "Catalogue records" card links the record's source PDF at
// its page, as the review queue does (MKC-617), with the shared `SourceLink` (not compact):
// - a button "Open the stored PDF, page N" in the card (the record detail has no operator URL);
//   N is the record's `body.source.page`, the document is the detail's `document_hash`;
// - a click fetches GET /api/catalogue/documents/<document_hash> through `apiFetch` and opens the
//   blob URL in a new tab at `#page=N` (opener cleared).
// - a record whose body has no numeric source page shows no link.
// The records API already returns `document_hash`, so no backend change is pinned.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const BLOB_URL = 'blob:http://localhost/synthetic-pdf'

function body(page: number | undefined) {
  return {
    operator: 'stromnetz-berlin',
    number: '3',
    title: 'Valid record',
    applications: ['PV-Anlagen'],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
    components: [{ kind: 'G', attached_to: 'Z1' }],
    formulas: [],
    lbs: [{ code: '9992000000133', condition: null, provenance: 'stated', rationale: 'printed' }],
    footnotes: [],
    source: page === undefined ? { document: DOC } : { document: DOC, page },
  }
}

const record = (page: number | undefined) => ({
  record_id: 11,
  document_hash: DOC,
  concept_key: '3',
  body: body(page),
  body_hash: 'c'.repeat(64),
  approved_by: 'user_admin_1',
  approved_at: '2026-12-02T10:00:00Z',
  history: [],
})

function serve(page: number | undefined, document: () => Response = () => new Response(new Blob(['%PDF-1.4']))) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') {
      return Response.json({
        operators: [
          { operator_id: 'stromnetz-berlin', concepts: [{ record_id: 11, concept_key: '3', number: '3', title: 'Valid record', document: DOC, page: 3, lbs: [] }] },
        ],
        invalid: [],
      })
    }
    if (path === '/api/catalogue/11') return Response.json(record(page))
    if (path.startsWith('/api/catalogue/documents/')) return document()
    return new Response(null, { status: 404 })
  })
}

async function openCard() {
  render(<ReviewPage />)
  await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
  return screen.findByRole('article')
}

let tab: { opener: unknown; location: { href: string }; close: ReturnType<typeof vi.fn> }

beforeEach(() => {
  tab = { opener: {}, location: { href: '' }, close: vi.fn() }
  vi.spyOn(window, 'open').mockImplementation(() => tab as unknown as Window)
  URL.createObjectURL = vi.fn(() => BLOB_URL)
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

describe('the review page record card links its source PDF (MKC-657)', () => {
  it('opens the stored PDF at the record page through the API', async () => {
    serve(7)
    const card = await openCard()

    const button = await within(card).findByRole('button', { name: 'Open the stored PDF, page 7' })
    await userEvent.click(button)

    expect(apiFetch).toHaveBeenCalledWith(`/api/catalogue/documents/${DOC}`)
    expect(tab.opener).toBeNull()
    await vi.waitFor(() => expect(tab.location.href).toBe(`${BLOB_URL}#page=7`))
  })

  it('shows no link when the body has no source page', async () => {
    serve(undefined)
    const card = await openCard()

    await within(card).findByText('Valid record')
    expect(within(card).queryByRole('button', { name: /stored pdf/i })).not.toBeInTheDocument()
  })
})
