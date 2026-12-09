import { useAuth, useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { apiFetch } from '@/lib/api'

// MKC-615 red tests (test agent): the public showcase page ("How it's built") is the route
// `/about`, outside RequireSignIn and RequireAdmin. Pinned: a signed-out visitor sees the page
// (a level-1 heading, no Clerk sign-in); the main navigation links `/about` signed out and
// signed in (the link name is free); the signed-out Home has a link to `/about`.

const auth = vi.hoisted(() => ({ signedIn: false }))

vi.mock('@clerk/react', () => ({
  useAuth: vi.fn(),
  useUser: vi.fn(),
  getToken: vi.fn(async () => null),
  Show: ({ when, children }: { when: string; children: ReactNode }) =>
    (when === 'signed-in') === auth.signedIn ? children : null,
  SignInButton: ({ children }: { children: ReactNode }) => children,
  UserButton: () => null,
  SignIn: () => <p>clerk sign-in</p>,
}))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type UserState = ReturnType<typeof useUser>
type AuthState = ReturnType<typeof useAuth>

function session(signedIn: boolean) {
  auth.signedIn = signedIn
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: signedIn } as unknown as AuthState)
  vi.mocked(useUser).mockReturnValue({
    isLoaded: true,
    isSignedIn: signedIn,
    user: signedIn ? { publicMetadata: {} } : null,
  } as unknown as UserState)
  vi.mocked(apiFetch).mockImplementation(async () => Response.json([]))
}

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

afterEach(() => vi.resetAllMocks())

describe('the /about route (MKC-615)', () => {
  it('shows the showcase page to a signed-out visitor, without sign-in', async () => {
    session(false)
    renderAt('/about')

    expect(await screen.findByRole('heading', { level: 1 })).toBeInTheDocument()
    expect(screen.queryByText('clerk sign-in')).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Admin role required' })).not.toBeInTheDocument()
  })

  it.each([
    ['signed out', false],
    ['signed in', true],
  ])('links /about in the main navigation when %s', (_, signedIn) => {
    session(signedIn)
    renderAt('/about')

    const nav = screen.getByRole('navigation', { name: 'Main' })
    const hrefs = within(nav)
      .getAllByRole('link')
      .map((link) => link.getAttribute('href'))
    expect(hrefs).toContain('/about')
  })

  it('links /about from the signed-out Home', () => {
    session(false)
    renderAt('/')

    const main = screen.getByRole('main')
    const hrefs = within(main)
      .getAllByRole('link')
      .map((link) => link.getAttribute('href'))
    expect(hrefs).toContain('/about')
  })
})
