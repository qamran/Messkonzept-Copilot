import { describe, expect, it } from 'vitest'

import { checkKey, keyEntryOf, withKey } from './messkonzept'

// MKC-488 item 1 (decision 207, development agent): the key entered in the revise form for a
// stored body whose key can't be read.

const DOC = 'a'.repeat(64)
const RIGHT = { operator: 'stromnetz-berlin', number: '3', document: DOC, page: '3' }

describe('keyEntryOf', () => {
  it('takes the stored body’s readable parts first', () => {
    const body = { operator: 'netze-bw', number: '12', source: { document: 'b'.repeat(64), page: 4 } }
    expect(keyEntryOf(body, '3', DOC)).toEqual({ operator: 'netze-bw', number: '12', document: 'b'.repeat(64), page: '4' })
  })

  it.each([
    ['a string', 'a string'],
    ['a list', ['a']],
    ['odd parts', { operator: { id: 'x' }, number: ['3'], source: { document: 5, page: 0 } }],
    ['a page that is not whole', { source: { page: 2.5 } }],
    ['a page as text', { source: { page: '3' } }],
  ])('falls back to the record’s key for %s, operator and page empty', (_name, body) => {
    expect(keyEntryOf(body, '3', DOC)).toEqual({ operator: '', number: '3', document: DOC, page: '' })
  })
})

describe('checkKey', () => {
  it('accepts a complete key', () => {
    expect(checkKey(RIGHT)).toEqual({})
  })

  it.each([
    ['operator', { ...RIGHT, operator: '  ' }, 'key.operator'],
    ['number', { ...RIGHT, number: '' }, 'key.number'],
    ['document', { ...RIGHT, document: ' ' }, 'key.document'],
    ['page empty', { ...RIGHT, page: '' }, 'key.page'],
    ['page 0', { ...RIGHT, page: '0' }, 'key.page'],
    ['page -1', { ...RIGHT, page: '-1' }, 'key.page'],
    ['page 2.5', { ...RIGHT, page: '2.5' }, 'key.page'],
    ['page as words', { ...RIGHT, page: 'drei' }, 'key.page'],
    ['page 1e2', { ...RIGHT, page: '1e2' }, 'key.page'],
  ])('marks %s', (_name, entry, path) => {
    expect(Object.keys(checkKey(entry))).toEqual([path])
  })

  it('accepts a page with spaces around it', () => {
    expect(checkKey({ ...RIGHT, page: ' 7 ' })).toEqual({})
  })
})

describe('withKey', () => {
  it('puts the trimmed key into the label, the page as a number', () => {
    const label = { operator: '', number: '', title: 'T', meters: [] }
    expect(withKey(label, { operator: ' stromnetz-berlin ', number: ' 3 ', document: ` ${DOC} `, page: ' 7 ' })).toEqual({
      operator: 'stromnetz-berlin',
      number: '3',
      title: 'T',
      meters: [],
      source: { document: DOC, page: 7 },
    })
  })
})
