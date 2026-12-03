import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-288, red tests (test agent): revise a committed catalogue record in /review.
//
// Pinned page behaviour (backend shapes in backend/tests/catalogue/revise.py):
// - a mode button "Catalogue records" on the review page (heading "Catalogue records"); the
//   records load only when the mode opens: GET /api/catalogue (the list, as the catalogue page
//   reads it), then GET /api/catalogue/{record_id} for the selected record;
// - one record at a time beside the list (`MasterDetail`, a navigation named "... records",
//   `data-key` = the record id);
// - the record is shown read-only with a "Revise" button; "Revise" opens `LabelForm` filled
//   with the record's body (a form, not JSON);
// - "Save revision" checks the form, then sends POST /api/catalogue/{record_id}/revision
//   `{body}` with `If-Match: "<body_hash>"`; a 200 answers the detail shape, and the page shows
//   a status "Revised" and the new history; a 412 says the record changed elsewhere (reload);
//   a 422 shows at its field (`loc` ['body', 'body', ...]) or names the `validate_draft` finding;
// - a list named "History" shows the earlier bodies, one item each, with the title, who and
//   when approved it, and when it was revised.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const HASH = 'c'.repeat(64)
const TITLE = 'Überschusseinspeisung mit Erzeugungsmessung'
const OLD_TITLE = 'Überschusseinspeisung (first approval)'
const QUEUE_TITLE = 'A draft waiting in the queue'

function body(title: string, number = '3') {
  return {
    operator: 'stromnetz-berlin',
    number,
    title,
    applications: ['PV-Anlagen'],
    meters: [
      { label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] },
      { label: 'Z2', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
    ],
    components: [{ kind: 'G', attached_to: 'Z2' }],
    formulas: [],
    lbs: [{ code: '9992000000133', condition: null, provenance: 'stated', rationale: 'printed' }],
    footnotes: [],
    source: { document: DOC, page: 3 },
  }
}

const EARLIER = {
  body: body(OLD_TITLE),
  body_hash: 'd'.repeat(64),
  approved_by: 'user_first_approver',
  approved_at: '2026-12-01T09:00:00Z',
  revised_by: 'user_admin_1',
  revised_at: '2026-12-02T10:00:00Z',
}

const RECORD = {
  record_id: 11,
  document_hash: DOC,
  concept_key: '3',
  body: body(TITLE),
  body_hash: HASH,
  approved_by: 'user_admin_1',
  approved_at: '2026-12-02T10:00:00Z',
  history: [EARLIER],
}

const OTHER = {
  ...RECORD,
  record_id: 12,
  concept_key: '4.4',
  body: body('Verbrauchskaskade', '4.4'),
  body_hash: 'e'.repeat(64),
  history: [],
}

function listed(record: typeof RECORD) {
  const { record_id, concept_key, body: b } = record
  return { record_id, concept_key, number: b.number, title: b.title, document: DOC, page: 3, lbs: [] }
}

const CATALOGUE = { operators: [{ operator_id: 'stromnetz-berlin', concepts: [listed(RECORD), listed(OTHER)] }], invalid: [] }

type Answer = (init?: RequestInit) => Response

function serve(revision: Answer = (init) => Response.json(revised(init))) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/review/queue') {
      return Response.json([
        { draft_id: 7, item_id: 3, concept_key: '9', document_hash: DOC, priority: null, flagged: null, body: body(QUEUE_TITLE, '9') },
      ])
    }
    if (path === '/api/catalogue') return Response.json(CATALOGUE)
    if (path === '/api/catalogue/11') return Response.json(RECORD)
    if (path === '/api/catalogue/12') return Response.json(OTHER)
    if (path === '/api/catalogue/11/revision') return revision(init)
    return new Response(null, { status: 404 })
  })
}

/** The record as the API answers after the revision: the sent body, the old one in the history. */
function revised(init?: RequestInit) {
  const sent = JSON.parse(String(init?.body)) as { body: ReturnType<typeof body> }
  const before = { body: RECORD.body, body_hash: HASH, approved_by: RECORD.approved_by, approved_at: RECORD.approved_at,
    revised_by: 'user_admin_1', revised_at: '2026-12-03T08:00:00Z' }
  return { ...RECORD, body: sent.body, body_hash: 'f'.repeat(64), approved_at: '2026-12-03T08:00:00Z',
    history: [before, EARLIER] }
}

const calls = (match: (path: string) => boolean) =>
  vi.mocked(apiFetch).mock.calls.filter(([path]) => match(String(path)))
const revisions = () => calls((p) => p === '/api/catalogue/11/revision')

async function openRecords() {
  render(<ReviewPage />)
  await screen.findAllByText(QUEUE_TITLE)
  await userEvent.click(screen.getByRole('button', { name: /catalogue records/i }))
  await screen.findAllByText(TITLE)
  return screen.getByRole('article')
}

