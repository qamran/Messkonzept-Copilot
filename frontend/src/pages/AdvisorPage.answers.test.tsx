import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { SiteFacts } from '@/lib/advisor'

import { AdvisorPage } from './AdvisorPage'

// MKC-315: the open questions can be answered on the page (production, 02.12.2026: they were
// text only, "Options: yes, no", and the user could not reach a match).
//
// Pinned flow:
// - Each question from /api/advisor/questions is a group (`role="group"`) named by the
//   question's text. A question with options has one button per option, named by the
//   option. A question without options (`extra_households`) has a number input and a button
//   "Answer".
// - Answering takes the confirmed facts, sets the answered fact and removes its key from
//   `unknown`, then posts the new facts to /api/advisor/questions and then to
//   /api/advisor/recommend (no extra click) and shows both answers. The new facts are the
//   confirmed facts from then on (a second answer keeps the first) and the facts card
//   shows them (read view and a fresh Edit).
// - Answer to fact: `pv.feed_in` the option; `pv.generation_metered` yes = true, no = false;
//   `battery.present` yes = `{ present: true, inverter: null }`, no = `{ present: false,
//   inverter: null }`; `battery.inverter` the option; `sve.modul14a` the number, on every
//   device without a module; `extra_households` the number typed.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const OPERATORS = [{ id: 'stromnetz-berlin', label: 'Stromnetz Berlin' }]

const METER_TEXT = 'Should the PV generation be measured by a meter of its own?'
const HOUSEHOLDS_TEXT = 'How many further households share the grid connection?'
const METER_Q = { field: 'pv.generation_metered', text: METER_TEXT, options: ['yes', 'no'] }
const HOUSEHOLDS_Q = { field: 'extra_households', text: HOUSEHOLDS_TEXT, options: [] }

/** The production facts of 02.12.2026. */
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
      title: 'Überschusseinspeisung ohne Erzeugungsmessung und mit Speicher (separate Wechselrichter)',
      lbs: [{ code: '9992000000042', provenance: 'stated' }],
    },
  ],
  conditional: [],
  explanation: 'Messkonzept 2.2 fits the confirmed site facts.',
  citations: [
    { record_key: 'stromnetz-berlin:2.2', concept_id: 322, number: '2.2', document: 'b'.repeat(64), page: 13 },
  ],
  questions: [],
}

type Body = Record<string, unknown>

/** Answers by path; /questions asks only what the posted facts leave unknown. */
function serve(questions: (facts: SiteFacts) => unknown[] = defaultQuestions) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/advisor/facts') return Response.json(FACTS)
    const body = JSON.parse(String(init?.body)) as SiteFacts
    if (path === '/api/advisor/questions') return Response.json(questions(body))
    if (path === '/api/advisor/recommend') return Response.json(MATCH)
    throw new Error(`unexpected request ${path}`)
  })
}

function defaultQuestions(facts: SiteFacts): unknown[] {
  return [
    ...(facts.unknown.includes('pv.generation_metered') ? [METER_Q] : []),
    ...(facts.unknown.includes('extra_households') ? [HOUSEHOLDS_Q] : []),
  ]
}

async function confirmFacts() {
  render(<AdvisorPage operators={OPERATORS} />)
  await userEvent.type(screen.getByLabelText(/site description/i), 'EFH mit PV und Speicher')
  await userEvent.click(screen.getByRole('button', { name: /extract facts/i }))
  await userEvent.click(await screen.findByRole('button', { name: /confirm/i }))
}

function calls(): { path: string; body: Body | null }[] {
  return vi.mocked(apiFetch).mock.calls.map(([path, init]) => ({
    path: String(path),
    body: init?.body ? (JSON.parse(String(init.body)) as Body) : null,
  }))
}

/** The requests made after the first `count` ones. */
function after(count: number) {
  return calls().slice(count)
}

