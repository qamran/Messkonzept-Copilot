import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-288, review round 1 (R1, the coordinator's ruling on PR #386): each history entry can be
// opened to show that earlier body read-only, in the same view the card uses for the current
// body (not JSON), with its approver, approval time, reviser and revision time.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const TITLE = 'Überschusseinspeisung mit Erzeugungsmessung'

function body(code: string, meter: string) {
  return {
    operator: 'stromnetz-berlin',
    number: '3',
    title: TITLE,
    applications: ['PV-Anlagen'],
    meters: [{ label: meter, purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
    components: [{ kind: 'G', attached_to: meter }],
    formulas: [],
    lbs: [{ code, condition: null, provenance: 'stated', rationale: null }],
    footnotes: [],
    source: { document: DOC, page: 3 },
  }
}

const OLD_CODE = '9991111111111'
const NEW_CODE = '9992000000133'

const RECORD = {
  record_id: 11,
  document_hash: DOC,
  concept_key: '3',
  body: body(NEW_CODE, 'Z1'),
  body_hash: 'c'.repeat(64),
  approved_by: 'user_admin_1',
  approved_at: '2026-12-02T10:00:00Z',
  history: [
    {
      body: body(OLD_CODE, 'Z7'),
      body_hash: 'd'.repeat(64),
      approved_by: 'user_first_approver',
      approved_at: '2026-12-01T09:00:00Z',
      revised_by: 'user_admin_1',
      revised_at: '2026-12-02T10:00:00Z',
    },
    {
      body: 'a broken stored body',
      body_hash: 'e'.repeat(64),
      approved_by: 'user_importer',
      approved_at: '2026-11-20T09:00:00Z',
      revised_by: 'user_admin_1',
      revised_at: '2026-12-01T09:00:00Z',
    },
  ],
}

const CATALOGUE = {
  operators: [
    {
      operator_id: 'stromnetz-berlin',
      concepts: [{ record_id: 11, concept_key: '3', number: '3', title: TITLE, document: DOC, page: 3, lbs: [] }],
    },
  ],
  invalid: [],
}

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') return Response.json(CATALOGUE)
    if (path === '/api/catalogue/11') return Response.json(RECORD)
    return new Response(null, { status: 404 })
  })
}

async function openHistory() {
  render(<ReviewPage />)
  await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
  const card = await screen.findByRole('article')
  await within(card).findAllByText(TITLE)
  return { card, history: within(card).getByRole('list', { name: /history/i }) }
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('An earlier body in the history (MKC-288, R1)', () => {
  it('opens read-only in the card view, with its approval and revision', async () => {
    serve()
    const { card, history } = await openHistory()
    // The current body is shown in the card's read-only view; the earlier body is closed.
    expect(within(card).getAllByText(NEW_CODE)).not.toHaveLength(0)
    expect(within(card).queryByText(OLD_CODE)).not.toBeInTheDocument()

    const [first] = within(history).getAllByRole('button', { name: /show (this|the earlier) body/i })
    expect(first).toHaveAttribute('aria-expanded', 'false')
    await userEvent.click(first)
    expect(first).toHaveAttribute('aria-expanded', 'true')

    const shown = within(history).getByRole('region', { name: /earlier body/i })
    expect(shown).toHaveTextContent(OLD_CODE)
    expect(shown).toHaveTextContent('Z7')
    expect(shown).not.toHaveTextContent(NEW_CODE)
    expect(shown.textContent).not.toContain('{"') // a record view, never JSON
    expect(within(shown).queryByRole('textbox')).not.toBeInTheDocument() // read-only
    const entry = first.closest('li') as HTMLElement
    expect(entry).toHaveTextContent(/approved by another reviewer on/i)
    expect(entry).toHaveTextContent(/revised by another reviewer on/i)
    expect(entry.textContent).not.toContain('user_first_approver')

    await userEvent.click(first)
    expect(within(history).queryByRole('region', { name: /earlier body/i })).not.toBeInTheDocument()
  })

  it('shows an earlier body that is not a valid record without failing', async () => {
    serve()
    const { history } = await openHistory()
    const buttons = within(history).getAllByRole('button', { name: /show (this|the earlier) body/i })
    await userEvent.click(buttons[1])
    const shown = within(history).getByRole('region', { name: /earlier body/i })
    expect(shown).toHaveTextContent(/not a valid record/i)
  })
})

describe('One record that fails to load (MKC-288, review N3)', () => {
  it('shows the error in place of that record and keeps the list', async () => {
    const other = { record_id: 12, concept_key: '4.4', number: '4.4', title: 'Verbrauchskaskade', document: DOC, page: 4, lbs: [] }
    vi.mocked(apiFetch).mockImplementation(async (path: string) => {
      if (path === '/api/review/queue') return Response.json([])
      if (path === '/api/catalogue') {
        return Response.json({ ...CATALOGUE, operators: [{ ...CATALOGUE.operators[0], concepts: [...CATALOGUE.operators[0].concepts, other] }] })
      }
      if (path === '/api/catalogue/11') return Response.json({ detail: 'record 11 is not readable' }, { status: 409 })
      if (path === '/api/catalogue/12') return Response.json({ ...RECORD, record_id: 12, concept_key: '4.4', body: { ...RECORD.body, title: 'Verbrauchskaskade' }, history: [] })
      return new Response(null, { status: 404 })
    })
    render(<ReviewPage />)
    await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))

    const nav = await screen.findByRole('navigation', { name: /records/i })
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    await userEvent.click(nav.querySelector('[data-key="12"]') as HTMLElement)
    expect(await screen.findByRole('article')).toHaveTextContent('Verbrauchskaskade')
  })
})
