import { useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { apiFetch } from '@/lib/api'

import { MODELS_VIEW } from './ModelsPage.fixtures'

// MKC-595.14 red tests (test agent), issue #609 scope 6: the route `/admin/models` serves the
// "Models and prompts" page to admins only, behind `RequireAdmin`; the Admin menu links to it
// as "Models and prompts". A non-admin sees "Admin role required" and the page asks the
// backend nothing (the backend answers 403 too).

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
    if (path === '/api/admin/models') return Response.json(MODELS_VIEW)
    if (path === '/api/admin/backup-status') {
      return Response.json({ state: 'never', last_run: null, last_success: null, stale: true })
    }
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

const modelCalls = () => vi.mocked(apiFetch).mock.calls.filter(([p]) => String(p).startsWith('/api/admin/models'))

afterEach(() => vi.resetAllMocks())

describe('the /admin/models route (MKC-595.14)', () => {
  it('shows the Models and prompts page to an admin', async () => {
    signIn('admin')
    renderAt('/admin/models')
    expect(await screen.findByRole('heading', { level: 1, name: 'Models and prompts' })).toBeInTheDocument()
  })

  it('is hidden from a signed-in user without the admin role', async () => {
    signIn()
    renderAt('/admin/models')
    expect(await screen.findByRole('heading', { name: 'Admin role required' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { level: 1, name: 'Models and prompts' })).not.toBeInTheDocument()
    expect(modelCalls()).toHaveLength(0)
  })

  it('is linked from the Admin menu', async () => {
    signIn('admin')
    renderAt('/runs')
    await userEvent.setup().click(screen.getByRole('button', { name: 'Admin' }))
    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Models and prompts' })).toHaveAttribute('href', '/admin/models')
  })
})
