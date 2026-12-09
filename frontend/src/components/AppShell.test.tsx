import { useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AppShell } from './AppShell'

vi.mock('@clerk/react', () => ({
  // MKC-595.3: the shell reads the role (the Admin menu and the open-work strip are admin only).
  // MKC-595.12: signed out by default; the navigation tests sign in (item 2).
  useUser: vi.fn(),
  getToken: async () => null,
  Show: ({ when, children }: { when: string; children: React.ReactNode }) =>
    when === 'signed-out' ? children : null,
  SignInButton: ({ children }: { children: React.ReactNode }) => children,
  UserButton: () => null,
}))

type UserState = ReturnType<typeof useUser>

function signedIn(yes: boolean) {
  vi.mocked(useUser).mockReturnValue(
    (yes
      ? { isLoaded: true, isSignedIn: true, user: { publicMetadata: {} } }
      : { isLoaded: true, isSignedIn: false, user: null }) as unknown as UserState,
  )
}

beforeEach(() => signedIn(false))

function renderAt(path = '/') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppShell>
        <p>page content</p>
      </AppShell>
    </MemoryRouter>,
  )
}

const NAV = [
  ['Home', '/'],
  ['Catalogue', '/catalogue'],
  ['Advisor', '/advisor'],
] as const

describe('AppShell', () => {
  it('shows the app name, the page content and a sign-in button when signed out', () => {
    renderAt()

    expect(screen.getByRole('link', { name: 'Messkonzept-Copilot' })).toBeInTheDocument()
    expect(screen.getByText('page content')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeInTheDocument()
  })

  // MKC-595.12 (the user's browser check, item 2): signed out, the top bar shows only "Public
  // demo" and "Sign in", as on canvas B's public top bar. Changed: these navigation tests now sign
  // in first, because the five page links are for signed-in users only.
  it('shows only the public demo in the navigation when signed out (MKC-595.12)', () => {
    renderAt('/demo')

    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getAllByRole('link').map((l) => [l.textContent, l.getAttribute('href')])).toEqual([
      ['Public demo', '/demo'],
    ])
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeInTheDocument()
  })

  it('shows no page links while the session is still loading (MKC-595.12)', () => {
    vi.mocked(useUser).mockReturnValue({ isLoaded: false, isSignedIn: undefined, user: undefined } as unknown as UserState)
    renderAt()

    expect(within(screen.getByRole('navigation', { name: 'Main' })).queryAllByRole('link')).toEqual([])
  })

  // Changed (the user, 08.12.2026): Review and Runs are admin pages and moved into the Admin
  // menu, so the main navigation holds Home, Catalogue and Advisor only.
  it('links Home, Catalogue and Advisor in the main navigation, not Review or Runs', () => {
    signedIn(true)
    renderAt()

    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getAllByRole('link').map((l) => [l.textContent, l.getAttribute('href')])).toEqual(
      NAV.map(([name, href]) => [name, href]),
    )
    expect(within(nav).queryByRole('link', { name: 'Review' })).not.toBeInTheDocument()
    expect(within(nav).queryByRole('link', { name: 'Runs' })).not.toBeInTheDocument()
  })

  it('marks only the current page as current (MKC-595.3)', () => {
    signedIn(true)
    renderAt('/catalogue')

    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Catalogue' })).toHaveAttribute('aria-current', 'page')
    for (const [name] of NAV.filter(([n]) => n !== 'Catalogue')) {
      expect(within(nav).getByRole('link', { name })).not.toHaveAttribute('aria-current')
    }
  })

  it('does not mark Home on another page, nor Advisor on the advisor rules (MKC-595.3)', () => {
    signedIn(true)
    renderAt('/advisor/rules')

    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Home' })).not.toHaveAttribute('aria-current')
    expect(within(nav).getByRole('link', { name: 'Advisor' })).not.toHaveAttribute('aria-current')
  })

  it('has the theme switch in the header (MKC-595.3)', () => {
    renderAt()

    const header = screen.getByRole('banner')
    expect(within(header).getByRole('button', { name: /^switch to (light|dark) theme$/i })).toBeInTheDocument()
  })

  it('links the public demo from the footer (MKC-595.3)', () => {
    renderAt()

    const footer = screen.getByRole('contentinfo')
    expect(within(footer).getByRole('link', { name: 'Public demo' })).toHaveAttribute('href', '/demo')
  })
})
