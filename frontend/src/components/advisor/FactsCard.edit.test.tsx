import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { SiteFacts } from '@/lib/advisor'

import { FactsCard } from './FactsCard'

// MKC-315: the edit form covers every fact the matcher uses, and each field starts from the
// facts (production, 02.12.2026: the read view said "separate inverter" and the form was
// reported to show "shared").
//
// Pinned labels (native selects; an empty value means "not stated", as in MKC-36):
// - "PV system": yes / no. "no" sets `pv` to null; "yes" on a site without PV sets
//   `pv: { kwp: null, feed_in: null, generation_metered: null }`.
// - "PV feed-in": surplus / full (MKC-36), while there is PV.
// - "Own generation meter": yes / no, while there is PV (`pv.generation_metered`).
// - "Battery": yes / no. "yes" gives `{ present: true, inverter: <kept or null> }`, "no"
//   `{ present: false, inverter: null }`, not stated `battery: null`.
// - "Battery inverter": shared / separate (MKC-36), while a battery is present.
// - §14a devices: a button "Add §14a device" adds `{ type: 'heat_pump', modul14a: null }`;
//   per device a select "§14a device type" (heat_pump / wallbox / other), the MKC-36 module
//   select "§14a module (<type label>)" (1 / 2) and a button "Remove §14a device".
// - "Further households": a number input (`extra_households`); empty is not stated (null).
// - `unknown`: a fact given a value leaves `unknown`; a fact set to "not stated" joins it
//   (`pv.feed_in`, `pv.generation_metered`, `battery.present`, `battery.inverter`,
//   `extra_households`), so the follow-up questions still ask it. Other keys stay as they are.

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
  sve: [{ type: 'heat_pump', modul14a: 2 }],
  extra_households: 0,
}

/** The production facts of 02.12.2026. */
const PRODUCTION: SiteFacts = {
  ...EMPTY,
  pv: { kwp: null, feed_in: 'surplus', generation_metered: null },
  battery: { present: true, inverter: 'separate' },
  unknown: ['pv.kwp', 'pv.generation_metered', 'extra_households'],
}

async function edit(facts: SiteFacts) {
  const onConfirm = vi.fn()
  render(<FactsCard facts={facts} onConfirm={onConfirm} />)
  await userEvent.click(screen.getByRole('button', { name: /edit/i }))
  return onConfirm
}

async function confirm(onConfirm: ReturnType<typeof vi.fn>): Promise<SiteFacts> {
  await userEvent.click(screen.getByRole('button', { name: /confirm/i }))
  expect(onConfirm).toHaveBeenCalledTimes(1)
  return onConfirm.mock.calls[0][0] as SiteFacts
}

