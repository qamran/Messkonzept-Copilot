import { describe, expect, it } from 'vitest'

import { conditionSentence, needsSentence, type RuleBody } from './advisorRules'

// MKC-307: the open rule's drafted condition and needs, each as one readable sentence.

const ANY: RuleBody['when'] = {
  pv: null,
  feed_in: null,
  generation_metered: null,
  battery: null,
  battery_inverter: null,
  sve: null,
  sve_modul14a: null,
  extra_households: null,
}

const NO_NEEDS: RuleBody['concept'] = { meter_purposes: [], no_meter_purposes: [], components: [], no_components: [] }

describe('conditionSentence (MKC-307)', () => {
  it('names only the set conditions, in form order, then the LBS codes', () => {
    expect(
      conditionSentence({ when: { ...ANY, feed_in: 'full', battery_inverter: 'separate' }, lbs: ['9992000000042'] }),
    ).toBe('Feed-in: full; battery inverter: its own; LBS 9992000000042')
  })

  it('writes yes and no, the module number and every code', () => {
    expect(
      conditionSentence({
        when: { ...ANY, pv: true, generation_metered: false, battery: true, sve: true, sve_modul14a: 2, extra_households: false },
        lbs: ['9992000000026', '9992000000133'],
      }),
    ).toBe(
      'PV: yes; generation metered: no; battery: yes; controllable consumer: yes; §14a module: 2; extra households: no; LBS 9992000000026, 9992000000133',
    )
  })

  it('says "any site" when no condition is set, and "no LBS code" when none is chosen', () => {
    expect(conditionSentence({ when: ANY, lbs: [] })).toBe('Any site; no LBS code')
    expect(conditionSentence({ when: { ...ANY, feed_in: 'surplus', battery_inverter: 'shared' }, lbs: ['1'] })).toBe(
      'Feed-in: surplus; battery inverter: shared with the PV; LBS 1',
    )
  })
})

describe('needsSentence (MKC-307)', () => {
  it('lists the required and excluded meters and components that are set', () => {
    expect(
      needsSentence({ meter_purposes: ['Zweirichtung'], no_meter_purposes: ['Erzeugung'], components: ['G', 'B'], no_components: ['S'] }),
    ).toBe('Meters: Zweirichtung; no meter: Erzeugung; components: G, B; no component: S')
  })

  it('is empty when the rule needs nothing', () => {
    expect(needsSentence(NO_NEEDS)).toBe('')
  })
})
