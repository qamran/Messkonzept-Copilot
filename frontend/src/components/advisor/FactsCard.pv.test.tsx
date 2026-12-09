import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { SiteFacts } from '@/lib/advisor'
import { chooseOption } from '@/test/chooseOption'

import { FactsCard } from './FactsCard'

// MKC-315, development agent: a PV system added in the form leaves its generation meter not
// stated; the meter is asked only when listed unknown, so it must be listed, or no question
// asks it and the matcher reads it as unknown (a dead end, as in production on 02.12.2026).

const EMPTY: SiteFacts = {
  operator_id: 'stromnetz-berlin',
  pv: null,
  battery: null,
  sve: [],
  extra_households: null,
  unknown: [],
  out_of_scope: [],
}

describe('FactsCard PV added in the form (MKC-315)', () => {
  it('lists the new PV system generation meter as unknown', async () => {
    const onConfirm = vi.fn()
    render(<FactsCard facts={EMPTY} onConfirm={onConfirm} />)
    await userEvent.click(screen.getByRole('button', { name: /edit/i }))

    await chooseOption('PV system', 'yes')
    await userEvent.click(screen.getByRole('button', { name: /confirm/i }))

    const confirmed = onConfirm.mock.calls[0][0] as SiteFacts
    expect(confirmed.pv).toEqual({ kwp: null, feed_in: null, generation_metered: null })
    expect(confirmed.unknown).toEqual(['pv.generation_metered'])
  })
})
