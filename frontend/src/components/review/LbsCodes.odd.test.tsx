import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { LbsEntry } from '@/lib/review'

import { LbsCodes } from './EntryCard'

// MKC-393 item 4, red tests (test agent; coordinator ruling 5, PR #386 round 2 note N6):
// `LbsCodes` never throws on an odd entry, and never calls a code "stated" unless the entry
// says so.
// - A string `code` with an object (or array) `condition` or `rationale` renders, without
//   throwing; the object is not shown as "[object Object]".
// - An entry without `provenance` (missing, null, or a value other than "stated" or
//   "inferred") reads "provenance missing", never "stated" (and is not marked "inferred").
// - The two real provenances keep their markers (guards).

function odd(entries: unknown[]): LbsEntry[] {
  return entries as unknown as LbsEntry[]
}

const CODE = '9992000000133'

describe('LbsCodes with odd entries (MKC-393 item 4)', () => {
  it.each([
    ['an object condition', { code: CODE, provenance: 'stated', condition: { if: 'pv' }, rationale: 'printed' }],
    ['an object rationale', { code: CODE, provenance: 'stated', condition: null, rationale: { why: 'printed' } }],
    ['an array condition', { code: CODE, provenance: 'inferred', condition: ['a', 'b'], rationale: null }],
  ])('renders an entry with %s without throwing', (_name, entry) => {
    expect(() => render(<LbsCodes codes={odd([entry])} />)).not.toThrow()
    expect(screen.getByText(CODE)).toBeInTheDocument()
    expect(document.body.textContent).not.toContain('[object Object]')
  })

  it.each([
    ['a missing', { code: CODE, condition: null, rationale: null }],
    ['a null', { code: CODE, provenance: null, condition: null, rationale: null }],
    ['an unknown', { code: CODE, provenance: 'printed', condition: null, rationale: null }],
  ])('shows %s provenance as "provenance missing", never "stated"', (_name, entry) => {
    render(<LbsCodes codes={odd([entry])} />)
    expect(screen.getByText(/provenance missing/i)).toBeInTheDocument()
    expect(screen.queryByText(/^stated$/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/^inferred$/i)).not.toBeInTheDocument()
  })

  it('keeps "stated" and the "inferred" mark for real provenances', () => {
    render(
      <LbsCodes
        codes={odd([
          { code: CODE, provenance: 'stated', condition: null, rationale: '' },
          { code: '9992000000042', provenance: 'inferred', condition: 'bei Speicher', rationale: 'from the drawing' },
        ])}
      />,
    )
    expect(screen.getByText(/^stated$/i)).toBeInTheDocument()
    expect(screen.getByText(/^inferred$/i).tagName).toBe('MARK')
    expect(screen.queryByText(/provenance missing/i)).not.toBeInTheDocument()
    expect(screen.getByText(/bei Speicher/)).toBeInTheDocument()
  })
})
