import { useAuth } from '@clerk/react'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { HomePage } from './HomePage'

// MKC-438 red test (test agent), item 1 (coordinator ruling 2): the home page links the public
// demo at `/demo`, also for a visitor who is signed out. Rendered inside a router, so the link
// may be a router `Link` or a plain anchor.

vi.mock('@clerk/react', () => ({ useAuth: vi.fn() }))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type AuthState = ReturnType<typeof useAuth>

afterEach(() => vi.resetAllMocks())

describe('HomePage demo link (MKC-438)', () => {
  it('links the public demo for a signed-out visitor', () => {
    vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: false } as unknown as AuthState)
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    )

    expect(screen.getByRole('link', { name: /demo/i })).toHaveAttribute('href', '/demo')
    expect(apiFetch).not.toHaveBeenCalled()
  })
})
