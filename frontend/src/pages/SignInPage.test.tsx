import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { SignInPage } from './SignInPage'

// MKC-595.11: the sign-in page places Clerk's `<SignIn>` in a direction B panel named "Sign in",
// under a heading that names the page the user asked for. Where Clerk returns stays as MKC-393
// made it (`App.signInReturn*` pin the routes end to end).

const signInProps = vi.hoisted(() => [] as Record<string, unknown>[])

vi.mock('@clerk/react', () => ({
  SignIn: (props: Record<string, unknown>) => {
    signInProps.push(props)
    return <p>clerk sign-in</p>
  },
}))

afterEach(() => {
  signInProps.length = 0
})

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <SignInPage />
    </MemoryRouter>,
  )
}

describe('SignInPage (MKC-595.11)', () => {
  it('puts the Clerk sign-in in a panel named "Sign in"', () => {
    renderAt('/sign-in?redirect_url=%2Freview')

    expect(screen.getByRole('heading', { level: 1, name: /sign in/i })).toBeInTheDocument()
    const panel = screen.getByRole('region', { name: 'Sign in' })
    expect(within(panel).getByText('clerk sign-in')).toBeInTheDocument()
  })

  it('names the page the user returns to, and returns there', () => {
    renderAt('/sign-in?redirect_url=%2Freview')

    expect(screen.getByText('/review')).toBeInTheDocument()
    expect(signInProps.at(-1)?.forceRedirectUrl).toBe('/review')
  })
})
