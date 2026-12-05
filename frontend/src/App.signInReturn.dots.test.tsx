import { useUser } from '@clerk/react'
import { render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from './App'

// PR #480 review round 1, F1 (development agent's red test): a target whose path starts with
// "//" once its dot segments are removed is never handed to Clerk; the sign-in page returns to "/".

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

describe('the sign-in page refuses a target that leaves the site after dot segments (PR #480 F1)', () => {
  it.each(['/.//evil.example/x', '/..//evil.example/x', '/%2e//evil.example/x'])('returns to "/" for %s', async (target) => {
    signOut()
    renderAt(`/sign-in?redirect_url=${encodeURIComponent(target)}`)
    expect(await screen.findByText('clerk sign-in')).toBeInTheDocument()
    expect(returnTarget()).toBe('/')
  })
})
