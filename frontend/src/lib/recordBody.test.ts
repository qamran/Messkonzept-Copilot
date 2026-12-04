import { describe, expect, it } from 'vitest'

import { isRecordBody, keyReadable } from './recordBody'

// MKC-393 item 4 (development agent): the structural check behind "not a valid record".

const GOOD = {
  operator: 'stromnetz-berlin',
  number: '3',
  title: 'T',
  applications: ['A'],
  meters: [{ label: 'Z1', purpose: 'Bezug', directions: ['Bezug'], upstream: null, types: [{ band: 'b', type: 't' }] }],
  components: [{ kind: 'G', attached_to: 'Z1' }],
  formulas: [{ expression: 'Z1', provenance: 'printed' }],
  lbs: [{ code: '9992000000133', condition: null, provenance: 'stated', rationale: 'r' }],
  footnotes: ['F'],
  source: { document: 'd', page: 3 },
}

describe('isRecordBody', () => {
  it('accepts a complete body, one without formulas or types, and an LBS rationale of null', () => {
    expect(isRecordBody(GOOD)).toBe(true)
    expect(isRecordBody({ ...GOOD, formulas: undefined })).toBe(true)
    expect(isRecordBody({ ...GOOD, meters: [{ label: 'Z1', purpose: 'Bezug', directions: [], upstream: 'Z0' }] })).toBe(true)
    expect(isRecordBody({ ...GOOD, lbs: [{ code: '9992000000133', provenance: 'inferred', rationale: null }] })).toBe(true)
  })

  it.each([
    ['a missing title', { ...GOOD, title: undefined }],
    ['applications not texts', { ...GOOD, applications: [1] }],
    ['a meter without directions', { ...GOOD, meters: [{ label: 'Z1', purpose: 'Bezug', upstream: null }] }],
    ['a meter type without a band', { ...GOOD, meters: [{ ...GOOD.meters[0], types: [{ type: 't' }] }] }],
    ['a component without attached_to', { ...GOOD, components: [{ kind: 'G' }] }],
    ['a formula without provenance', { ...GOOD, formulas: [{ expression: 'Z1' }] }],
    ['an LBS entry with an unknown provenance', { ...GOOD, lbs: [{ code: '1', provenance: 'printed', rationale: 'r' }] }],
    ['an LBS entry with an object rationale', { ...GOOD, lbs: [{ code: '1', provenance: 'stated', rationale: { a: 1 } }] }],
    ['footnotes not a list', { ...GOOD, footnotes: 'F' }],
    ['a page that is not a whole number', { ...GOOD, source: { document: 'd', page: 1.5 } }],
    ['null', null],
  ])('refuses %s', (_name, body) => {
    expect(isRecordBody(body)).toBe(false)
  })
})

describe('keyReadable', () => {
  it('reads the number, operator, document and page as their types', () => {
    expect(keyReadable({ number: '3', operator: 'o', source: { document: 'd', page: 1 } })).toBe(true)
    expect(keyReadable({ number: '3', operator: 'o', source: { document: 'd', page: '1' } })).toBe(false)
    expect(keyReadable({ number: '3', operator: 'o', source: 5 })).toBe(false)
    expect(keyReadable({ number: 3, operator: 'o', source: { document: 'd', page: 1 } })).toBe(false)
    expect(keyReadable('a string')).toBe(false)
    // The schema's types: non-empty texts and a page of at least 1.
    expect(keyReadable({ number: '', operator: 'o', source: { document: 'd', page: 1 } })).toBe(false)
    expect(keyReadable({ number: '3', operator: '', source: { document: 'd', page: 1 } })).toBe(false)
    expect(keyReadable({ number: '3', operator: 'o', source: { document: '', page: 1 } })).toBe(false)
    expect(keyReadable({ number: '3', operator: 'o', source: { document: 'd', page: 0 } })).toBe(false)
  })
})
