import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import { ComparisonTable } from '@/components/catalogue/ComparisonTable'
import { OperatorConcepts } from '@/components/catalogue/OperatorConcepts'

import { type Comparison, type CatalogueConcept, marker } from './catalogue'

// MKC-488 item 2 (lane brief ruling B2; MKC-393 follow-up 2), red tests (test agent):
// `marker()` reads "(inferred)" only for `inferred`, keeps "(stated)" for `stated` (unchanged),
// and reads "provenance missing" for anything else (a missing, empty, unknown or mis-cased
// value), never "(stated)" nor "(inferred)": like `LbsCodes` on the review page (MKC-393).
// Through the catalogue page's per-operator list and the comparison table as well.
// MKC-595.7: the lists mark codes with `LbsCode` (or its tag), which knows only stated and
// inferred; an unknown provenance gets no such mark, so it never takes the stated style.

const ODD: unknown[] = ['', 'Stated', 'INFERRED', 'printed', 'derived', undefined, null, 5]
const DOC = 'a'.repeat(64)

afterEach(cleanup)

describe('marker (MKC-488 item 2)', () => {
  it('keeps "(stated)" for stated and "(inferred)" for inferred', () => {
    expect(marker('stated')).toBe('(stated)')
    expect(marker('inferred')).toBe('(inferred)')
  })

  it.each(ODD.map((value) => [JSON.stringify(value) ?? 'undefined', value]))(
    'reads "provenance missing" for %s, neither stated nor inferred',
    (_name, value) => {
      const shown = String(marker(value as string))
      expect(shown).toMatch(/provenance missing/i)
      expect(shown).not.toMatch(/stated|inferred/i)
    },
  )
})

function concept(provenance: unknown): CatalogueConcept {
  return {
    record_id: 1,
    concept_key: '3',
    number: '3',
    title: 'Überschusseinspeisung',
    document: DOC,
    page: 3,
    lbs: [{ code: '9992000000133', provenance: provenance as 'stated', condition: null }],
  }
}

describe('the catalogue lists show "provenance missing" (MKC-488 item 2)', () => {
  it('the per-operator list', () => {
    render(<OperatorConcepts operator="stromnetz-berlin" concepts={[concept(undefined)]} />)
    const item = screen.getByRole('listitem')
    expect(item).toHaveTextContent(/provenance missing/i)
    expect(item).not.toHaveTextContent(/\((stated|inferred)\)/i)
    expect(item.querySelector('[data-provenance]')).toBeNull()
  })

  it('the comparison table', () => {
    const comparison: Comparison = {
      operators: ['stromnetz-berlin'],
      rows: [
        {
          code: '9992000000133',
          by_operator: {
            'stromnetz-berlin': [{ ...concept('printed'), provenance: 'printed' as 'stated', condition: null }],
          },
        },
      ],
      no_lbs: [],
    }
    render(<ComparisonTable comparison={comparison} />)
    const cell = screen.getByRole('table')
    expect(cell).toHaveTextContent(/provenance missing/i)
    expect(cell).not.toHaveTextContent(/\((stated|inferred)\)/i)
    expect(cell.querySelector('[data-provenance]')).toBeNull()
  })
})
