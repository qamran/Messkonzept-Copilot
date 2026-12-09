import { useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { Link, MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { AppShell } from './AppShell'

// MKC-595.3: the Admin menu (Eval sets, Eval reports, Advisor rules, Admin) and the open-work
// strip (review count, stopped runs) are for admins only. The strip uses the existing
// `/api/review/queue` and `/api/runs`; a cell whose request fails is left out.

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

const QUEUE = [{ draft_id: 1 }, { draft_id: 2 }, { draft_id: 3 }]
const RUNS = [
  { id: 1, state: 'stopped' },
  { id: 2, state: 'done' },
  { id: 3, state: 'running' },
]
// MKC-595.12 (item 24): the strip counts the advisor rules that need review, from the same
// `/api/advisor/rules` Home reads.
const RULES = [
  { id: 'a', status: 'needs_review' },
  { id: 'b', status: 'needs_review' },
  { id: 'c', status: 'human_verified' },
  { id: 'd', status: 'derived' },
]

function signIn(role?: string) {
  vi.mocked(useUser).mockReturnValue({
    isLoaded: true,
    isSignedIn: true,
    user: { publicMetadata: role ? { role } : {} },
  } as unknown as UserState)
}

function answer({ queueFails = false, runsFails = false, rulesFails = false } = {}) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') {
      return queueFails ? new Response('{}', { status: 500 }) : Response.json(QUEUE)
    }
    if (path === '/api/runs') return runsFails ? new Response('{}', { status: 503 }) : Response.json(RUNS)
    if (path === '/api/advisor/rules') return rulesFails ? new Response('{}', { status: 500 }) : Response.json(RULES)
    return Response.json({})
  })
}

// MKC-595.12 (item 25): changed from '/' to '/catalogue', because the strip is hidden on Home.
// MKC-595 (the user, 08.12.2026): changed from '/catalogue' to '/runs', because the strip now
// shows only on the admin work pages.
function renderAt(path = '/runs') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppShell>
        <Link to="/catalogue">page link</Link>
      </AppShell>
    </MemoryRouter>,
  )
}

function shellCalls(): string[] {
  return vi
    .mocked(apiFetch)
    .mock.calls.map(([p]) => String(p))
    .filter((p) => p.startsWith('/api/review') || p.startsWith('/api/runs') || p.startsWith('/api/advisor'))
}

afterEach(() => vi.resetAllMocks())

describe('the Admin menu (MKC-595.3)', () => {
  it('is absent for a signed-in user without the admin role', () => {
    signIn()
    answer()
    renderAt()

    expect(screen.queryByRole('button', { name: 'Admin' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Eval sets' })).not.toBeInTheDocument()
  })

  it('is absent when signed out', () => {
    vi.mocked(useUser).mockReturnValue({ isLoaded: true, isSignedIn: false, user: null } as unknown as UserState)
    answer()
    renderAt()

    expect(screen.queryByRole('button', { name: 'Admin' })).not.toBeInTheDocument()
  })

  // Changed (the user, 08.12.2026): Review and Runs moved from the main navigation into the menu.
  // MKC-595.14 (issue #609): "Models and prompts" (/admin/models) joins the menu before Admin.
  // MKC-595.15 (issue #610): "Operators and sources" (/operators) follows it, before Admin.
  it('lists the eight admin menu pages for an admin, opened by a button', async () => {
    signIn('admin')
    answer()
    renderAt()
    const user = userEvent.setup()

    const button = screen.getByRole('button', { name: 'Admin' })
    expect(button).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('link', { name: 'Eval sets' })).not.toBeInTheDocument()

    await user.click(button)

    expect(button).toHaveAttribute('aria-expanded', 'true')
    const menu = document.getElementById(button.getAttribute('aria-controls') ?? '')
    expect(menu).not.toBeNull()
    const links = within(menu!).getAllByRole('link')
    expect(links.map((l) => [l.textContent, l.getAttribute('href')])).toEqual([
      ['Review', '/review'],
      ['Runs', '/runs'],
      ['Eval sets', '/eval/sets'],
      ['Eval reports', '/eval/reports'],
      ['Advisor rules', '/advisor/rules'],
      ['Models and prompts', '/admin/models'],
      ['Operators and sources', '/operators'],
      ['Admin', '/admin'],
    ])
  })

  it('closes on Escape and gives the focus back to its button', async () => {
    signIn('admin')
    answer()
    renderAt()
    const user = userEvent.setup()

    const button = screen.getByRole('button', { name: 'Admin' })
    await user.click(button)
    await user.keyboard('{Escape}')

    expect(button).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('link', { name: 'Eval sets' })).not.toBeInTheDocument()
    expect(button).toHaveFocus()
  })

  it('closes when the page changes', async () => {
    signIn('admin')
    answer()
    renderAt()
    const user = userEvent.setup()

    await user.click(screen.getByRole('button', { name: 'Admin' }))
    await user.click(screen.getByRole('link', { name: 'Eval sets' }))

    expect(screen.getByRole('button', { name: 'Admin' })).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('link', { name: 'Eval reports' })).not.toBeInTheDocument()
  })
})

