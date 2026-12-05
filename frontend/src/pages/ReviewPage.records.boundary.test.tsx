import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-393 item 4, red tests (test agent; coordinator ruling 5): an error boundary around each
// record body (the current body and each opened earlier body) shows a short error in its place
// (`role="alert"`, saying the body could not be shown) instead of a blank page. The rest stays:
// the records list, the card's title and "Revise", the history and the other bodies.
// For an earlier body the alert sits inside its "Earlier body" region (the region stays).
//
// The trigger: `LbsCodes` (the record view's LBS list, from `@/components/review/EntryCard`)
// is mocked to throw for an entry whose rationale is the marker "BOOM" (a valid record
// otherwise), so the boundary is tested on its own, whatever the
// validity check lets through.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
vi.mock('@/components/review/EntryCard', async (importOriginal) => {
  const real = await importOriginal<typeof import('@/components/review/EntryCard')>()
  return {
    ...real,
    LbsCodes: (props: Parameters<typeof real.LbsCodes>[0]) => {
      if (props.codes.some((entry) => entry.rationale === 'BOOM')) throw new Error('a render failure')
      return <real.LbsCodes {...props} />
    },
  }
})

const DOC = 'a'.repeat(64)
const TITLE = 'Überschusseinspeisung mit Erzeugungsmessung'
const BOOM = 'BOOM'
const FINE = '9992000000133'

/** A valid record; `rationale` "BOOM" makes the mocked `LbsCodes` throw. */
function body(rationale: string, title = TITLE) {
  return {
    operator: 'stromnetz-berlin',
    number: '3',
    title,
    applications: ['PV-Anlagen'],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
    components: [],
    formulas: [],
    lbs: [{ code: FINE, condition: null, provenance: 'stated', rationale }],
    footnotes: [],
    source: { document: DOC, page: 3 },
  }
}

function entry(rationale: string, title: string, day: number) {
  return {
    body: body(rationale, title),
    body_hash: String(day).repeat(64).slice(0, 64),
    approved_by: 'user_importer',
    approved_at: `2026-11-${10 + day}T09:00:00Z`,
    revised_by: 'user_admin_1',
    revised_at: `2026-11-${11 + day}T09:00:00Z`,
  }
}

function serve(current: string, history: ReturnType<typeof entry>[]) {
  const record = {
    record_id: 11,
    document_hash: DOC,
    concept_key: '3',
    body: body(current),
    body_hash: 'c'.repeat(64),
    approved_by: 'user_admin_1',
    approved_at: '2026-12-02T10:00:00Z',
    history,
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

async function openRecords() {
  render(<ReviewPage />)
  await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
  return screen.findByRole('article')
}

beforeEach(() => {
  // React reports a caught render error on the console; keep the test output short.
  vi.spyOn(console, 'error').mockImplementation(() => {})
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

describe('an error boundary around each record body (MKC-393 item 4)', () => {
  it('shows a short error in place of a current body that fails to render', async () => {
    serve(BOOM, [entry('printed', 'Earlier fine body', 1)])
    const card = await openRecords()

    const alert = await within(card).findByRole('alert')
    expect(alert).toHaveTextContent(/could not be shown/i)
    expect(screen.getByRole('navigation', { name: /records/i })).toBeInTheDocument()
    expect(within(card).getByRole('heading', { name: TITLE })).toBeInTheDocument()
    expect(within(card).getByRole('button', { name: /^revise$/i })).toBeInTheDocument()
    expect(within(card).getByRole('list', { name: /history/i })).toHaveTextContent('Earlier fine body')
  })

  it('shows a short error in place of an earlier body that fails to render, and keeps the rest', async () => {
    serve('printed', [entry(BOOM, 'Broken earlier body', 1), entry('printed', 'Fine earlier body', 2)])
    const card = await openRecords()
    await within(card).findAllByText(FINE)
    const history = within(card).getByRole('list', { name: /history/i })
    const [broken, fine] = within(history).getAllByRole('button', { name: /show (this|the earlier) body/i })

    await userEvent.click(broken)
    const alert = await within(history).findByRole('alert')
    expect(alert).toHaveTextContent(/could not be shown/i)
    expect(alert.closest('[role="region"], section[aria-label]')).toHaveAccessibleName(/earlier body/i)
    expect(within(card).getAllByText(FINE)).not.toHaveLength(0) // the current body stays
    expect(within(card).getByRole('button', { name: /^revise$/i })).toBeInTheDocument()

    await userEvent.click(fine)
    const regions = within(history).getAllByRole('region', { name: /earlier body/i })
    expect(regions).toHaveLength(2)
    expect(regions[1]).toHaveTextContent(FINE)
  })
})
