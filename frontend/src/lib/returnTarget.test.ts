import { describe, expect, it } from 'vitest'

import { safeReturnTarget, signInPath } from './returnTarget'

// MKC-393 item 2 (development agent): the checked target and the sign-in path round trip.

describe('safeReturnTarget', () => {
  it.each([null, undefined, '', 'runs', 'https://evil.example', '//evil.example', String.raw`/\evil.example`])(
    'falls back to "/" for %s',
    (target) => {
      expect(safeReturnTarget(target)).toBe('/')
    },
  )

  it('keeps a same-site path with its query and hash', () => {
    expect(safeReturnTarget('/review?mode=records&key=11#history')).toBe('/review?mode=records&key=11#history')
  })
})

describe('signInPath', () => {
  it('carries the target encoded in redirect_url', () => {
    const path = signInPath('/advisor/rules?rule=a&b=c#h')
    expect(path).toBe('/sign-in?redirect_url=%2Fadvisor%2Frules%3Frule%3Da%26b%3Dc%23h')
    expect(new URLSearchParams(path.split('?')[1]).get('redirect_url')).toBe('/advisor/rules?rule=a&b=c#h')
  })
})
