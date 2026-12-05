import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-393 item 4, red tests (test agent; coordinator ruling 5, PR #386 round 2 note N6):
// an earlier body in a record's history that does not validate as a record is named "not a
// valid record", with its stored JSON behind a toggle button (its name says "JSON", closed at
// first, `aria-expanded`), instead of a sparse record ("Concept ?", "No LBS code.") or a crash.
// It never shows a code as "stated".
//
// Pinned: the page decides from the body alone (the detail route's history carries no validity
// flag). The shapes are the six stored bodies of the PR #386 round 1 review table, and three
// near-records: an LBS entry with an object condition, one without provenance, and meters that
// are not a list. A complete body is still shown as a record (guard).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const TITLE = 'Überschusseinspeisung mit Erzeugungsmessung'
const CODE = '9992000000133'

function good(title = TITLE) {
  return {
    operator: 'stromnetz-berlin',
    number: '3',
    title,
    applications: ['PV-Anlagen'],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
    components: [{ kind: 'G', attached_to: 'Z1' }],
    formulas: [],
    lbs: [{ code: CODE, condition: null, provenance: 'stated', rationale: 'printed' }],
    footnotes: [],
    source: { document: DOC, page: 3 },
  }
}

const SHAPES: [string, unknown, string][] = [
  ['a list in number', { number: ['3'], title: 'x' }, '"number"'],
  ['an object in operator', { operator: { id: 'x' }, number: '3' }, '"operator"'],
  ['a list in source.document', { source: { document: ['a'], page: 1 } }, '"source"'],
  ['a list', ['a', 'list'], '"list"'],
  ['a string', 'a string', 'a string'],
  ['numbers for texts', { number: 3, operator: 7, source: 5 }, '"operator"'],
  ['an LBS entry with an object condition', { ...good('Near record A'), lbs: [{ code: CODE, provenance: 'stated', condition: { if: 'pv' }, rationale: null }] }, '"if"'],
  ['an LBS entry without provenance', { ...good('Near record B'), lbs: [{ code: CODE, condition: null, rationale: null }] }, '"lbs"'],
  ['meters that are not a list', { ...good('Near record C'), meters: 'Z1' }, '"meters"'],
]

function serve(earlier: unknown) {
  const record = {
    record_id: 11,
    document_hash: DOC,
    concept_key: '3',
    body: good(),
    body_hash: 'c'.repeat(64),
    approved_by: 'user_admin_1',
    approved_at: '2026-12-02T10:00:00Z',
    history: [
      {
        body: earlier,
        body_hash: 'd'.repeat(64),
        approved_by: 'user_importer',
        approved_at: '2026-11-20T09:00:00Z',
        revised_by: 'user_admin_1',
        revised_at: '2026-12-01T09:00:00Z',
      },
    ],
  }
  const catalogue = {
    operators: [{ operator_id: 'stromnetz-berlin', concepts: [{ record_id: 11, concept_key: '3', number: '3', title: TITLE, document: DOC, page: 3, lbs: [] }] }],
    invalid: [],
  }
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') return Response.json(catalogue)
    if (path === '/api/catalogue/11') return Response.json(record)
    return new Response(null, { status: 404 })
  })
}

/** Opens the record's one earlier body and returns its region. */
async function openEarlier(earlier: unknown) {
  serve(earlier)
  render(<ReviewPage />)
  await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
  const card = await screen.findByRole('article')
  await within(card).findAllByText(TITLE)
  const history = within(card).getByRole('list', { name: /history/i })
  await userEvent.click(within(history).getByRole('button', { name: /show (this|the earlier) body/i }))
  return within(history).getByRole('region', { name: /earlier body/i })
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('an earlier body that is not a valid record (MKC-393 item 4)', () => {
  it.each(SHAPES)('names %s "not a valid record", never a sparse record', async (_name, earlier) => {
    const shown = await openEarlier(earlier)
    expect(shown).toHaveTextContent(/not a valid record/i)
    expect(shown).not.toHaveTextContent(/concept \?/i)
    expect(shown).not.toHaveTextContent(/no lbs code/i)
    expect(shown).not.toHaveTextContent(/stated/i)
  })

  it.each(SHAPES)('shows %s as stored JSON behind a toggle', async (_name, earlier, part) => {
    const shown = await openEarlier(earlier)
    const toggle = within(shown).getByRole('button', { name: /json/i })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(shown.textContent).not.toContain(part)

    await userEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(shown.textContent).toContain(part)
    expect(shown.textContent).toContain(JSON.stringify(earlier, null, 2).split('\n')[0])

    await userEvent.click(toggle)
    expect(shown.textContent).not.toContain(part)
  })

  it('still shows a complete earlier body as a record, without a JSON toggle', async () => {
    const shown = await openEarlier(good('Complete earlier body'))
    expect(shown).not.toHaveTextContent(/not a valid record/i)
    expect(shown).toHaveTextContent(CODE)
    expect(shown).toHaveTextContent(/stated/i)
    expect(within(shown).queryByRole('button', { name: /json/i })).not.toBeInTheDocument()
  })
})
