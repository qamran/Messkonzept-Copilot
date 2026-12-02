import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { SiteFacts } from '@/lib/advisor'

import { AdvisorPage } from './AdvisorPage'

// MKC-38: gap tests from the test agent's mutation pass on the recommendation card and flow.
// Each test kills a mutant that survived the acceptance tests (named in the test).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const OPERATORS = [{ id: 'musterstadt-netz', label: 'Musterstadt Netz' }]

const FACTS: SiteFacts = {
  operator_id: 'musterstadt-netz',
  pv: { kwp: 9.5, feed_in: 'surplus', generation_metered: true },
  battery: null,
  sve: [],
  extra_households: 0,
  unknown: [],
  out_of_scope: [],
}

const C3 = {
  concept_id: 103,
  record_key: 'musterstadt-netz:3',
  number: '3',
  title: 'PV Überschuss mit Erzeugungszähler',
  lbs: [{ code: '9992000000133', provenance: 'inferred' }],
}

const MATCH = {
  operator_id: 'musterstadt-netz',
  status: 'match',
  concepts: [C3],
  explanation: 'Messkonzept 3 fits the confirmed site facts.',
  citations: [{ record_key: C3.record_key, concept_id: 103, number: '3', document: 'e'.repeat(64), page: 5 }],
  questions: [],
}

const HEADING = 'Messkonzept 3: PV Überschuss mit Erzeugungszähler'

type Answer = () => Response | Promise<Response>

function serve(recommend: Answer, questions: Answer = () => Response.json([])) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/advisor/facts') return Response.json(FACTS)
    if (path === '/api/advisor/questions') return questions()
    if (path === '/api/advisor/recommend') return recommend()
    throw new Error(`unexpected request ${path}`)
  })
}

async function confirmFacts() {
  render(<AdvisorPage operators={OPERATORS} />)
  await userEvent.type(screen.getByLabelText(/site description/i), 'EFH mit PV')
  await userEvent.click(screen.getByRole('button', { name: /extract facts/i }))
  await userEvent.click(await screen.findByRole('button', { name: /confirm/i }))
}

async function clickRecommend() {
  await userEvent.click(await screen.findByRole('button', { name: /get recommendation/i }))
}

describe('AdvisorPage recommendation gaps (MKC-38 mutation pass)', () => {
  it('F10: shows a single citation', async () => {
    serve(() => Response.json(MATCH))
    await confirmFacts()
    await clickRecommend()

    const list = await screen.findByRole('list', { name: /citations/i })
    expect(list.textContent).toMatch(/Messkonzept 3\b.*page 5\b/)
  })

  it('F4, F5: hides a concept whose citation names another record id', async () => {
    const wrongId = { ...MATCH.citations[0], concept_id: 999 }
    serve(() => Response.json({ ...MATCH, citations: [wrongId] }))
    await confirmFacts()
    await clickRecommend()

    expect(await screen.findByText(/without a citation/i)).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: HEADING })).not.toBeInTheDocument()
  })

  it('F17: offers no recommendation while the questions are still loading', async () => {
    serve(
      () => Response.json(MATCH),
      () => new Promise<Response>(() => {}),
    )
    await confirmFacts()

    await vi.waitFor(() => expect(apiFetch).toHaveBeenCalledTimes(2))
    expect(screen.queryByRole('button', { name: /get recommendation/i })).not.toBeInTheDocument()
  })

  it('F18, F25: disables the button while the recommendation loads', async () => {
    serve(() => new Promise<Response>(() => {}))
    await confirmFacts()
    await clickRecommend()

    expect(screen.getByRole('button', { name: /get recommendation/i })).toBeDisabled()
  })

  it('F20: removes the recommendation when the facts are confirmed again', async () => {
    serve(() => Response.json(MATCH))
    await confirmFacts()
    await clickRecommend()
    await screen.findByRole('heading', { name: HEADING })

    await userEvent.click(screen.getByRole('button', { name: /confirm/i }))

    await screen.findByRole('button', { name: /get recommendation/i })
    expect(screen.queryByRole('heading', { name: HEADING })).not.toBeInTheDocument()
  })

  it('F21: removes the old recommendation when a new request fails', async () => {
    let calls = 0
    serve(() => (++calls === 1 ? Response.json(MATCH) : new Response('', { status: 500 })))
    await confirmFacts()
    await clickRecommend()
    await screen.findByRole('heading', { name: HEADING })

    await clickRecommend()

    expect(await screen.findByText(/500/)).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: HEADING })).not.toBeInTheDocument()
  })
})
