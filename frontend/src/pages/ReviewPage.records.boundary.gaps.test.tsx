import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-393 mutation pass, gap test (test agent): the error boundary around the current body is
// per body, so after a revision saves a new body (a new `body_hash`) the card shows that body
// again; the boundary does not keep the old body's error. Trigger as in
// `ReviewPage.records.boundary.test.tsx`: the mocked `LbsCodes` throws for the rationale "BOOM".

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
vi.mock('@/components/review/EntryCard', async (importOriginal) => {
  const real = await importOriginal<typeof import('@/components/review/EntryCard')>()
  return {
    ...real,
    LbsCodes: (props: Parameters<typeof real.LbsCodes>[0]) => {
      if (props.codes.some((entry) => entry.rationale === 'BOOM')) throw new Error('a render failure')
      return <real.LbsCodes {...props} />
    },
  }
})

const DOC = 'a'.repeat(64)
const TITLE = 'Überschusseinspeisung mit Erzeugungsmessung'
const FINE = '9992000000133'

function body(rationale: string) {
  return {
    operator: 'stromnetz-berlin',
    number: '3',
    title: TITLE,
    applications: ['PV-Anlagen'],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
    components: [],
    formulas: [],
    lbs: [{ code: FINE, condition: null, provenance: 'stated', rationale }],
    footnotes: [],
    source: { document: DOC, page: 3 },
  }
}

function record(rationale: string, hash: string) {
  return {
    record_id: 11,
    document_hash: DOC,
    concept_key: '3',
    body: body(rationale),
    body_hash: hash,
    approved_by: 'user_admin_1',
    approved_at: '2026-12-02T10:00:00Z',
    history: [],
  }
}

function serve() {
  const catalogue = {
    operators: [{ operator_id: 'stromnetz-berlin', concepts: [{ record_id: 11, concept_key: '3', number: '3', title: TITLE, document: DOC, page: 3, lbs: [] }] }],
    invalid: [],
  }
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') return Response.json(catalogue)
    if (path === '/api/catalogue/11') return Response.json(record('BOOM', 'c'.repeat(64)))
    if (path === '/api/catalogue/11/revision') return Response.json(record('printed', 'd'.repeat(64)))
    return new Response(null, { status: 404 })
  })
}

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

describe('the record body boundary after a revision (MKC-393 item 4, mutation gap)', () => {
  it('shows the revised body, not the old body\'s error', async () => {
    serve()
    render(<ReviewPage />)
    await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
    const card = await screen.findByRole('article')
    expect(await within(card).findByRole('alert')).toHaveTextContent(/could not be shown/i)

    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))

    const revised = await screen.findByRole('article')
    expect(await within(revised).findByText(/revised/i, { selector: '[role="status"]' })).toBeInTheDocument()
    expect(within(revised).getAllByText(FINE)).not.toHaveLength(0)
    expect(within(revised).queryByRole('alert')).toBeNull()
  })
})
