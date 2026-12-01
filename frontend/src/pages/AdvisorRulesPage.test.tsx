import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'

// MKC-37 (coordinator ruling 1): the rule table is verified in the product, in a form, never
// as JSON or YAML. `AdvisorRulesPage` (route `/advisor/rules`, admin only) lists every rule
// row with its provenance and sources, lets the admin correct it and marks it verified.
//
// Pinned: one region per rule, named by its title. In it: "Drafted by <model>", each source,
// "Not verified" or "Verified by <id>" with a <time dateTime=verified_at>, "Edited" when the
// row was changed. Form: a text input "Title"; selects "PV", "Feed-in", "Generation metered",
// "Battery", "Battery inverter", "Controllable consumer", "§14a module", "Extra households"
// (value '' = any; yes/no selects use 'yes' and 'no'); one checkbox per Codeliste structure
// (name holds code and Bezeichnung); groups "Required meters", "Excluded meters" (one checkbox
// per purpose) and "Required components", "Excluded components" (one per kind, the name starts
// with the kind's code). "Verify" posts the form as `RuleBody`.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const LBS = [
  { code: '9992000000026', bezeichnung: 'Verbrauch mit einer Messlokation (Standard)' },
  { code: '9992000000042', bezeichnung: 'Erzeugung ohne getrennt gemessene Erzeugung' },
  { code: '9992000000133', bezeichnung: 'Erzeugung mit getrennt gemessener Erzeugung' },
]

const PV: RuleRow = {
  id: 'pv-ueberschuss',
  title: 'PV surplus without battery',
  when: {
    pv: true,
    feed_in: 'surplus',
    generation_metered: false,
    battery: false,
    battery_inverter: null,
    sve: false,
    sve_modul14a: null,
    extra_households: null,
  },
  lbs: ['9992000000042'],
  concept: { meter_purposes: ['Zweirichtung'], no_meter_purposes: ['Erzeugung'], components: ['G'], no_components: ['B'] },
  provenance: { drafted_by: 'openrouter:some/model', sources: ['BDEW Codeliste LBS 1.0, p. 23', 'Musterstadt catalogue p. 4'] },
  verified_by: null,
  verified_at: null,
  edited: false,
}

const BEZUG: RuleRow = {
  id: 'bezug',
  title: 'Household without PV',
  when: {
    pv: false,
    feed_in: null,
    generation_metered: null,
    battery: null,
    battery_inverter: null,
    sve: false,
    sve_modul14a: null,
    extra_households: null,
  },
  lbs: ['9992000000026'],
  concept: { meter_purposes: ['Bezug'], no_meter_purposes: [], components: [], no_components: [] },
  provenance: { drafted_by: 'openrouter:some/model', sources: ['BDEW Codeliste LBS 1.0, p. 19'] },
  verified_by: 'user_admin_1',
  verified_at: '2026-12-01T10:15:00Z',
  edited: true,
}

type Answer = (path: string, init?: RequestInit) => Response | undefined

function serve(answer?: Answer) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    const special = answer?.(path, init)
    if (special) return special
    if (path === '/api/advisor/rules') return Response.json([BEZUG, PV])
    if (path === '/api/advisor/lbs') return Response.json(LBS)
    if (path.startsWith('/api/advisor/rules/')) {
      const sentBody = JSON.parse(String(init?.body))
      return Response.json({ ...PV, ...sentBody, verified_by: 'user_admin_1', verified_at: '2026-12-01T11:00:00Z' })
    }
    return new Response(null, { status: 404 })
  })
}

function posts() {
  return vi.mocked(apiFetch).mock.calls.filter(([path, init]) => String(path).startsWith('/api/advisor/rules/') && init?.method === 'POST')
}

async function region(title: string) {
  return within(await screen.findByRole('region', { name: title }))
}

function expectNoJson() {
  expect(document.querySelector('pre')).toBeNull()
  const text = document.body.textContent ?? ''
  expect(text).not.toMatch(/[{}]/)
  expect(text).not.toContain('":')
}

