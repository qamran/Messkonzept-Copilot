import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { sendToReview } from './advisorRules'

// MKC-37 (decision 110): "Send to review" posts to `POST /api/advisor/rules/{id}/review`, no body.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

describe('sendToReview (MKC-37)', () => {
  it('posts to the review path of the encoded id and returns the row', async () => {
    const row = { id: 'a/b', status: 'needs_review' }
    vi.mocked(apiFetch).mockResolvedValue(Response.json(row))

    expect(await sendToReview('a/b')).toEqual(row)

    const [path, init] = vi.mocked(apiFetch).mock.calls[0]
    expect(path).toBe('/api/advisor/rules/a%2Fb/review')
    expect(init?.method).toBe('POST')
    expect(init?.body).toBeUndefined()
  })

  it('throws with the backend status when the call fails', async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response('', { status: 409 }))
    await expect(sendToReview('x')).rejects.toThrow(/409/)
  })
})
