import { useUser } from '@clerk/react'
import { render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { CATALOGUE, COMPARISON, EXAMPLES } from '@/pages/demo/DemoPage.fixtures'

import App from './App'

// MKC-43 red test (test agent): the route `/demo` shows the public demo to a signed-out
// visitor (no sign-in, no admin role); its requests go to `/api/public/*` with no token.
// The version check of the shell (`apiFetch('/api/version')`) is not the page's.

vi.mock('@clerk/react', () => ({
  useUser: vi.fn(),
  getToken: vi.fn(async () => null),
  Show: ({ when, children }: { when: string; children: ReactNode }) =>
    when === 'signed-out' ? children : null,
  SignInButton: ({ children }: { children: ReactNode }) => children,
  UserButton: () => null,
}))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type UserState = ReturnType<typeof useUser>
const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  vi.mocked(useUser).mockReturnValue({ isLoaded: true, isSignedIn: false, user: null } as unknown as UserState)
  vi.mocked(apiFetch).mockImplementation(async () => Response.json({}))
  fetchMock.mockImplementation(async (input) => {
    const url = String(input)
    if (url.endsWith('/api/public/catalogue')) return Response.json(CATALOGUE)
    if (url.endsWith('/api/public/comparison')) return Response.json(COMPARISON)
    if (url.endsWith('/api/public/examples')) return Response.json(EXAMPLES)
    return new Response('{}', { status: 404 })
  })
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.resetAllMocks()
})

describe('the /demo route (MKC-43)', () => {
  it('shows the demo to a signed-out visitor', async () => {
    render(
      <MemoryRouter initialEntries={['/demo']}>
        <App />
      </MemoryRouter>,
    )

    expect(await screen.findByRole('heading', { level: 1, name: /demo/i })).toBeInTheDocument()
    expect(await screen.findByRole('region', { name: /advisor examples/i })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Admin role required' })).not.toBeInTheDocument()

    const publicCalls = fetchMock.mock.calls.filter(([url]) => String(url).includes('/api/public/'))
    expect(publicCalls.length).toBeGreaterThanOrEqual(3)
    for (const [, init] of publicCalls) {
      expect(new Headers(init?.headers).has('Authorization')).toBe(false)
    }
    expect(vi.mocked(apiFetch).mock.calls.every(([path]) => !String(path).startsWith('/api/public'))).toBe(true)
  })
})
