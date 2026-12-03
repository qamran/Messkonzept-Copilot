import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'

// MKC-37 (coordinator ruling F, decision 110): a machine-verified row is listed with "Send to
// review"; sent, it becomes a `needs_review` form that names who sent it, and is verified
// there. A failed send shows its status.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

const MACHINE: RuleRow = {
  id: 'pv-speicher-gemeinsam',
  title: 'PV with a battery on the shared inverter',
  when: {
    pv: true,
    feed_in: 'surplus',
    generation_metered: false,
    battery: true,
    battery_inverter: 'shared',
    sve: false,
    sve_modul14a: null,
    extra_households: null,
  },
  lbs: ['9992000000042'],
  concept: { meter_purposes: ['Zweirichtung'], no_meter_purposes: [], components: ['G', 'B'], no_components: [] },
  status: 'machine_verified',
  provenance: {
    sources: ['musterstadt-netz:4'],
    drafted_by: 'openrouter:a/cheap',
    checked_by: 'anthropic:c-haiku',
    citation: { document: 'd'.repeat(64), page: 6, quote: 'Der Speicher ist am gemeinsamen Wechselrichter.' },
  },
  verified_by: null,
  verified_at: null,
  edited: false,
}

const SENT: RuleRow = {
  ...MACHINE,
  status: 'needs_review',
  review_reason: 'contradicts derived battery',
  review_requested_by: 'user_admin_1',
  review_requested_at: '2026-12-01T12:00:00Z',
}

function serve(sendStatus = 200) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/advisor/rules') return Response.json([MACHINE])
    if (path === '/api/advisor/lbs') return Response.json([{ code: '9992000000042', bezeichnung: 'Erzeugung' }])
    if (path.endsWith('/review') && init?.method === 'POST') {
      return sendStatus === 200 ? Response.json(SENT) : new Response('', { status: sendStatus })
    }
    if (init?.method === 'POST') {
      return Response.json({ ...SENT, status: 'human_verified', verified_by: 'user_admin_1', verified_at: '2026-12-01T12:05:00Z' })
    }
    return new Response(null, { status: 404 })
  })
}

const SEND = { name: `Send to review: ${MACHINE.title}` }

// MKC-307: the machine-verified rows sit in a collapsed section; open it first.
async function expandMachineRows() {
  await userEvent.click(await screen.findByRole('button', { name: /checked by two models/i }))
}

describe('AdvisorRulesPage, send to review (MKC-37)', () => {
  it('lists a machine-verified row with a send button, not as a form', async () => {
    serve()
    render(<AdvisorRulesPage />)

    await expandMachineRows()
    expect(await screen.findByRole('button', SEND)).toBeInTheDocument()
    expect(screen.getByText(/no rows need review/i)).toBeInTheDocument()
    expect(screen.queryAllByRole('region')).toHaveLength(0)
  })

  it('moves the row into a review form that names who sent it, then verifies it', async () => {
    serve()
    render(<AdvisorRulesPage />)

    await expandMachineRows()
    await userEvent.click(await screen.findByRole('button', SEND))

    const row = within(await screen.findByRole('region', { name: MACHINE.title }))
    expect(row.getByText(/sent to review by user_admin_1/i)).toBeInTheDocument()
    expect(row.getByText('Why it needs review: contradicts derived battery')).toBeInTheDocument()
    // MKC-307: the form fields appear only on "Edit"; "Verify" there sends the form.
    await userEvent.click(row.getByRole('button', { name: 'Edit' }))
    expect(row.getByLabelText('Battery inverter')).toHaveValue('shared')
    expect(screen.queryByRole('button', SEND)).toBeNull()
    expect(vi.mocked(apiFetch)).toHaveBeenCalledWith('/api/advisor/rules/pv-speicher-gemeinsam/review', { method: 'POST' })

    await userEvent.click(row.getByRole('button', { name: 'Verify' }))
    expect(await row.findByText(/verified by Ada Admin/i)).toBeInTheDocument()
  })

  it('shows a failed send with its status', async () => {
    serve(409)
    render(<AdvisorRulesPage />)

    await expandMachineRows()
    await userEvent.click(await screen.findByRole('button', SEND))

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent(/409/))
    expect(screen.queryAllByRole('region')).toHaveLength(0)
  })
})