describe('AdvisorPage answers the open questions (MKC-315)', () => {
  it('gives each open question an answer control built from its options', async () => {
    serve()
    await confirmFacts()

    const meter = await screen.findByRole('group', { name: METER_TEXT })
    expect(within(meter).getByRole('button', { name: 'yes' })).toBeInTheDocument()
    expect(within(meter).getByRole('button', { name: 'no' })).toBeInTheDocument()
    const households = screen.getByRole('group', { name: HOUSEHOLDS_TEXT })
    expect(within(households).getByRole('spinbutton')).toBeInTheDocument()
    expect(within(households).getByRole('button', { name: 'Answer' })).toBeInTheDocument()
  })

  it('updates the facts and re-runs the questions and the recommendation', async () => {
    serve()
    await confirmFacts()
    const meter = await screen.findByRole('group', { name: METER_TEXT })
    const before = calls().length

    await userEvent.click(within(meter).getByRole('button', { name: 'no' }))
    await screen.findByRole('heading', { name: /Messkonzept 2\.2/ })

    const made = after(before)
    expect(made.map((c) => c.path)).toEqual(['/api/advisor/questions', '/api/advisor/recommend'])
    for (const { body } of made) {
      const facts = body as unknown as SiteFacts
      expect(facts.pv).toEqual({ kwp: null, feed_in: 'surplus', generation_metered: false })
      expect(facts.unknown).toEqual(['pv.kwp', 'extra_households'])
      expect(facts.battery).toEqual(FACTS.battery)
    }
  })

  it('answers a question without options with a number', async () => {
    serve()
    await confirmFacts()
    const households = await screen.findByRole('group', { name: HOUSEHOLDS_TEXT })
    const before = calls().length

    await userEvent.type(within(households).getByRole('spinbutton'), '0')
    await userEvent.click(within(households).getByRole('button', { name: 'Answer' }))
    await screen.findByRole('heading', { name: /Messkonzept 2\.2/ })

    const made = after(before)
    expect(made.map((c) => c.path)).toEqual(['/api/advisor/questions', '/api/advisor/recommend'])
    const facts = made[1].body as unknown as SiteFacts
    expect(facts.extra_households).toBe(0)
    expect(facts.unknown).toEqual(['pv.kwp', 'pv.generation_metered'])
  })

  it('keeps the first answer when the second comes', async () => {
    serve()
    await confirmFacts()
    await userEvent.click(within(await screen.findByRole('group', { name: METER_TEXT })).getByRole('button', { name: 'no' }))
    // The households group was there before the click: wait for the new questions.
    await waitFor(() => expect(screen.queryByRole('group', { name: METER_TEXT })).not.toBeInTheDocument())
    await screen.findByRole('heading', { name: /Messkonzept 2\.2/ })
    const households = screen.getByRole('group', { name: HOUSEHOLDS_TEXT })

    await userEvent.type(within(households).getByRole('spinbutton'), '0')
    await userEvent.click(within(households).getByRole('button', { name: 'Answer' }))
    await screen.findByText(/no further questions/i)

    const last = calls().at(-1)
    expect(last?.path).toBe('/api/advisor/recommend')
    const facts = last?.body as unknown as SiteFacts
    expect(facts.pv?.generation_metered).toBe(false)
    expect(facts.extra_households).toBe(0)
    expect(facts.unknown).toEqual(['pv.kwp'])
  })

  it('shows the answered fact in the facts card', async () => {
    serve()
    await confirmFacts()

    await userEvent.click(within(await screen.findByRole('group', { name: METER_TEXT })).getByRole('button', { name: 'no' }))
    await screen.findByRole('heading', { name: /Messkonzept 2\.2/ })

    expect(screen.getByText('PV: size not stated, surplus feed-in, no own generation meter')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /edit/i }))
    expect(screen.getByLabelText('Own generation meter')).toHaveValue('no')
    expect(screen.getByLabelText('Battery inverter')).toHaveValue('separate')
  })

  it.each([
    {
      field: 'battery.present',
      facts: { battery: null, unknown: ['battery.present'] },
      options: ['yes', 'no'],
      click: 'yes',
      expected: { battery: { present: true, inverter: null } },
    },
    {
      field: 'battery.present',
      facts: { battery: null, unknown: ['battery.present'] },
      options: ['yes', 'no'],
      click: 'no',
      expected: { battery: { present: false, inverter: null } },
    },
    {
      field: 'battery.inverter',
      facts: { battery: { present: true, inverter: null }, unknown: [] },
      options: ['shared', 'separate'],
      click: 'shared',
      expected: { battery: { present: true, inverter: 'shared' } },
    },
    {
      field: 'pv.feed_in',
      facts: { pv: { kwp: 5, feed_in: null, generation_metered: false }, unknown: ['pv.feed_in'] },
      options: ['surplus', 'full'],
      click: 'full',
      expected: { pv: { kwp: 5, feed_in: 'full', generation_metered: false } },
    },
    {
      field: 'sve.modul14a',
      facts: { sve: [{ type: 'heat_pump', modul14a: null }], unknown: ['sve.modul14a'] },
      options: ['1', '2'],
      click: '2',
      expected: { sve: [{ type: 'heat_pump', modul14a: 2 }] },
    },
  ])('answers $field with $click', async ({ field, facts, options, click, expected }) => {
    const site = { ...FACTS, ...facts } as SiteFacts
    const question = { field, text: `Question on ${field}?`, options }
    vi.mocked(apiFetch).mockImplementation(async (path: string) => {
      if (path === '/api/advisor/facts') return Response.json(site)
      if (path === '/api/advisor/questions') return Response.json([question])
      if (path === '/api/advisor/recommend') return Response.json(MATCH)
      throw new Error(`unexpected request ${path}`)
    })
    await confirmFacts()
    const group = await screen.findByRole('group', { name: question.text })
    const before = calls().length

    await userEvent.click(within(group).getByRole('button', { name: click }))
    await screen.findByRole('heading', { name: /Messkonzept 2\.2/ })

    const made = after(before)
    expect(made.map((c) => c.path)).toEqual(['/api/advisor/questions', '/api/advisor/recommend'])
    const posted = made[1].body as Body
    expect(posted).toMatchObject(expected)
    expect(posted.unknown).not.toContain(field)
  })
})
