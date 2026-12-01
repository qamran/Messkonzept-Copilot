import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { RegionImage } from './RegionImage'

// MKC-30.8: a card's source region loads when the card comes near the view, not all ~60 at once.

const loadImage = vi.fn<(path: string) => Promise<string | null>>()
vi.mock('@/lib/review', () => ({ loadImage: (path: string) => loadImage(path) }))

type Callback = (entries: Array<{ isIntersecting: boolean }>) => void
const observers: Array<{ callback: Callback; disconnect: ReturnType<typeof vi.fn> }> = []

class FakeObserver {
  callback: Callback
  disconnect = vi.fn()
  observe = vi.fn()
  unobserve = vi.fn()
  constructor(callback: Callback) {
    this.callback = callback
    observers.push(this)
  }
}

beforeEach(() => {
  loadImage.mockResolvedValue('blob:region')
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  loadImage.mockReset()
  observers.length = 0
})

describe('RegionImage (MKC-30.8)', () => {
  it('waits until the card is near the view', async () => {
    vi.stubGlobal('IntersectionObserver', FakeObserver)
    render(<RegionImage path="/api/review/blind/k/region" alt="Source region of k" />)

    expect(loadImage).not.toHaveBeenCalled()
    expect(observers).toHaveLength(1)

    await act(async () => observers[0].callback([{ isIntersecting: true }]))

    expect(loadImage).toHaveBeenCalledWith('/api/review/blind/k/region')
    expect(await screen.findByRole('img', { name: 'Source region of k' })).toHaveAttribute('src', 'blob:region')
    expect(observers[0].disconnect).toHaveBeenCalled()
  })

  it('loads at once where the browser has no IntersectionObserver', async () => {
    vi.stubGlobal('IntersectionObserver', undefined)
    render(<RegionImage path="/api/review/7/region" alt="Source region of draft 7" />)

    expect(await screen.findByRole('img', { name: 'Source region of draft 7' })).toBeInTheDocument()
    expect(loadImage).toHaveBeenCalledTimes(1)
  })
})
