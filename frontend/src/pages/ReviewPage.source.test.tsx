import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

// MKC-617 (the user, 09.12.2026): "i want to be able to open the actual document as well", then:
// our stored copy first, the operator's link beside it. The item header has a button "Open the
// stored PDF, page N" (the exact edition the draft was read from, fetched from
// `/api/review/<draft_id>/document` with the token, opened as a blob URL at `#page=N` in a new
// tab) and, when the entry has a `source_url`, a link "Open the operator's PDF, page N".

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const TITLE = 'Volleinspeisung'
const OPERATOR_URL = 'https://www.stromnetz.berlin/files/synthetic-edition-1.pdf'
const BLOB_URL = 'blob:stored-pdf'

function entry(sourceUrl: string | null) {
  return {
    draft_id: 7,
    item_id: 3,
    concept_key: '1',
    document_hash: 'a'.repeat(64),
    priority: null,
    flagged: null,
    source_url: sourceUrl,
    body: {
      operator: 'stromnetz-berlin',
      number: '1',
      title: TITLE,
      applications: ['PV-Anlagen'],
      meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null }],
      components: [],
      lbs: [{ code: '9992000000034', condition: null, provenance: 'stated', rationale: 'printed' }],
      footnotes: [],
      source: { document: 'a'.repeat(64), page: 8 },
    },
  }
}

function serve(queue: unknown[]) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') return Response.json(queue)
    if (/^\/api\/review\/\d+\/region$/.test(path)) return new Response(new Blob([new Uint8Array([137])]))
    if (path === '/api/review/7/document') {
      return new Response(new Blob(['%PDF-1.4'], { type: 'application/pdf' }))
    }
    if (path === '/api/review/blind') return Response.json([])
    return new Response(null, { status: 404 })
  })
}

async function renderPage() {
  const { ReviewPage } = await import('./ReviewPage')
  render(<ReviewPage />)
  await screen.findByRole('heading', { name: TITLE })
}

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => BLOB_URL)
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

describe('ReviewPage: open the source PDF (MKC-617)', () => {
  it("opens the draft's stored PDF at its page in a new tab", async () => {
    serve([entry(OPERATOR_URL)])
    const tab = { opener: {}, location: { href: '' }, close: vi.fn() }
    vi.stubGlobal('open', vi.fn(() => tab))
    await renderPage()

    await userEvent.click(screen.getByRole('button', { name: 'Open the stored PDF, page 8' }))

    expect(window.open).toHaveBeenCalledWith('', '_blank')
    expect(vi.mocked(apiFetch).mock.calls.some(([path]) => path === '/api/review/7/document')).toBe(true)
    await vi.waitFor(() => expect(tab.location.href).toBe(`${BLOB_URL}#page=8`))
    expect(tab.opener).toBeNull()
  })

  it("links the operator's PDF at the page beside it, in a new tab", async () => {
    serve([entry(OPERATOR_URL)])
    await renderPage()
    const link = screen.getByRole('link', { name: "Open the operator's PDF, page 8" })
    expect(link).toHaveAttribute('href', `${OPERATOR_URL}#page=8`)
    expect(link).toHaveAttribute('target', '_blank')
  })

  it('has no operator link without a source_url, and still the stored PDF', async () => {
    serve([entry(null)])
    await renderPage()
    expect(screen.queryByRole('link', { name: /operator's PDF/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Open the stored PDF, page 8' })).toBeInTheDocument()
  })
})
