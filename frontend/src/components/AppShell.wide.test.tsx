import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { AppShell } from './AppShell'

// MKC-30.17: the review page uses the window's width (24 px gutter, at most about 1800 px);
// the other pages keep their reading column.

vi.mock('@clerk/react', () => ({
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

describe('AppShell width (MKC-30.17)', () => {
  it('is wide on /review', () => {
    const main = mainAt('/review')
    expect(main.className).toMatch(/max-w-\[1800px\]/)
    expect(main.className).toMatch(/px-6/)
  })

  it('keeps the reading column elsewhere', () => {
    expect(mainAt('/advisor').className).toMatch(/max-w-4xl/)
  })
})
