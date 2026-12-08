import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { AppShell } from './AppShell'

vi.mock('@clerk/react', () => ({
  // MKC-595.3: the shell reads the role (the Admin menu and the open-work strip are admin only).
  useUser: () => ({ isLoaded: true, isSignedIn: false, user: null }),
  getToken: async () => null,
  Show: ({ when, children }: { when: string; children: React.ReactNode }) =>
    when === 'signed-out' ? children : null,
  SignInButton: ({ children }: { children: React.ReactNode }) => children,
  UserButton: () => null,
}))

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
  ['Review', '/review'],
  ['Runs', '/runs'],
] as const

describe('AppShell', () => {
  it('shows the app name, the page content and a sign-in button when signed out', () => {
    renderAt()

    expect(screen.getByRole('link', { name: 'Messkonzept-Copilot' })).toBeInTheDocument()
    expect(screen.getByText('page content')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeInTheDocument()
  })

  it('links Home, Catalogue, Advisor, Review and Runs in the main navigation (MKC-595.3)', () => {
    renderAt()

    const nav = screen.getByRole('navigation', { name: 'Main' })
    for (const [name, href] of NAV) {
      expect(within(nav).getByRole('link', { name })).toHaveAttribute('href', href)
    }
  })

  it('marks only the current page as current (MKC-595.3)', () => {
    renderAt('/catalogue')

    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Catalogue' })).toHaveAttribute('aria-current', 'page')
    for (const [name] of NAV.filter(([n]) => n !== 'Catalogue')) {
      expect(within(nav).getByRole('link', { name })).not.toHaveAttribute('aria-current')
    }
  })

  it('does not mark Home on another page, nor Advisor on the advisor rules (MKC-595.3)', () => {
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
