import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import * as advisor from '@/lib/advisor'
import type { SiteFacts } from '@/lib/advisor'

import { AdvisorPage } from './AdvisorPage'

// MKC-315 mutation pass (test agent): what AdvisorPage.answers.test.tsx left open; each test
// names the mutant it kills.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const OPERATORS = [{ id: 'stromnetz-berlin', label: 'Stromnetz Berlin' }]
const METER_TEXT = 'Should the PV generation be measured by a meter of its own?'
const HOUSEHOLDS_TEXT = 'How many further households share the grid connection?'
const QUESTIONS = [
  { field: 'pv.generation_metered', text: METER_TEXT, options: ['yes', 'no'] },
  { field: 'extra_households', text: HOUSEHOLDS_TEXT, options: [] },
]

const FACTS: SiteFacts = {
  operator_id: 'stromnetz-berlin',
  pv: { kwp: null, feed_in: 'surplus', generation_metered: null },
  battery: { present: true, inverter: 'separate' },
  sve: [],
  extra_households: null,
  unknown: ['pv.kwp', 'pv.generation_metered', 'extra_households'],
  out_of_scope: [],
}

const MATCH = {
  operator_id: 'stromnetz-berlin',
  status: 'match',
  concepts: [
    {
      concept_id: 322,
      record_key: 'stromnetz-berlin:2.2',
      number: '2.2',
      title: 'Überschusseinspeisung ohne Erzeugungsmessung',
      lbs: [{ code: '9992000000042', provenance: 'stated' }],
    },
  ],
  conditional: [],
  explanation: 'Messkonzept 2.2 fits the confirmed site facts.',
  citations: [{ record_key: 'stromnetz-berlin:2.2', concept_id: 322, number: '2.2', document: 'b'.repeat(64), page: 13 }],
  questions: [],
}

async function confirmFacts() {
  render(<AdvisorPage operators={OPERATORS} />)
  await userEvent.type(screen.getByLabelText(/site description/i), 'EFH mit PV und Speicher')
  await userEvent.click(screen.getByRole('button', { name: /extract facts/i }))
  await userEvent.click(await screen.findByRole('button', { name: /confirm/i }))
}

describe('AdvisorPage answer gaps (MKC-315 mutation pass)', () => {
  it('offers no answer before a number is typed (P7)', async () => {
    vi.mocked(apiFetch).mockImplementation(async (path: string) =>
      path === '/api/advisor/facts' ? Response.json(FACTS) : Response.json(QUESTIONS),
    )
    await confirmFacts()
    const households = await screen.findByRole('group', { name: HOUSEHOLDS_TEXT })

    expect(within(households).getByRole('button', { name: 'Answer' })).toBeDisabled()
    await userEvent.type(within(households).getByRole('spinbutton'), '0')
    expect(within(households).getByRole('button', { name: 'Answer' })).toBeEnabled()
  })

  it('disables the answers while an answer is sent (P6)', async () => {
    let release: (response: Response) => void = () => undefined
    let calls = 0
    vi.mocked(apiFetch).mockImplementation(async (path: string) => {
      if (path === '/api/advisor/facts') return Response.json(FACTS)
      calls += 1
      if (calls === 1) return Response.json(QUESTIONS)
      return new Promise<Response>((resolve) => {
        release = resolve
      })
    })
    await confirmFacts()
    const meter = await screen.findByRole('group', { name: METER_TEXT })

    await userEvent.click(within(meter).getByRole('button', { name: 'no' }))

    expect(within(meter).getByRole('button', { name: 'yes' })).toBeDisabled()
    release(Response.json([]))
  })

  it('shows no earlier recommendation when the one after an answer fails (P9)', async () => {
    let recommends = 0
    vi.mocked(apiFetch).mockImplementation(async (path: string) => {
      if (path === '/api/advisor/facts') return Response.json(FACTS)
      if (path === '/api/advisor/questions') return Response.json(QUESTIONS)
      recommends += 1
      return recommends === 1 ? Response.json(MATCH) : new Response('', { status: 500 })
    })
    await confirmFacts()
    await userEvent.click(await screen.findByRole('button', { name: /get recommendation/i }))
    await screen.findByRole('heading', { name: /Messkonzept 2\.2/ })

    await userEvent.click(within(screen.getByRole('group', { name: METER_TEXT })).getByRole('button', { name: 'no' }))

    expect(await screen.findByText(/500/)).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /Messkonzept 2\.2/ })).not.toBeInTheDocument()
  })
})

describe('applyAnswer (MKC-315 mutation pass)', () => {
  it('sets the module only on the devices without one (L5)', () => {
    const facts: SiteFacts = {
      ...FACTS,
      sve: [
        { type: 'wallbox', modul14a: null },
        { type: 'heat_pump', modul14a: 1 },
      ],
      unknown: ['sve.modul14a'],
    }

    const next = advisor.applyAnswer(facts, 'sve.modul14a', '2')

    expect(next.sve).toEqual([
      { type: 'wallbox', modul14a: 2 },
      { type: 'heat_pump', modul14a: 1 },
    ])
    expect(next.unknown).toEqual([])
  })
})
