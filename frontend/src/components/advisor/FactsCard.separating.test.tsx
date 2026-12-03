import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { SiteFacts } from '@/lib/advisor'

import { FactsCard } from './FactsCard'

// MKC-317: the facts card shows and edits the facts that separate Messkonzept 3.3, 4.2 and
// 5.2 (`pv.several_plants`, `pv.delimitation`).
//
// Pinned:
// - Read view: the PV line ends with ", several generation plants" or ", one generation
//   plant" when `several_plants` is true or false, then ", delimitation measurement" or ", no
//   delimitation measurement" when `delimitation` is true or false; a fact that is null (or
//   absent) adds nothing, so the MKC-36 line stays as it was.
// - Edit form (native selects, empty = "not stated", as in MKC-315): "Several generation
//   plants" (yes / no) while there is PV and "Own generation meter" is yes;
//   "Delimitation measurement" (yes / no) while "Several generation plants" is yes. A value
//   takes the key out of `unknown`, "not stated" puts it in.

const BASE = {
  operator_id: 'stromnetz-berlin',
  battery: { present: true, inverter: 'separate' },
  sve: [],
  extra_households: 0,
  out_of_scope: [],
}

function site(pv: Record<string, unknown> | null, unknown: string[] = ['pv.kwp']): SiteFacts {
  return { ...BASE, pv, unknown } as unknown as SiteFacts
}

const METERED = { kwp: null, feed_in: 'surplus', generation_metered: true }

function show(facts: SiteFacts) {
  const onConfirm = vi.fn()
  render(<FactsCard facts={facts} onConfirm={onConfirm} />)
  return onConfirm
}

async function edit(facts: SiteFacts) {
  const onConfirm = show(facts)
  await userEvent.click(screen.getByRole('button', { name: /edit/i }))
  return onConfirm
}

async function confirm(onConfirm: ReturnType<typeof vi.fn>): Promise<SiteFacts> {
  await userEvent.click(screen.getByRole('button', { name: /confirm/i }))
  expect(onConfirm).toHaveBeenCalledTimes(1)
  return onConfirm.mock.calls[0][0] as SiteFacts
}

describe('FactsCard read view (MKC-317)', () => {
  it('names several plants and their delimitation measurement', () => {
    show(site({ ...METERED, several_plants: true, delimitation: true }))

    expect(
      screen.getByText(
        'PV: size not stated, surplus feed-in, own generation meter, several generation plants, delimitation measurement',
      ),
    ).toBeInTheDocument()
  })

  it('names several plants without a delimitation measurement', () => {
    show(site({ ...METERED, several_plants: true, delimitation: false }))

    expect(
      screen.getByText(
        'PV: size not stated, surplus feed-in, own generation meter, several generation plants, no delimitation measurement',
      ),
    ).toBeInTheDocument()
  })

  it('names one plant', () => {
    show(site({ ...METERED, several_plants: false, delimitation: null }))

    expect(
      screen.getByText('PV: size not stated, surplus feed-in, own generation meter, one generation plant'),
    ).toBeInTheDocument()
  })

  it('keeps the MKC-36 line while the new facts are not stated', () => {
    // A pin: green before MKC-317 and after.
    show(site({ ...METERED, several_plants: null, delimitation: null }))

    expect(screen.getByText('PV: size not stated, surplus feed-in, own generation meter')).toBeInTheDocument()
  })
})

describe('FactsCard edit form (MKC-317)', () => {
  it('starts the new fields from the facts', async () => {
    await edit(site({ ...METERED, several_plants: true, delimitation: false }))

    expect(screen.getByLabelText('Several generation plants')).toHaveValue('yes')
    expect(screen.getByLabelText('Delimitation measurement')).toHaveValue('no')
  })

  it('asks for several plants only with an own generation meter', async () => {
    await edit(site({ ...METERED, generation_metered: false, several_plants: null }))

    expect(screen.queryByLabelText('Several generation plants')).not.toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('Own generation meter'), 'yes')
    expect(screen.getByLabelText('Several generation plants')).toHaveValue('')
  })

  it('asks for the delimitation only with several plants', async () => {
    await edit(site({ ...METERED, several_plants: false, delimitation: null }))

    expect(screen.queryByLabelText('Delimitation measurement')).not.toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('Several generation plants'), 'yes')
    expect(screen.getByLabelText('Delimitation measurement')).toHaveValue('')
  })

  it('sets both facts and takes them out of unknown', async () => {
    const onConfirm = await edit(
      site({ ...METERED, several_plants: null, delimitation: null }, ['pv.kwp', 'pv.several_plants', 'pv.delimitation']),
    )

    await userEvent.selectOptions(screen.getByLabelText('Several generation plants'), 'yes')
    await userEvent.selectOptions(screen.getByLabelText('Delimitation measurement'), 'no')
    const facts = await confirm(onConfirm)

    expect(facts.pv).toMatchObject({ generation_metered: true, several_plants: true, delimitation: false })
    expect(facts.unknown).toEqual(['pv.kwp'])
  })

  it('lists a fact set to "not stated" as unknown', async () => {
    const onConfirm = await edit(site({ ...METERED, several_plants: false, delimitation: null }))

    await userEvent.selectOptions(screen.getByLabelText('Several generation plants'), 'not stated')
    const facts = await confirm(onConfirm)

    expect(facts.pv).toMatchObject({ several_plants: null })
    expect(facts.unknown).toContain('pv.several_plants')
  })
})
