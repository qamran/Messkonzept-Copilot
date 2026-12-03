import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'

// MKC-37 (new ruling 1, 01.12.2026, "minimize reliance on the user"): derived and
// machine-verified rows need no human. `AdvisorRulesPage` (route `/advisor/rules`, admin
// only) lists only the `needs_review` rows, in a form, never as JSON or YAML, and verifies
// them.
//
// Pinned: one region per `needs_review` rule, named by its title; no region for other rows;
// "No rows need review" when there are none. In a region: the sources, "Drafted by <id>",
// "Checked by <id>" (when set), the citation's quote and "page <n>". After a verify:
// "Verified by <name>" (MKC-311.2: the signed-in user's name) with a <time dateTime=verified_at>. Form: a text input "Title"; selects
// "PV", "Feed-in", "Generation metered", "Battery", "Battery inverter", "Controllable
// consumer", "§14a module", "Extra households" (value '' = any; yes/no selects use 'yes' and
// 'no'); one checkbox per Codeliste structure (name holds code and Bezeichnung); groups
// "Required meters", "Excluded meters" (one checkbox per purpose) and "Required components",
// "Excluded components" (one per kind, the name starts with the kind's code). "Verify" posts
// the form as `RuleBody`.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

const LBS = [
  { code: '9992000000026', bezeichnung: 'Verbrauch mit einer Messlokation (Standard)' },
  { code: '9992000000042', bezeichnung: 'Erzeugung ohne getrennt gemessene Erzeugung' },
  { code: '9992000000133', bezeichnung: 'Erzeugung mit getrennt gemessener Erzeugung' },
]

const PENDING: RuleRow = {
  id: 'pv-speicher-getrennt',
  title: 'PV with a battery on its own inverter',
  when: {
    pv: true,
    feed_in: 'surplus',
    generation_metered: false,
    battery: true,
    battery_inverter: 'separate',
    sve: false,
    sve_modul14a: null,
    extra_households: null,
  },
  lbs: ['9992000000042'],
  concept: { meter_purposes: ['Zweirichtung'], no_meter_purposes: ['Erzeugung'], components: ['G', 'B'], no_components: [] },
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

const DERIVED: RuleRow = {
  id: 'musterstadt-netz-1',
  title: 'Household without PV',
  when: {
    pv: false,
    feed_in: null,
    generation_metered: null,
    battery: false,
    battery_inverter: null,
    sve: false,
    sve_modul14a: null,
    extra_households: null,
  },
  lbs: ['9992000000026'],
  concept: { meter_purposes: ['Bezug'], no_meter_purposes: [], components: [], no_components: [] },
  status: 'derived',
  provenance: { sources: ['musterstadt-netz:1', 'LBS 9992000000026'], drafted_by: null, checked_by: null, citation: null },
  verified_by: null,
  verified_at: null,
  edited: false,
}

const MACHINE: RuleRow = {
  ...PENDING,
  id: 'pv-speicher-gemeinsam',
  title: 'PV with a battery on the shared inverter',
  when: { ...PENDING.when, battery_inverter: 'shared' },
  status: 'machine_verified',
}

type Answer = (path: string, init?: RequestInit) => Response | undefined

function serve(answer?: Answer, rows: RuleRow[] = [DERIVED, PENDING, MACHINE]) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    const special = answer?.(path, init)
    if (special) return special
    if (path === '/api/advisor/rules') return Response.json(rows)
    if (path === '/api/advisor/lbs') return Response.json(LBS)
    if (path.startsWith('/api/advisor/rules/')) {
      const sentBody = JSON.parse(String(init?.body))
      return Response.json({
        ...PENDING,
        ...sentBody,
        status: 'human_verified',
        verified_by: 'user_admin_1',
        verified_at: '2026-12-01T11:00:00Z',
      })
    }
    return new Response(null, { status: 404 })
  })
}

