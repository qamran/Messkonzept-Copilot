import { describe, expect, it } from 'vitest'

import { CatalogueRefused, invalidBodyOf } from './catalogue'

// MKC-393 mutation pass, gap tests (test agent): `invalidBodyOf` reads only the admin 409 of an
// invalid stored body, and only when its `body_hash` is a string (the `If-Match` a revision sends).

const HASH = 'e'.repeat(64)
const detail = { message: 'invalid stored body', record_id: 21, body_hash: HASH, body: { number: '4' } }

describe('invalidBodyOf (MKC-393 item 5, mutation gaps)', () => {
  it('reads the 409 of an invalid stored body', () => {
    expect(invalidBodyOf(new CatalogueRefused(409, detail))).toEqual({ record_id: 21, body_hash: HASH, body: { number: '4' } })
  })

  it.each([400, 403, 404, 412, 422, 500])('is null for a %i, even with a body_hash in its detail', (status) => {
    expect(invalidBodyOf(new CatalogueRefused(status, detail))).toBeNull()
  })

  it.each([
    ['a number', 7],
    ['null', null],
    ['an object', { hash: HASH }],
  ])('is null for a 409 whose body_hash is %s', (_name, bodyHash) => {
    expect(invalidBodyOf(new CatalogueRefused(409, { ...detail, body_hash: bodyHash }))).toBeNull()
  })

  it('is null for an error that is not a catalogue refusal', () => {
    expect(invalidBodyOf(Object.assign(new Error('409'), { status: 409, detail }))).toBeNull()
  })
})
