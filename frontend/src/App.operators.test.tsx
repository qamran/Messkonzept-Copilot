import { useAuth, useUser } from '@clerk/react'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { FICTIONAL_ONLY, OPERATORS } from '@/pages/OperatorsPage.fixtures'

import App from './App'

// MKC-595.15 red tests (test agent), issue #610 success criterion 2: the Runs page offers every
// operator with a segmenter (NEW Netz included) and the Advisor the operators with approved
// records, both from `GET /api/operators`; no hard-coded operator list remains (App's
// `ADVISOR_OPERATORS` goes).
//
// Pinned: `App` loads `GET /api/operators` for the `/runs` and `/advisor` routes and passes
// the filtered list to the pages' existing `operators` prop ({id, label}; the label is the
// API's `name`). Runs: `segmenter` true. Advisor: `records` > 0. Order as the API sends it.
// After the load the first operator is selected. An answer that is not a list leaves the
// select empty; the page still renders.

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

function signIn(role: string | undefined, operators: unknown = OPERATORS) {
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: true } as unknown as AuthState)
  vi.mocked(useUser).mockReturnValue({
    isLoaded: true,
    isSignedIn: true,
    user: { publicMetadata: role ? { role } : {} },
  } as unknown as UserState)
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase()
    if (path === '/api/operators') return Response.json(operators)
    if (path === '/api/runs' && method === 'POST') return Response.json({ id: 1, state: 'running' }, { status: 201 })
    if (path === '/api/runs/limits') return Response.json({ max_cost_eur: '1.25' })
    // A well-formed facts answer: the fallback `[]` made the facts card throw after the test.
    if (path === '/api/advisor/facts') {
      return Response.json({
        operator_id: 'beispiel-netz',
        pv: { kwp: null, feed_in: 'surplus', generation_metered: null },
        battery: { present: false, inverter: null },
        sve: [],
        extra_households: 0,
        unknown: [],
        out_of_scope: [],
      })
    }
    if (path === '/api/admin/backup-status') {
      return Response.json({ state: 'never', last_run: null, last_success: null, stale: true })
    }
    if (path === '/api/admin/usage') return Response.json({ database_bytes: null, storage_bytes: null })
    if (path === '/api/admin/ping') return Response.json({ status: 'ok' })
    return Response.json([])
  })
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

function operatorSelect() {
  return screen.getByRole('combobox', { name: /operator/i }) as HTMLSelectElement
}

function optionTexts() {
  return within(operatorSelect())
    .queryAllByRole('option')
    .map((o) => o.textContent)
}

afterEach(() => vi.resetAllMocks())

describe('the Runs page takes its operators from the API (MKC-595.15)', () => {
  it('offers every operator with a segmenter, NEW Netz included, and no other', async () => {
    signIn('admin')
    renderAt('/runs')
    await screen.findByRole('heading', { level: 1, name: /runs/i })
    await waitFor(() => expect(optionTexts()).toEqual(['Stromnetz Berlin GmbH', 'Sachsen Netze GmbH', 'NEW Netz GmbH']))
    expect(vi.mocked(apiFetch).mock.calls.some(([p]) => p === '/api/operators')).toBe(true)
  })

  it('offers only what the API names (no hard-coded list)', async () => {
    signIn('admin', FICTIONAL_ONLY)
    renderAt('/runs')
    await screen.findByRole('heading', { level: 1, name: /runs/i })
    await waitFor(() => expect(optionTexts()).toEqual(['Beispiel Netz AG']))
  })

  it('selects the first operator once loaded and starts a run for it', async () => {
    signIn('admin', FICTIONAL_ONLY)
    renderAt('/runs')
    await waitFor(() => expect(operatorSelect().value).toBe('beispiel-netz'))
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /start run/i }))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: /confirm/i }))
    await waitFor(() => {
      const posts = vi.mocked(apiFetch).mock.calls.filter(([p, i]) => p === '/api/runs' && i?.method === 'POST')
      expect(posts).toHaveLength(1)
      expect(JSON.parse(String(posts[0][1]?.body))).toEqual({ operator: 'beispiel-netz' })
    })
  })

  it('renders with an empty select when the answer is not a list', async () => {
    signIn('admin', { detail: 'unexpected' })
    renderAt('/runs')
    await screen.findByRole('heading', { level: 1, name: /runs/i })
    await waitFor(() => expect(vi.mocked(apiFetch).mock.calls.some(([p]) => p === '/api/operators')).toBe(true))
    expect(optionTexts()).toEqual([])
  })
})

describe('the Advisor takes its operators from the API (MKC-595.15)', () => {
  it('offers the operators with approved records, and no other', async () => {
    signIn(undefined)
    renderAt('/advisor')
    await waitFor(() => expect(optionTexts()).toEqual(['Stromnetz Berlin GmbH', 'Sachsen Netze GmbH']))
    expect(operatorSelect().value).toBe('stromnetz-berlin')
  })

  it('offers only what the API names (no hard-coded list)', async () => {
    signIn(undefined, FICTIONAL_ONLY)
    renderAt('/advisor')
    await waitFor(() => expect(optionTexts()).toEqual(['Beispiel Netz AG']))
  })

  it('holds the first loaded operator in its state: the facts request names it', async () => {
    // A select shows its first option even when its value matches none, so `.value` alone
    // proves nothing: the request does.
    signIn(undefined, FICTIONAL_ONLY)
    renderAt('/advisor')
    await waitFor(() => expect(optionTexts()).toEqual(['Beispiel Netz AG']))
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Site description'), 'Synthetic house with PV')
    await user.click(screen.getByRole('button', { name: /extract facts/i }))
    await waitFor(() => {
      const facts = vi.mocked(apiFetch).mock.calls.filter(([p]) => p === '/api/advisor/facts')
      expect(facts).toHaveLength(1)
      expect(JSON.parse(String(facts[0][1]?.body))).toMatchObject({ operator_id: 'beispiel-netz' })
    })
  })
})

describe('no hard-coded operator list in App (MKC-595.15)', () => {
  it('has no ADVISOR_OPERATORS and names no operator id', async () => {
    const sources = import.meta.glob('./App.tsx', { query: '?raw', import: 'default', eager: true })
    const app = String(sources['./App.tsx'])
    expect(app.length).toBeGreaterThan(0)
    expect(app).not.toMatch(/ADVISOR_OPERATORS/)
    expect(app).not.toMatch(/stromnetz-berlin|sachsennetze|new-netz/)
  })
})
