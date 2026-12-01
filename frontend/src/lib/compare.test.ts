import { describe, expect, it } from 'vitest'

import { compareWithSecond } from './compare'
import { toForm } from './messkonzept'

// MKC-30.15: the Gold check compares the user's current form with the second opinion's payload:
// "differs" (both have it, another value), "only" (this draft only) and ghosts (the second
// opinion only: "missing", with an add that copies it into the form on the user's click).

const DOC = 'a'.repeat(64)

function label(changes: Record<string, unknown> = {}) {
  return {
    operator: 'stromnetz-berlin',
    number: '1.1',
    title: 'Speicher',
    applications: ['PV-Anlagen'],
    meters: [
      { label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] },
      { label: 'Z2', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
    ],
    components: [{ kind: 'G', attached_to: 'Z2' }],
    formulas: [],
    lbs: [{ code: '9992000000034', condition: null, provenance: 'stated', rationale: 'printed' }],
    footnotes: ['*1) Erzeugung - mit Speicher', 'Die Beladung erfolgt aus der Erzeugungsanlage.'],
    source: { document: DOC, page: 5 },
    ...changes,
  }
}

const DRAFTER = 'claude-haiku-5.5'

describe('compareWithSecond (MKC-30.15)', () => {
  it('finds nothing when both read the same (whitespace and order aside)', () => {
    const second = label({
      footnotes: ['Die Beladung erfolgt  aus der\nErzeugungsanlage.', '*1) Erzeugung\n- mit Speicher'],
      meters: [
        { label: 'Z 2', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
        { label: 'Z1', purpose: 'Zweirichtung', directions: ['Einspeisung', 'Bezug'], upstream: null, types: [] },
      ],
    })
    const found = compareWithSecond(toForm(label()), second, DRAFTER)
    expect(found.marks).toEqual({})
    expect(found.ghosts).toEqual({})
    expect(found.counts).toEqual({ differs: 0, only: 0, missing: 0 })
  })

  it('marks each kind at its field, row or section', () => {
    const second = label({
      title: 'Speicher mit Erzeugung',
      meters: [
        { label: 'Z1', purpose: 'Einspeisung', directions: ['Einspeisung'], upstream: null, types: [] },
        { label: 'S', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
      ],
      components: [{ kind: 'S', attached_to: 'Z1' }],
      lbs: [{ code: '9992000000026', condition: null, provenance: 'stated', rationale: 'printed' }],
      footnotes: ['*1) Erzeugung', '*2) Wechselrichter', 'Die Beladung erfolgt aus der Erzeugungsanlage.'],
    })
    const found = compareWithSecond(toForm(label()), second, DRAFTER)
    expect(found.marks).toEqual({
      title: { kind: 'differs', note: 'claude-haiku-5.5 read: Speicher mit Erzeugung' },
      'meters.0.purpose': { kind: 'differs', note: 'claude-haiku-5.5 read: Einspeisung' },
      'meters.0.directions': { kind: 'differs', note: 'claude-haiku-5.5 read: Einspeisung' },
      'meters.1': { kind: 'only', note: 'claude-haiku-5.5 has no meter Z2' },
      'components.0': { kind: 'only', note: 'claude-haiku-5.5 has no G on Z2' },
      'lbs.0': { kind: 'only', note: 'claude-haiku-5.5 has no 9992000000034' },
      'footnotes.0': { kind: 'differs', note: 'claude-haiku-5.5 read: *1) Erzeugung' },
    })
    expect(Object.fromEntries(Object.entries(found.ghosts).map(([k, v]) => [k, v.map((g) => g.text)]))).toEqual({
      meters: ['claude-haiku-5.5 also read: meter S Erzeugung (Einspeisung), upstream Z1'],
      components: ['claude-haiku-5.5 also read: S on Z1'],
      lbs: ['claude-haiku-5.5 also read: 9992000000026'],
      footnotes: ['claude-haiku-5.5 also read: *2) Wechselrichter'],
    })
    expect(found.counts).toEqual({ differs: 4, only: 3, missing: 4 })
  })

  it('pairs differing applications by position; the rest are only here or missing', () => {
    const here = toForm(label({ applications: ['PV-Anlagen', 'Speicher', 'KWK'] }))
    const found = compareWithSecond(here, label({ applications: ['PV', 'Speicher'] }), DRAFTER)
    expect(found.marks['applications.0']).toEqual({ kind: 'differs', note: 'claude-haiku-5.5 read: PV' })
    expect(found.marks['applications.1']).toBeUndefined()
    expect(found.marks['applications.2']).toEqual({ kind: 'only', note: 'claude-haiku-5.5 has no KWK' })
  })

  it("adds a ghost row's value to the form on request", () => {
    const form = toForm(label())
    const found = compareWithSecond(form, label({ components: [{ kind: 'G', attached_to: 'Z2' }, { kind: 'S', attached_to: 'Z1' }] }), DRAFTER)
    const [ghost] = found.ghosts.components
    const next = structuredClone(form)
    ghost.add(next)
    expect(next.components).toEqual([
      { kind: 'G', attached_to: 'Z2' },
      { kind: 'S', attached_to: 'Z1' },
    ])
    expect(compareWithSecond(next, label({ components: [{ kind: 'G', attached_to: 'Z2' }, { kind: 'S', attached_to: 'Z1' }] }), DRAFTER).ghosts).toEqual({})
  })
})
