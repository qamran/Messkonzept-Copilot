import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Recommendation } from '@/lib/advisor'

import { RecommendationCard } from './RecommendationCard'

// MKC-317: the card names the separating facts in a condition, as the backend's `FACT_NAMES`
// does: `pv.several_plants` "several generation plants", `pv.delimitation` "delimitation
// measurement". The 'yes' case before any answer: 4.2, 5.2 and 3.3 depend on the answers.

const HASH = 'b'.repeat(64)
const TITLE = {
  '3.3': 'Überschusseinspeisung mit Erzeugungsmessung und mit Speicher (separate Wechselrichter)',
  '4.2': 'Überschusseinspeisung mit Erzeugungsmessungen, Abgrenzungsmessung und mit Speicher (separate Wechselrichter)',
  '5.2': 'Überschusseinspeisung mit Erzeugungsmessungen, ohne Abgrenzungsmessung und mit Speicher (separate Wechselrichter)',
}
const PAGE = { '3.3': 16, '4.2': 19, '5.2': 23 }

type ConceptNumber = keyof typeof TITLE

function concept(number: ConceptNumber, depends: [string, string][]) {
  return {
    concept_id: Number(number.replace('.', '')) + 300,
    record_key: `stromnetz-berlin:${number}`,
    number,
    title: TITLE[number],
    lbs: [{ code: '9992000000133', provenance: 'stated' }],
    depends_on: depends.map(([field, value]) => ({ field, value })),
  }
}

function cite(number: ConceptNumber) {
  const c = concept(number, [])
  return { record_key: c.record_key, concept_id: c.concept_id, number, document: HASH, page: PAGE[number] }
}

const SEVERAL_TEXT = 'Are there several generation plants, each with a generation meter of its own?'

const YES_CASE = {
  operator_id: 'stromnetz-berlin',
  status: 'conditional',
  concepts: [],
  conditional: [
    concept('4.2', [
      ['pv.several_plants', 'yes'],
      ['pv.delimitation', 'yes'],
    ]),
    concept('5.2', [
      ['pv.several_plants', 'yes'],
      ['pv.delimitation', 'no'],
    ]),
    concept('3.3', [['pv.several_plants', 'no']]),
  ],
  explanation: 'These concepts depend on your answers.',
  citations: [cite('4.2'), cite('5.2'), cite('3.3')],
  questions: [
    {
      kind: 'unknown_fact',
      text: SEVERAL_TEXT,
      record_keys: [],
      field: 'pv.several_plants',
      answers: [
        { answer: 'yes', record_keys: ['stromnetz-berlin:4.2', 'stromnetz-berlin:5.2'] },
        { answer: 'no', record_keys: ['stromnetz-berlin:3.3'] },
      ],
    },
  ],
}

describe('RecommendationCard names the separating facts (MKC-317)', () => {
  it('writes each condition with the new fact names', () => {
    render(<RecommendationCard recommendation={YES_CASE as unknown as Recommendation} />)

    const region = screen.getByRole('region', { name: 'Depends on your answer' })
    const [c42, c52, c33] = within(region).getAllByRole('article')
    expect(c42.textContent).toContain('if several generation plants is yes and delimitation measurement is yes')
    expect(c52.textContent).toContain('if several generation plants is yes and delimitation measurement is no')
    expect(c33.textContent).toContain('if several generation plants is no')
  })

  it('says where each answer to the several-plants question leads', () => {
    // A pin: MKC-315's answers list, green before MKC-317 and after.
    render(<RecommendationCard recommendation={YES_CASE as unknown as Recommendation} />)

    const item = screen.getByText(SEVERAL_TEXT).closest('li') as HTMLElement
    expect(item.textContent).toContain('yes: Messkonzept 4.2, Messkonzept 5.2')
    expect(item.textContent).toContain('no: Messkonzept 3.3')
  })
})
