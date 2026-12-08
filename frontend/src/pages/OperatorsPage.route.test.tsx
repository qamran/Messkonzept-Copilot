import { useAuth, useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { apiFetch } from '@/lib/api'
import { CATALOGUE, COMPARISON } from '@/pages/CataloguePage.fixtures'

import { OPERATORS } from './OperatorsPage.fixtures'

// MKC-595.15 red tests (test agent), issue #610 success criteria 1 and 3: the route
// `/operators` is behind `RequireSignIn` (signed out: the sign-in page, which returns to
// `/operators`; the page is not shown and the API is not asked). It is linked as
// "Operators and sources" from the Catalogue page (any signed-in user) and from the Admin menu.

const signInProps = vi.hoisted(() => [] as Record<string, unknown>[])

vi.mock('@clerk/react', () => ({
  useAuth: vi.fn(),
  useUser: vi.fn(),
  getToken: vi.fn(async () => null),
  Show: ({ when, children }: { when: string; children: ReactNode }) =>
    when === 'signed-in' ? children : null,
  SignInButton: ({ children }: { children: ReactNode }) => children,
  UserButton: () => null,
  SignIn: (props: Record<string, unknown>) => {
    signInProps.push(props)
    return <p>clerk sign-in</p>
  },
}))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type UserState = ReturnType<typeof useUser>
type AuthState = ReturnType<typeof useAuth>

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/operators') return Response.json(OPERATORS)
    if (path === '/api/catalogue') return Response.json(CATALOGUE)
    if (path === '/api/catalogue/comparison') return Response.json(COMPARISON)
    if (path === '/api/admin/backup-status') {
      return Response.json({ state: 'never', last_run: null, last_success: null, stale: true })
    }
    if (path === '/api/admin/ping') return Response.json({ status: 'ok' })
    return Response.json([])
  })
}

function signIn(role?: string) {
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: true } as unknown as AuthState)
  vi.mocked(useUser).mockReturnValue({
    isLoaded: true,
    isSignedIn: true,
    user: { publicMetadata: role ? { role } : {} },
  } as unknown as UserState)
  serve()
}

function signOut() {
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: false } as unknown as AuthState)
  vi.mocked(useUser).mockReturnValue({ isLoaded: true, isSignedIn: false, user: null } as unknown as UserState)
  serve()
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

const operatorCalls = () => vi.mocked(apiFetch).mock.calls.filter(([p]) => String(p).startsWith('/api/operators'))

afterEach(() => {
  vi.resetAllMocks()
  signInProps.length = 0
})

describe('the /operators route (MKC-595.15)', () => {
  it('sends a signed-out visitor to sign-in, returning to /operators, without the page', async () => {
    signOut()
    renderAt('/operators')
    expect(await screen.findByText('clerk sign-in')).toBeInTheDocument()
    const props = signInProps.at(-1)
    expect(props?.forceRedirectUrl ?? props?.fallbackRedirectUrl).toBe('/operators')
    expect(screen.queryByRole('heading', { name: 'Operators and sources' })).not.toBeInTheDocument()
    expect(operatorCalls()).toHaveLength(0)
  })

  it('is linked from the Catalogue page for a signed-in user without the admin role', async () => {
    signIn()
    renderAt('/catalogue')
    await screen.findByRole('heading', { level: 1, name: /catalogue/i })
    // A non-admin has no Admin menu, so this link is the Catalogue page's own.
    expect(screen.queryByRole('button', { name: 'Admin' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Operators and sources' })).toHaveAttribute('href', '/operators')
  })

  it('is linked from the Admin menu', async () => {
    signIn('admin')
    renderAt('/admin')
    await userEvent.setup().click(screen.getByRole('button', { name: 'Admin' }))
    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Operators and sources' })).toHaveAttribute('href', '/operators')
  })
})
