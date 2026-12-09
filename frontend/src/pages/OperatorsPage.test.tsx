import { useAuth, useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { apiFetch } from '@/lib/api'

import { BERLIN_URL, MUSTER_URL, NEW_NETZ_URL, OPERATORS } from './OperatorsPage.fixtures'

// MKC-595.15 red tests (test agent), issue #610 success criterion 1: a signed-in user (no admin
// role needed) sees every supported operator with its source link, host, edition and segmenter
// status, and the catalogue count and last run.
//
// Pinned: the route `/operators` (inside `RequireSignIn`, not `RequireAdmin`) shows a page with
// the level-1 heading "Operators and sources", read from `GET /api/operators`. One region
// (`<section aria-labelledby>` or similar, named by the operator's `name`) per operator. In it:
// a link to the operator's PDF (`href` exactly the API's `source_url`, `target="_blank"`, `rel`
// with `noopener`), the allowed host, the edition text, "Segmenter" with yes or no, the
// record count and the last run (its id and state, or "No run" when there is none). A failed
// request shows an alert. Driven through `<App/>`, so a missing page fails on an assertion.

vi.mock('@clerk/react', () => ({
  useAuth: vi.fn(),
  useUser: vi.fn(),
  getToken: vi.fn(async () => null),
  Show: ({ when, children }: { when: string; children: ReactNode }) =>
    when === 'signed-in' ? children : null,
  SignInButton: ({ children }: { children: ReactNode }) => children,
  UserButton: () => null,
}))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type UserState = ReturnType<typeof useUser>
type AuthState = ReturnType<typeof useAuth>

function signIn(answer: () => Response = () => Response.json(OPERATORS)) {
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: true } as unknown as AuthState)
  vi.mocked(useUser).mockReturnValue({
    isLoaded: true,
    isSignedIn: true,
    user: { publicMetadata: {} },
  } as unknown as UserState)
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/operators') return answer()
    return Response.json([])
  })
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={['/operators']}>
      <App />
    </MemoryRouter>,
  )
}

async function region(name: string) {
  return screen.findByRole('region', { name })
}

function sourceLink(container: HTMLElement, url: string) {
  const link = within(container)
    .getAllByRole('link')
    .find((l) => l.getAttribute('href') === url)
  expect(link, `a link to ${url}`).toBeDefined()
  return link!
}

afterEach(() => vi.resetAllMocks())

describe('the Operators and sources page (MKC-595.15)', () => {
  it('shows the page to a signed-in user without the admin role, from GET /api/operators', async () => {
    signIn()
    renderPage()
    expect(await screen.findByRole('heading', { level: 1, name: 'Operators and sources' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Admin role required' })).not.toBeInTheDocument()
    expect(vi.mocked(apiFetch).mock.calls.some(([p]) => p === '/api/operators')).toBe(true)
  })

  it('has one region per operator, named by the operator', async () => {
    signIn()
    renderPage()
    for (const operator of OPERATORS) {
      expect(await region(operator.name)).toBeInTheDocument()
      expect(screen.getAllByRole('region', { name: operator.name })).toHaveLength(1)
    }
  })

  it("links each operator's source PDF in a new tab", async () => {
    signIn()
    renderPage()
    for (const [name, url] of [
      ['Stromnetz Berlin GmbH', BERLIN_URL],
      ['NEW Netz GmbH', NEW_NETZ_URL],
      ['Musterstadt Netz GmbH', MUSTER_URL],
    ]) {
      const link = sourceLink(await region(name), url)
      expect(link).toHaveAttribute('target', '_blank')
      expect(link.getAttribute('rel') ?? '').toMatch(/\bnoopener\b/)
    }
  })

  it('shows the host and the edition', async () => {
    signIn()
    renderPage()
    const berlin = await region('Stromnetz Berlin GmbH')
    expect(berlin).toHaveTextContent('www.stromnetz.berlin')
    expect(berlin).toHaveTextContent('Messkonzepte, Ausgabe September 2026')
    const newNetz = await region('NEW Netz GmbH')
    expect(newNetz).toHaveTextContent('www.new-netz.de')
    expect(newNetz).toHaveTextContent('Zulässige Messkonzepte, Stand 10.09.2025')
  })

  it('says whether a segmenter exists', async () => {
    signIn()
    renderPage()
    expect(await region('NEW Netz GmbH')).toHaveTextContent(/segmenter[^a-z]*yes/i)
    expect(await region('Musterstadt Netz GmbH')).toHaveTextContent(/segmenter[^a-z]*no|no segmenter/i)
  })

  it('shows the records in the catalogue', async () => {
    signIn()
    renderPage()
    expect(await region('Stromnetz Berlin GmbH')).toHaveTextContent(/records?[^0-9]*4(?!\d)|(?<!\d)4\s*records?/i)
    expect(await region('NEW Netz GmbH')).toHaveTextContent(/records?[^0-9]*0(?!\d)|(?<!\d)0\s*records?|no records/i)
  })

  it('shows the last run, or that there was none', async () => {
    signIn()
    renderPage()
    const berlin = await region('Stromnetz Berlin GmbH')
    expect(berlin).toHaveTextContent(/run[^0-9]*17(?!\d)/i)
    expect(berlin).toHaveTextContent(/stopped/i)
    expect(await region('NEW Netz GmbH')).toHaveTextContent(/no run/i)
  })

  it('shows an alert when the operators cannot be read', async () => {
    signIn(() => new Response(null, { status: 500 }))
    renderPage()
    expect(await screen.findByRole('alert')).toBeInTheDocument()
  })
})
