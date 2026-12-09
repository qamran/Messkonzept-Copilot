import { useAuth } from '@clerk/react'
import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { HomePage } from './HomePage'

vi.mock('@clerk/react', () => ({ useAuth: vi.fn() }))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type AuthState = ReturnType<typeof useAuth>

function mockAuth(isLoaded: boolean, isSignedIn: boolean) {
  vi.mocked(useAuth).mockReturnValue({ isLoaded, isSignedIn } as unknown as AuthState)
}

afterEach(() => vi.resetAllMocks())

describe('HomePage', () => {
  it('asks a signed-out user to sign in and calls no protected route', () => {
    mockAuth(true, false)
    render(<HomePage />)
    expect(screen.getByText(/You are signed out/)).toBeInTheDocument()
    expect(apiFetch).not.toHaveBeenCalled()
  })

  it('shows the product line, the public demo and Sign in to a signed-out visitor', () => {
    mockAuth(true, false)
    render(<HomePage />)
    expect(screen.getByText(/Messkonzept PDFs/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Try the public demo' })).toHaveAttribute('href', '/demo')
    expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/sign-in')
    expect(apiFetch).not.toHaveBeenCalled()
  })

  // MKC-595.4: the identity checks ("Signed in: what the backend sees") moved to AdminPage.test.tsx.
})
