import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Recommendation } from '@/lib/advisor'

import { RecommendationCard } from './RecommendationCard'

// MKC-365.2, decision 329 (the ruling of 11.12.2026 on finding 3): a record that prints two
// LBS codes shows both, each with the condition the operator prints for it; the advisor picks
// none. A code without a condition shows as before.

const MIT = 'mit Anlagenzusammenfassung'
const OHNE = 'ohne Anlagenzusammenfassung'

function rec(): Recommendation {
  return {
    operator_id: 'musterstadt-netz',
    status: 'match',
    concepts: [
      {
        concept_id: 105,
        record_key: 'musterstadt-netz:5',
        number: '5',
        title: 'Synthetic concept 5',
        lbs: [
          { code: '9992000000084', provenance: 'stated', condition: MIT },
          { code: '9992000000133', provenance: 'stated', condition: OHNE },
          { code: '9992000000042', provenance: 'stated', condition: null },
        ],
      },
    ],
    conditional: [],
    explanation: 'Synthetic explanation.',
    citations: [{ record_key: 'musterstadt-netz:5', concept_id: 105, number: '5', document: 'c'.repeat(64), page: 7, source_url: null }],
    questions: [],
  } as unknown as Recommendation
}

describe('RecommendationCard shows every printed code with its condition (MKC-365.2)', () => {
  it('lists each code with its condition', () => {
    render(<RecommendationCard recommendation={rec()} />)

    const items = within(screen.getByRole('list', { name: 'LBS codes' })).getAllByRole('listitem')
    expect(items).toHaveLength(3)
    expect(items[0].textContent).toContain('9992000000084')
    expect(items[0].textContent).toContain(MIT)
    expect(items[1].textContent).toContain('9992000000133')
    expect(items[1].textContent).toContain(OHNE)
    expect(items[2].textContent).not.toContain('Anlagenzusammenfassung')
  })

  it('reads the condition to a screen reader', () => {
    render(<RecommendationCard recommendation={rec()} />)

    expect(screen.getByText(`9992000000084 (stated), if ${MIT}`)).toHaveClass('sr-only')
    expect(screen.getByText('9992000000042 (stated)')).toHaveClass('sr-only')
  })
})
