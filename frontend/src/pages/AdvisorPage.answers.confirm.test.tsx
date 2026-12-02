import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { SiteFacts } from '@/lib/advisor'

import { AdvisorPage } from './AdvisorPage'

// MKC-315, development agent: after an answer the facts card holds the new facts, so a later
// "Confirm" re-posts them and never the facts from before the answer (the coordinator's risk).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const METER_TEXT = 'Should the PV generation be measured by a meter of its own?'

const FACTS: SiteFacts = {
  operator_id: 'stromnetz-berlin',
  pv: { kwp: null, feed_in: 'surplus', generation_metered: null },
  battery: { present: true, inverter: 'separate' },
  sve: [],
  extra_households: 0,
  unknown: ['pv.kwp', 'pv.generation_metered'],
  out_of_scope: [],
}

const NONE = {
  operator_id: 'stromnetz-berlin',
  status: 'none',
  concepts: [],
  conditional: [],
  explanation: 'No approved concept fits.',
  citations: [],
  questions: [],
}

describe('AdvisorPage confirm after an answer (MKC-315)', () => {
  it('confirms the answered facts, not the ones from before the answer', async () => {
    vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
      if (path === '/api/advisor/facts') return Response.json(FACTS)
      const body = JSON.parse(String(init?.body)) as SiteFacts
      if (path === '/api/advisor/questions') {
        const open = body.unknown.includes('pv.generation_metered')
        return Response.json(open ? [{ field: 'pv.generation_metered', text: METER_TEXT, options: ['yes', 'no'] }] : [])
      }
      if (path === '/api/advisor/recommend') return Response.json(NONE)
      throw new Error(`unexpected request ${path}`)
    })
    render(<AdvisorPage operators={[{ id: 'stromnetz-berlin', label: 'Stromnetz Berlin' }]} />)
    await userEvent.type(screen.getByLabelText(/site description/i), 'EFH mit PV und Speicher')
    await userEvent.click(screen.getByRole('button', { name: /extract facts/i }))
    await userEvent.click(await screen.findByRole('button', { name: /confirm/i }))
    await userEvent.click(within(await screen.findByRole('group', { name: METER_TEXT })).getByRole('button', { name: 'yes' }))
    await screen.findByText(/no further questions/i)
    const before = vi.mocked(apiFetch).mock.calls.length

    await userEvent.click(screen.getByRole('button', { name: /confirm/i }))
    await screen.findByText(/no further questions/i)

    const [path, init] = vi.mocked(apiFetch).mock.calls[before]
    expect(path).toBe('/api/advisor/questions')
    const posted = JSON.parse(String(init?.body)) as SiteFacts
    expect(posted.pv?.generation_metered).toBe(true)
    expect(posted.unknown).toEqual(['pv.kwp'])
  })
})
