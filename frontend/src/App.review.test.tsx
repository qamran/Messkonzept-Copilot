import { useUser } from '@clerk/react'
import { render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import App from './App'

// MKC-29 red test (test agent): the route `/review` serves the review queue to admins only,
// behind `RequireAdmin` like `/admin`. The backend checks the role on every request too.

vi.mock('@clerk/react', () => ({
  useUser: vi.fn(),
  getToken: vi.fn(async () => null),
  Show: ({ when, children }: { when: string; children: ReactNode }) =>
    when === 'signed-in' ? children : null,
  SignInButton: ({ children }: { children: ReactNode }) => children,
  UserButton: () => null,
}))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type UserState = ReturnType<typeof useUser>

function signIn(role?: string) {
  vi.mocked(useUser).mockReturnValue({
    isLoaded: true,
    isSignedIn: true,
    user: { publicMetadata: role ? { role } : {} },
  } as unknown as UserState)
  vi.mocked(apiFetch).mockImplementation(async () => Response.json([]))
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

afterEach(() => vi.resetAllMocks())

describe('the /review route (MKC-29)', () => {
  it('shows the review queue to an admin', async () => {
    signIn('admin')
    renderAt('/review')
    expect(await screen.findByRole('heading', { name: /review queue/i })).toBeInTheDocument()
  })

  it('blocks a signed-in user without the admin role', async () => {
    signIn()
    renderAt('/review')
    expect(await screen.findByRole('heading', { name: 'Admin role required' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /review queue/i })).not.toBeInTheDocument()
    expect(vi.mocked(apiFetch).mock.calls.filter(([p]) => String(p).startsWith('/api/review'))).toHaveLength(0)
  })
})
