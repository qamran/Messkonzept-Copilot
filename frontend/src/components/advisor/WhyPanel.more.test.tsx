import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { Recommendation } from '@/lib/advisor'
import type { WithLegalReasons } from '@/lib/why'

import { WhyPanel } from './WhyPanel'

// MKC-51.4: what the pinned panel tests leave open.
// - `legal_reasons: null` (an optional field the backend leaves unset) is shown like a missing one.
// - The answer text is plain text: a link in it is never made clickable (the backend already
//   replaces links that are no cited source).
// - An answer belongs to the recommendation it was asked about: a new recommendation clears it.
// - A conditional concept can be asked about too.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const C3 = {
  concept_id: 103,
  record_key: 'musterstadt-netz:3',
  number: '3',
  title: 'PV Überschuss mit Erzeugungszähler',
  lbs: [],
}

function rec(overrides: Partial<Recommendation & WithLegalReasons> = {}): Recommendation & WithLegalReasons {
  return {
    operator_id: 'musterstadt-netz',
    status: 'match',
    concepts: [C3],
    conditional: [],
    explanation: 'Messkonzept 3 fits.',
    citations: [{ record_key: C3.record_key, concept_id: 103, number: '3', document: 'e'.repeat(64), page: 5 }],
    questions: [],
    legal_reasons: { status: 'not_covered', passages: [] },
    ...overrides,
  }
}

const ANSWER = {
  status: 'answered',
  text: 'Siehe https://example.org/enwg-14a dazu.',
  passages: [],
  records: [{ record_key: C3.record_key, concept_id: 103, number: '3', document: 'e'.repeat(64), page: 5 }],
}

async function ask(question: string) {
  const panel = screen.getByRole('region', { name: /ask why/i })
  await userEvent.type(within(panel).getByRole('textbox', { name: /question/i }), question)
  await userEvent.click(within(panel).getByRole('button', { name: /^ask$/i }))
}

describe('WhyPanel details (MKC-51.4)', () => {
  it('shows no legal-reasons region when the field is null', () => {
    render(<WhyPanel recommendation={rec({ legal_reasons: null })} />)

    expect(screen.queryByRole('region', { name: /legal reasons/i })).toBeNull()
    expect(screen.getByRole('region', { name: /ask why/i })).toBeInTheDocument()
  })

  it('never makes a link of the answer text', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json(ANSWER))
    render(<WhyPanel recommendation={rec()} />)

    await ask('Warum?')

    const answer = await screen.findByRole('region', { name: /^answer$/i })
    expect(answer).toHaveTextContent(ANSWER.text)
    expect(within(answer).queryByRole('link')).toBeNull()
  })

  it('clears the answer when the recommendation changes', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json(ANSWER))
    const { rerender } = render(<WhyPanel recommendation={rec()} />)
    await ask('Warum?')
    await screen.findByRole('region', { name: /^answer$/i })

    rerender(<WhyPanel recommendation={rec({ explanation: 'A new recommendation.' })} />)

    expect(screen.queryByRole('region', { name: /^answer$/i })).toBeNull()
  })

  it('asks about a conditional concept', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json(ANSWER))
    const c8 = { ...C3, concept_id: 108, record_key: 'musterstadt-netz:8', number: '8', depends_on: [] }
    render(<WhyPanel recommendation={rec({ status: 'conditional', concepts: [], conditional: [c8] })} />)

    await ask('Warum 8?')

    const [, init] = vi.mocked(apiFetch).mock.calls[0]
    expect(JSON.parse(String(init?.body))).toEqual({ record_key: c8.record_key, question: 'Warum 8?' })
  })

  it('disables "Ask" while the request runs', async () => {
    let finish: (response: Response) => void = () => {}
    vi.mocked(apiFetch).mockReturnValue(new Promise((resolve) => (finish = resolve)))
    render(<WhyPanel recommendation={rec()} />)

    await ask('Warum?')

    expect(screen.getByRole('button', { name: /^ask$/i })).toBeDisabled()
    finish(Response.json(ANSWER))
    await screen.findByRole('region', { name: /^answer$/i })
    expect(screen.getByRole('button', { name: /^ask$/i })).toBeEnabled()
  })
})
