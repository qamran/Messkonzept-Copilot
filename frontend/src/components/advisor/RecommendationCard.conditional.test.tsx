import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Recommendation } from '@/lib/advisor'

import { RecommendationCard } from './RecommendationCard'

// MKC-315: conditional candidates on the recommendation card, never as the confirmed answer.
//
// Pinned shape (backend `mkc.advisor.explain`, see test_explain_conditional.py), added to
// MKC-38's `Recommendation` in `@/lib/advisor`:
//   Dependency { field: FactKey; value: string }
//   ConditionalConcept extends RecommendedConcept { depends_on: Dependency[] }
//   AnswerOutcome { answer: string; record_keys: string[] }
//   OpenQuestion gains `answers: AnswerOutcome[]` (empty unless an answer leads somewhere)
//   Recommendation.status gains 'conditional'; Recommendation gains
//   `conditional: ConditionalConcept[]`; `citations` cite the conditional concepts too.
//
// Pinned card:
// - a region (`<section>` named by its heading) with the heading "Depends on your answer"
//   when `conditional` is not empty; inside it one `<article>` per conditional concept with
//   the heading "Messkonzept <number>: <title>", the list "LBS codes" ("<code> (stated)" or
//   "<code> (inferred)") and its condition "if <fact> is <value>" (several joined by
//   " and "). Fact names: pv.feed_in "PV feed-in", pv.generation_metered "own generation
//   meter", battery.present "battery", battery.inverter "battery inverter", sve.modul14a
//   "§14a module", extra_households "further households".
// - a conditional concept is never under the confirmed concepts, and the card never says
//   "No matching concept" for a `conditional` result;
// - the "Citations" list holds the conditional concepts' citations too;
// - an open question with `answers` says where each answer leads: "<answer>: Messkonzept
//   <number>" (several numbers joined by ", "), in the question's list item;
// - a conditional concept without a citation hides the whole recommendation, as MKC-38 does
//   for a confirmed one ("without a citation").

const HASH = 'b'.repeat(64)
const TITLE_22 = 'Überschusseinspeisung ohne Erzeugungsmessung und mit Speicher (separate Wechselrichter)'
const TITLE_33 = 'Überschusseinspeisung mit Erzeugungsmessung und mit Speicher (separate Wechselrichter)'

const C22 = {
  concept_id: 322,
  record_key: 'stromnetz-berlin:2.2',
  number: '2.2',
  title: TITLE_22,
  lbs: [{ code: '9992000000042', provenance: 'stated' }],
}
const C33 = {
  concept_id: 333,
  record_key: 'stromnetz-berlin:3.3',
  number: '3.3',
  title: TITLE_33,
  lbs: [{ code: '9992000000133', provenance: 'inferred' }],
}
const CITE_22 = { record_key: C22.record_key, concept_id: 322, number: '2.2', document: HASH, page: 13 }
const CITE_33 = { record_key: C33.record_key, concept_id: 333, number: '3.3', document: HASH, page: 16 }

const METER = 'Should the PV generation be measured by a meter of its own?'

const CONDITIONAL = {
  operator_id: 'stromnetz-berlin',
  status: 'conditional',
  concepts: [],
  conditional: [
    { ...C22, depends_on: [{ field: 'pv.generation_metered', value: 'no' }] },
    {
      ...C33,
      depends_on: [
        { field: 'pv.generation_metered', value: 'yes' },
        { field: 'extra_households', value: '0' },
      ],
    },
  ],
  explanation: 'Messkonzept 2.2 or 3.3 may apply, depending on your answers.',
  citations: [CITE_22, CITE_33],
  questions: [
    {
      kind: 'unknown_fact',
      text: METER,
      record_keys: [],
      field: 'pv.generation_metered',
      answers: [
        { answer: 'yes', record_keys: [C33.record_key] },
        { answer: 'no', record_keys: [C22.record_key] },
      ],
    },
  ],
}

function show(rec: unknown) {
  render(<RecommendationCard recommendation={rec as Recommendation} />)
}

function region() {
  return screen.getByRole('region', { name: 'Depends on your answer' })
}

