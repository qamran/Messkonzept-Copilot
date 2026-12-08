import { useAuth, useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { HomePage } from './HomePage'

// MKC-595.4: Home shows what needs attention. A signed-in admin gets an "Open work" panel with
// one row per kind of open work, counted from the existing APIs: drafts awaiting approval
// (`/api/review/queue`), stopped or failed runs (`/api/runs`), advisor rules that need review
// (`/api/advisor/rules`) and approved records with an inferred LBS code (`/api/catalogue`).
// A row whose request fails, or whose count is 0, is left out; with no row the panel says
// "Nothing needs you right now". A signed-in non-admin gets entry points to Catalogue and
// Advisor and fires no admin request. An admin with an empty catalogue sees the first steps.

vi.mock('@clerk/react', () => ({ useAuth: vi.fn(), useUser: vi.fn() }))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type AuthState = ReturnType<typeof useAuth>
type UserState = ReturnType<typeof useUser>

const QUEUE = [{ draft_id: 1 }, { draft_id: 2 }, { draft_id: 3 }]

const RUNS = [
  { id: 1, state: 'stopped', items: {} },
  { id: 2, state: 'done', items: { failed: 2 } },
  { id: 3, state: 'running', items: {} },
  { id: 4, state: 'awaiting_approval', items: {} },
  { id: 5, state: 'failed', items: {} },
  { id: 6, state: 'stopped', items: {} },
]

const RULES = [
  { rule_id: 'r1', status: 'needs_review' },
  { rule_id: 'r2', status: 'machine_verified' },
  { rule_id: 'r3', status: 'human_verified' },
  { rule_id: 'r4', status: 'derived' },
  { rule_id: 'r5', status: 'needs_review' },
  { rule_id: 'r6', status: 'needs_review' },
  { rule_id: 'r7', status: 'needs_review' },
]

function concept(record_id: number, provenances: (string | undefined)[]) {
  return {
    record_id,
    concept_key: `k${record_id}`,
    number: `${record_id}`,
    title: `Konzept ${record_id}`,
    document: 'abc',
    page: 1,
    lbs: provenances.map((provenance, i) => ({ code: `9${record_id}${i}`, provenance, condition: null })),
  }
}

// Stated only (1), inferred twice (2: counts once), stated and inferred (3), missing provenance (4),
// no code at all (5): two records carry an inferred code.
const CATALOGUE = {
  operators: [
    { operator_id: 'stromnetz-berlin', concepts: [concept(1, ['stated']), concept(2, ['inferred', 'inferred'])] },
    { operator_id: 'sachsennetze', concepts: [concept(3, ['stated', 'inferred']), concept(4, [undefined]), concept(5, [])] },
  ],
}

const EMPTY_CATALOGUE = { operators: [] }

type Paths = '/api/review/queue' | '/api/runs' | '/api/advisor/rules' | '/api/catalogue'

function answer(bodies: Partial<Record<Paths, unknown>> = {}, failing: Paths[] = []) {
  const all: Record<Paths, unknown> = {
    '/api/review/queue': QUEUE,
    '/api/runs': RUNS,
    '/api/advisor/rules': RULES,
    '/api/catalogue': CATALOGUE,
    ...bodies,
  }
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (failing.includes(path as Paths)) return new Response('{}', { status: 500 })
    if (path in all) return Response.json(all[path as Paths])
    return Response.json({})
  })
}

function signIn(role?: string, userLoaded = true) {
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: true } as unknown as AuthState)
  vi.mocked(useUser).mockReturnValue({
    isLoaded: userLoaded,
    isSignedIn: userLoaded ? true : undefined,
    user: userLoaded ? { publicMetadata: role ? { role } : {} } : undefined,
  } as unknown as UserState)
}

function renderHome() {
  return render(
    <MemoryRouter>
      <HomePage />
    </MemoryRouter>,
  )
}

async function openWork() {
  return screen.findByRole('region', { name: /open work/i })
}

/** The row (a list item) of the open-work panel whose text matches `title`. */
function row(panel: HTMLElement, title: RegExp) {
  const item = within(panel)
    .getAllByRole('listitem')
    .find((li) => title.test(li.textContent ?? ''))
  if (!item) throw new Error(`no open-work row matches ${title}`)
  return item
}

