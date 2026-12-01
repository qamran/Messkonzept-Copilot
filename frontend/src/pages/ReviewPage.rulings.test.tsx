import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-29 (development agent): the coordinator's rulings on the review screen.
// - The queue shows each draft's code-only validation findings and the checks that did not run.
// - A decision sends `If-Match` with the body hash the reviewer saw (Q4).
// - A refused approval (422, validation errors) can be overridden with a reason (Q3).
// - An edit sends the whole edited draft as JSON.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const TITLE = 'Konzept 3 mit Erzeugung'
const HASH = 'b'.repeat(64)

function body() {
  return {
    operator: 'stromnetz-berlin',
    number: '3',
    title: TITLE,
    applications: [],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null }],
    components: [],
    lbs: [],
    footnotes: [],
    source: { document: 'a'.repeat(64), page: 3 },
  }
}

function entry(overrides: Record<string, unknown> = {}) {
  return {
    draft_id: 7,
    item_id: 3,
    concept_key: '3',
    document_hash: 'a'.repeat(64),
    priority: null,
    flagged: null,
    body: body(),
    body_hash: HASH,
    errors: [],
    warnings: [],
    unchecked: [],
    ...overrides,
  }
}

type Answer = (init?: RequestInit) => Response

function serve(queue: unknown[], decision: Answer = () => Response.json({ state: 'approved' })) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/review/queue') return Response.json(queue)
    if (path.endsWith('/region')) return new Response(new Blob([new Uint8Array([1])], { type: 'image/png' }))
    if (path === '/api/review/7/decision') return decision(init)
    return new Response(null, { status: 404 })
  })
}

const decisions = () => vi.mocked(apiFetch).mock.calls.filter(([p]) => p === '/api/review/7/decision')

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => 'blob:region')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => vi.resetAllMocks())

describe('ReviewPage rulings (MKC-29)', () => {
  it('shows the validation findings and the checks that did not run', async () => {
    serve([
      entry({
        errors: [{ code: 'lbs_not_printed', message: '9992000000042 is printed nowhere' }],
        warnings: [{ code: 'root_count', message: '2 meters at the grid connection' }],
        unchecked: ['priority', 'injection'],
      }),
    ])
    render(<ReviewPage />)
    await screen.findByText(TITLE)
    expect(screen.getByText(/lbs_not_printed/)).toBeInTheDocument()
    expect(screen.getByText(/9992000000042 is printed nowhere/)).toBeInTheDocument()
    expect(screen.getByText(/root_count/)).toBeInTheDocument()
    expect(screen.getByText(/not checked/i).textContent).toMatch(/priority.*injection/)
  })

  it('sends the body hash it showed in If-Match', async () => {
    serve([entry()])
    render(<ReviewPage />)
    await screen.findByText(TITLE)
    await userEvent.click(screen.getByRole('button', { name: /approve/i }))
    await vi.waitFor(() => expect(decisions()).toHaveLength(1))
    const [, init] = decisions()[0]
    expect(new Headers(init?.headers).get('If-Match')).toBe(`"${HASH}"`)
  })

  it('offers an override with a reason after a refusal for validation errors', async () => {
    let attempts = 0
    serve([entry()], () => {
      attempts += 1
      return attempts === 1
        ? Response.json(
            { detail: { message: 'validate_draft finds errors', errors: [{ code: 'label_not_in_text', message: 'Z2 is drawn' }] } },
            { status: 422 },
          )
        : Response.json({ state: 'approved' })
    })
    render(<ReviewPage />)
    await screen.findByText(TITLE)
    await userEvent.click(screen.getByRole('button', { name: /approve/i }))
    expect(await screen.findByText(/label_not_in_text/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: /override/i }))
    await userEvent.click(screen.getByRole('button', { name: /approve/i }))
    expect(decisions()).toHaveLength(1)
    await userEvent.type(screen.getByLabelText(/why approve anyway/i), 'Z2 is a drawn glyph')
    await userEvent.click(screen.getByRole('button', { name: /approve/i }))
    await vi.waitFor(() => expect(decisions()).toHaveLength(2))
    const [, init] = decisions()[1]
    expect(JSON.parse(String(init?.body))).toEqual({
      action: 'approve',
      override: true,
      override_reason: 'Z2 is a drawn glyph',
    })
    await vi.waitFor(() => expect(screen.queryByText(TITLE)).not.toBeInTheDocument())
  })

  it('sends an edit as the whole draft', async () => {
    serve([entry()])
    render(<ReviewPage />)
    await screen.findByText(TITLE)
    await userEvent.click(screen.getByRole('button', { name: /^edit$/i }))
    // MKC-30.20: the edit is the label form (no JSON box); the whole draft is sent as the form
    // gives it back (types and formulas filled in as empty lists)
    const field = screen.getByLabelText(/^title$/i)
    const draft = body()
    const edited = {
      ...draft,
      title: 'Konzept 3 (corrected)',
      meters: draft.meters.map((m) => ({ ...m, types: [] })),
      formulas: [],
    }
    await userEvent.clear(field)
    await userEvent.type(field, edited.title)
    await userEvent.click(screen.getByRole('button', { name: /save edit/i }))
    await vi.waitFor(() => expect(decisions()).toHaveLength(1))
    const [, init] = decisions()[0]
    expect(JSON.parse(String(init?.body))).toEqual({ action: 'edit', edited })
    expect(new Headers(init?.headers).get('Idempotency-Key')).toBeTruthy()
  })
})