async function openRevise() {
  const card = await openRecords()
  await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
  return card
}

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => 'blob:region')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('Revise a catalogue record (MKC-288)', () => {
  it('loads the records only when the mode opens, one at a time beside the list', async () => {
    serve()
    render(<ReviewPage />)
    await screen.findAllByText(QUEUE_TITLE)
    expect(calls((p) => p.startsWith('/api/catalogue'))).toHaveLength(0)

    await userEvent.click(screen.getByRole('button', { name: /catalogue records/i }))
    await screen.findAllByText(TITLE)

    expect(screen.getByRole('heading', { level: 1, name: /catalogue records/i })).toBeInTheDocument()
    expect(calls((p) => p === '/api/catalogue')).toHaveLength(1)
    expect(calls((p) => p === '/api/catalogue/11')).toHaveLength(1)
    const nav = screen.getByRole('navigation', { name: /records/i })
    const keys = [...nav.querySelectorAll('[data-key]')].map((n) => n.getAttribute('data-key'))
    expect(keys).toEqual(['11', '12'])
    await userEvent.click(nav.querySelector('[data-key="12"]') as HTMLElement)
    expect(await screen.findAllByText('Verbrauchskaskade')).not.toHaveLength(0)
    expect(calls((p) => p === '/api/catalogue/12')).toHaveLength(1)
  })

  it('shows the record read-only until "Revise" opens the label form filled with it', async () => {
    serve()
    const card = await openRecords()
    expect(within(card).queryByLabelText(/^title$/i)).not.toBeInTheDocument()
    expect(within(card).queryByRole('button', { name: /save revision/i })).not.toBeInTheDocument()

    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))

    expect((within(card).getByLabelText(/^title$/i) as HTMLTextAreaElement).value).toBe(TITLE)
    expect((within(card).getByLabelText(/meter 2 upstream/i) as HTMLSelectElement).value).toBe('Z1')
    expect((within(card).getByLabelText(/component 1 kind/i) as HTMLSelectElement).value).toBe('G')
    expect(within(card).queryByRole('textbox', { name: /json/i })).not.toBeInTheDocument()
  })

  it('sends the form as the revision with If-Match, then shows it and the new history', async () => {
    serve()
    const card = await openRevise()
    const title = within(card).getByLabelText(/^title$/i)
    await userEvent.clear(title)
    await userEvent.type(title, 'Überschusseinspeisung, korrigiert')
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))

    await vi.waitFor(() => expect(revisions()).toHaveLength(1))
    const [, init] = revisions()[0]
    expect(init?.method).toBe('POST')
    expect(new Headers(init?.headers).get('If-Match')).toBe(`"${HASH}"`)
    expect(JSON.parse(String(init?.body))).toEqual({ body: { ...body(TITLE), title: 'Überschusseinspeisung, korrigiert' } })
    expect(await within(card).findByText(/revised/i, { selector: '[role="status"]' })).toBeInTheDocument()
    const history = within(card).getByRole('list', { name: /history/i })
    expect(within(history).getAllByRole('listitem')).toHaveLength(2)
    expect(history).toHaveTextContent(TITLE)
  })

  it('checks the form before sending', async () => {
    serve()
    const card = await openRevise()
    await userEvent.clear(within(card).getByLabelText(/^title$/i))
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))
    expect(revisions()).toHaveLength(0)
    expect(within(card).getByLabelText(/^title$/i)).toHaveAttribute('aria-invalid', 'true')
  })

  it('shows the earlier bodies and their approvals as a history list', async () => {
    serve()
    const card = await openRecords()
    const history = within(card).getByRole('list', { name: /history/i })
    const [earlier] = within(history).getAllByRole('listitem')
    expect(within(history).getAllByRole('listitem')).toHaveLength(1)
    expect(earlier).toHaveTextContent(OLD_TITLE)
    expect(earlier).toHaveTextContent(/approved/i)
    expect(earlier).toHaveTextContent(/revised/i)
    expect(earlier.textContent).not.toContain('user_first_approver') // never a raw Clerk id
  })

  it('shows a 422 at its field', async () => {
    serve(() => Response.json({ detail: [{ loc: ['body', 'body', 'title'], msg: 'title refused' }] }, { status: 422 }))
    const card = await openRevise()
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))
    expect(await within(card).findByText('title refused')).toBeInTheDocument()
    expect(within(card).getByLabelText(/^title$/i)).toHaveAccessibleDescription('title refused')
  })

  it('names a validate_draft finding that refused the revision', async () => {
    serve(() =>
      Response.json(
        { detail: { message: 'the revision has validation errors', errors: [{ code: 'lbs_not_printed', message: 'code 9992000000042 is not printed' }] } },
        { status: 422 },
      ),
    )
    const card = await openRevise()
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))
    expect(await within(card).findByText(/9992000000042 is not printed/)).toBeInTheDocument()
  })

  it('says a 412 means the record changed elsewhere', async () => {
    serve(() => Response.json({ detail: 'the record changed since it was read' }, { status: 412 }))
    const card = await openRevise()
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))
    expect(await within(card).findByText(/changed .*reload/i)).toBeInTheDocument()
  })

  it('never sends a queue decision or a gold call', async () => {
    serve()
    const card = await openRevise()
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))
    await vi.waitFor(() => expect(revisions()).toHaveLength(1))
    const paths = vi.mocked(apiFetch).mock.calls.map(([p]) => String(p))
    expect(paths.filter((p) => p.endsWith('/decision') || p.startsWith('/api/review/gold'))).toEqual([])
  })
})
