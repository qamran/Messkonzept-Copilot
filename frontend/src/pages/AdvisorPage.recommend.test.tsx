import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { SiteFacts } from '@/lib/advisor'

import { AdvisorPage } from './AdvisorPage'

// MKC-38 (feature 55): the recommendation card on /advisor.
//
// Pinned flow: describe the site, extract, confirm (the page asks /api/advisor/questions as
// in MKC-36), then a "Get recommendation" button (shown once the questions are answered)
// posts the confirmed facts, a bare SiteFacts, to /api/advisor/recommend. The MKC-36 tests
// mock the calls in order and expect exactly facts then questions, so the recommendation
// waits for this button.
//
// Pinned card (a `Recommendation`, see src/lib/advisor.recommend.test.ts):
// - a heading "Recommendation";
// - per shown concept, a heading "Messkonzept <number>: <title>" and a list labelled
//   "LBS codes" whose items read "<code> (stated)" or "<code> (inferred)";
// - the explanation text as it came;
// - a list labelled "Citations", one item per citation naming the operator id,
//   "Messkonzept <number>" and "page <page>";
// - a list labelled "Open questions" with each question's text (shown for every status);
// - status "none": the text "No matching concept" and no concept heading;
// - a recommendation with a shown concept that has no citation is not shown at all: no
//   concept heading, no LBS code, no explanation (it would describe the uncited concept);
//   the text "without a citation" says why. The backend never sends one (check_citations).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const OPERATORS = [{ id: 'musterstadt-netz', label: 'Musterstadt Netz' }]

const FACTS: SiteFacts = {
  operator_id: 'musterstadt-netz',
  pv: { kwp: 9.5, feed_in: 'surplus', generation_metered: null },
  battery: null,
  sve: [],
  extra_households: 0,
  unknown: [],
  out_of_scope: [],
}

const HASH = 'e'.repeat(64)

const C2 = {
  concept_id: 102,
  record_key: 'musterstadt-netz:2',
  number: '2',
  title: 'PV Überschuss',
  lbs: [{ code: '9992000000042', provenance: 'stated' }],
}
const C8 = {
  concept_id: 108,
  record_key: 'musterstadt-netz:8',
  number: '8',
  title: 'PV Überschuss (Variante)',
  lbs: [{ code: '9992000000042', provenance: 'inferred' }],
}

const AMBIGUOUS = {
  operator_id: 'musterstadt-netz',
  status: 'ambiguous',
  concepts: [C2, C8],
  explanation: 'Two concepts fit equally: 2 (LBS stated) and 8 (LBS inferred).',
  citations: [
    { record_key: C2.record_key, concept_id: 102, number: '2', document: HASH, page: 4 },
    { record_key: C8.record_key, concept_id: 108, number: '8', document: HASH, page: 10 },
  ],
  questions: [
    {
      kind: 'ambiguous',
      text: 'Ask the operator whether Messkonzept 2 or 8 applies.',
      record_keys: [C2.record_key, C8.record_key],
      field: null,
    },
    {
      kind: 'unknown_fact',
      text: 'Should the PV generation be measured by a meter of its own?',
      record_keys: [],
      field: 'pv.generation_metered',
    },
  ],
}

const NONE = {
  operator_id: 'musterstadt-netz',
  status: 'none',
  concepts: [],
  explanation: 'No approved concept of this operator fits the site.',
  citations: [],
  questions: [{ kind: 'no_match', text: 'Clarify the metering with the operator.', record_keys: [], field: null }],
}

type Route = Record<string, () => Response>

/** Answers each request by its path, so the order of calls does not matter. */
function serve(routes: Route) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    const answer = routes[path]
    if (answer === undefined) throw new Error(`unexpected request ${path}`)
    return answer()
  })
}

async function confirmFacts() {
  render(<AdvisorPage operators={OPERATORS} />)
  await userEvent.type(screen.getByLabelText(/site description/i), 'EFH, 9,5 kWp PV Überschuss')
  await userEvent.click(screen.getByRole('button', { name: /extract facts/i }))
  await userEvent.click(await screen.findByRole('button', { name: /confirm/i }))
}

async function showRecommendation(recommendation: unknown) {
  serve({
    '/api/advisor/facts': () => Response.json(FACTS),
    '/api/advisor/questions': () => Response.json([]),
    '/api/advisor/recommend': () => Response.json(recommendation),
  })
  await confirmFacts()
  await userEvent.click(await screen.findByRole('button', { name: /get recommendation/i }))
  await screen.findByRole('heading', { name: /^recommendation$/i })
}

function itemTexts(label: RegExp): string[] {
  const list = screen.getByRole('list', { name: label })
  return within(list)
    .getAllByRole('listitem')
    .map((item) => item.textContent ?? '')
}

