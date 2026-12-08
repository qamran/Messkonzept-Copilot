import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'

import type { SiteFacts } from '@/lib/advisor'
import { chooseOption } from '@/test/chooseOption'

import { FactsCard } from './FactsCard'

// MKC-317 mutation pass (test agent): the delimitation select needs an own generation meter
// too, not only "several plants: yes". A plant count kept from before the meter was set to
// "no" must not bring the delimitation back. A mutant that dropped the meter check survived.
// A delimitation set to "not stated" is listed unknown (a mutant that left it out survived).

const FACTS = {
  operator_id: 'stromnetz-berlin',
  pv: { kwp: null, feed_in: 'surplus', generation_metered: false, several_plants: true, delimitation: null },
  battery: null,
  sve: [],
  extra_households: 0,
  out_of_scope: [],
  unknown: [],
} as unknown as SiteFacts

it('asks no delimitation without an own generation meter', async () => {
  render(<FactsCard facts={FACTS} onConfirm={vi.fn()} />)
  await userEvent.click(screen.getByRole('button', { name: /edit/i }))

  expect(screen.queryByRole('group', { name: 'Several generation plants' })).not.toBeInTheDocument()
  expect(screen.queryByRole('group', { name: 'Delimitation measurement' })).not.toBeInTheDocument()
})

it('lists a delimitation set to "not stated" as unknown', async () => {
  const onConfirm = vi.fn()
  const facts = {
    ...FACTS,
    pv: { kwp: null, feed_in: 'surplus', generation_metered: true, several_plants: true, delimitation: false },
  } as unknown as SiteFacts
  render(<FactsCard facts={facts} onConfirm={onConfirm} />)
  await userEvent.click(screen.getByRole('button', { name: /edit/i }))

  await chooseOption('Delimitation measurement', 'not stated')
  await userEvent.click(screen.getByRole('button', { name: /confirm/i }))

  const confirmed = onConfirm.mock.calls[0][0] as SiteFacts
  expect(confirmed.pv).toMatchObject({ delimitation: null })
  expect(confirmed.unknown).toContain('pv.delimitation')
})
