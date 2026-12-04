import { useUser } from '@clerk/react'
import { render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from './App'

// MKC-393 item 2, red tests (test agent; coordinator ruling 3, PR #378 review note 2):
// `RequireAdmin`'s bounce to `/sign-in` keeps the full path and query (`?rule=...`) as the
// return target, and the sign-in page returns there after sign-in.
//
// Pinned: the route pair end to end. A signed-out visit to an admin page lands on the sign-in
// route, whose Clerk `<SignIn>` gets the full path, query and hash as its redirect target
// (`forceRedirectUrl` or `fallbackRedirectUrl`; how the target travels from the guard to the
// sign-in page is free: router state or a query parameter such as Clerk's `redirect_url`).
// A visit to the sign-in page without a target still returns to "/". A target that is not a
// path on this site ("https://...", "//host") is never used.

const signInProps = vi.hoisted(() => [] as Record<string, unknown>[])

vi.mock('@clerk/react', () => ({
  useUser: vi.fn(),
  getToken: vi.fn(async () => null),
  Show: ({ when, children }: { when: string; children: ReactNode }) => (when === 'signed-out' ? children : null),
  SignInButton: ({ children }: { children: ReactNode }) => children,
  UserButton: () => null,
  SignIn: (props: Record<string, unknown>) => {
    signInProps.push(props)
    return <p>clerk sign-in</p>
  },
}))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type UserState = ReturnType<typeof useUser>

function signOut() {
  vi.mocked(useUser).mockReturnValue({ isLoaded: true, isSignedIn: false, user: null } as unknown as UserState)
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

/** Where Clerk's `<SignIn>` sends the user after sign-in, as the last render passed it. */
function returnTarget(): unknown {
  const props = signInProps.at(-1)
  expect(props).toBeDefined()
  return props?.forceRedirectUrl ?? props?.fallbackRedirectUrl
}

afterEach(() => {
  vi.resetAllMocks()
  signInProps.length = 0
})

describe('the sign-in bounce keeps the return target (MKC-393 item 2)', () => {
  it('returns to the open rule: path and query', async () => {
    signOut()
    renderAt('/advisor/rules?rule=stromnetz-berlin-1-2-prose')
    expect(await screen.findByText('clerk sign-in')).toBeInTheDocument()
    expect(returnTarget()).toBe('/advisor/rules?rule=stromnetz-berlin-1-2-prose')
  })

  it('returns to the review page with its mode, key and hash', async () => {
    signOut()
    renderAt('/review?mode=records&key=11#history')
    expect(await screen.findByText('clerk sign-in')).toBeInTheDocument()
    expect(returnTarget()).toBe('/review?mode=records&key=11#history')
  })

  it('returns to a page without a query by its path', async () => {
    signOut()
    renderAt('/runs')
    expect(await screen.findByText('clerk sign-in')).toBeInTheDocument()
    expect(returnTarget()).toBe('/runs')
  })

  it('returns to "/" from a sign-in visit without a target', async () => {
    signOut()
    renderAt('/sign-in')
    expect(await screen.findByText('clerk sign-in')).toBeInTheDocument()
    expect(returnTarget()).toBe('/')
  })

  it.each(['https://evil.example/x', '//evil.example/x', 'javascript:alert(1)'])(
    'never returns to %s, a target off this site',
    async (target) => {
      signOut()
      renderAt(`/sign-in?redirect_url=${encodeURIComponent(target)}`)
      expect(await screen.findByText('clerk sign-in')).toBeInTheDocument()
      expect(returnTarget()).toBe('/')
    },
  )
})
