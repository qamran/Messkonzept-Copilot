import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'

// MKC-37 mutation pass (test agent): the page survivors. A yes/no select sends `true` for
// "yes" and `false` for "no"; the Verify button is disabled while its request runs; "No rows
// need review" appears only once the rows are loaded.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

const PENDING: RuleRow = {
  id: 'pv-speicher-getrennt',
  title: 'PV with a battery on its own inverter',
  when: {
    pv: true,
    feed_in: null,
    generation_metered: false,
    battery: null,
    battery_inverter: 'separate',
    sve: null,
    sve_modul14a: null,
    extra_households: null,
  },
  lbs: ['9992000000042'],
  concept: { meter_purposes: [], no_meter_purposes: [], components: [], no_components: [] },
  status: 'needs_review',
  provenance: {
    sources: ['musterstadt-netz:4'],
    drafted_by: 'openrouter:a/cheap',
    checked_by: 'anthropic:c-haiku',
    citation: { document: 'd'.repeat(64), page: 6, quote: 'Der Speicher hat einen eigenen Wechselrichter.' },
  },
  verified_by: null,
  verified_at: null,
  edited: false,
}

const LBS = [{ code: '9992000000042', bezeichnung: 'Erzeugung ohne getrennt gemessene Erzeugung' }]

const never = () => new Promise<Response>(() => {})

function serve(post: () => Promise<Response>) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/advisor/rules' && !init?.method) return Response.json([PENDING])
    if (path === '/api/advisor/lbs') return Response.json(LBS)
    return post()
  })
}

function posts() {
  return vi.mocked(apiFetch).mock.calls.filter(([, init]) => init?.method === 'POST')
}

describe('AdvisorRulesPage mutation pass (MKC-37)', () => {
  it('sends yes as true and no as false', async () => {
    serve(async () => Response.json({ ...PENDING, status: 'human_verified', verified_by: 'u', verified_at: '2026-12-01T11:00:00Z' }))
    render(<AdvisorRulesPage />)

    const row = within(await screen.findByRole('region', { name: PENDING.title }))
    // MKC-307: the form fields appear only on "Edit".
    await userEvent.click(row.getByRole('button', { name: 'Edit' }))
    await userEvent.selectOptions(row.getByLabelText('Battery'), 'yes')
    await userEvent.selectOptions(row.getByLabelText('Extra households'), 'yes')
    await userEvent.selectOptions(row.getByLabelText('PV'), 'no')
    await userEvent.selectOptions(row.getByLabelText('Generation metered'), 'yes')
    await userEvent.click(row.getByRole('button', { name: 'Verify' }))

    await waitFor(() => expect(posts()).toHaveLength(1))
    const sent = JSON.parse(String(posts()[0][1]?.body))
    expect(sent.when).toMatchObject({ battery: true, extra_households: true, pv: false, generation_metered: true })
  })

  it('disables Verify while the request runs', async () => {
    serve(never)
    render(<AdvisorRulesPage />)

    const row = within(await screen.findByRole('region', { name: PENDING.title }))
    const button = row.getByRole('button', { name: 'Verify' })
    await userEvent.click(button)

    await waitFor(() => expect(button).toBeDisabled())
    await userEvent.click(button)
    expect(posts()).toHaveLength(1)
  })

  it('says "No rows need review" only after the rows are loaded', async () => {
    vi.mocked(apiFetch).mockImplementation(never)
    render(<AdvisorRulesPage />)

    await screen.findByRole('heading', { name: /rule table/i })
    expect(screen.queryByText(/no rows need review/i)).toBeNull()
  })
})