function posts() {
  return vi.mocked(apiFetch).mock.calls.filter(([path, init]) => String(path).startsWith('/api/advisor/rules/') && init?.method === 'POST')
}

const TITLE = 'PV with a battery on its own inverter'

async function region(title: string = TITLE) {
  return within(await screen.findByRole('region', { name: title }))
}

function expectNoJson() {
  expect(document.querySelector('pre')).toBeNull()
  const text = document.body.textContent ?? ''
  expect(text).not.toMatch(/[{}]/)
  expect(text).not.toContain('":')
}

describe('AdvisorRulesPage (MKC-37)', () => {
  it('lists only the rows that need review', async () => {
    serve()
    render(<AdvisorRulesPage />)

    expect(await screen.findByRole('heading', { name: /rule table/i })).toBeInTheDocument()
    await region()
    expect(screen.getAllByRole('region')).toHaveLength(1)
    expect(screen.queryByRole('region', { name: DERIVED.title })).toBeNull()
    expect(screen.queryByRole('region', { name: MACHINE.title })).toBeNull()
  })

  it('says so when no row needs review', async () => {
    serve(undefined, [DERIVED, MACHINE])
    render(<AdvisorRulesPage />)

    expect(await screen.findByText(/no rows need review/i)).toBeInTheDocument()
    expect(screen.queryAllByRole('region')).toHaveLength(0)
  })

  it('shows the provenance: sources, both models and the citation', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const row = await region()
    expect(row.getByText(/musterstadt-netz:4/)).toBeInTheDocument()
    expect(row.getByText(/drafted by openrouter:a\/cheap/i)).toBeInTheDocument()
    expect(row.getByText(/checked by anthropic:c-haiku/i)).toBeInTheDocument()
    expect(row.getByText(/Der Speicher hat einen eigenen Wechselrichter\./)).toBeInTheDocument()
    expect(row.getByText(/page 6/i)).toBeInTheDocument()
    expect(row.queryByText(/verified by/i)).toBeNull()
  })

  it('shows the rule as a form, not as JSON', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const row = await region()
    // MKC-307: the read view has no JSON either; the form fields appear only on "Edit", the
    // unselected LBS codes only in the picker ("Add LBS code").
    expectNoJson()
    await userEvent.click(row.getByRole('button', { name: 'Edit' }))
    await userEvent.click(row.getByRole('button', { name: /add lbs code/i }))
    expect(row.getByLabelText('Title')).toHaveValue(TITLE)
    expect(row.getByLabelText('PV')).toHaveValue('yes')
    expect(row.getByLabelText('Feed-in')).toHaveValue('surplus')
    expect(row.getByLabelText('Generation metered')).toHaveValue('no')
    expect(row.getByLabelText('Battery')).toHaveValue('yes')
    expect(row.getByLabelText('Battery inverter')).toHaveValue('separate')
    expect(row.getByLabelText('Controllable consumer')).toHaveValue('no')
    expect(row.getByLabelText('§14a module')).toHaveValue('')
    expect(row.getByLabelText('Extra households')).toHaveValue('')

    expect(row.getByRole('checkbox', { name: /9992000000042.*Erzeugung ohne getrennt gemessene Erzeugung/ })).toBeChecked()
    expect(row.getByRole('checkbox', { name: /9992000000133/ })).not.toBeChecked()

    const required = within(row.getByRole('group', { name: 'Required meters' }))
    expect(required.getByRole('checkbox', { name: /^Zweirichtung/ })).toBeChecked()
    expect(required.getByRole('checkbox', { name: /^Bezug/ })).not.toBeChecked()
    const excluded = within(row.getByRole('group', { name: 'Excluded meters' }))
    expect(excluded.getByRole('checkbox', { name: /^Erzeugung/ })).toBeChecked()
    const parts = within(row.getByRole('group', { name: 'Required components' }))
    expect(parts.getByRole('checkbox', { name: /^G\b/ })).toBeChecked()
    expect(parts.getByRole('checkbox', { name: /^B\b/ })).toBeChecked()
    const noParts = within(row.getByRole('group', { name: 'Excluded components' }))
    expect(noParts.getByRole('checkbox', { name: /^B\b/ })).not.toBeChecked()

    expectNoJson()
  })

  it('verifies a row unchanged with its own values', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const row = await region()
    await userEvent.click(row.getByRole('button', { name: 'Verify' }))

    await waitFor(() => expect(posts()).toHaveLength(1))
    const [path, init] = posts()[0]
    expect(path).toBe('/api/advisor/rules/pv-speicher-getrennt')
    expect(JSON.parse(String(init?.body))).toEqual({
      title: PENDING.title,
      when: PENDING.when,
      lbs: PENDING.lbs,
      concept: PENDING.concept,
    })
    expect(await screen.findByText(/verified by Ada Admin/i)).toBeInTheDocument()
    expect(document.querySelector('time[datetime="2026-12-01T11:00:00Z"]')).not.toBeNull()
  })

  it('sends the corrections made in the form', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const row = await region()
    // MKC-307: the form fields appear only on "Edit", the unselected LBS codes only in the picker.
    await userEvent.click(row.getByRole('button', { name: 'Edit' }))
    await userEvent.click(row.getByRole('button', { name: /add lbs code/i }))
    const title = row.getByLabelText('Title')
    await userEvent.clear(title)
    await userEvent.type(title, 'PV with a battery, corrected')
    await userEvent.selectOptions(row.getByLabelText('Battery inverter'), 'shared')
    await userEvent.selectOptions(row.getByLabelText('Generation metered'), '')
    await userEvent.selectOptions(row.getByLabelText('§14a module'), '2')
    await userEvent.click(row.getByRole('checkbox', { name: /9992000000133/ }))
    await userEvent.click(row.getByRole('checkbox', { name: /9992000000042/ }))
    await userEvent.click(within(row.getByRole('group', { name: 'Required meters' })).getByRole('checkbox', { name: /^Erzeugung/ }))
    await userEvent.click(row.getByRole('button', { name: 'Verify' }))

    await waitFor(() => expect(posts()).toHaveLength(1))
    const sentBody = JSON.parse(String(posts()[0][1]?.body))
    expect(sentBody.title).toBe('PV with a battery, corrected')
    expect(sentBody.when).toEqual({ ...PENDING.when, battery_inverter: 'shared', generation_metered: null, sve_modul14a: 2 })
    expect(sentBody.lbs).toEqual(['9992000000133'])
    expect(sentBody.concept.meter_purposes).toEqual(expect.arrayContaining(['Zweirichtung', 'Erzeugung']))
    expect(sentBody.concept.meter_purposes).toHaveLength(2)
    expect(Object.keys(sentBody).sort()).toEqual(['concept', 'lbs', 'title', 'when'])
  })

  it('shows a failed save with its status and no JSON', async () => {
    serve((path, init) =>
      init?.method === 'POST' && path.startsWith('/api/advisor/rules/')
        ? Response.json({ detail: [{ loc: ['body', 'lbs'], msg: 'unknown code' }] }, { status: 422 })
        : undefined,
    )
    render(<AdvisorRulesPage />)

    const row = await region()
    await userEvent.click(row.getByRole('button', { name: 'Verify' }))

    expect(await row.findByRole('alert')).toHaveTextContent(/422/)
    expect(row.queryByText(/verified by/i)).toBeNull()
    expectNoJson()
  })

  it('shows a failed load with its status', async () => {
    serve((path) => (path === '/api/advisor/rules' ? new Response('{"detail":"x"}', { status: 500 }) : undefined))
    render(<AdvisorRulesPage />)

    expect(await screen.findByRole('alert')).toHaveTextContent(/500/)
    expectNoJson()
  })
})
