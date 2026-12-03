import { describe, expect, it } from 'vitest'

import { applyAnswer, type FactKey, type SiteFacts } from './advisor'

// MKC-317: the facts that separate Messkonzept 3.3, 4.2 and 5.2 (backend
// `mkc.advisor.facts`): `Pv.several_plants` and `Pv.delimitation`, keys `pv.several_plants`
// and `pv.delimitation`. In the frontend types both are optional (`several_plants?: boolean
// | null`, `delimitation?: boolean | null`): the backend always sends them, and the older
// fixtures need not change. `applyAnswer` sets them from a yes/no answer and takes the key
// out of `unknown`, keeping the other PV facts.

const SEVERAL = 'pv.several_plants' as FactKey
const DELIMITATION = 'pv.delimitation' as FactKey

/** The 'yes' case of 02.12.2026: PV surplus with an own generation meter, battery separate. */
const YES_CASE = {
  operator_id: 'stromnetz-berlin',
  pv: { kwp: null, feed_in: 'surplus', generation_metered: true, several_plants: null, delimitation: null },
  battery: { present: true, inverter: 'separate' },
  sve: [],
  extra_households: 0,
  unknown: ['pv.kwp', 'pv.several_plants', 'pv.delimitation'],
  out_of_scope: [],
} as unknown as SiteFacts

describe('applyAnswer for the separating facts (MKC-317)', () => {
  it.each([
    ['yes', true],
    ['no', false],
  ])('sets several generation plants from "%s"', (answer, value) => {
    const next = applyAnswer(YES_CASE, SEVERAL, answer)

    expect(next.pv).toEqual({ ...YES_CASE.pv, several_plants: value })
    expect(next.unknown).toEqual(['pv.kwp', 'pv.delimitation'])
    expect(next.battery).toEqual(YES_CASE.battery)
  })

  it.each([
    ['yes', true],
    ['no', false],
  ])('sets the delimitation measurement from "%s"', (answer, value) => {
    const several = applyAnswer(YES_CASE, SEVERAL, 'yes')
    const next = applyAnswer(several, DELIMITATION, answer)

    expect(next.pv).toEqual({ ...YES_CASE.pv, several_plants: true, delimitation: value })
    expect(next.unknown).toEqual(['pv.kwp'])
  })
})