afterEach(() => vi.resetAllMocks())

describe('Home for a signed-in admin: open work (MKC-595.4)', () => {
  it('counts each kind of open work from the existing APIs and links to its page', async () => {
    signIn('admin')
    answer()
    renderHome()

    const panel = await openWork()
    expect(await within(panel).findAllByRole('listitem')).toHaveLength(4)

    const drafts = row(panel, /3 drafts awaiting approval/)
    expect(within(drafts).getByRole('link', { name: 'Review next' })).toHaveAttribute('href', '/review')
    expect(drafts.querySelector('[data-slot="status-badge"]')).toHaveAttribute('data-variant', 'awaiting')

    // Stopped (1, 6) and failed (5); a done run with failed items and the running or
    // awaiting runs are not counted.
    const runs = row(panel, /3 runs stopped or failed/)
    expect(within(runs).getByRole('link', { name: 'Open runs' })).toHaveAttribute('href', '/runs')
    expect(runs.querySelector('[data-slot="status-badge"]')).toHaveAttribute('data-variant', 'stopped')

    const rules = row(panel, /4 advisor rules need review/)
    expect(within(rules).getByRole('link', { name: 'Open rules' })).toHaveAttribute('href', '/advisor/rules')
    expect(rules.querySelector('[data-slot="status-badge"]')).toHaveAttribute('data-variant', 'needsReview')

    const inferred = row(panel, /2 approved records with an inferred LBS code/)
    expect(within(inferred).getByRole('link', { name: 'Open catalogue' })).toHaveAttribute('href', '/catalogue')
    // "Inferred" never uses amber (design tokens): not the awaiting or needs-review badge.
    const badge = inferred.querySelector('[data-slot="status-badge"]')
    expect(badge).not.toBeNull()
    expect(['awaiting', 'needsReview']).not.toContain(badge?.getAttribute('data-variant'))

    for (const item of within(panel).getAllByRole('listitem')) {
      expect(item.querySelector('[data-slot="status-badge"]')).not.toBeNull()
    }
    expect(screen.queryByText('Nothing needs you right now')).not.toBeInTheDocument()

    const paths = vi.mocked(apiFetch).mock.calls.map(([p]) => String(p))
    expect(paths).toEqual(
      expect.arrayContaining(['/api/review/queue', '/api/runs', '/api/advisor/rules', '/api/catalogue']),
    )
  })

  it('uses the singular for a count of one', async () => {
    signIn('admin')
    answer({
      '/api/review/queue': [{ draft_id: 1 }],
      '/api/runs': [{ id: 1, state: 'stopped', items: {} }],
      '/api/advisor/rules': [{ rule_id: 'r1', status: 'needs_review' }],
      '/api/catalogue': { operators: [{ operator_id: 'x', concepts: [concept(1, ['inferred'])] }] },
    })
    renderHome()

    const panel = await openWork()
    expect(await within(panel).findByText(/1 draft awaiting approval/)).toBeInTheDocument()
    expect(within(panel).getByText(/1 run stopped or failed/)).toBeInTheDocument()
    expect(within(panel).getByText(/1 advisor rule needs review/)).toBeInTheDocument()
    expect(within(panel).getByText(/1 approved record with an inferred LBS code/)).toBeInTheDocument()
  })

  it('leaves out the row whose request fails and keeps the others', async () => {
    signIn('admin')
    answer({}, ['/api/runs'])
    renderHome()

    const panel = await openWork()
    expect(await within(panel).findAllByRole('listitem')).toHaveLength(3)
    expect(within(panel).queryByRole('link', { name: 'Open runs' })).not.toBeInTheDocument()
    expect(within(panel).getByRole('link', { name: 'Review next' })).toBeInTheDocument()
    expect(within(panel).getByRole('link', { name: 'Open rules' })).toBeInTheDocument()
    expect(within(panel).getByRole('link', { name: 'Open catalogue' })).toBeInTheDocument()
  })

  it('leaves out a row whose count is 0', async () => {
    signIn('admin')
    answer({ '/api/review/queue': [] })
    renderHome()

    const panel = await openWork()
    expect(await within(panel).findAllByRole('listitem')).toHaveLength(3)
    expect(within(panel).queryByRole('link', { name: 'Review next' })).not.toBeInTheDocument()
  })

  it('says nothing needs the admin when no row is left', async () => {
    signIn('admin')
    answer({
      '/api/review/queue': [],
      '/api/runs': [{ id: 1, state: 'done', items: {} }],
      '/api/advisor/rules': [{ rule_id: 'r1', status: 'human_verified' }],
      '/api/catalogue': { operators: [{ operator_id: 'x', concepts: [concept(1, ['stated'])] }] },
    })
    renderHome()

    const panel = await openWork()
    expect(await within(panel).findByText('Nothing needs you right now')).toBeInTheDocument()
    expect(within(panel).queryAllByRole('listitem')).toHaveLength(0)
    expect(screen.queryByRole('link', { name: /start a run/i })).not.toBeInTheDocument()
  })

  it('shows a loading state, not the empty state, while the requests are pending', async () => {
    signIn('admin')
    vi.mocked(apiFetch).mockImplementation(() => new Promise<Response>(() => {}))
    renderHome()

    const panel = await openWork()
    expect(within(panel).getByRole('status')).toBeInTheDocument()
    expect(screen.queryByText('Nothing needs you right now')).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /start a run/i })).not.toBeInTheDocument()
  })

  it('does not show the backend identity card any more (it moved to Admin)', async () => {
    signIn('admin')
    answer()
    renderHome()

    await openWork()
    expect(screen.queryByText('Signed in: what the backend sees')).not.toBeInTheDocument()
    expect(vi.mocked(apiFetch).mock.calls.map(([p]) => String(p))).not.toContain('/api/me')
  })
})

