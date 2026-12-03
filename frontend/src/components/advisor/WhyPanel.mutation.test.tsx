import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { Recommendation } from '@/lib/advisor'
import { askWhy, type QuotedPassage, type WithLegalReasons } from '@/lib/why'

import { WhyPanel } from './WhyPanel'

// MKC-51 mutation pass: what the survivors showed open.
// - Only an `https:` URL becomes a link: not `http:`, not `data:`, not a string that is no URL;
//   the title is still shown as text.
// - A source link opens in a new tab without the opener (`rel="noopener noreferrer"`).
// - The question box takes at most 1000 characters (the backend's `MAX_QUESTION_CHARS`).
// - With several concepts and none picked, the question is about the first one shown.
// - `askWhy` throws on every non-2xx status, not only on a 5xx.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const C3 = {
  concept_id: 103,
  record_key: 'musterstadt-netz:3',
  number: '3',
  title: 'PV Überschuss mit Erzeugungszähler',
  lbs: [],
}
const C8 = { ...C3, concept_id: 108, record_key: 'musterstadt-netz:8', number: '8', title: 'PV Variante' }

const PASSAGE: QuotedPassage = {
  chunk_id: 11,
  source_id: 'enwg-14a',
  title: 'EnWG § 14a',
  url: 'https://www.gesetze-im-internet.de/enwg_2005/__14a.html',
  source_ref: '§ 14a Abs. 1',
  quote: '(1) Betreiber dürfen steuern.',
  guard: 'clean',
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
    legal_reasons: { status: 'found', passages: [PASSAGE] },
    ...overrides,
  }
}

function legalReasons() {
  return screen.getByRole('region', { name: /legal reasons/i })
}

describe('WhyPanel mutation-pass pins (MKC-51)', () => {
  it.each(['http://www.gesetze-im-internet.de/enwg_2005/__14a.html', 'data:text/html,hallo', 'keine URL'])(
    'makes no link of %s and still shows the title',
    (url) => {
      render(<WhyPanel recommendation={rec({ legal_reasons: { status: 'found', passages: [{ ...PASSAGE, url }] } })} />)

      expect(within(legalReasons()).queryByRole('link')).toBeNull()
      expect(legalReasons()).toHaveTextContent('EnWG § 14a')
    },
  )

  it('opens a source link in a new tab without the opener', () => {
    render(<WhyPanel recommendation={rec()} />)

    const link = within(legalReasons()).getByRole('link', { name: 'EnWG § 14a' })
    expect(link).toHaveAttribute('target', '_blank')
    expect(link.getAttribute('rel')?.split(' ')).toEqual(expect.arrayContaining(['noopener', 'noreferrer']))
  })

  it('takes at most 1000 characters in the question box', () => {
    render(<WhyPanel recommendation={rec()} />)

    expect(screen.getByRole('textbox', { name: /question/i })).toHaveAttribute('maxLength', '1000')
  })

  it('asks about the first concept when several are shown and none was picked', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json({ status: 'not_covered', text: 'x', passages: [], records: [] }))
    render(<WhyPanel recommendation={rec({ status: 'ambiguous', concepts: [C3, C8] })} />)

    await userEvent.type(screen.getByRole('textbox', { name: /question/i }), 'Warum?')
    await userEvent.click(screen.getByRole('button', { name: /^ask$/i }))

    const [, init] = vi.mocked(apiFetch).mock.calls[0]
    expect(JSON.parse(String(init?.body))).toEqual({ record_key: C3.record_key, question: 'Warum?' })
  })
})

describe('askWhy mutation-pass pins (MKC-51)', () => {
  it.each([404, 422])('throws on status %i', async (status) => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json({ detail: 'x' }, { status }))

    await expect(askWhy('musterstadt-netz:3', 'Warum?')).rejects.toThrow(String(status))
  })
})
