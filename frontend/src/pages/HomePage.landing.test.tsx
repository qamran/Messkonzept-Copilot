import { useAuth, useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { HomePage } from './HomePage'

// MKC-595 (landing page, the user's brief of 08.12.2026): the start page in two states.
// Signed out, it persuades: a promise as the page heading, the public demo as the primary
// action and Sign in as the second, and one worked example traced from the operator's PDF page
// to an approved record to an advisor answer, all static and labelled (no API call). It shows
// the stated / inferred distinction and makes no claim the product cannot back. Signed in, it
// is a start screen: the Advisor and the Catalogue for everyone, Open work on top for an admin.

vi.mock('@clerk/react', () => ({ useAuth: vi.fn(), useUser: vi.fn() }))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type AuthState = ReturnType<typeof useAuth>
type UserState = ReturnType<typeof useUser>

function signedOut() {
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: false } as unknown as AuthState)
}

function signIn(role?: string) {
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: true } as unknown as AuthState)
  vi.mocked(useUser).mockReturnValue({
    isLoaded: true,
    isSignedIn: true,
    user: { publicMetadata: role ? { role } : {} },
  } as unknown as UserState)
  vi.mocked(apiFetch).mockImplementation(async () => Response.json([]))
}

afterEach(() => vi.resetAllMocks())

describe('Home, signed out: the landing page', () => {
  it('states the promise as the page heading, with the demo first and Sign in second', () => {
    signedOut()
    render(<HomePage />)

    const heading = screen.getByRole('heading', { level: 1 })
    expect(heading).toHaveTextContent(/page/i)
    const demo = screen.getByRole('link', { name: 'Try the public demo' })
    const signInLink = screen.getByRole('link', { name: 'Sign in' })
    // The demo is the primary (filled) action, Sign in the outlined one, in that order.
    expect(demo).toHaveAttribute('data-variant', 'default')
    expect(signInLink).toHaveAttribute('data-variant', 'outline')
    expect(demo.compareDocumentPosition(signInLink) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(apiFetch).not.toHaveBeenCalled()
  })

  it('traces one catalogue entry from the PDF page to an approved record to an advisor answer', () => {
    signedOut()
    render(<HomePage />)

    const example = screen.getByRole('region', { name: /worked example/i })
    // Labelled as an example on a synthetic site.
    expect(example).toHaveTextContent(/synthetic/i)
    // The stages, in order.
    const steps = within(example).getAllByRole('listitem')
    expect(steps).toHaveLength(4)
    expect(steps[0]).toHaveTextContent(/Stromnetz Berlin/)
    expect(steps[0]).toHaveTextContent(/p\. 11/)
    expect(steps[1]).toHaveTextContent(/Überschusseinspeisung ohne Erzeugungsmessung/)
    expect(steps[2]).toHaveTextContent(/approv/i)
    expect(steps[3]).toHaveTextContent(/advisor/i)
    // The code is the stated one, shown with LbsCode, in the record and in the answer.
    const codes = example.querySelectorAll('[data-slot="lbs-code"]')
    expect(codes.length).toBeGreaterThanOrEqual(2)
    for (const code of codes) {
      expect(code).toHaveTextContent('9992000000042')
      expect(code).toHaveAttribute('data-provenance', 'stated')
    }
    // The answer carries its citation.
    expect(steps[3]).toHaveTextContent(/p\. 11/)
  })

  it('explains stated and inferred with both marks', () => {
    signedOut()
    render(<HomePage />)

    const marks = screen.getByRole('region', { name: /stated or inferred/i })
    expect(marks.querySelector('[data-slot="lbs-code"][data-provenance="stated"]')).not.toBeNull()
    expect(marks.querySelector('[data-slot="lbs-code"][data-provenance="inferred"]')).not.toBeNull()
  })

  it('says what it covers today and claims nothing it cannot back', () => {
    signedOut()
    const { container } = render(<HomePage />)

    expect(screen.getByRole('region', { name: /covers today/i })).toHaveTextContent(/Stromnetz Berlin/)
    const text = container.textContent ?? ''
    expect(text).not.toMatch(/all German|every (German )?operator|customers|partner|pricing|accuracy|\d+\s?%|revolution/i)
  })
})

describe('Home, signed in: the start screen', () => {
  it('opens the Advisor and the Catalogue for a signed-in user, without the landing content', () => {
    signIn()
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    )

    expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open the advisor' })).toHaveAttribute('href', '/advisor')
    expect(screen.getByRole('link', { name: 'Open the catalogue' })).toHaveAttribute('href', '/catalogue')
    expect(screen.queryByRole('region', { name: /worked example/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Sign in' })).not.toBeInTheDocument()
  })

  it('gives an admin the Advisor and the Catalogue too, below Open work', async () => {
    signIn('admin')
    render(
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>,
    )

    const openWork = await screen.findByRole('region', { name: /open work/i })
    const advisor = screen.getByRole('link', { name: 'Open the advisor' })
    expect(advisor).toHaveAttribute('href', '/advisor')
    expect(screen.getByRole('link', { name: 'Open the catalogue' })).toHaveAttribute('href', '/catalogue')
    expect(openWork.compareDocumentPosition(advisor) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })
})
