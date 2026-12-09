import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { CatalogueConcept, Comparison, RowEntry } from '@/lib/catalogue'

import { ComparisonTable } from './ComparisonTable'
import { OperatorConcepts } from './OperatorConcepts'

// MKC-595.12 (the user's browser check, items 5 to 7): the Records list and each "By LBS code"
// cell sort their concepts by number as numbers (1, 1.2, 2, ... 11, 11.1), not as text; the
// cell's stated or inferred tag reads in the same line as the page.

const NUMBERS = ['11.1', '2', '11', '1.2', '1']
const SORTED = ['1', '1.2', '2', '11', '11.1']

function cited(number: string, index: number) {
  return { record_id: index + 1, concept_key: `k${number}`, number, title: `T${number}`, document: 'd'.repeat(64), page: index + 3 }
}

describe('catalogue order (MKC-595.12)', () => {
  it('lists an operator\'s records by concept number', () => {
    const concepts: CatalogueConcept[] = NUMBERS.map((n, i) => ({ ...cited(n, i), lbs: [] }))
    render(<OperatorConcepts operator="stromnetz-berlin" concepts={concepts} onSelect={() => {}} />)

    const rows = within(screen.getByRole('region', { name: 'stromnetz-berlin' })).getAllByRole('button')
    expect(rows.map((r) => r.textContent?.match(/Messkonzept (\S+)/)?.[1])).toEqual(SORTED)
  })

  it('lists each comparison cell by concept number, the tag in the page\'s line', () => {
    const entries: RowEntry[] = NUMBERS.map((n, i) => ({ ...cited(n, i), provenance: 'stated', condition: null }))
    const comparison: Comparison = {
      operators: ['stromnetz-berlin'],
      rows: [{ code: '9992000000042', by_operator: { 'stromnetz-berlin': entries } }],
      no_lbs: [],
    }
    render(<ComparisonTable comparison={comparison} />)

    const items = within(screen.getByRole('table', { name: 'LBS comparison' })).getAllByRole('listitem')
    expect(items.map((li) => li.textContent?.match(/Messkonzept (\S+)/)?.[1])).toEqual(SORTED)
    const tag = items[0].querySelector('[data-slot="lbs-tag"]')
    expect(tag).not.toBeNull()
    expect(tag!.closest('.block')).toBeNull()
  })
})