describe('Home for an admin on the first run (MKC-595.4)', () => {
  it('says to start a run first and what happens next when the catalogue is empty', async () => {
    signIn('admin')
    answer({ '/api/review/queue': [], '/api/runs': [], '/api/advisor/rules': [], '/api/catalogue': EMPTY_CATALOGUE })
    renderHome()

    const start = await screen.findByRole('link', { name: /start a run/i })
    expect(start).toHaveAttribute('href', '/runs')
    const firstRun = screen.getByRole('region', { name: /first run/i })
    // What happens next: the drafts wait in Review, approved records enter the catalogue.
    expect(firstRun).toHaveTextContent(/review/i)
    expect(firstRun).toHaveTextContent(/catalogue/i)
  })

  it('still lists open work next to the first steps', async () => {
    signIn('admin')
    answer({ '/api/catalogue': EMPTY_CATALOGUE })
    renderHome()

    expect(await screen.findByRole('link', { name: /start a run/i })).toBeInTheDocument()
    const panel = await openWork()
    expect(within(panel).getByRole('link', { name: 'Review next' })).toBeInTheDocument()
    expect(within(panel).queryByRole('link', { name: 'Open catalogue' })).not.toBeInTheDocument()
  })

  it('is not a first run when the catalogue request fails', async () => {
    signIn('admin')
    answer({}, ['/api/catalogue'])
    renderHome()

    const panel = await openWork()
    expect(await within(panel).findAllByRole('listitem')).toHaveLength(3)
    expect(screen.queryByRole('region', { name: /first run/i })).not.toBeInTheDocument()
  })
})

describe('Home for a signed-in non-admin (MKC-595.4)', () => {
  it('offers Catalogue and Advisor and sends no admin request', async () => {
    signIn()
    answer()
    renderHome()

    expect(screen.getByRole('link', { name: /catalogue/i })).toHaveAttribute('href', '/catalogue')
    expect(screen.getByRole('link', { name: /advisor/i })).toHaveAttribute('href', '/advisor')
    expect(screen.queryByRole('region', { name: /open work/i })).not.toBeInTheDocument()
    await Promise.resolve()
    expect(apiFetch).not.toHaveBeenCalled()
  })

  it('sends no admin request while the user is still loading', async () => {
    signIn(undefined, false)
    answer()
    renderHome()

    await Promise.resolve()
    expect(screen.queryByRole('region', { name: /open work/i })).not.toBeInTheDocument()
    expect(apiFetch).not.toHaveBeenCalled()
  })
})
