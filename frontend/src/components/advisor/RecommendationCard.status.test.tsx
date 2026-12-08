import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Recommendation } from '@/lib/advisor'

import { RecommendationCard } from './RecommendationCard'

// MKC-595.12 (the user's browser check, items 11 to 13):
// - a status badge at the top of the card for every outcome, mapped as on the public demo
//   (match: done, ambiguous: needsReview, conditional: awaiting, none: stopped);
// - the PDF page as a tag next to each concept's heading (the heading's name stays
//   "Messkonzept <number>: <title>");
// - the explanation folded into a "Full explanation" disclosure, closed at first;
// - on a "none" result the open questions sit in the demo's dashed box.

const HASH = 'c'.repeat(64)
const C3 = {
  concept_id: 103,
  record_key: 'musterstadt-netz:3',
  number: '3',
  title: 'PV Überschuss',
  lbs: [{ code: '9992000000042', provenance: 'stated' }],
}
const CITE_3 = { record_key: C3.record_key, concept_id: 103, number: '3', document: HASH, page: 7 }

const MATCH = {
  operator_id: 'musterstadt-netz',
  status: 'match',
  concepts: [C3],
  conditional: [],
  explanation: 'Messkonzept 3 fits the confirmed site facts because the PV system feeds in its surplus.',
  citations: [CITE_3],
  questions: [],
}

const NONE = {
  operator_id: 'musterstadt-netz',
  status: 'none',
  concepts: [],
  conditional: [],
  explanation: 'No approved concept of this operator fits the site.',
  citations: [],
  questions: [{ kind: 'no_match', text: 'Is the heat pump on a meter of its own?', record_keys: [], field: null, answers: [] }],
}

function show(rec: unknown) {
  render(<RecommendationCard recommendation={rec as Recommendation} />)
}

function badge(): HTMLElement | null {
  return screen.getByRole('region', { name: 'Recommendation' }).querySelector('[data-slot="status-badge"]')
}

describe('RecommendationCard status, page tags and explanation (MKC-595.12)', () => {
  it.each([
    ['match', 'done'],
    ['ambiguous', 'needsReview'],
    ['conditional', 'awaiting'],
    ['none', 'stopped'],
  ])('shows a %s result with the %s badge', (status, variant) => {
    const rec =
      status === 'none'
        ? NONE
        : status === 'conditional'
          ? { ...MATCH, status, concepts: [], conditional: [{ ...C3, depends_on: [{ field: 'battery.present', value: 'yes' }] }] }
          : { ...MATCH, status }
    show(rec)

    expect(badge()).toHaveAttribute('data-variant', variant)
  })

  it('puts the page tag next to the concept heading, outside the heading', () => {
    show(MATCH)

    const heading = screen.getByRole('heading', { name: 'Messkonzept 3: PV Überschuss' })
    const tag = within(heading.parentElement!).getByText('page 7')
    expect(heading).not.toContainElement(tag)
  })

  it('folds the explanation into a closed "Full explanation" disclosure', () => {
    show(MATCH)

    const text = screen.getByText(MATCH.explanation)
    const details = text.closest('details')
    expect(details).not.toBeNull()
    expect(details).not.toHaveAttribute('open')
    expect(within(details!).getByText('Full explanation').tagName).toBe('SUMMARY')
  })

  it('shows the open question of a "none" result in a dashed box', () => {
    show(NONE)

    const question = screen.getByText(/Is the heat pump on a meter of its own\?/)
    expect(question.closest('.border-dashed')).not.toBeNull()
  })
})
