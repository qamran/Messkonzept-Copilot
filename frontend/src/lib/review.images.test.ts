import { getToken } from '@clerk/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { loadImage, MAX_PARALLEL_IMAGES } from './review'

// MKC-30.8 (the user's /review bug, 01.12.2026): the blind panel asked for every source region
// at once. The browser sends a few at a time; the rest waited with a token read at the start,
// which had expired (Clerk tokens live 60 s) when the request finally went out: 401.

vi.mock('@clerk/react', () => ({ getToken: vi.fn() }))

const fetchMock = vi.fn<typeof fetch>()

function png(): Response {
  return new Response(new Blob([new Uint8Array([1])], { type: 'image/png' }))
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  URL.createObjectURL = vi.fn(() => 'blob:region')
})

afterEach(() => {
  vi.unstubAllGlobals()
  fetchMock.mockReset()
  vi.mocked(getToken).mockReset()
})

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve()
}

describe('loadImage (MKC-30.8)', () => {
  it('retries a 401 once with a fresh token', async () => {
    vi.mocked(getToken).mockResolvedValueOnce('tok_old').mockResolvedValueOnce('tok_new')
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 401 })).mockResolvedValueOnce(png())

    await expect(loadImage('/api/review/blind/k/region')).resolves.toBe('blob:region')

    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(vi.mocked(getToken).mock.calls[1]).toEqual([{ skipCache: true }])
    expect(new Headers(fetchMock.mock.calls[1][1]?.headers).get('Authorization')).toBe('Bearer tok_new')
  })

  it('gives up after one retry', async () => {
    vi.mocked(getToken).mockResolvedValue('tok')
    fetchMock.mockImplementation(async () => new Response(null, { status: 401 }))

    await expect(loadImage('/api/review/7/region')).resolves.toBeNull()

    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('does not retry a 404', async () => {
    vi.mocked(getToken).mockResolvedValue('tok')
    fetchMock.mockImplementation(async () => new Response(null, { status: 404 }))

    await expect(loadImage('/api/review/7/region')).resolves.toBeNull()

    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('sends at most a few images at a time and reads each token when its request goes out', async () => {
    vi.mocked(getToken).mockResolvedValue('tok')
    const pending: Array<(response: Response) => void> = []
    fetchMock.mockImplementation(() => new Promise<Response>((resolve) => pending.push(resolve)))

    const loads = Array.from({ length: 12 }, (_, n) => loadImage(`/api/review/blind/k${n}/region`))
    await settle()

    expect(MAX_PARALLEL_IMAGES).toBeGreaterThan(0)
    expect(MAX_PARALLEL_IMAGES).toBeLessThanOrEqual(6)
    expect(fetchMock).toHaveBeenCalledTimes(MAX_PARALLEL_IMAGES)
    expect(getToken).toHaveBeenCalledTimes(MAX_PARALLEL_IMAGES)

    pending.shift()?.(png())
    await settle()
    expect(fetchMock).toHaveBeenCalledTimes(MAX_PARALLEL_IMAGES + 1)
    expect(getToken).toHaveBeenCalledTimes(MAX_PARALLEL_IMAGES + 1)

    while (pending.length > 0 || fetchMock.mock.calls.length < 12) {
      pending.shift()?.(png())
      await settle()
    }
    await expect(Promise.all(loads)).resolves.toHaveLength(12)
  })

  it('frees its slot when a request fails', async () => {
    vi.mocked(getToken).mockResolvedValue('tok')
    fetchMock.mockImplementation(async () => {
      throw new TypeError('network down')
    })

    const loads = Array.from({ length: MAX_PARALLEL_IMAGES + 2 }, () => loadImage('/api/review/7/region'))
    const results = await Promise.allSettled(loads)

    expect(results.every((r) => r.status === 'rejected')).toBe(true)
    expect(fetchMock).toHaveBeenCalledTimes(MAX_PARALLEL_IMAGES + 2)
  })
})
