import { describe, expect, it } from 'vitest'

import {
  checkForm,
  COMPONENT_KINDS,
  LabelRefused,
  normaliseCode,
  PURPOSES,
  serverErrors,
  toForm,
  toLabel,
} from './messkonzept'

// MKC-30.10: the blind label is a form. This module turns a template or a saved label into the
// form's state and back, normalises LBS codes typed as printed, and checks the form before it
// is sent (the server stays the authority).

const DOC = 'a'.repeat(64)

const TEMPLATE = {
  operator: 'stromnetz-berlin',
  number: '1',
  title: 'TODO: the title as printed',
  applications: [],
  meters: [{ label: 'TODO: Z1', purpose: 'Bezug', directions: ['Bezug'], upstream: null, types: [] }],
  components: [],
  formulas: [],
  lbs: [],
  footnotes: [],
  source: { document: DOC, page: 4 },
}

const LABEL = {
  operator: 'stromnetz-berlin',
  number: '3',
  title: 'Überschusseinspeisung',
  applications: ['PV-Anlagen', 'KWK-Anlagen'],
  meters: [
    { label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] },
    {
      label: 'Z2',
      purpose: 'Erzeugung',
      directions: ['Einspeisung'],
      upstream: 'Z1',
      types: [{ band: '<= 100 kW', type: 'mME' }],
    },
  ],
  components: [{ kind: 'G', attached_to: 'Z2' }],
  formulas: [{ expression: 'Z1 - Z2', provenance: 'derived' }],
  lbs: [{ code: '9992000000034', condition: null, provenance: 'stated', rationale: 'printed in the bullet' }],
  footnotes: ['*1) Wechselrichter'],
  source: { document: DOC, page: 3 },
}

describe('the enum lists (MKC-30.10)', () => {
  it('are the draft schema values, from one file', () => {
    expect(PURPOSES).toContain('Summenzähler')
    expect(COMPONENT_KINDS.map((k) => k.value)).toEqual(['G', 'B', 'WR', 'SE', 'SV', 'sVE', 'S'])
    expect(COMPONENT_KINDS.find((k) => k.value === 'WR')?.name).toMatch(/inverter/i)
  })
})

describe('normaliseCode', () => {
  it.each([
    ['9992 00000 003 4', '9992000000034'],
    ['LBS 9992 00000 003 4', '9992000000034'],
    ['9992000000034', '9992000000034'],
    [' 9992-00000-003-4 ', '9992000000034'],
  ])('reads %j as printed', (typed, code) => {
    expect(normaliseCode(typed)).toBe(code)
  })

  it.each(['9992 00000 003', '9992 00000 003 44', '', 'abc'])('refuses %j', (typed) => {
    expect(normaliseCode(typed)).toBeNull()
  })
})

describe('toForm and toLabel', () => {
  it('turns placeholders into empty fields with the placeholder as hint', () => {
    const form = toForm(TEMPLATE)
    expect(form.title).toBe('')
    expect(form.hints.title).toBe('the title as printed')
    expect(form.meters[0].label).toBe('')
    expect(form.hints['meters.0.label']).toBe('Z1')
    expect(form.source).toEqual({ document: DOC, page: 4 })
    expect(form.meters[0].purpose).toBe('Bezug')
  })

  it('gives a saved label back unchanged', () => {
    expect(toLabel(toForm(LABEL))).toEqual(LABEL)
  })

  it('normalises codes and saves an empty condition as null', () => {
    const form = toForm(LABEL)
    form.lbs[0].code = '9992 00000 003 4'
    form.lbs[0].condition = '  '
    expect((toLabel(form).lbs as unknown[])[0]).toEqual(LABEL.lbs[0])
  })

  it('leaves out source when the template has none', () => {
    const { source: _omit, ...withoutSource } = TEMPLATE
    void _omit
    const form = toForm(withoutSource)
    expect(form.source).toBeNull()
    expect(toLabel(form)).not.toHaveProperty('source')
  })
})

describe('checkForm', () => {
  it('passes a complete label', () => {
    expect(checkForm(toForm(LABEL))).toEqual({})
  })

  it('names each problem at its field', () => {
    const form = toForm(TEMPLATE)
    form.applications = ['']
    form.meters.push({ label: 'Z2', purpose: '', directions: [], upstream: 'Z9', types: [{ band: '', type: 'x' }] })
    form.components = [{ kind: '', attached_to: 'Z7' }]
    form.formulas = [{ expression: '', provenance: '' }]
    form.lbs = [{ code: '9992 00000 003', condition: '', provenance: '', rationale: '' }]
    const errors = checkForm(form)
    expect(Object.keys(errors).sort()).toEqual(
      [
        'applications.0',
        'components.0.attached_to',
        'components.0.kind',
        'formulas.0.expression',
        'formulas.0.provenance',
        'lbs.0.code',
        'lbs.0.provenance',
        'lbs.0.rationale',
        'meters.0.label',
        'meters.1.directions',
        'meters.1.purpose',
        'meters.1.types.0.band',
        'meters.1.upstream',
        'title',
      ].sort(),
    )
    expect(errors['lbs.0.code']).toMatch(/13 digits/)
  })

  it('needs at least one meter and refuses a TODO: left in a field', () => {
    const form = toForm(LABEL)
    form.meters = []
    form.components = []
    form.title = 'TODO: the title'
    const errors = checkForm(form)
    expect(errors.meters).toMatch(/meter/i)
    expect(errors.title).toMatch(/TODO:/)
  })

  it('refuses two meters with one label', () => {
    const form = toForm(LABEL)
    form.meters[1].label = 'Z1'
    form.meters[1].upstream = null
    form.components = []
    expect(checkForm(form)['meters.1.label']).toMatch(/twice|unique|already/i)
  })
})

describe('serverErrors', () => {
  it('maps a 422 detail to fields where its loc allows', () => {
    const refused = new LabelRefused(422, [
      { loc: ['body', 'label', 'meters', 0, 'label'], msg: 'String should have at least 1 character' },
      { loc: ['body'], msg: 'Field required' },
    ])
    expect(serverErrors(refused)).toEqual({
      'meters.0.label': 'String should have at least 1 character',
      '': 'Field required',
    })
  })

  it('keeps a plain message for the whole form', () => {
    expect(serverErrors(new LabelRefused(404, ['unknown key']))).toEqual({ '': 'unknown key' })
    expect(serverErrors(new LabelRefused(422, 'replace every TODO: placeholder first'))).toEqual({
      '': 'replace every TODO: placeholder first',
    })
    expect(serverErrors(new Error('network down'))).toEqual({ '': 'network down' })
  })
})
