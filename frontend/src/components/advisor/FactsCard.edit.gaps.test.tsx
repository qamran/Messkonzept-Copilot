import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { SiteFacts } from '@/lib/advisor'

import { FactsCard } from './FactsCard'

// MKC-315 mutation pass (test agent): what FactsCard.edit.test.tsx left open. A value takes
// its fact out of `unknown`, "not stated" puts it in, once; each test names its mutant.

const EMPTY: SiteFacts = {
  operator_id: 'stromnetz-berlin',
  pv: null,
  battery: null,
  sve: [],
  extra_households: null,
  unknown: [],
  out_of_scope: [],
}

const FULL: SiteFacts = {
  ...EMPTY,
  pv: { kwp: 9.5, feed_in: 'surplus', generation_metered: false },
  battery: { present: true, inverter: 'separate' },
  extra_households: 0,
}

async function edit(facts: SiteFacts) {
  const onConfirm = vi.fn()
  render(<FactsCard facts={facts} onConfirm={onConfirm} />)
  await userEvent.click(screen.getByRole('button', { name: /edit/i }))
  return onConfirm
}

async function confirm(onConfirm: ReturnType<typeof vi.fn>): Promise<SiteFacts> {
  await userEvent.click(screen.getByRole('button', { name: /confirm/i }))
  return onConfirm.mock.calls[0][0] as SiteFacts
}

describe('FactsCard edit form gaps (MKC-315 mutation pass)', () => {
  it('takes the PV facts out of unknown when there is no PV (F2)', async () => {
    const onConfirm = await edit({
      ...EMPTY,
      pv: { kwp: null, feed_in: 'surplus', generation_metered: null },
      unknown: ['pv.kwp', 'pv.generation_metered', 'extra_households'],
    })

    await userEvent.selectOptions(screen.getByLabelText('PV system'), 'no')

    expect((await confirm(onConfirm)).unknown).toEqual(['extra_households'])
  })

  it('lists a feed-in set to not stated as unknown (F3)', async () => {
    const onConfirm = await edit(FULL)

    await userEvent.selectOptions(screen.getByLabelText('PV feed-in'), '')

    expect((await confirm(onConfirm)).unknown).toEqual(['pv.feed_in'])
  })

  it('takes an answered feed-in out of unknown (F4)', async () => {
    const onConfirm = await edit({
      ...FULL,
      pv: { kwp: null, feed_in: null, generation_metered: false },
      unknown: ['pv.feed_in'],
    })

    await userEvent.selectOptions(screen.getByLabelText('PV feed-in'), 'surplus')

    expect((await confirm(onConfirm)).unknown).toEqual([])
  })

  it('shows no battery as "no", not as not stated (F7)', async () => {
    await edit(EMPTY)

    expect(screen.getByLabelText('Battery')).toHaveValue('no')
  })

  it('takes a battery answered "no" out of unknown (F10)', async () => {
    const onConfirm = await edit({ ...EMPTY, unknown: ['battery.present'] })

    await userEvent.selectOptions(screen.getByLabelText('Battery'), 'no')
    const confirmed = await confirm(onConfirm)

    expect(confirmed.battery).toEqual({ present: false, inverter: null })
    expect(confirmed.unknown).toEqual([])
  })

  it('lists an inverter set to not stated as unknown (F12)', async () => {
    const onConfirm = await edit(FULL)

    await userEvent.selectOptions(screen.getByLabelText('Battery inverter'), '')

    expect((await confirm(onConfirm)).unknown).toEqual(['battery.inverter'])
  })

  it('adds a heat pump without a module (F14)', async () => {
    const onConfirm = await edit(EMPTY)

    await userEvent.click(screen.getByRole('button', { name: 'Add §14a device' }))

    expect((await confirm(onConfirm)).sve).toEqual([{ type: 'heat_pump', modul14a: null }])
  })

  it('never takes a negative number of households (F18)', async () => {
    const onConfirm = await edit(EMPTY)

    await userEvent.type(screen.getByLabelText('Further households'), '-2')

    expect((await confirm(onConfirm)).extra_households).toBeNull()
  })

  it('lists a fact unknown only once (F19)', async () => {
    const onConfirm = await edit({ ...EMPTY, unknown: ['pv.generation_metered'] })

    await userEvent.selectOptions(screen.getByLabelText('PV system'), 'yes')

    expect((await confirm(onConfirm)).unknown).toEqual(['pv.generation_metered'])
  })

  it('offers only yes and no for the PV system (F21)', async () => {
    await edit(FULL)

    const values = Array.from(screen.getByLabelText('PV system').querySelectorAll('option')).map((o) => o.value)
    expect(values).toEqual(['yes', 'no'])
  })
})
