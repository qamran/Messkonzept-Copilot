import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { CurrentUser } from '@/lib/currentUser'

import { ReviewPage } from './ReviewPage'

// MKC-288 mutation pass (test agent): the gaps the first run of the hand mutants left open in
// "Catalogue records" (`RecordsPanel`). Each test is green on the development agent's code and
// red against the named mutant (`handoff/lane-a.md`, section "Mutation pass (MKC-288)").

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const ME = 'user_admin_1'
const DOC = 'a'.repeat(64)
const HASH = 'c'.repeat(64)
const TITLE = 'Überschusseinspeisung mit Erzeugungsmessung'
const OLD_TITLE = 'Überschusseinspeisung (first approval)'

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

// Two stamps on different days, so a swap shows in the text.
const APPROVED_AT = '2026-11-20T09:00:00Z'
const REVISED_AT = '2026-12-02T10:00:00Z'
const EARLIER = {
  body: body(OLD_TITLE),
  body_hash: 'd'.repeat(64),
  approved_by: 'user_first_approver',
  approved_at: APPROVED_AT,
  revised_by: ME,
  revised_at: REVISED_AT,
}
const RECORD = {
  record_id: 11,
  document_hash: DOC,
  concept_key: '3',
  body: body(TITLE),
  body_hash: HASH,
  approved_by: ME,
  approved_at: REVISED_AT,
  history: [EARLIER],
}
const OTHER = { ...RECORD, record_id: 12, concept_key: '4.4', body: body('Verbrauchskaskade', '4.4'), history: [] }

function listed(record: typeof RECORD) {
  const { record_id, concept_key, body: b } = record
  return { record_id, concept_key, number: b.number, title: b.title, document: DOC, page: 3, lbs: [] }
}

type Answer = (init?: RequestInit) => Response
const ok: Answer = () => Response.json({ ...RECORD, body_hash: 'f'.repeat(64) })

function serve({ revision = ok, records = [RECORD, OTHER], detail12 }: { revision?: Answer; records?: (typeof RECORD)[]; detail12?: () => Response } = {}) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') {
      return Response.json({ operators: records.length ? [{ operator_id: 'stromnetz-berlin', concepts: records.map(listed) }] : [], invalid: [] })
    }
    if (path === '/api/catalogue/11') return Response.json(RECORD)
    if (path === '/api/catalogue/12') return detail12 ? detail12() : Response.json(OTHER)
    if (path === '/api/catalogue/11/revision') return revision(init)
    return new Response(null, { status: 404 })
  })
}

const calls = (path: string) => vi.mocked(apiFetch).mock.calls.filter(([p]) => String(p) === path)
const nav = () => screen.getByRole('navigation', { name: /records/i })
const pick = (id: string) => userEvent.click(nav().querySelector(`[data-key="${id}"]`) as HTMLElement)
const save = (card: HTMLElement) => userEvent.click(within(card).getByRole('button', { name: /save revision/i }))

function stamp(value: string) {
  return new Date(value).toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' })
}

async function openRecords(wait: RegExp | string = TITLE) {
  render(
    <CurrentUser.Provider value={{ id: ME, name: 'Qamran' }}>
      <ReviewPage />
    </CurrentUser.Provider>,
  )
  await screen.findByText(/no drafts wait/i)
  await userEvent.click(screen.getByRole('button', { name: /catalogue records/i }))
  await screen.findAllByText(wait)
}

async function openRevise() {
  await openRecords()
  const card = screen.getByRole('article')
  await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
  return card
}

beforeEach(() => {
  window.history.replaceState(null, '', '/')
  URL.createObjectURL = vi.fn(() => 'blob:region')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
  window.history.replaceState(null, '', '/')
})