describe('the open-work strip (MKC-595.3)', () => {
  it('shows an admin the review count and the stopped runs', async () => {
    signIn('admin')
    answer()
    renderAt()

    const strip = await screen.findByRole('region', { name: 'Open work' })
    expect(await within(strip).findByRole('link', { name: /3 drafts awaiting review/i })).toHaveAttribute(
      'href',
      '/review',
    )
    expect(await within(strip).findByRole('link', { name: /1 stopped run\b/i })).toHaveAttribute('href', '/runs')
  })

  it('is absent for a user without the admin role, and the shell asks the backend nothing', async () => {
    signIn()
    answer()
    renderAt()

    // let any effect run before checking
    await screen.findByText('page link')
    expect(screen.queryByRole('region', { name: 'Open work' })).not.toBeInTheDocument()
    expect(shellCalls()).toEqual([])
  })

  it('is absent when signed out, and the shell asks the backend nothing', async () => {
    vi.mocked(useUser).mockReturnValue({ isLoaded: true, isSignedIn: false, user: null } as unknown as UserState)
    answer()
    renderAt()

    await screen.findByText('page link')
    expect(screen.queryByRole('region', { name: 'Open work' })).not.toBeInTheDocument()
    expect(shellCalls()).toEqual([])
  })

  it('counts the advisor rules that need review, linked to the rule table (MKC-595.12)', async () => {
    signIn('admin')
    answer()
    renderAt()

    const strip = await screen.findByRole('region', { name: 'Open work' })
    expect(await within(strip).findByRole('link', { name: /2 rules to review/i })).toHaveAttribute(
      'href',
      '/advisor/rules',
    )
  })

  it('hides the rules cell when the rules fail and keeps the others (MKC-595.12)', async () => {
    signIn('admin')
    answer({ rulesFails: true })
    renderAt()

    const strip = await screen.findByRole('region', { name: 'Open work' })
    expect(await within(strip).findByRole('link', { name: /3 drafts awaiting review/i })).toBeInTheDocument()
    expect(await within(strip).findByRole('link', { name: /1 stopped run\b/i })).toBeInTheDocument()
    expect(within(strip).queryByRole('link', { name: /rules? to review/i })).not.toBeInTheDocument()
  })

  it('is absent on Home, which shows the same work, and the shell asks the backend nothing (MKC-595.12)', async () => {
    signIn('admin')
    answer()
    renderAt('/')

    await screen.findByText('page link')
    expect(screen.queryByRole('region', { name: 'Open work' })).not.toBeInTheDocument()
    expect(shellCalls()).toEqual([])
  })

  it('hides the review cell when the queue fails and keeps the runs cell', async () => {
    signIn('admin')
    answer({ queueFails: true })
    renderAt()

    const strip = await screen.findByRole('region', { name: 'Open work' })
    expect(await within(strip).findByRole('link', { name: /1 stopped run\b/i })).toBeInTheDocument()
    expect(within(strip).queryByRole('link', { name: /awaiting review/i })).not.toBeInTheDocument()
  })

  it('hides the runs cell when the runs fail and keeps the review cell', async () => {
    signIn('admin')
    answer({ runsFails: true })
    renderAt()

    const strip = await screen.findByRole('region', { name: 'Open work' })
    expect(await within(strip).findByRole('link', { name: /3 drafts awaiting review/i })).toBeInTheDocument()
    expect(within(strip).queryByRole('link', { name: /stopped run/i })).not.toBeInTheDocument()
  })

  // MKC-595 (the user, 08.12.2026): only on the admin work pages, not on Catalogue, Advisor or
  // the public pages.
  // MKC-612 (the user, 09.12.2026): the Models and prompts page is settings, not open work.
  it.each(['/catalogue', '/advisor', '/demo', '/sign-in', '/admin/models'])(
    'is absent on %s, and the shell asks the backend nothing',
    async (path) => {
      signIn('admin')
      answer()
      renderAt(path)

      await screen.findByText('page link')
      expect(screen.queryByRole('region', { name: 'Open work' })).not.toBeInTheDocument()
      expect(shellCalls()).toEqual([])
    },
  )

  it.each(['/review', '/runs', '/advisor/rules', '/eval/sets', '/eval/reports', '/admin', '/runs/7'])(
    'shows on the admin work page %s',
    async (path) => {
      signIn('admin')
      answer()
      renderAt(path)

      expect(await screen.findByRole('region', { name: 'Open work' })).toBeInTheDocument()
    },
  )
})