describe('FactsCard edit form (MKC-315: every fact the matcher uses)', () => {
  it('starts each field from the facts', async () => {
    await edit(FULL)

    expect(screen.getByLabelText('PV system')).toHaveValue('yes')
    expect(screen.getByLabelText('PV feed-in')).toHaveValue('surplus')
    expect(screen.getByLabelText('Own generation meter')).toHaveValue('no')
    expect(screen.getByLabelText('Battery')).toHaveValue('yes')
    expect(screen.getByLabelText('Battery inverter')).toHaveValue('separate')
    expect(screen.getByLabelText('§14a device type')).toHaveValue('heat_pump')
    expect(screen.getByLabelText(/§14a module/i)).toHaveValue('2')
    expect(screen.getByLabelText('Further households')).toHaveValue(0)
  })

  it('shows the separate inverter the read view showed', async () => {
    // A pin (green before MKC-315): the select starts from the facts, so "shared" in
    // production was the user's change, or a card kept from older facts (see the page test
    // "shows the answered fact in the facts card").
    render(<FactsCard facts={PRODUCTION} onConfirm={vi.fn()} />)
    expect(screen.getByText('Battery: separate inverter')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /edit/i }))

    expect(screen.getByLabelText('Battery inverter')).toHaveValue('separate')
  })

  it('starts an unstated fact as not stated', async () => {
    await edit(PRODUCTION)

    expect(screen.getByLabelText('Own generation meter')).toHaveValue('')
    expect(screen.getByLabelText('Further households')).toHaveValue(null)
  })

  it('sets every fact on a site that had none', async () => {
    const onConfirm = await edit(EMPTY)

    await userEvent.selectOptions(screen.getByLabelText('PV system'), 'yes')
    await userEvent.selectOptions(screen.getByLabelText('PV feed-in'), 'surplus')
    await userEvent.selectOptions(screen.getByLabelText('Own generation meter'), 'no')
    await userEvent.selectOptions(screen.getByLabelText('Battery'), 'yes')
    await userEvent.selectOptions(screen.getByLabelText('Battery inverter'), 'separate')
    await userEvent.click(screen.getByRole('button', { name: 'Add §14a device' }))
    await userEvent.selectOptions(screen.getByLabelText('§14a device type'), 'wallbox')
    await userEvent.selectOptions(screen.getByLabelText(/§14a module/i), '1')
    await userEvent.type(screen.getByLabelText('Further households'), '2')
    const confirmed = await confirm(onConfirm)

    expect(confirmed.pv).toEqual({ kwp: null, feed_in: 'surplus', generation_metered: false })
    expect(confirmed.battery).toEqual({ present: true, inverter: 'separate' })
    expect(confirmed.sve).toEqual([{ type: 'wallbox', modul14a: 1 }])
    expect(confirmed.extra_households).toBe(2)
    expect(confirmed.operator_id).toBe('stromnetz-berlin')
  })

  it('answers the production questions in the form and takes them out of unknown', async () => {
    const onConfirm = await edit(PRODUCTION)

    await userEvent.selectOptions(screen.getByLabelText('Own generation meter'), 'no')
    await userEvent.type(screen.getByLabelText('Further households'), '0')
    const confirmed = await confirm(onConfirm)

    expect(confirmed.pv?.generation_metered).toBe(false)
    expect(confirmed.extra_households).toBe(0)
    expect(confirmed.unknown).toEqual(['pv.kwp'])
    expect(confirmed.battery).toEqual({ present: true, inverter: 'separate' })
  })

  it('takes an answered battery out of unknown', async () => {
    // With a battery set and `battery.present` still listed, the matcher would read the
    // battery as unknown while no question asks it: a dead end.
    const onConfirm = await edit({ ...EMPTY, unknown: ['battery.present'] })

    await userEvent.selectOptions(screen.getByLabelText('Battery'), 'yes')
    await userEvent.selectOptions(screen.getByLabelText('Battery inverter'), 'shared')
    const confirmed = await confirm(onConfirm)

    expect(confirmed.battery).toEqual({ present: true, inverter: 'shared' })
    expect(confirmed.unknown).toEqual([])
  })

  it('lists a fact set to not stated as unknown', async () => {
    const onConfirm = await edit(FULL)

    await userEvent.selectOptions(screen.getByLabelText('Own generation meter'), '')
    await userEvent.selectOptions(screen.getByLabelText('Battery'), '')
    await userEvent.clear(screen.getByLabelText('Further households'))
    const confirmed = await confirm(onConfirm)

    expect(confirmed.pv?.generation_metered).toBeNull()
    expect(confirmed.battery).toBeNull()
    expect(confirmed.extra_households).toBeNull()
    expect(confirmed.unknown).toEqual(
      expect.arrayContaining(['pv.generation_metered', 'battery.present', 'extra_households']),
    )
  })

  it('removes the PV and the battery when the answer is no', async () => {
    const onConfirm = await edit(FULL)

    await userEvent.selectOptions(screen.getByLabelText('PV system'), 'no')
    await userEvent.selectOptions(screen.getByLabelText('Battery'), 'no')

    expect(screen.queryByLabelText('PV feed-in')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Own generation meter')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Battery inverter')).not.toBeInTheDocument()
    const confirmed = await confirm(onConfirm)
    expect(confirmed.pv).toBeNull()
    expect(confirmed.battery).toEqual({ present: false, inverter: null })
  })

  it('removes a §14a device', async () => {
    const onConfirm = await edit(FULL)

    await userEvent.click(screen.getByRole('button', { name: 'Remove §14a device' }))

    expect(screen.queryByLabelText(/§14a module/i)).not.toBeInTheDocument()
    const confirmed = await confirm(onConfirm)
    expect(confirmed.sve).toEqual([])
  })
})
