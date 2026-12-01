import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-29 mutation pass (test agent): tests that kill the review page's survivors classed G.
// Each test names its mutant (handoff/lane-a.md, "Mutation pass (MKC-29)").

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const TITLE = 'Konzept 3 mit Erzeugung'
const KEY = 'stromnetz-berlin:3.2'

function body(title = TITLE) {
  return {
    operator: 'stromnetz-berlin',
    number: '3',
    title,
    applications: [],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null }],
    components: [],
    lbs: [],
    footnotes: [],
    source: { document: 'a'.repeat(64), page: 3 },
  }
}

function entry() {
  return {
    draft_id: 7,
    item_id: 3,
    concept_key: '3',
    document_hash: 'a'.repeat(64),
    priority: null,
    flagged: null,
    body: body(),
    body_hash: 'b'.repeat(64),
    errors: [],
    warnings: [],
    unchecked: [],
  }
}

type Handler = (path: string, init?: RequestInit) => Response | Promise<Response> | undefined

function serve(queue: unknown, handler?: Handler) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    const special = await handler?.(path, init)
    if (special) return special
    if (path === '/api/review/queue') return Response.json(queue)
    if (path.endsWith('/region')) return new Response(new Blob([new Uint8Array([1])], { type: 'image/png' }))
    if (path === '/api/review/7/decision') return Response.json({ state: 'approved' })
    return new Response(null, { status: 404 })
  })
}

const decisions = () => vi.mocked(apiFetch).mock.calls.filter(([p]) => p === '/api/review/7/decision')
const keyOf = (init?: RequestInit) => new Headers(init?.headers).get('Idempotency-Key')

async function open() {
  const view = render(<ReviewPage />)
  await screen.findByText(TITLE)
  return view
}

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => 'blob:region')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => vi.resetAllMocks())

describe('ReviewPage mutation pass (MKC-29)', () => {
  it('reads a queue sent as {items} (F4)', async () => {
    serve({ items: [entry()] })
    await open()
  })

  it('says the region is unavailable when it fails to load (F5, F31)', async () => {
    serve([entry()], (path) => (path.endsWith('/region') ? new Response(null, { status: 404 }) : undefined))
    await open()
    expect(await screen.findByText(/source region is not available/i)).toBeInTheDocument()
    expect(screen.queryByRole('img')).not.toBeInTheDocument()
  })

  it('releases the region image when it unmounts (F32)', async () => {
    serve([entry()])
    const view = await open()
    await screen.findByRole('img', { name: /source region/i })
    view.unmount()
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:region')
  })

  it('reuses the key after a request that never reached the server (F3)', async () => {
    let attempts = 0
    serve([entry()], (path) => {
      if (path !== '/api/review/7/decision') return undefined
      attempts += 1
      if (attempts === 1) throw new TypeError('Failed to fetch')
      return Response.json({ state: 'approved' })
    })
    await open()
    await userEvent.click(screen.getByRole('button', { name: /approve/i }))
    await vi.waitFor(() => expect(decisions()).toHaveLength(1))
    await userEvent.click(await screen.findByRole('button', { name: /approve/i }))
    await vi.waitFor(() => expect(decisions()).toHaveLength(2))
    const [first, second] = decisions().map(([, init]) => init)
    expect(keyOf(second)).toBe(keyOf(first))
  })

  it('uses a new key for another request after a failure (F11)', async () => {
    serve([entry()], (path) =>
      path === '/api/review/7/decision' ? new Response(null, { status: 503 }) : undefined,
    )
    await open()
    await userEvent.click(screen.getByRole('button', { name: /approve/i }))
    await vi.waitFor(() => expect(decisions()).toHaveLength(1))
    await userEvent.type(screen.getByLabelText(/reason/i), 'Z2 is misread')
    await userEvent.click(screen.getByRole('button', { name: /reject/i }))
    await vi.waitFor(() => expect(decisions()).toHaveLength(2))
    const [approve, reject] = decisions().map(([, init]) => init)
    expect(keyOf(reject)).toBeTruthy()
    expect(keyOf(reject)).not.toBe(keyOf(approve))
  })

  it('shows a refusal given as plain text (F8)', async () => {
    const detail = 'draft 7 changed since it was read; reload it'
    serve([entry()], (path) =>
      path === '/api/review/7/decision' ? Response.json({ detail }, { status: 409 }) : undefined,
    )
    await open()
    await userEvent.click(screen.getByRole('button', { name: /approve/i }))
    expect(await screen.findByText(detail)).toBeInTheDocument()
  })

  it('does not reject with a blank reason (F12)', async () => {
    serve([entry()])
    await open()
    await userEvent.type(screen.getByLabelText(/reason/i), '   ')
    await userEvent.click(screen.getByRole('button', { name: /reject/i }))
    expect(await screen.findByText(/a reject needs a reason/i)).toBeInTheDocument()
    expect(decisions()).toHaveLength(0)
  })

  it('sends an overridden edit with its reason (F22)', async () => {
    let attempts = 0
    serve([entry()], (path) => {
      if (path !== '/api/review/7/decision') return undefined
      attempts += 1
      return attempts === 1
        ? Response.json(
            { detail: { message: 'validate_draft finds errors', errors: [{ code: 'label_not_in_text', message: 'Z2' }] } },
            { status: 422 },
          )
        : Response.json({ state: 'approved' })
    })
    await open()
    await userEvent.click(screen.getByRole('button', { name: /^edit$/i }))
    await userEvent.click(screen.getByRole('button', { name: /save edit/i }))
    expect(await screen.findByText(/label_not_in_text/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: /override/i }))
    await userEvent.type(screen.getByLabelText(/why approve anyway/i), 'Z2 is a drawn glyph')
    await userEvent.click(screen.getByRole('button', { name: /save edit/i }))
    await vi.waitFor(() => expect(decisions()).toHaveLength(2))
    const sent = JSON.parse(String(decisions()[1][1]?.body))
    expect(sent).toMatchObject({ action: 'edit', override: true, override_reason: 'Z2 is a drawn glyph' })
  })

  it('shows a saved blind label in its field (F27)', async () => {
    serve([entry()], (path) =>
      path === '/api/review/blind'
        ? Response.json([{ key: KEY, split: 'dev', label: body('Meine Beschriftung') }])
        : undefined,
    )
    await open()
    await userEvent.click(screen.getByRole('button', { name: /blind/i }))
    await screen.findByText(KEY)
    // MKC-30.10: the label is a form; the saved title is in its title field.
    expect((screen.getByLabelText(/^title$/i) as HTMLInputElement).value).toBe('Meine Beschriftung')
  })
})
