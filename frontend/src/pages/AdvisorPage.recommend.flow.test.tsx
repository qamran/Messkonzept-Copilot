import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { SiteFacts } from '@/lib/advisor'

import { AdvisorPage } from './AdvisorPage'

// MKC-38 (decision 111): the development agent's flow tests beside the test agent's
// AdvisorPage.recommend.test.tsx. The button is offered once the questions are shown, also
// when some remain open (they come back as the card's open questions), and a new
// extraction removes the shown recommendation.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const OPERATORS = [{ id: 'musterstadt-netz', label: 'Musterstadt Netz' }]

const FACTS: SiteFacts = {
  operator_id: 'musterstadt-netz',
  pv: { kwp: 9.5, feed_in: null, generation_metered: false },
  battery: null,
  sve: [],
  extra_households: 0,
  unknown: [],
  out_of_scope: [],
}

const QUESTION = {
  field: 'pv.feed_in',
  text: 'Does the PV system feed in only the surplus or all of its generation?',
  options: ['surplus', 'full'],
}

const NONE = {
  operator_id: 'musterstadt-netz',
  status: 'none',
  concepts: [],
  explanation: 'No approved concept of musterstadt-netz fits the confirmed site facts.',
  citations: [],
  questions: [{ kind: 'unknown_fact', text: QUESTION.text, record_keys: [], field: 'pv.feed_in' }],
}

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/advisor/facts') return Response.json(FACTS)
    if (path === '/api/advisor/questions') return Response.json([QUESTION])
    if (path === '/api/advisor/recommend') return Response.json(NONE)
    throw new Error(`unexpected request ${path}`)
  })
}

async function extract() {
  await userEvent.click(screen.getByRole('button', { name: /extract facts/i }))
}

describe('AdvisorPage recommendation flow (MKC-38)', () => {
  it('offers the recommendation while questions are still open', async () => {
    serve()
    render(<AdvisorPage operators={OPERATORS} />)
    await userEvent.type(screen.getByLabelText(/site description/i), 'EFH mit PV')
    await extract()
    await userEvent.click(await screen.findByRole('button', { name: /confirm/i }))
    await userEvent.click(await screen.findByRole('button', { name: /get recommendation/i }))

    expect(await screen.findByRole('heading', { name: /^recommendation$/i })).toBeInTheDocument()
  })

  it('removes the recommendation when the facts are extracted again', async () => {
    serve()
    render(<AdvisorPage operators={OPERATORS} />)
    await userEvent.type(screen.getByLabelText(/site description/i), 'EFH mit PV')
    await extract()
    await userEvent.click(await screen.findByRole('button', { name: /confirm/i }))
    await userEvent.click(await screen.findByRole('button', { name: /get recommendation/i }))
    await screen.findByRole('heading', { name: /^recommendation$/i })

    await extract()
    await screen.findByRole('button', { name: /confirm/i })

    expect(screen.queryByRole('heading', { name: /^recommendation$/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /get recommendation/i })).not.toBeInTheDocument()
  })
})
