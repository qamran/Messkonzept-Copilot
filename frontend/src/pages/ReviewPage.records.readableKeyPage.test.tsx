import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-488 PR #509 review round 1 F1 (coordinator ruling B11; development agent's red test): an
// invalid imported record whose key can be read but whose stored page is wrong (99, not in the
// document; 1 or 2, not the concept's page) is revised in the page: every invalid record's
// revise form offers the key fields, filled from the stored key, so the page can be set to 3.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const HASH = 'e'.repeat(64)

function stored(page: number) {
  return {
    operator: 'stromnetz-berlin',
    number: '3',
    title: 'Readable key, wrong page',
    applications: ['PV-Anlagen'],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
    components: [],
    formulas: [],
    lbs: [],
    footnotes: [],
    source: { document: DOC, page },
    legacy_note: 'imported before MKC-30',
  }
}

function serve(body: unknown) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') return Response.json({ operators: [], invalid: [{ record_id: 21, concept_key: '3', document: DOC }] })
    if (path === '/api/catalogue/21') {
      return Response.json({ detail: { message: 'invalid stored body', record_id: 21, body_hash: HASH, body } }, { status: 409 })
    }
    if (path === '/api/catalogue/21/revision') {
      const sent = JSON.parse(String(init?.body)) as { body: Record<string, unknown> }
      return Response.json({
        record_id: 21, document_hash: DOC, concept_key: '3', body: sent.body, body_hash: 'f'.repeat(64),
        approved_by: 'user_admin_1', approved_at: '2026-12-06T10:00:00Z', history: [],
      })
    }
    return new Response(null, { status: 404 })
  })
}

const revisions = () => vi.mocked(apiFetch).mock.calls.filter(([path]) => path === '/api/catalogue/21/revision')

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('an invalid record with a readable key and a wrong stored page (MKC-488 F1, ruling B11)', () => {
  it.each([99, 1, 2])('stored page %i is set to 3 in the page and sent', async (page) => {
    serve(stored(page))
    render(<ReviewPage />)
    await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
    const card = await screen.findByRole('article')
    await within(card).findByText(/not a valid record/i)
    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))

    expect(within(card).getByRole('textbox', { name: /^operator$/i })).toHaveValue('stromnetz-berlin')
    expect(within(card).getByRole('textbox', { name: /^concept number$/i })).toHaveValue('3')
    expect(within(card).getByRole('textbox', { name: /^source document$/i })).toHaveValue(DOC)
    const pageField = within(card).getByRole('textbox', { name: /^source page$/i })
    expect(pageField).toHaveValue(String(page))
    await userEvent.clear(pageField)
    await userEvent.type(pageField, '3')
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))

    await vi.waitFor(() => expect(revisions()).toHaveLength(1))
    const sent = (JSON.parse(String(revisions()[0][1]?.body)) as { body: Record<string, unknown> }).body
    expect(sent).toMatchObject({ operator: 'stromnetz-berlin', number: '3', source: { document: DOC, page: 3 } })
  })
})
