import { getToken } from '@clerk/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { CATALOGUE, COMPARISON, EXAMPLES } from '@/pages/demo/DemoPage.fixtures'

import {
  fetchPublicCatalogue,
  fetchPublicComparison,
  fetchPublicExamples,
  publicFetch,
  type DemoExample,
} from './publicApi'

// MKC-43 red test (test agent): the public fetch helper of the demo (coordinator ruling 3).
// Pinned: `publicFetch(path)` reads only paths under `/api/public/` on `VITE_API_URL`, never
// asks Clerk for a token and sends no Authorization header, even for a signed-in visitor;
// `fetchPublicCatalogue`, `fetchPublicComparison` and `fetchPublicExamples` read
// `GET /api/public/catalogue`, `/comparison` and `/examples` (the examples unwrapped from
// `{examples}`) and throw with the status on an error.

vi.mock('@clerk/react', () => ({ getToken: vi.fn(async () => 'tok_signed_in') }))

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  fetchMock.mockImplementation(async (input) => {
    const url = String(input)
    if (url.endsWith('/api/public/catalogue')) return Response.json(CATALOGUE)
    if (url.endsWith('/api/public/comparison')) return Response.json(COMPARISON)
    if (url.endsWith('/api/public/examples')) return Response.json(EXAMPLES)
    return new Response('{}', { status: 404 })
  })
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

function sent(n = 0): { url: string; headers: Headers } {
  const [url, init] = fetchMock.mock.calls[n]
  return { url: String(url), headers: new Headers(init?.headers) }
}

describe('publicFetch', () => {
  it('sends no token, even for a signed-in visitor', async () => {
    await publicFetch('/api/public/catalogue')

    expect(sent().url).toBe('http://api.test/api/public/catalogue')
    expect(sent().headers.has('Authorization')).toBe(false)
    expect(getToken).not.toHaveBeenCalled()
  })

  it.each(['/api/catalogue', '/api/advisor/recommend', '/api/publicx', '//evil.test/api/public/x',
    'https://evil.test/api/public/catalogue'])('refuses %s', async (path) => {
    await expect(publicFetch(path)).rejects.toThrow()
    expect(fetchMock).not.toHaveBeenCalled()
  })
})

describe('the public readers', () => {
  it('read the catalogue, the comparison and the examples', async () => {
    expect(await fetchPublicCatalogue()).toEqual(CATALOGUE)
    expect(await fetchPublicComparison()).toEqual(COMPARISON)
    const examples: DemoExample[] = await fetchPublicExamples()
    expect(examples).toEqual(EXAMPLES.examples)

    expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual([
      'http://api.test/api/public/catalogue',
      'http://api.test/api/public/comparison',
      'http://api.test/api/public/examples',
    ])
    for (let n = 0; n < 3; n++) expect(sent(n).headers.has('Authorization')).toBe(false)
  })

  it('throw with the status', async () => {
    fetchMock.mockImplementation(async () => new Response('slow down', { status: 429 }))

    await expect(fetchPublicCatalogue()).rejects.toThrow(/429/)
    await expect(fetchPublicComparison()).rejects.toThrow(/429/)
    await expect(fetchPublicExamples()).rejects.toThrow(/429/)
  })
})
