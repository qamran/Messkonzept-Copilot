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
      // MKC-30.16 (the user's amendment): a plain lead line and the value; no "has no" wording
      title: { kind: 'differs', lead: 'claude-haiku-5.5 read:', value: 'Speicher mit Erzeugung', diff: expect.any(Array) },
      'meters.0.purpose': { kind: 'differs', lead: 'claude-haiku-5.5 read:', value: 'Einspeisung' },
      'meters.0.directions': { kind: 'differs', lead: 'claude-haiku-5.5 read:', value: 'Einspeisung' },
      'meters.1': { kind: 'only', lead: "not in claude-haiku-5.5's reading" },
      'components.0': { kind: 'only', lead: "not in claude-haiku-5.5's reading" },
      'lbs.0': { kind: 'only', lead: "not in claude-haiku-5.5's reading" },
      'footnotes.0': { kind: 'differs', lead: 'claude-haiku-5.5 read:', value: '*1) Erzeugung', diff: expect.any(Array) },
    })
    expect(Object.fromEntries(Object.entries(found.ghosts).map(([k, v]) => [k, v.map((g) => g.text)]))).toEqual({
      meters: ['claude-haiku-5.5 also read: meter S Erzeugung (Einspeisung), upstream Z1'],
      components: ['claude-haiku-5.5 also read: S on Z1'],
      lbs: ['claude-haiku-5.5 also read: 9992000000026'],
      footnotes: ['claude-haiku-5.5 also read: *2) Wechselrichter'],
    })
    expect(found.counts).toEqual({ differs: 4, only: 3, missing: 4 })
  })

  it('pairs differing applications by similarity (MKC-30.16); the rest are only here or missing', () => {
    const here = toForm(label({ applications: ['PV-Anlagen mit Speicher', 'Speicher', 'KWK'] }))
    const found = compareWithSecond(here, label({ applications: ['Speicher', 'PV-Anlagen mit Batteriespeicher'] }), DRAFTER)
    expect(found.marks['applications.0']).toMatchObject({
      kind: 'differs',
      value: 'PV-Anlagen mit Batteriespeicher',
    })
    expect(found.marks['applications.1']).toBeUndefined()
    expect(found.marks['applications.2']).toEqual({ kind: 'only', lead: "not in claude-haiku-5.5's reading" })
    expect(found.ghosts.applications).toBeUndefined()
  })

  it("pairs the user's footnote example into one differing item with a word diff (MKC-30.16)", () => {
    const wonder =
      '*1) Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei: - Anlagenzusammenfassungen nach KWKG - Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen'
    const haiku =
      'Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei Anlagenzusammenfassungen nach KWKG, Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen.'
    const found = compareWithSecond(toForm(label({ footnotes: [wonder] })), label({ footnotes: [haiku] }), DRAFTER)
    const mark = found.marks['footnotes.0']
    expect(mark?.kind).toBe('differs')
    expect(mark?.diff?.filter((p) => p.kind === 'only').map((p) => p.token)).toEqual(['*1)', ':', '-', '-'])
    expect(mark?.diff?.filter((p) => p.kind === 'missing').map((p) => p.token)).toEqual([',', '.'])
    expect(found.ghosts.footnotes).toBeUndefined()
  })

  it('keeps an unrelated pair apart (MKC-30.16)', () => {
    const found = compareWithSecond(
      toForm(label({ footnotes: ['*1) Der Anschluss weiterer Anlagen ist möglich.'] })),
      label({ footnotes: ['Wechselrichter mit eigenem Zähler.'] }),
      DRAFTER,
    )
    expect(found.marks['footnotes.0']?.kind).toBe('only')
    expect(found.ghosts.footnotes?.map((g) => g.text)).toEqual(['claude-haiku-5.5 also read: Wechselrichter mit eigenem Zähler.'])
  })

  it('compares the condition and rationale of an LBS code both have (MKC-30.16)', () => {
    const lbs = (condition: string | null, rationale: string) => [
      { code: '9992000000034', condition, provenance: 'stated', rationale },
    ]
    const found = compareWithSecond(
      toForm(label({ lbs: lbs('mit gemessener Erzeugung', 'printed in the bullet') })),
      label({ lbs: lbs(null, 'printed in the LBS bullet') }),
      DRAFTER,
    )
    expect(found.marks['lbs.0.condition']).toMatchObject({ kind: 'differs' })
    // MKC-30.17 (the user's amendment): the rationale is the drafter's own words, never compared
    expect(found.marks['lbs.0.rationale']).toBeUndefined()
    expect(found.marks['lbs.0']).toBeUndefined()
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
