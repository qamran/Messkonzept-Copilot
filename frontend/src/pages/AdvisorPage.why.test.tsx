import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { SiteFacts } from '@/lib/advisor'

import { AdvisorPage } from './AdvisorPage'

// MKC-51 (success criterion of #51: "UI shows quoted passages with source links"): on
// /advisor, the recommendation is followed by lane D's `WhyPanel` (see
// src/components/advisor/WhyPanel.test.tsx): the legal reasons quoted with source links, and
// "Ask why". The panel makes no request of its own until "Ask", so the MKC-38 flow (facts,
// questions, recommend) keeps its exact request list.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const OPERATORS = [{ id: 'musterstadt-netz', label: 'Musterstadt Netz' }]
const HASH = 'e'.repeat(64)
const ENWG_URL = 'https://www.gesetze-im-internet.de/enwg_2005/__14a.html'

const FACTS: SiteFacts = {
  operator_id: 'musterstadt-netz',
  pv: { kwp: 9.5, feed_in: 'surplus', generation_metered: null },
  battery: null,
  sve: [{ type: 'heat_pump', modul14a: 2 }],
  extra_households: 0,
  unknown: [],
  out_of_scope: [],
}

const PASSAGE = {
  chunk_id: 11,
  source_id: 'enwg-14a',
  title: 'EnWG § 14a',
  url: ENWG_URL,
  source_ref: '§ 14a Abs. 1',
  quote: '(1) Betreiber von Elektrizitätsverteilernetzen dürfen steuerbare Verbrauchseinrichtungen steuern.',
  guard: 'not_checked',
}

const RECOMMENDATION = {
  operator_id: 'musterstadt-netz',
  status: 'match',
  concepts: [
    {
      concept_id: 106,
      record_key: 'musterstadt-netz:6',
      number: '6',
      title: 'PV Überschuss mit Wärmepumpe',
      lbs: [{ code: '9992000000076', provenance: 'stated' }],
    },
  ],
  explanation: 'Messkonzept 6 fits the confirmed site facts.',
  citations: [{ record_key: 'musterstadt-netz:6', concept_id: 106, number: '6', document: HASH, page: 7 }],
  questions: [],
  conditional: [],
  legal_reasons: { status: 'found', passages: [PASSAGE] },
}

const ANSWER = {
  status: 'answered',
  text: 'Die Wärmepumpe fällt unter § 14a.',
  passages: [PASSAGE],
  records: [{ record_key: 'musterstadt-netz:6', concept_id: 106, number: '6', document: HASH, page: 7 }],
}

function serve(routes: Record<string, () => Response>) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    const answer = routes[path]
    if (answer === undefined) throw new Error(`unexpected request ${path}`)
    return answer()
  })
}

async function showRecommendation() {
  serve({
    '/api/advisor/facts': () => Response.json(FACTS),
    '/api/advisor/questions': () => Response.json([]),
    '/api/advisor/recommend': () => Response.json(RECOMMENDATION),
    '/api/advisor/why': () => Response.json(ANSWER),
  })
  render(<AdvisorPage operators={OPERATORS} />)
  await userEvent.type(screen.getByLabelText(/site description/i), 'EFH, PV Überschuss, Wärmepumpe Modul 2')
  await userEvent.click(screen.getByRole('button', { name: /extract facts/i }))
  await userEvent.click(await screen.findByRole('button', { name: /confirm/i }))
  await userEvent.click(await screen.findByRole('button', { name: /get recommendation/i }))
  await screen.findByRole('heading', { name: /^recommendation$/i })
}

describe('AdvisorPage legal reasons and ask why (MKC-51)', () => {
  it('shows the legal reasons as quoted passages with source links', async () => {
    await showRecommendation()

    const region = await screen.findByRole('region', { name: /legal reasons/i })
    expect(within(region).getByText(PASSAGE.quote).closest('blockquote')).not.toBeNull()
    expect(within(region).getByRole('link', { name: /EnWG § 14a/ })).toHaveAttribute('href', ENWG_URL)
    expect(region).toHaveTextContent(/not checked/i)
  })

  it('adds no request to the recommendation flow', async () => {
    await showRecommendation()

    const paths = vi.mocked(apiFetch).mock.calls.map(([path]) => path)
    expect(paths).toEqual(['/api/advisor/facts', '/api/advisor/questions', '/api/advisor/recommend'])
  })

  it('answers a "why" question about the recommended concept with quoted sources', async () => {
    await showRecommendation()

    const panel = await screen.findByRole('region', { name: /ask why/i })
    await userEvent.type(within(panel).getByRole('textbox', { name: /question/i }), 'Warum Messkonzept 6?')
    await userEvent.click(within(panel).getByRole('button', { name: /^ask$/i }))

    const answer = await screen.findByRole('region', { name: /^answer$/i })
    expect(answer).toHaveTextContent(ANSWER.text)
    expect(within(answer).getByRole('link', { name: /EnWG § 14a/ })).toHaveAttribute('href', ENWG_URL)
    const [path, init] = vi.mocked(apiFetch).mock.calls.at(-1) ?? []
    expect(path).toBe('/api/advisor/why')
    expect(JSON.parse(String(init?.body))).toEqual({ record_key: 'musterstadt-netz:6', question: 'Warum Messkonzept 6?' })
  })
})
