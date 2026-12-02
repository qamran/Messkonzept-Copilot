import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Recommendation } from '@/lib/advisor'

import { RecommendationCard } from './RecommendationCard'

// MKC-315 mutation pass (test agent): an answer that leads to several conditional concepts
// names each of them (R8).

const HASH = 'e'.repeat(64)
const concept = (id: number, number: string, title: string) => ({
  concept_id: id,
  record_key: `musterstadt-netz:${number}`,
  number,
  title,
  lbs: [{ code: '9992000000042', provenance: 'stated' }],
  depends_on: [{ field: 'pv.generation_metered', value: 'no' }],
})
const cite = (id: number, number: string, page: number) => ({
  record_key: `musterstadt-netz:${number}`,
  concept_id: id,
  number,
  document: HASH,
  page,
})

const REC = {
  operator_id: 'musterstadt-netz',
  status: 'conditional',
  concepts: [],
  conditional: [concept(102, '2', 'PV Überschuss'), concept(108, '8', 'PV Überschuss (Variante)')],
  explanation: 'Messkonzept 2 or 8, depending on your answers.',
  citations: [cite(102, '2', 4), cite(108, '8', 10)],
  questions: [
    {
      kind: 'unknown_fact',
      text: 'Should the PV generation be measured by a meter of its own?',
      record_keys: [],
      field: 'pv.generation_metered',
      answers: [{ answer: 'no', record_keys: ['musterstadt-netz:2', 'musterstadt-netz:8'] }],
    },
  ],
}

describe('RecommendationCard answer outcomes (MKC-315 mutation pass)', () => {
  it('names every concept an answer leads to', () => {
    render(<RecommendationCard recommendation={REC as unknown as Recommendation} />)

    const [item] = within(screen.getByRole('list', { name: /open questions/i })).getAllByRole('listitem')
    expect(item.textContent).toMatch(/no: Messkonzept 2, Messkonzept 8/)
  })
})
