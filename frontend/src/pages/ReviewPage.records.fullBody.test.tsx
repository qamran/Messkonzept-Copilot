import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-393 item 3, red tests (test agent; coordinator ruling 4, PR #386 round 2 note N5):
// the read-only view of a catalogue record shows its applications, formulas (expression and
// provenance), footnotes and each meter's types (band and type), in the earlier bodies of the
// history as in the current body (one shared read-only view). Still never JSON, never a form.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const TITLE = 'Überschusseinspeisung mit Erzeugungsmessung'

interface Parts {
  application: string
  formula: string
  formulaProvenance: string
  footnote: string
  band: string
  type: string
}

const NOW: Parts = {
  application: 'PV-Anlagen bis 30 kWp',
  formula: 'Z1.Bezug - Z2.Erzeugung',
  formulaProvenance: 'printed',
  footnote: 'Fußnote: Zählerplatz nach VDE-AR-N 4100',
  band: 'Hausanschluss',
  type: 'eHZ-Zweirichtungszähler',
}

const BEFORE: Parts = {
  application: 'Kleine Wärmepumpen',
  formula: 'Z1.Einspeisung + Z2.Erzeugung',
  formulaProvenance: 'derived',
  footnote: 'Fußnote: alte Fassung des Blattes',
  band: 'Unterzähler',
  type: 'Drehstromzähler mit Rücklaufsperre',
}

function body(parts: Parts) {
  return {
    operator: 'stromnetz-berlin',
    number: '3',
    title: TITLE,
    applications: [parts.application],
    meters: [
      { label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [{ band: parts.band, type: parts.type }] },
      { label: 'Z2', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
    ],
    components: [{ kind: 'G', attached_to: 'Z2' }],
    formulas: [{ expression: parts.formula, provenance: parts.formulaProvenance }],
    lbs: [{ code: '9992000000133', condition: null, provenance: 'stated', rationale: 'Seite 3, Tabelle 2' }],
    footnotes: [parts.footnote],
    source: { document: DOC, page: 3 },
  }
}

const RECORD = {
  record_id: 11,
  document_hash: DOC,
  concept_key: '3',
  body: body(NOW),
  body_hash: 'c'.repeat(64),
  approved_by: 'user_admin_1',
  approved_at: '2026-12-02T10:00:00Z',
  history: [
    {
      body: body(BEFORE),
      body_hash: 'd'.repeat(64),
      approved_by: 'user_first_approver',
      approved_at: '2026-12-01T09:00:00Z',
      revised_by: 'user_admin_1',
      revised_at: '2026-12-02T10:00:00Z',
    },
  ],
}

const CATALOGUE = {
  operators: [{ operator_id: 'stromnetz-berlin', concepts: [{ record_id: 11, concept_key: '3', number: '3', title: TITLE, document: DOC, page: 3, lbs: [] }] }],
  invalid: [],
}

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') return Response.json(CATALOGUE)
    if (path === '/api/catalogue/11') return Response.json(RECORD)
    return new Response(null, { status: 404 })
  })
}

async function openCard() {
  render(<ReviewPage />)
  await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
  const card = await screen.findByRole('article')
  await within(card).findAllByText(TITLE)
  return card
}

function expectParts(view: HTMLElement, parts: Parts) {
  for (const text of [parts.application, parts.formula, parts.footnote, parts.band, parts.type]) {
    expect(view).toHaveTextContent(text)
  }
  // The formula's provenance is shown beside it (printed or derived).
  expect(view).toHaveTextContent(new RegExp(`${parts.formula.replace(/[.+]/g, '\\$&')}.*${parts.formulaProvenance}`))
  expect(view.textContent).not.toContain('{"') // a record view, never JSON
  expect(within(view).queryByRole('textbox')).not.toBeInTheDocument()
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('the read-only record view shows the whole body (MKC-393 item 3)', () => {
  it('shows the current body\'s applications, formulas, footnotes and meter types', async () => {
    serve()
    const card = await openCard()
    const history = within(card).getByRole('list', { name: /history/i })
    // The current body's view is the card without its history list.
    const current = card.cloneNode(true) as HTMLElement
    current.querySelector('[aria-label="History"]')?.remove()
    expectParts(current, NOW)
    expect(history).not.toHaveTextContent(BEFORE.application) // the earlier body is closed
  })

  it('shows an earlier body\'s applications, formulas, footnotes and meter types', async () => {
    serve()
    const card = await openCard()
    const history = within(card).getByRole('list', { name: /history/i })
    await userEvent.click(within(history).getByRole('button', { name: /show (this|the earlier) body/i }))
    const shown = within(history).getByRole('region', { name: /earlier body/i })
    expectParts(shown, BEFORE)
    for (const text of [NOW.application, NOW.formula, NOW.footnote, NOW.type]) {
      expect(shown).not.toHaveTextContent(text)
    }
  })
})
