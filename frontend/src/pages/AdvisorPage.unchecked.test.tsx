import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { AdvisorPage } from './AdvisorPage'

// MKC-47 mutation pass: the page passes the guards that could not run (decision 97) to the
// notices, so the user sees that the checks did not happen.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const FACTS = {
  operator_id: 'stromnetz-berlin',
  pv: { kwp: 10, feed_in: 'surplus', generation_metered: null },
  battery: null,
  sve: [],
  extra_households: null,
  unknown: [],
  out_of_scope: [],
  flagged: [],
  unchecked: ['scope', 'stated', 'injection'],
}

describe('AdvisorPage unchecked guards (MKC-47)', () => {
  it('shows the checks that did not run', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json(FACTS))
    render(<AdvisorPage operators={[{ id: 'stromnetz-berlin', label: 'Stromnetz Berlin' }]} />)

    await userEvent.type(screen.getByLabelText(/site description/i), 'EFH mit PV')
    await userEvent.click(screen.getByRole('button', { name: /extract facts/i }))

    const notice = await screen.findByRole('region', { name: /checks not run/i })
    expect(within(notice).getAllByRole('listitem')).toHaveLength(3)
  })
})
