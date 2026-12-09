import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { AppShell } from './AppShell'

// MKC-30.17: the review page uses the window's width (24 px gutter, at most about 1800 px).
// MKC-595.3: the other pages use direction B's content width, at most 1440 px.

vi.mock('@clerk/react', () => ({
  // MKC-595.3: the shell reads the role (the Admin menu and the open-work strip are admin only).
  useUser: () => ({ isLoaded: true, isSignedIn: false, user: null }),
  getToken: async () => null,
  Show: () => null,
  SignInButton: ({ children }: { children: React.ReactNode }) => children,
  UserButton: () => null,
}))

function mainAt(path: string): HTMLElement {
  render(
    <MemoryRouter initialEntries={[path]}>
      <AppShell>
        <p>page</p>
      </AppShell>
    </MemoryRouter>,
  )
  return screen.getByRole('main')
}

describe('AppShell width (MKC-30.17, MKC-595.3)', () => {
  it('is wide on /review', () => {
    const main = mainAt('/review')
    expect(main.className).toMatch(/max-w-\[1800px\]/)
    expect(main.className).toMatch(/px-6/)
    expect(main.className).not.toMatch(/max-w-\[1440px\]/)
  })

  it('uses the 1440 px content width elsewhere, narrower than review', () => {
    const main = mainAt('/advisor')
    expect(main.className).toMatch(/max-w-\[1440px\]/)
    expect(main.className).not.toMatch(/max-w-\[1800px\]/)
  })
})