describe('AdvisorRulesPage (MKC-37)', () => {
  it('lists every rule with its provenance, sources and verification state', async () => {
    serve()
    render(<AdvisorRulesPage />)

    expect(await screen.findByRole('heading', { name: /rule table/i })).toBeInTheDocument()
    const pv = await region('PV surplus without battery')
    expect(pv.getByText(/drafted by openrouter:some\/model/i)).toBeInTheDocument()
    expect(pv.getByText(/BDEW Codeliste LBS 1\.0, p\. 23/)).toBeInTheDocument()
    expect(pv.getByText(/Musterstadt catalogue p\. 4/)).toBeInTheDocument()
    expect(pv.getByText(/not verified/i)).toBeInTheDocument()

    const bezug = await region('Household without PV')
    expect(bezug.getByText(/verified by user_admin_1/i)).toBeInTheDocument()
    const time = document.querySelector('time[datetime="2026-12-01T10:15:00Z"]')
    expect(time).not.toBeNull()
    expect(bezug.getByText(/^edited$/i)).toBeInTheDocument()
    expect(pv.queryByText(/^edited$/i)).toBeNull()
  })

  it('shows the rule as a form, not as JSON', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const pv = await region('PV surplus without battery')
    expect(pv.getByLabelText('Title')).toHaveValue('PV surplus without battery')
    expect(pv.getByLabelText('PV')).toHaveValue('yes')
    expect(pv.getByLabelText('Feed-in')).toHaveValue('surplus')
    expect(pv.getByLabelText('Generation metered')).toHaveValue('no')
    expect(pv.getByLabelText('Battery')).toHaveValue('no')
    expect(pv.getByLabelText('Battery inverter')).toHaveValue('')
    expect(pv.getByLabelText('Controllable consumer')).toHaveValue('no')
    expect(pv.getByLabelText('§14a module')).toHaveValue('')
    expect(pv.getByLabelText('Extra households')).toHaveValue('')

    expect(pv.getByRole('checkbox', { name: /9992000000042.*Erzeugung ohne getrennt gemessene Erzeugung/ })).toBeChecked()
    expect(pv.getByRole('checkbox', { name: /9992000000133/ })).not.toBeChecked()

    const required = within(pv.getByRole('group', { name: 'Required meters' }))
    expect(required.getByRole('checkbox', { name: /^Zweirichtung/ })).toBeChecked()
    expect(required.getByRole('checkbox', { name: /^Bezug/ })).not.toBeChecked()
    const excluded = within(pv.getByRole('group', { name: 'Excluded meters' }))
    expect(excluded.getByRole('checkbox', { name: /^Erzeugung/ })).toBeChecked()
    const parts = within(pv.getByRole('group', { name: 'Required components' }))
    expect(parts.getByRole('checkbox', { name: /^G\b/ })).toBeChecked()
    const noParts = within(pv.getByRole('group', { name: 'Excluded components' }))
    expect(noParts.getByRole('checkbox', { name: /^B\b/ })).toBeChecked()

    expectNoJson()
  })

  it('verifies a row unchanged with its own values', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const pv = await region('PV surplus without battery')
    await userEvent.click(pv.getByRole('button', { name: 'Verify' }))

    await waitFor(() => expect(posts()).toHaveLength(1))
    const [path, init] = posts()[0]
    expect(path).toBe('/api/advisor/rules/pv-ueberschuss')
    expect(JSON.parse(String(init?.body))).toEqual({ title: PV.title, when: PV.when, lbs: PV.lbs, concept: PV.concept })
    expect(await pv.findByText(/verified by user_admin_1/i)).toBeInTheDocument()
  })

  it('sends the corrections made in the form', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const pv = await region('PV surplus without battery')
    const title = pv.getByLabelText('Title')
    await userEvent.clear(title)
    await userEvent.type(title, 'PV surplus, corrected')
    await userEvent.selectOptions(pv.getByLabelText('Battery'), '')
    await userEvent.selectOptions(pv.getByLabelText('Battery inverter'), 'separate')
    await userEvent.selectOptions(pv.getByLabelText('§14a module'), '2')
    await userEvent.click(pv.getByRole('checkbox', { name: /9992000000133/ }))
    await userEvent.click(pv.getByRole('checkbox', { name: /9992000000042/ }))
    await userEvent.click(within(pv.getByRole('group', { name: 'Required meters' })).getByRole('checkbox', { name: /^Erzeugung/ }))
    await userEvent.click(pv.getByRole('button', { name: 'Verify' }))

    await waitFor(() => expect(posts()).toHaveLength(1))
    const sentBody = JSON.parse(String(posts()[0][1]?.body))
    expect(sentBody.title).toBe('PV surplus, corrected')
    expect(sentBody.when).toEqual({ ...PV.when, battery: null, battery_inverter: 'separate', sve_modul14a: 2 })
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

    const pv = await region('PV surplus without battery')
    await userEvent.click(pv.getByRole('button', { name: 'Verify' }))

    expect(await pv.findByRole('alert')).toHaveTextContent(/422/)
    expect(pv.getByText(/not verified/i)).toBeInTheDocument()
    expectNoJson()
  })

  it('shows a failed load with its status', async () => {
    serve((path) => (path === '/api/advisor/rules' ? new Response('{"detail":"x"}', { status: 500 }) : undefined))
    render(<AdvisorRulesPage />)

    expect(await screen.findByRole('alert')).toHaveTextContent(/500/)
    expectNoJson()
  })
})
