import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { SiteFacts } from '@/lib/advisor'

import { AdvisorPage } from './AdvisorPage'

// MKC-317: the 'yes' case (PV surplus, battery on its own inverter, own generation meter yes)
// is answered on the page with buttons, as MKC-315's questions are: "several generation
// plants?" (`pv.several_plants`, yes / no), then "delimitation measurement?"
// (`pv.delimitation`, yes / no). Each answer posts the new facts to /questions and then to
// /recommend: yes = true, no = false, the key leaves `unknown`, the other PV facts stay. The
// facts card shows the answer (read view and a fresh Edit).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const OPERATORS = [{ id: 'stromnetz-berlin', label: 'Stromnetz Berlin' }]

const SEVERAL_TEXT = 'Are there several generation plants, each with a generation meter of its own?'
const DELIMITATION_TEXT = 'Do the plants need a delimitation measurement (Abgrenzungsmessung)?'
const SEVERAL_Q = { field: 'pv.several_plants', text: SEVERAL_TEXT, options: ['yes', 'no'] }
const DELIMITATION_Q = { field: 'pv.delimitation', text: DELIMITATION_TEXT, options: ['yes', 'no'] }

/** The 'yes' case as the backend sends it (both new facts not stated). */
const FACTS = {
  operator_id: 'stromnetz-berlin',
  pv: { kwp: null, feed_in: 'surplus', generation_metered: true, several_plants: null, delimitation: null },
  battery: { present: true, inverter: 'separate' },
  sve: [],
  extra_households: 0,
  unknown: ['pv.kwp'],
  out_of_scope: [],
} as unknown as SiteFacts

const TITLES: Record<string, string> = {
  '3.3': 'Überschusseinspeisung mit Erzeugungsmessung und mit Speicher (separate Wechselrichter)',
  '4.2': 'Überschusseinspeisung mit Erzeugungsmessungen, Abgrenzungsmessung und mit Speicher (separate Wechselrichter)',
  '5.2': 'Überschusseinspeisung mit Erzeugungsmessungen, ohne Abgrenzungsmessung und mit Speicher (separate Wechselrichter)',
}
const PAGES: Record<string, number> = { '3.3': 16, '4.2': 19, '5.2': 23 }

function matchOf(number: string) {
  const key = `stromnetz-berlin:${number}`
  const id = Number(number.replace('.', '')) + 300
  return {
    operator_id: 'stromnetz-berlin',
    status: 'match',
    concepts: [{ concept_id: id, record_key: key, number, title: TITLES[number], lbs: [{ code: '9992000000133', provenance: 'stated' }] }],
    conditional: [],
    explanation: `Messkonzept ${number} fits the confirmed site facts.`,
    citations: [{ record_key: key, concept_id: id, number, document: 'b'.repeat(64), page: PAGES[number] }],
    questions: [],
  }
}

type Pv = Record<string, unknown>

/** The backend's nesting: several plants first, the delimitation after "yes". */
function questions(facts: SiteFacts): unknown[] {
  const pv = facts.pv as unknown as Pv
  if (pv.several_plants === null || pv.several_plants === undefined) return [SEVERAL_Q]
  if (pv.several_plants === true && (pv.delimitation === null || pv.delimitation === undefined)) return [DELIMITATION_Q]
  return []
}

/** The one concept each answer gives (MKC-317's backend); none while an answer is open, so
 * a heading on the page always comes from the last answer's /recommend. */
function concept(facts: SiteFacts): string | null {
  const pv = facts.pv as unknown as Pv
  if (pv.several_plants === false) return '3.3'
  if (pv.several_plants !== true || pv.delimitation === null || pv.delimitation === undefined) return null
  return pv.delimitation === true ? '4.2' : '5.2'
}

const OPEN = {
  operator_id: 'stromnetz-berlin',
  status: 'conditional',
  concepts: [],
  conditional: [],
  explanation: 'The result depends on the open questions.',
  citations: [],
  questions: [],
}

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/advisor/facts') return Response.json(FACTS)
    const body = JSON.parse(String(init?.body)) as SiteFacts
    if (path === '/api/advisor/questions') return Response.json(questions(body))
    if (path === '/api/advisor/recommend') {
      const number = concept(body)
      return Response.json(number === null ? OPEN : matchOf(number))
    }
    throw new Error(`unexpected request ${path}`)
  })
}

async function confirmFacts() {
  render(<AdvisorPage operators={OPERATORS} />)
  await userEvent.type(screen.getByLabelText(/site description/i), 'EFH mit PV, eigenem Erzeugungszähler und Speicher')
  await userEvent.click(screen.getByRole('button', { name: /extract facts/i }))
  await userEvent.click(await screen.findByRole('button', { name: /confirm/i }))
}

function posted(): { path: string; body: SiteFacts }[] {
  return vi
    .mocked(apiFetch)
    .mock.calls.filter(([, init]) => init?.body !== undefined)
    .map(([path, init]) => ({ path: String(path), body: JSON.parse(String(init?.body)) as SiteFacts }))
}

async function answer(text: string, option: string) {
  const group = await screen.findByRole('group', { name: text })
  await userEvent.click(within(group).getByRole('button', { name: option }))
}

describe('AdvisorPage answers the separating questions (MKC-317)', () => {
  it('answers "one plant" and gets 3.3', async () => {
    serve()
    await confirmFacts()

    await answer(SEVERAL_TEXT, 'no')
    await screen.findByRole('heading', { name: /Messkonzept 3\.3/ })

    const last = posted().at(-1)
    expect(last?.path).toBe('/api/advisor/recommend')
    expect(last?.body.pv).toEqual({ ...FACTS.pv, several_plants: false })
    expect(last?.body.unknown).toEqual(['pv.kwp'])
  })

  it.each([
    ['yes', true, '4\\.2'],
    ['no', false, '5\\.2'],
  ])('answers several plants, delimitation "%s", and gets one concept', async (option, value, number) => {
    serve()
    await confirmFacts()

    await answer(SEVERAL_TEXT, 'yes')
    await answer(DELIMITATION_TEXT, option)
    await screen.findByRole('heading', { name: new RegExp(`Messkonzept ${number}`) })

    const last = posted().at(-1)
    expect(last?.path).toBe('/api/advisor/recommend')
    expect(last?.body.pv).toEqual({ ...FACTS.pv, several_plants: true, delimitation: value })
    expect(screen.getAllByRole('heading', { name: /Messkonzept \d\.\d/ })).toHaveLength(1)
  })

  it('shows the answers in the facts card', async () => {
    serve()
    await confirmFacts()

    await answer(SEVERAL_TEXT, 'yes')
    await answer(DELIMITATION_TEXT, 'no')
    await screen.findByRole('heading', { name: /Messkonzept 5\.2/ })

    expect(
      screen.getByText(
        'PV: size not stated, surplus feed-in, own generation meter, several generation plants, no delimitation measurement',
      ),
    ).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /edit/i }))
    expect(screen.getByLabelText('Several generation plants')).toHaveValue('yes')
    expect(screen.getByLabelText('Delimitation measurement')).toHaveValue('no')
  })
})
