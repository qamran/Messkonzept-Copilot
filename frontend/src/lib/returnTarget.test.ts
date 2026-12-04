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

  // PR #480 review round 1, F1: dot segments are removed by the URL parser, so these keep this
  // origin while parsed but their path starts with "//": as a returned value they leave the site.
  it.each([
    '/.//evil.example/x',
    '/..//evil.example/x',
    '/%2e//evil.example/x',
    '/x/..//evil.example/x',
    '/./\\/evil.example',
    '/.\\/evil.example',
    '/./\\evil.example',
    '/x/..\\\\evil.example',
  ])('never returns a target that leaves the site after dot segments: %s', (target) => {
    const result = safeReturnTarget(target)
    expect(result.startsWith('//') || result.startsWith('/\\')).toBe(false)
    expect(new URL(result, window.location.origin).origin).toBe(window.location.origin)
    expect(result).toBe('/')
  })

  it('never returns a same-origin absolute URL whose path starts with "//"', () => {
    expect(safeReturnTarget(`${window.location.origin}//evil.example/x`)).toBe('/')
  })

  it('keeps a same-site path with a dot segment that stays on the site', () => {
    expect(safeReturnTarget('/x/../runs?y=1')).toBe('/runs?y=1')
  })
})

describe('signInPath', () => {
  it('carries the target encoded in redirect_url', () => {
    const path = signInPath('/advisor/rules?rule=a&b=c#h')
    expect(path).toBe('/sign-in?redirect_url=%2Fadvisor%2Frules%3Frule%3Da%26b%3Dc%23h')
    expect(new URLSearchParams(path.split('?')[1]).get('redirect_url')).toBe('/advisor/rules?rule=a&b=c#h')
  })
})
