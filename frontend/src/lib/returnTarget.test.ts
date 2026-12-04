import { describe, expect, it } from 'vitest'

import { safeReturnTarget, signInPath } from './returnTarget'

// MKC-393 item 2 (development agent): the checked target and the sign-in path round trip.

describe('safeReturnTarget', () => {
  it.each([
    null,
    undefined,
    '',
    'runs',
    'https://evil.example',
    '//evil.example',
    String.raw`/\evil.example`,
    '/\t/evil.example', // browsers drop tabs and newlines: "//evil.example"
    '/\n/evil.example',
    'javascript:alert(1)',
  ])(
    'falls back to "/" for %s',
    (target) => {
      expect(safeReturnTarget(target)).toBe('/')
    },
  )

  it('keeps a same-site path with its query and hash', () => {
    expect(safeReturnTarget('/review?mode=records&key=11#history')).toBe('/review?mode=records&key=11#history')
  })

  it('turns an absolute URL on this site into its path', () => {
    expect(safeReturnTarget(`${window.location.origin}/runs?x=1#h`)).toBe('/runs?x=1#h')
  })
})

describe('signInPath', () => {
  it('carries the target encoded in redirect_url', () => {
    const path = signInPath('/advisor/rules?rule=a&b=c#h')
    expect(path).toBe('/sign-in?redirect_url=%2Fadvisor%2Frules%3Frule%3Da%26b%3Dc%23h')
    expect(new URLSearchParams(path.split('?')[1]).get('redirect_url')).toBe('/advisor/rules?rule=a&b=c#h')
  })
})
