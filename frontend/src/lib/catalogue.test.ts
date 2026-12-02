import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { CATALOGUE, COMPARISON } from '@/pages/CataloguePage.fixtures'

import { fetchCatalogue, fetchComparison, type Catalogue, type Comparison } from './catalogue'

// MKC-41 (feature 59), red tests (test agent): the catalogue client.
// Pinned: `fetchCatalogue()` reads GET /api/catalogue, `fetchComparison()` reads
// GET /api/catalogue/comparison (both read-only: no method other than GET, no body), each
// returns the JSON as typed (`Catalogue`, `Comparison`) and throws with the status on an error.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

function sent(): { path: string; init: RequestInit } {
  const [path, init] = vi.mocked(apiFetch).mock.calls[0]
  return { path, init: init ?? {} }
}

describe('the catalogue client (MKC-41)', () => {
  it('reads the records per operator from /api/catalogue', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json(CATALOGUE))

    const catalogue: Catalogue = await fetchCatalogue()

    const { path, init } = sent()
    expect(path).toBe('/api/catalogue')
    expect(init.method ?? 'GET').toBe('GET')
    expect(init.body).toBeUndefined()
    expect(catalogue).toEqual(CATALOGUE)
  })

  it('reads the rows by LBS code from /api/catalogue/comparison', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json(COMPARISON))

    const comparison: Comparison = await fetchComparison()

    const { path, init } = sent()
    expect(path).toBe('/api/catalogue/comparison')
    expect(init.method ?? 'GET').toBe('GET')
    expect(comparison).toEqual(COMPARISON)
  })

  it('throws with the backend status when a call fails', async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response('', { status: 401 }))
    await expect(fetchCatalogue()).rejects.toThrow(/401/)
    vi.mocked(apiFetch).mockResolvedValue(new Response('', { status: 500 }))
    await expect(fetchComparison()).rejects.toThrow(/500/)
  })
})
