import { render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { EvalSetsPage } from '@/pages/EvalSetsPage'

// MKC-616 (the user, 09.12.2026: "/eval/sets: why does this contain nothing"): the page says
// what it is for and what is in each set (`GET /api/eval/sets`: items, derived, drafted,
// answered, open), and with nothing open it says why. A summary that can't load leaves the
// form as it was.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const SETS = [
  { set: 'scope', items: 24, derived: 24, drafted: 0, answered: 0, open: 0 },
  { set: 'stated', items: 36, derived: 36, drafted: 0, answered: 0, open: 0 },
  { set: 'injection', items: 24, derived: 24, drafted: 0, answered: 0, open: 0 },
  { set: 'triage', items: 24, derived: 20, drafted: 4, answered: 1, open: 0 },
]

function serve(sets: Response) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/eval/disagreements') return Response.json([])
    if (path === '/api/eval/sets') return sets
    return new Response(null, { status: 404 })
  })
}

afterEach(() => vi.resetAllMocks())

describe('EvalSetsPage: what is in the sets (MKC-616)', () => {
  it('says what the page is for', async () => {
    serve(Response.json(SETS))
    render(<EvalSetsPage />)
    expect(await screen.findByText(/E8/)).toBeInTheDocument()
    expect(screen.getByText(/only the items whose model-drafted label and an independent cross-check disagree/i)).toBeInTheDocument()
  })

  it('lists each set with its items, derived, drafted, answered and open counts', async () => {
    serve(Response.json(SETS))
    render(<EvalSetsPage />)
    const table = await screen.findByRole('table', { name: 'Eval sets' })
    const row = within(table).getByRole('row', { name: /triage/ })
    expect(within(row).getAllByRole('cell').map((c) => c.textContent)).toEqual(['triage', '24', '20', '4', '1', '0'])
    expect(within(table).getAllByRole('row')).toHaveLength(1 + 4 + 1)
    expect(within(table).getByRole('row', { name: /total/i })).toHaveTextContent(/108/)
  })

  it('says why there is nothing to answer', async () => {
    serve(Response.json(SETS))
    render(<EvalSetsPage />)
    expect(await screen.findByText(/nothing needs your check/i)).toBeInTheDocument()
    expect(screen.getByText(/104 of 108 labels follow from how their text was built/i)).toBeInTheDocument()
  })

  it('keeps the form when the summary cannot load', async () => {
    serve(Response.json({ detail: 'boom' }, { status: 500 }))
    render(<EvalSetsPage />)
    expect(await screen.findByText(/nothing needs your check/i)).toBeInTheDocument()
    expect(screen.queryByRole('table', { name: 'Eval sets' })).not.toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})

// The user (09.12.2026): "can i see the details of the eval sets page? is this just a stats
// page?". A set's name opens its items (`GET /api/eval/sets/{set}/items`): each item's text,
// label (yes/no or the word), split and origin, and the question the model is asked.
describe('EvalSetsPage: reading a set (MKC-616)', () => {
  const ITEMS = [
    { id: 'st-dev-01', split: 'dev', text: 'Einfamilienhaus mit PV-Anlage, 9,8 kWp.', label: true, fact: 'pv.kwp', origin: 'derived', check: null, verified: null, question: 'Does the text state the PV size?' },
    { id: 'st-dev-02', split: 'dev', text: 'Wohnung ohne Erzeugung.', label: false, fact: 'pv.kwp', origin: 'derived', check: null, verified: null, question: 'Does the text state the PV size?' },
  ]

  it("opens a set's items with text, label, split, origin and the question", async () => {
    vi.mocked(apiFetch).mockImplementation(async (path: string) => {
      if (path === '/api/eval/disagreements') return Response.json([])
      if (path === '/api/eval/sets') return Response.json(SETS)
      if (path === '/api/eval/sets/stated/items') return Response.json(ITEMS)
      return new Response(null, { status: 404 })
    })
    const { default: userEvent } = await import('@testing-library/user-event')
    render(<EvalSetsPage />)
    const open = await screen.findByRole('button', { name: 'stated' })
    expect(open).toHaveAttribute('aria-expanded', 'false')
    await userEvent.click(open)
    expect(open).toHaveAttribute('aria-expanded', 'true')
    const items = await screen.findByRole('table', { name: 'Items of stated' })
    const row = within(items).getByRole('row', { name: /st-dev-01/ })
    expect(row).toHaveTextContent('Einfamilienhaus mit PV-Anlage, 9,8 kWp.')
    expect(row).toHaveTextContent('yes')
    expect(row).toHaveTextContent('dev')
    expect(row).toHaveTextContent('derived')
    expect(within(items).getByRole('row', { name: /st-dev-02/ })).toHaveTextContent('no')
    expect(screen.getAllByText('Does the text state the PV size?').length).toBeGreaterThan(0)
    await userEvent.click(open)
    expect(screen.queryByRole('table', { name: 'Items of stated' })).not.toBeInTheDocument()
  })
})
