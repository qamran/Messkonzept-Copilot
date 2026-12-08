import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { AppShell } from './AppShell'

// MKC-595.11: the public top bar. On the public pages (`/demo`, `/sign-in`) the header carries a
// status strip: the session ("signed out"), and on the demo that no model runs. The other pages
// keep the plain header. The navigation, sign-in button and footer stay as MKC-595.3 made them.

vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: false, user: null }),
  getToken: async () => null,
  Show: ({ when, children }: { when: string; children: React.ReactNode }) =>
    when === 'signed-out' ? children : null,
  SignInButton: ({ children }: { children: React.ReactNode }) => children,
  UserButton: () => null,
}))

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppShell>
        <p>page content</p>
      </AppShell>
    </MemoryRouter>,
  )
}

function strip() {
  return within(screen.getByRole('banner')).queryByRole('group', { name: /page status/i })
}

describe('AppShell public top bar (MKC-595.11)', () => {
  it('shows the session and that no model runs on the demo', () => {
    renderAt('/demo')

    const cells = strip()
    expect(cells).not.toBeNull()
    expect(cells?.textContent).toMatch(/session\s*signed out/i)
    expect(cells?.textContent).toMatch(/model calls\s*none on this page/i)
  })

  it('shows the session on the sign-in page, without the model line', () => {
    renderAt('/sign-in')

    const cells = strip()
    expect(cells?.textContent).toMatch(/session\s*signed out/i)
    expect(cells?.textContent).not.toMatch(/model calls/i)
  })

  it('leaves the other pages without the strip', () => {
    renderAt('/catalogue')

    expect(strip()).toBeNull()
  })

  // MKC-595.12 (item 2): changed, signed out the navigation holds only the public demo link.
  it('keeps the navigation and the sign-in button on the demo', () => {
    renderAt('/demo')

    expect(within(screen.getByRole('navigation', { name: 'Main' })).getByRole('link', { name: 'Public demo' })).toBeInTheDocument()
    expect(within(screen.getByRole('navigation', { name: 'Main' })).queryByRole('link', { name: 'Home' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeInTheDocument()
  })
})