describe('Catalogue records, the mutation pass (MKC-288)', () => {
  it('names who approved and who revised an earlier body, each with its own time (F13, F14, F14b)', async () => {
    serve()
    await openRecords()
    const [earlier] = within(screen.getByRole('list', { name: /history/i })).getAllByRole('listitem')
    expect(earlier).toHaveTextContent(`Approved by another reviewer on ${stamp(APPROVED_AT)}`)
    expect(earlier).toHaveTextContent(`revised by you on ${stamp(REVISED_AT)}`)
  })

  it('shows the record’s own approval in its header (F38)', async () => {
    serve()
    await openRecords()
    const header = screen.getByRole('article').querySelector('header')
    expect(header).toHaveTextContent(`Approved by you on ${stamp(REVISED_AT)}`)
  })

  it('closes the form after a saved revision (F10) and on Cancel (F28)', async () => {
    serve()
    let card = await openRevise()
    await save(card)
    expect(await within(card).findByText(/revised/i, { selector: '[role="status"]' })).toBeInTheDocument()
    expect(within(card).queryByRole('button', { name: /save revision/i })).not.toBeInTheDocument()

    cleanup()
    window.history.replaceState(null, '', '/')
    card = await openRevise()
    await userEvent.click(within(card).getByRole('button', { name: /^cancel$/i }))
    expect(within(card).queryByLabelText(/^title$/i)).not.toBeInTheDocument()
    expect(within(card).getByRole('button', { name: /^revise$/i })).toBeInTheDocument()
  })

  it('shows the finding’s code, and clears the findings on the next save (F31, F36)', async () => {
    let refuse = true
    serve({
      revision: (init) =>
        refuse
          ? Response.json({ detail: { message: 'refused', errors: [{ code: 'lbs_not_printed', message: 'code 9992000000042 is not printed' }] } }, { status: 422 })
          : ok(init),
    })
    const card = await openRevise()
    await save(card)
    expect(await within(card).findByText('lbs_not_printed')).toBeInTheDocument()
    refuse = false
    await save(card)
    await vi.waitFor(() => expect(within(card).queryByText(/9992000000042 is not printed/)).not.toBeInTheDocument())
  })

  it('never carries an open form over to another record (F34)', async () => {
    serve()
    await openRecords()
    await pick('12') // both records loaded, so the switch below swaps the card at once
    await screen.findAllByText('Verbrauchskaskade')
    await pick('11')
    const card = screen.getByRole('article')
    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
    expect(within(card).getByLabelText(/^title$/i)).toBeInTheDocument()
    await pick('12')
    expect(await screen.findAllByText('Verbrauchskaskade')).not.toHaveLength(0)
    const shown = screen.getByRole('article')
    expect(within(shown).queryByLabelText(/^title$/i)).not.toBeInTheDocument()
    expect(within(shown).queryByRole('button', { name: /save revision/i })).not.toBeInTheDocument()
  })

  it('keeps the mode and the record in the URL and opens them after a reload (F23, F24)', async () => {
    serve()
    await openRecords()
    await pick('12')
    const params = new URLSearchParams(window.location.search)
    expect(params.get('mode')).toBe('records')
    expect(params.get('key')).toBe('12')

    cleanup()
    render(<ReviewPage />)
    expect(await screen.findAllByText('Verbrauchskaskade')).not.toHaveLength(0)
    expect(within(screen.getByRole('article')).getByRole('heading', { level: 2 })).toHaveTextContent('Verbrauchskaskade')
  })

  it('reads a record once, also when the user comes back to it (F29)', async () => {
    serve()
    await openRecords()
    await pick('12')
    await screen.findAllByText('Verbrauchskaskade')
    await pick('11')
    await pick('12')
    expect(calls('/api/catalogue/11')).toHaveLength(1)
    expect(calls('/api/catalogue/12')).toHaveLength(1)
  })

  it('says when a record could not be read (F37)', async () => {
    serve({ detail12: () => Response.json({ detail: { message: 'invalid stored body' } }, { status: 409 }) })
    await openRecords()
    await pick('12')
    expect(await screen.findByText(/status 409/i)).toBeInTheDocument()
  })

  it('says when there is no committed record yet (F40)', async () => {
    serve({ records: [] })
    await openRecords(/no committed records yet/i)
  })
})
