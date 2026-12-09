import { useAuth, useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { CATALOGUE, COMPARISON } from '@/pages/CataloguePage.fixtures'

import App from './App'

// MKC-41 red test (test agent): the route `/catalogue` serves the catalogue and comparison
// page to any signed-in user (not behind `RequireAdmin`: the backend lets any signed-in user
// read it, and MKC-43 makes it public), and the navigation links to it as "Catalogue".

vi.mock('@clerk/react', () => ({
  useAuth: vi.fn(),
  useUser: vi.fn(),
  getToken: vi.fn(async () => null),
  Show: ({ when, children }: { when: string; children: ReactNode }) =>
    when === 'signed-in' ? children : null,
  SignInButton: ({ children }: { children: ReactNode }) => children,
  UserButton: () => null,
}))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type UserState = ReturnType<typeof useUser>
type AuthState = ReturnType<typeof useAuth>

function signInWithoutAdminRole() {
  // MKC-595: RequireSignIn guards /catalogue and reads useAuth.
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: true } as unknown as AuthState)
  vi.mocked(useUser).mockReturnValue({
    isLoaded: true,
    isSignedIn: true,
    user: { publicMetadata: {} },
  } as unknown as UserState)
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/catalogue') return Response.json(CATALOGUE)
    if (path === '/api/catalogue/comparison') return Response.json(COMPARISON)
    return Response.json([])
  })
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

afterEach(() => vi.resetAllMocks())

describe('the /catalogue route (MKC-41)', () => {
  it('shows the catalogue to a signed-in user without the admin role', async () => {
    signInWithoutAdminRole()
    renderAt('/catalogue')

    expect(await screen.findByRole('heading', { level: 1, name: /catalogue/i })).toBeInTheDocument()
    expect(await screen.findByRole('table', { name: /lbs comparison/i })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Admin role required' })).not.toBeInTheDocument()
  })

  it('links to the catalogue from the navigation', () => {
    signInWithoutAdminRole()
    renderAt('/catalogue') // the home page needs more of Clerk than this mock gives

    expect(screen.getByRole('link', { name: 'Catalogue' })).toHaveAttribute('href', '/catalogue')
  })

  it('keeps the Catalogue link top level, outside the admin menu (MKC-595.3)', () => {
    signInWithoutAdminRole()
    renderAt('/catalogue')

    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Catalogue' })).toHaveAttribute('href', '/catalogue')
    expect(within(nav).getByRole('link', { name: 'Catalogue' })).toHaveAttribute('aria-current', 'page')
    // a user without the admin role sees no Admin menu at all
    expect(screen.queryByRole('button', { name: 'Admin' })).not.toBeInTheDocument()
    // nor the admin pages Review and Runs (the user, 08.12.2026)
    expect(within(nav).queryByRole('link', { name: 'Review' })).not.toBeInTheDocument()
    expect(within(nav).queryByRole('link', { name: 'Runs' })).not.toBeInTheDocument()
  })
})