describe('RecommendationCard conditional candidates (MKC-315)', () => {
  it('shows conditional candidates under "Depends on your answer"', () => {
    show(CONDITIONAL)

    expect(screen.getByRole('heading', { name: 'Depends on your answer' })).toBeInTheDocument()
    const inside = within(region())
    expect(inside.getByRole('heading', { name: `Messkonzept 2.2: ${TITLE_22}` })).toBeInTheDocument()
    expect(inside.getByRole('heading', { name: `Messkonzept 3.3: ${TITLE_33}` })).toBeInTheDocument()
    expect(screen.getAllByRole('heading', { name: /Messkonzept 2\.2/ })).toHaveLength(1)
    expect(screen.getAllByRole('heading', { name: /Messkonzept 3\.3/ })).toHaveLength(1)
  })

  it('names the condition of each candidate', () => {
    show(CONDITIONAL)

    const [first, second] = within(region()).getAllByRole('article')
    expect(first.textContent).toMatch(/if own generation meter is no/i)
    expect(second.textContent).toMatch(/if own generation meter is yes and further households is 0/i)
  })

  it('marks each candidate LBS code stated or inferred', () => {
    show(CONDITIONAL)

    const [first, second] = within(region()).getAllByRole('article')
    expect(within(first).getByRole('list', { name: /lbs codes/i }).textContent).toContain('9992000000042 (stated)')
    const inferred = within(second).getByRole('list', { name: /lbs codes/i }).textContent ?? ''
    expect(inferred).toContain('9992000000133 (inferred)')
    expect(inferred).not.toContain('(stated)')
  })

  it('cites each conditional candidate', () => {
    show(CONDITIONAL)

    const items = within(screen.getByRole('list', { name: /citations/i }))
      .getAllByRole('listitem')
      .map((item) => item.textContent ?? '')
    expect(items).toHaveLength(2)
    expect(items[0]).toMatch(/Messkonzept 2\.2\b/)
    expect(items[0]).toMatch(/page 13\b/)
    expect(items[1]).toMatch(/Messkonzept 3\.3\b/)
    expect(items[1]).toMatch(/page 16\b/)
  })

  it('never says no matching concept for a conditional result', () => {
    show(CONDITIONAL)

    expect(screen.queryByText(/no matching concept/i)).not.toBeInTheDocument()
  })

  it('says which concept each answer leads to', () => {
    show(CONDITIONAL)

    const [item] = within(screen.getByRole('list', { name: /open questions/i })).getAllByRole('listitem')
    expect(item.textContent).toContain(METER)
    expect(item.textContent).toMatch(/yes: Messkonzept 3\.3/)
    expect(item.textContent).toMatch(/no: Messkonzept 2\.2/)
  })

  it('keeps a confirmed concept out of the conditional ones', () => {
    show({
      ...CONDITIONAL,
      status: 'match',
      concepts: [C22],
      conditional: [CONDITIONAL.conditional[1]],
      explanation: 'Messkonzept 2.2 fits the confirmed site facts.',
    })

    expect(screen.getByRole('heading', { name: `Messkonzept 2.2: ${TITLE_22}` })).toBeInTheDocument()
    expect(within(region()).queryByRole('heading', { name: /Messkonzept 2\.2/ })).not.toBeInTheDocument()
    expect(within(region()).getByRole('heading', { name: /Messkonzept 3\.3/ })).toBeInTheDocument()
  })

  it('shows no conditional region when there is none', () => {
    show({ ...CONDITIONAL, status: 'match', concepts: [C22], conditional: [], citations: [CITE_22] })

    expect(screen.queryByRole('region', { name: 'Depends on your answer' })).not.toBeInTheDocument()
  })

  it('hides the recommendation when a conditional candidate has no citation', () => {
    show({ ...CONDITIONAL, citations: [CITE_22] })

    expect(screen.getByText(/without a citation/i)).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /Messkonzept 3\.3/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /Messkonzept 2\.2/ })).not.toBeInTheDocument()
    expect(screen.queryByText(CONDITIONAL.explanation)).not.toBeInTheDocument()
  })
})
