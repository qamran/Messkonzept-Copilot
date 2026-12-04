import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-393 item 5, red tests (test agent; coordinator ruling 6, PR #386 round 1 note N1):
// records listed in the catalogue's `invalid` appear in "Catalogue records", marked invalid,
// and can be revised there (MKC-288's revise path), not only by script.
//
// Pinned:
// - the list (`data-key` = the record id) holds the valid records and then the invalid ones;
//   an invalid item's text names its concept key and says "invalid". A catalogue with only
//   invalid records lists them (not "No committed records yet").
// - the invalid record's view is an `article` (like a valid record's card);
// - selecting one reads `GET /api/catalogue/{id}`, which answers 409 for an invalid stored
//   body with `detail: {message, record_id, body_hash, body}` (`body`: the stored body as it
//   is; the backend's red test `test_invalid_record_detail_body.py` adds it). The card says
//   "not a valid record", shows the stored JSON behind a toggle (a button named "... JSON"),
//   and offers "Revise": the label form filled from the stored body (`toForm`); "Save
//   revision" sends POST /api/catalogue/{id}/revision with `If-Match: "<the 409's body_hash>"`.
//   After a 200 the card shows the revised record and the list item is no longer invalid.
// - a 409 without a `body_hash` in its detail stays an error in place of the record (MKC-288
//   review N3, `ReviewPage.revise.history.test.tsx`, unchanged).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const TITLE = 'Überschusseinspeisung mit Erzeugungsmessung'
const BAD_TITLE = 'Synthetic record stored before the schema'
const BAD_HASH = 'e'.repeat(64)

function body(title: string, number: string) {
  return {
    operator: 'stromnetz-berlin',
    number,
    title,
    applications: ['PV-Anlagen'],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
    components: [{ kind: 'G', attached_to: 'Z1' }],
    formulas: [],
    lbs: [{ code: '9992000000133', condition: null, provenance: 'stated', rationale: 'printed' }],
    footnotes: [],
    source: { document: DOC, page: 7 },
  }
}

/** Not a `MesskonzeptDraft`: a field the schema forbids. The form drops it. */
const STORED = { ...body(BAD_TITLE, '7.7'), legacy_note: 'imported before MKC-30' }

const VALID = {
  record_id: 11,
  document_hash: DOC,
  concept_key: '3',
  body: body(TITLE, '3'),
  body_hash: 'c'.repeat(64),
  approved_by: 'user_admin_1',
  approved_at: '2026-12-02T10:00:00Z',
  history: [],
}

const LISTED_VALID = { record_id: 11, concept_key: '3', number: '3', title: TITLE, document: DOC, page: 3, lbs: [] }
const INVALID = { record_id: 21, concept_key: '7.7', document: DOC }

const CONFLICT = {
  detail: {
    message: 'catalogue record 21 has an invalid stored body; revise it: POST .../revision with this body_hash in If-Match',
    record_id: 21,
    body_hash: BAD_HASH,
    body: STORED,
  },
}

function serve(operators = [{ operator_id: 'stromnetz-berlin', concepts: [LISTED_VALID] }]) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') return Response.json({ operators, invalid: [INVALID] })
    if (path === '/api/catalogue/11') return Response.json(VALID)
    if (path === '/api/catalogue/21') return Response.json(CONFLICT, { status: 409 })
    if (path === '/api/catalogue/21/revision') {
      const sent = JSON.parse(String(init?.body)) as { body: Record<string, unknown> }
      return Response.json({
        record_id: 21,
        document_hash: DOC,
        concept_key: '7.7',
        body: sent.body,
        body_hash: 'f'.repeat(64),
        approved_by: 'user_admin_1',
        approved_at: '2026-12-04T10:00:00Z',
        history: [
          { body: STORED, body_hash: BAD_HASH, approved_by: 'user_importer', approved_at: '2026-11-20T09:00:00Z',
            revised_by: 'user_admin_1', revised_at: '2026-12-04T10:00:00Z' },
        ],
      })
    }
    return new Response(null, { status: 404 })
  })
}

const revisions = () => vi.mocked(apiFetch).mock.calls.filter(([path]) => path === '/api/catalogue/21/revision')

async function openRecords() {
  render(<ReviewPage />)
  await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
  return screen.findByRole('navigation', { name: /records/i })
}

async function openInvalid() {
  const nav = await openRecords()
  await userEvent.click(nav.querySelector('[data-key="21"]') as HTMLElement)
  const card = await screen.findByRole('article')
  await within(card).findByText(/not a valid record/i)
  return { nav, card }
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('invalid records in "Catalogue records" (MKC-393 item 5)', () => {
  it('lists an invalid record after the valid ones, marked invalid', async () => {
    serve()
    const nav = await openRecords()
    const keys = [...nav.querySelectorAll('[data-key]')].map((n) => n.getAttribute('data-key'))
    expect(keys).toEqual(['11', '21'])
    const item = nav.querySelector('[data-key="21"]') as HTMLElement
    expect(item).toHaveTextContent('7.7')
    expect(item).toHaveTextContent(/invalid/i)
    expect(nav.querySelector('[data-key="11"]')).not.toHaveTextContent(/invalid/i)
  })

  it('lists the invalid records when no record is valid', async () => {
    serve([])
    render(<ReviewPage />)
    await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
    const nav = await screen.findByRole('navigation', { name: /records/i })
    expect(nav.querySelector('[data-key="21"]')).toHaveTextContent(/invalid/i)
    expect(screen.queryByText(/no committed records yet/i)).not.toBeInTheDocument()
  })

  it('names the stored body "not a valid record", with its JSON behind a toggle and "Revise"', async () => {
    serve()
    const { card } = await openInvalid()
    expect(card.querySelector('[role="alert"]')).toBeNull() // a known state, not a load failure
    const toggle = within(card).getByRole('button', { name: /json/i })
    expect(card.textContent).not.toContain('legacy_note')
    await userEvent.click(toggle)
    expect(card.textContent).toContain('legacy_note')
    expect(within(card).getByRole('button', { name: /^revise$/i })).toBeInTheDocument()
  })

  it('revises it from a form filled with the stored body, with the 409\'s hash in If-Match', async () => {
    serve()
    const { nav, card } = await openInvalid()
    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
    expect((within(card).getByLabelText(/^title$/i) as HTMLTextAreaElement).value).toBe(BAD_TITLE)
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))

    await vi.waitFor(() => expect(revisions()).toHaveLength(1))
    const [, init] = revisions()[0]
    expect(init?.method).toBe('POST')
    expect(new Headers(init?.headers).get('If-Match')).toBe(`"${BAD_HASH}"`)
    expect(JSON.parse(String(init?.body))).toEqual({ body: body(BAD_TITLE, '7.7') })

    // The invalid view may be replaced by another card: wait for it to go, then read the card anew.
    await vi.waitFor(() => expect(screen.getByRole('article')).not.toHaveTextContent(/not a valid record/i))
    const revised = screen.getByRole('article')
    expect(await within(revised).findByText(/revised/i, { selector: '[role="status"]' })).toBeInTheDocument()
    expect(nav.querySelector('[data-key="21"]')).not.toHaveTextContent(/invalid/i)
  })
})
