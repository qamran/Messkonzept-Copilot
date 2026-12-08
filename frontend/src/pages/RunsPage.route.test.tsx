import { useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { apiFetch } from '@/lib/api'

// MKC-40 red test (test agent), ruling 1: the route `/runs` serves the runs page to admins
// only, behind `RequireAdmin` like `/admin` and `/review`; the navigation links to it. The
// backend checks the role on every request too.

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
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/admin/backup-status') {
      return Response.json({ state: 'never', last_run: null, last_success: null, stale: true })
    }
    if (path === '/api/admin/usage') return Response.json({ database_bytes: null, storage_bytes: null })
    if (path === '/api/admin/ping') return Response.json({ status: 'ok' })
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

describe('the /runs route (MKC-40)', () => {
  it('shows the runs page to an admin', async () => {
    signIn('admin')
    renderAt('/runs')
    expect(await screen.findByRole('heading', { level: 1, name: /runs/i })).toBeInTheDocument()
  })

  it('blocks a signed-in user without the admin role', async () => {
    signIn()
    renderAt('/runs')
    expect(await screen.findByRole('heading', { name: 'Admin role required' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { level: 1, name: /runs/i })).not.toBeInTheDocument()
    expect(vi.mocked(apiFetch).mock.calls.filter(([p]) => String(p).startsWith('/api/runs'))).toHaveLength(0)
  })

  it('has a navigation link to the runs page', async () => {
    signIn('admin')
    renderAt('/admin')
    // The user, 08.12.2026: Runs moved into the admin-only Admin menu of the navigation.
    await userEvent.setup().click(screen.getByRole('button', { name: 'Admin' }))
    // MKC-595.10: the Admin page itself now links to the admin areas, so the link is looked up in the main navigation.
    expect(within(screen.getByRole('navigation', { name: 'Main' })).getByRole('link', { name: /^runs$/i })).toHaveAttribute('href', '/runs')
  })
})
