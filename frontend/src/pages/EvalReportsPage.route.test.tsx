import { useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { apiFetch } from '@/lib/api'

// MKC-42 red tests (test agent), ruling F2: the route `/eval/reports` serves the eval report
// page behind `RequireAdmin`, the same sign-in as the review pages; the navigation links to
// it as "Eval reports". The page needs no backend route (ruling F1): it calls no `/api/eval`.

vi.mock('@clerk/react', () => ({
  useUser: vi.fn(),
  getToken: vi.fn(async () => null),
  Show: ({ when, children }: { when: string; children: ReactNode }) =>
    when === 'signed-in' ? children : null,
  SignInButton: ({ children }: { children: ReactNode }) => children,
  UserButton: () => null,
  SignIn: () => <p>clerk sign-in</p>,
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

const PAGE = { level: 1, name: /^eval reports$/i } as const

afterEach(() => vi.resetAllMocks())

describe('the /eval/reports route (MKC-42)', () => {
  it('shows the eval report page to an admin, without a backend call', async () => {
    signIn('admin')
    renderAt('/eval/reports')
    expect(await screen.findByRole('heading', PAGE)).toBeInTheDocument()
    expect(vi.mocked(apiFetch).mock.calls.filter(([p]) => String(p).startsWith('/api/eval'))).toHaveLength(0)
  })

  it('shows the committed reports through the route (E1 is committed)', async () => {
    signIn('admin')
    renderAt('/eval/reports')
    const e1 = await screen.findByRole('region', { name: /^E1\b/i })
    expect(e1).not.toHaveTextContent(/no report yet/i)
    expect(e1).toHaveTextContent(/\d\d\.\d\d\.\d{4}\s*\d\d:\d\d/)
  })

  it('blocks a signed-in user without the admin role', async () => {
    signIn()
    renderAt('/eval/reports')
    expect(await screen.findByRole('heading', { name: 'Admin role required' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', PAGE)).not.toBeInTheDocument()
  })

  it('sends a signed-out visitor to the sign-in page', async () => {
    signOut()
    renderAt('/eval/reports')
    expect(await screen.findByText('clerk sign-in')).toBeInTheDocument()
    expect(screen.queryByRole('heading', PAGE)).not.toBeInTheDocument()
  })

  it('has a navigation link to the eval report page', async () => {
    signIn('admin')
    renderAt('/admin')
    // MKC-595.3: the admin pages sit in the admin-only Admin menu of the navigation.
    await userEvent.setup().click(screen.getByRole('button', { name: 'Admin' }))
    // MKC-595.10: the Admin page itself now links to the admin areas, so the link is looked up in the main navigation.
    expect(within(screen.getByRole('navigation', { name: 'Main' })).getByRole('link', { name: /^eval reports$/i })).toHaveAttribute('href', '/eval/reports')
  })
})
