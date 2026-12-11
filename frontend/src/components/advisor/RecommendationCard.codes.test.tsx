import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Recommendation } from '@/lib/advisor'

import { RecommendationCard } from './RecommendationCard'

// MKC-365.2 (decision 329): the card of a concept whose matched rows list two printed
// LBS codes shows both, each with the condition the record holds for it (printed by the operator
// for a stated code); the advisor picks none. A code without a condition shows as before.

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

// The fix round after the review FAIL of PR #673: an inferred code's condition is not the
// operator's (it is written at extraction); the card shows it beside the `inferred` mark and
// never says the operator prints it. One code stored twice with two conditions gives two items
// without a duplicate React key.
describe('RecommendationCard with inferred or repeated codes (MKC-365.2 fix round)', () => {
  function withMarks(lbs: { code: string; provenance: 'stated' | 'inferred'; condition: string | null }[]) {
    const r = rec()
    r.concepts[0].lbs = lbs
    return r
  }

  it('shows an inferred code with its condition and its inferred mark, never as printed', () => {
    render(
      <RecommendationCard
        recommendation={withMarks([
          { code: '9992000000084', provenance: 'inferred', condition: MIT },
          { code: '9992000000133', provenance: 'inferred', condition: OHNE },
        ])}
      />,
    )

    const items = within(screen.getByRole('list', { name: 'LBS codes' })).getAllByRole('listitem')
    expect(screen.getByText(`9992000000084 (inferred), if ${MIT}`)).toHaveClass('sr-only')
    for (const item of items) {
      expect(item.textContent).toContain('inferred')
      expect(item.textContent).not.toMatch(/stated|prints|printed by the operator/)
    }
  })

  it('keys a code stored twice with two conditions apart', () => {
    const errors: unknown[][] = []
    const original = console.error
    console.error = (...args: unknown[]) => {
      errors.push(args)
    }
    try {
      render(
        <RecommendationCard
          recommendation={withMarks([
            { code: '9992000000084', provenance: 'stated', condition: MIT },
            { code: '9992000000084', provenance: 'stated', condition: OHNE },
          ])}
        />,
      )
    } finally {
      console.error = original
    }

    const items = within(screen.getByRole('list', { name: 'LBS codes' })).getAllByRole('listitem')
    expect(items).toHaveLength(2)
    expect(errors.filter((args) => String(args[0]).includes('same key'))).toEqual([])
  })
})
