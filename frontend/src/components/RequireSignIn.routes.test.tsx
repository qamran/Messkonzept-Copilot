import { useAuth, useUser } from '@clerk/react'
import { render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { apiFetch } from '@/lib/api'

// MKC-595 (review of PR #611, note 4): commit 886f7a5 put `/catalogue` and `/advisor` behind
// `RequireSignIn` (Feedback 1). A signed-out visitor gets the sign-in page, which returns to
// the route; the page is not shown and the API is not asked. Same shape as
// `OperatorsPage.route.test.tsx`. Added after the guard, so it was not red first.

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

function signOut() {
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: false } as unknown as AuthState)
  vi.mocked(useUser).mockReturnValue({ isLoaded: true, isSignedIn: false, user: null } as unknown as UserState)
  vi.mocked(apiFetch).mockImplementation(async () => Response.json([]))
}

afterEach(() => {
  vi.resetAllMocks()
  signInProps.length = 0
})

describe.each([
  ['/catalogue', /catalogue/i],
  ['/advisor', /advisor/i],
])('the %s route is behind RequireSignIn', (path, heading) => {
  it('sends a signed-out visitor to sign-in, returning to the route, without the page', async () => {
    signOut()
    render(
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>,
    )
    expect(await screen.findByText('clerk sign-in')).toBeInTheDocument()
    const props = signInProps.at(-1)
    expect(props?.forceRedirectUrl ?? props?.fallbackRedirectUrl).toBe(path)
    expect(screen.queryByRole('heading', { level: 1, name: heading })).not.toBeInTheDocument()
    expect(vi.mocked(apiFetch).mock.calls.filter(([p]) => String(p).startsWith('/api/'))).toHaveLength(0)
  })
})