describe('AdvisorPage recommendation (MKC-38)', () => {
  it('posts the confirmed facts to /api/advisor/recommend after the questions', async () => {
    await showRecommendation(AMBIGUOUS)

    const paths = vi.mocked(apiFetch).mock.calls.map(([path]) => path)
    expect(paths).toEqual(['/api/advisor/facts', '/api/advisor/questions', '/api/advisor/recommend'])
    const [, init] = vi.mocked(apiFetch).mock.calls[2]
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual(FACTS)
  })

  it('offers no recommendation before the facts are confirmed', async () => {
    serve({ '/api/advisor/facts': () => Response.json(FACTS) })
    render(<AdvisorPage operators={OPERATORS} />)
    await userEvent.type(screen.getByLabelText(/site description/i), 'EFH mit PV')
    await userEvent.click(screen.getByRole('button', { name: /extract facts/i }))
    await screen.findByRole('button', { name: /confirm/i })

    expect(screen.queryByRole('button', { name: /get recommendation/i })).not.toBeInTheDocument()
  })

  it('shows each concept with its number and title', async () => {
    await showRecommendation(AMBIGUOUS)

    expect(screen.getByRole('heading', { name: 'Messkonzept 2: PV Überschuss' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Messkonzept 8: PV Überschuss (Variante)' })).toBeInTheDocument()
  })

  it('marks each LBS code stated or inferred, never an inferred one as stated', async () => {
    await showRecommendation(AMBIGUOUS)

    const lists = screen.getAllByRole('list', { name: /lbs codes/i })
    const texts = lists.map((list) => list.textContent ?? '')
    expect(texts).toHaveLength(2)
    expect(texts[0]).toContain('9992000000042 (stated)')
    expect(texts[1]).toContain('9992000000042 (inferred)')
    expect(texts[1]).not.toContain('(stated)')
  })

  it('shows the explanation', async () => {
    await showRecommendation(AMBIGUOUS)

    expect(screen.getByText(AMBIGUOUS.explanation)).toBeInTheDocument()
  })

  it('lists the citations with operator, record and PDF page', async () => {
    await showRecommendation(AMBIGUOUS)

    const items = itemTexts(/citations/i)
    expect(items).toHaveLength(2)
    expect(items[0]).toMatch(/musterstadt-netz/)
    expect(items[0]).toMatch(/Messkonzept 2\b/)
    expect(items[0]).toMatch(/page 4\b/i)
    expect(items[1]).toMatch(/Messkonzept 8\b/)
    expect(items[1]).toMatch(/page 10\b/i)
  })

  it('lists the open questions for the operator', async () => {
    await showRecommendation(AMBIGUOUS)

    expect(itemTexts(/open questions/i)).toEqual(AMBIGUOUS.questions.map((q) => q.text))
  })

  it('says so when no concept fits, and still lists the questions', async () => {
    await showRecommendation(NONE)

    expect(screen.getByText(/no matching concept/i)).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /^messkonzept/i })).not.toBeInTheDocument()
    expect(itemTexts(/open questions/i)).toEqual([NONE.questions[0].text])
  })

  it('never shows a concept without a citation as a recommendation', async () => {
    await showRecommendation({ ...AMBIGUOUS, status: 'match', concepts: [C2], citations: [] })

    expect(screen.queryByRole('heading', { name: /^messkonzept 2/i })).not.toBeInTheDocument()
    expect(screen.queryByText(/9992000000042/)).not.toBeInTheDocument()
    expect(screen.queryByText(AMBIGUOUS.explanation)).not.toBeInTheDocument()
    expect(screen.getByText(/without a citation/i)).toBeInTheDocument()
  })

  it('shows nothing of the recommendation when one of two concepts has no citation', async () => {
    await showRecommendation({ ...AMBIGUOUS, citations: [AMBIGUOUS.citations[0]] })

    expect(screen.queryByRole('heading', { name: /^messkonzept/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('list', { name: /lbs codes/i })).not.toBeInTheDocument()
    expect(screen.queryByText(AMBIGUOUS.explanation)).not.toBeInTheDocument()
    expect(screen.getByText(/without a citation/i)).toBeInTheDocument()
  })

  it('shows the status when the recommendation request fails', async () => {
    serve({
      '/api/advisor/facts': () => Response.json(FACTS),
      '/api/advisor/questions': () => Response.json([]),
      '/api/advisor/recommend': () => new Response('', { status: 500 }),
    })
    await confirmFacts()
    await userEvent.click(await screen.findByRole('button', { name: /get recommendation/i }))

    expect(await screen.findByText(/500/)).toBeInTheDocument()
  })
})
