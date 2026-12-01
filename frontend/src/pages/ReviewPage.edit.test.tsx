import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-30.20 (the user's approval pass, 01.12.2026): the queue's "Edit" opens the label form,
// filled with the draft, not a raw JSON box. "Save edit" sends `{action: 'edit', edited}` with
// If-Match and the idempotency key; the form is checked first; the decision API's 422 shows at
// its field; line breaks are kept; no gold item or blind label is ever fetched here.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const TITLE = 'Überschusseinspeisung mit Erzeugungsmessung'
const HASH = 'c'.repeat(64)

function body() {
  return {
    operator: 'stromnetz-berlin',
    number: '3',
    title: TITLE,
    applications: ['PV-Anlagen'],
    meters: [
      { label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] },
      { label: 'Z2', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
    ],
    components: [{ kind: 'G', attached_to: 'Z2' }],
    formulas: [],
    lbs: [{ code: '9992000000133', condition: null, provenance: 'inferred', rationale: 'fits the topology' }],
    footnotes: [],
    source: { document: 'a'.repeat(64), page: 3 },
  }
}

const ENTRY = {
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
}

type Decision = (init?: RequestInit) => Response

function serve(decision: Decision = () => Response.json({ state: 'approved' })) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/review/queue') return Response.json([ENTRY])
    if (path.endsWith('/region')) return new Response(new Blob([new Uint8Array([1])], { type: 'image/png' }))
    if (path === '/api/review/7/decision') return decision(init)
    return new Response(null, { status: 404 })
  })
}

const decisions = () => vi.mocked(apiFetch).mock.calls.filter(([p]) => p === '/api/review/7/decision')

async function openEdit() {
  render(<ReviewPage />)
  await screen.findAllByText(TITLE)
  await userEvent.click(screen.getByRole('button', { name: /^edit$/i }))
  return screen.getByRole('article')
}

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => 'blob:region')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('Edit in the review queue (MKC-30.20)', () => {
  it('opens the label form filled with the draft, beside the read-only summary', async () => {
    serve()
    const card = await openEdit()
    expect(within(card).queryByLabelText(/edited draft/i)).not.toBeInTheDocument()
    expect((within(card).getByLabelText(/^title$/i) as HTMLTextAreaElement).value).toBe(TITLE)
    expect((within(card).getByLabelText(/meter 2 upstream/i) as HTMLSelectElement).value).toBe('Z1')
    expect((within(card).getByLabelText(/component 1 kind/i) as HTMLSelectElement).value).toBe('G')
    expect(within(card).getByText('inferred', { selector: 'mark' })).toBeInTheDocument()
    expect(card.querySelector('[data-diff]')).toBeNull()
  })

  it('sends the form as the edit, with If-Match and a key, line breaks kept', async () => {
    serve()
    const card = await openEdit()
    const title = within(card).getByLabelText(/^title$/i)
    await userEvent.clear(title)
    await userEvent.type(title, 'Überschusseinspeisung{Enter}mit Erzeugungsmessung')
    await userEvent.click(within(card).getByRole('button', { name: /save edit/i }))
    await vi.waitFor(() => expect(decisions()).toHaveLength(1))
    const [, init] = decisions()[0]
    const edited = { ...body(), title: 'Überschusseinspeisung\nmit Erzeugungsmessung' }
    expect(JSON.parse(String(init?.body))).toEqual({ action: 'edit', edited })
    expect(new Headers(init?.headers).get('If-Match')).toBe(`"${HASH}"`)
    expect(new Headers(init?.headers).get('Idempotency-Key')).toBeTruthy()
  })

  it('checks the form before sending', async () => {
    serve()
    const card = await openEdit()
    await userEvent.clear(within(card).getByLabelText(/^title$/i))
    await userEvent.click(within(card).getByRole('button', { name: /save edit/i }))
    expect(decisions()).toHaveLength(0)
    expect(within(card).getByLabelText(/^title$/i)).toHaveAttribute('aria-invalid', 'true')
  })

  it("shows the decision API's 422 at its field", async () => {
    serve(() =>
      Response.json({ detail: [{ loc: ['body', 'edited', 'meters', 0, 'label'], msg: 'label refused' }] }, { status: 422 }),
    )
    const card = await openEdit()
    await userEvent.click(within(card).getByRole('button', { name: /save edit/i }))
    expect(await within(card).findByText('label refused')).toBeInTheDocument()
    expect(within(card).getByLabelText(/meter 1 label/i)).toHaveAccessibleDescription('label refused')
  })

  it('never asks for gold items or blind labels', async () => {
    serve()
    await openEdit()
    const paths = vi.mocked(apiFetch).mock.calls.map(([p]) => String(p))
    expect(paths.filter((p) => p.startsWith('/api/review/gold') || p === '/api/review/blind')).toEqual([])
  })
})
