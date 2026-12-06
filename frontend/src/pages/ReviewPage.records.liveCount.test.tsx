import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-488 item 3 (lane brief ruling B3; PR #480 round 1 note 4, MKC-393 follow-up 3), red tests
// (test agent): the progress line of "Catalogue records" ("1 committed record, 2 invalid")
// follows a revision made in the page, without a reload: a revised invalid record counts as a
// committed record and no longer as invalid. A refused revision changes no count.
//
// The invalid records here have a readable key (an extra field the schema forbids), so they are
// revisable before MKC-488 (MKC-393 item 5); only the count is under test.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)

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

const VALID = {
  record_id: 11,
  document_hash: DOC,
  concept_key: '3',
  body: body('Valid record', '3'),
  body_hash: 'c'.repeat(64),
  approved_by: 'user_admin_1',
  approved_at: '2026-12-02T10:00:00Z',
  history: [],
}
const LISTED_VALID = { record_id: 11, concept_key: '3', number: '3', title: 'Valid record', document: DOC, page: 3, lbs: [] }

const stored = (id: number) => ({ ...body(`Broken ${id}`, `7.${id}`), legacy_note: 'imported before MKC-30' })
const hashOf = (id: number) => String(id % 10).repeat(64)

function serve(invalidIds: number[], revision: 'ok' | 'refused' = 'ok') {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') {
      return Response.json({
        operators: [{ operator_id: 'stromnetz-berlin', concepts: [LISTED_VALID] }],
        invalid: invalidIds.map((id) => ({ record_id: id, concept_key: `7.${id}`, document: DOC })),
      })
    }
    if (path === '/api/catalogue/11') return Response.json(VALID)
    const match = /^\/api\/catalogue\/(\d+)(\/revision)?$/.exec(path)
    if (match && invalidIds.includes(Number(match[1]))) {
      const id = Number(match[1])
      if (!match[2]) {
        return Response.json({ detail: { message: 'invalid stored body', record_id: id, body_hash: hashOf(id), body: stored(id) } }, { status: 409 })
      }
      if (revision === 'refused') {
        return Response.json(
          { detail: { message: 'validate_draft finds errors in the revision; correct the body', errors: [{ code: 'label_missing', message: 'Z1 is not printed' }] } },
          { status: 422 },
        )
      }
      const sent = JSON.parse(String(init?.body)) as { body: Record<string, unknown> }
      return Response.json({
        record_id: id,
        document_hash: DOC,
        concept_key: `7.${id}`,
        body: sent.body,
        body_hash: 'f'.repeat(64),
        approved_by: 'user_admin_1',
        approved_at: '2026-12-06T10:00:00Z',
        history: [],
      })
    }
    return new Response(null, { status: 404 })
  })
}

async function openRecords() {
  render(<ReviewPage />)
  await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
  return screen.findByRole('navigation', { name: /records/i })
}

const progress = (nav: HTMLElement) => within(nav).getByText(/committed record/i)

async function revise(nav: HTMLElement, id: number) {
  await userEvent.click(nav.querySelector(`[data-key="${id}"]`) as HTMLElement)
  const card = await screen.findByRole('article')
  await within(card).findByText(/not a valid record/i)
  await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
  await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))
  await vi.waitFor(() =>
    expect(vi.mocked(apiFetch).mock.calls.some(([path]) => path === `/api/catalogue/${id}/revision`)).toBe(true),
  )
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('the progress line follows a revision (MKC-488 item 3)', () => {
  it('drops "invalid" once the only invalid record is revised', async () => {
    serve([21])
    const nav = await openRecords()
    expect(progress(nav)).toHaveTextContent(/^1 committed record, 1 invalid$/)

    await revise(nav, 21)

    await vi.waitFor(() => expect(progress(nav)).toHaveTextContent(/^2 committed records$/))
    expect(progress(nav)).not.toHaveTextContent(/invalid/i)
  })

  it('counts one invalid record less when one of two is revised', async () => {
    serve([21, 22])
    const nav = await openRecords()
    expect(progress(nav)).toHaveTextContent(/^1 committed record, 2 invalid$/)

    await revise(nav, 21)

    await vi.waitFor(() => expect(progress(nav)).toHaveTextContent(/^2 committed records, 1 invalid$/))
    expect(nav.querySelector('[data-key="22"]')).toHaveTextContent(/invalid/i)
  })

  it('keeps the counts when the revision is refused', async () => {
    serve([21], 'refused')
    const nav = await openRecords()

    await revise(nav, 21)

    const card = screen.getByRole('article')
    expect(await within(card).findByText(/label_missing/)).toBeInTheDocument()
    expect(progress(nav)).toHaveTextContent(/^1 committed record, 1 invalid$/)
    expect(nav.querySelector('[data-key="21"]')).toHaveTextContent(/invalid/i)
  })
})
