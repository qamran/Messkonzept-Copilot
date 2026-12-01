import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-30.11 (the user's ruling, 01.12.2026): "Gold check" lists the drafted gold items
// (`GET /api/review/gold`), each in the label form with its source region; "Save and verify"
// sends `POST /api/review/gold/{key}` `{payload}` with `If-Match: "<version>"`.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const DRAFTER = 'anthropic/claude-haiku-5.5'
const EXTRACTOR_TITLE = 'Extractor draft title'

function payload(number: string, title: string) {
  return {
    operator: 'stromnetz-berlin',
    number,
    title,
    applications: ['PV-Anlagen'],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
    components: [],
    formulas: [],
    lbs: [],
    footnotes: [],
    source: { document: DOC, page: 3 },
  }
}

const GOLD = [
  {
    key: 'stromnetz-berlin:2',
    split: 'test',
    drafted_by: DRAFTER,
    verified_by: null,
    payload: payload('2', 'Bezug ohne Erzeugung'),
    version: 'v2',
  },
  {
    key: 'stromnetz-berlin:1',
    split: 'dev',
    drafted_by: DRAFTER,
    verified_by: 'user_x',
    payload: payload('1', 'Schon geprüft'),
    version: 'v1',
  },
]

type Answer = (path: string, init?: RequestInit) => Response | undefined

function serve(answer?: Answer) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    const special = answer?.(path, init)
    if (special) return special
    if (path === '/api/review/queue') {
      return Response.json([
        {
          draft_id: 7,
          item_id: 3,
          concept_key: '3',
          document_hash: DOC,
          priority: null,
          flagged: null,
          body: payload('3', EXTRACTOR_TITLE),
        },
      ])
    }
    if (path === '/api/review/gold') return Response.json(GOLD)
    if (path.startsWith('/api/review/gold/')) return Response.json({ ok: true })
    if (path.endsWith('/region')) return new Response(null, { status: 404 })
    return new Response(null, { status: 404 })
  })
}

function calls(match: (path: string) => boolean) {
  return vi.mocked(apiFetch).mock.calls.filter(([path]) => match(String(path)))
}

async function openGold() {
  render(<ReviewPage />)
  await screen.findByText(EXTRACTOR_TITLE)
  await userEvent.click(screen.getByRole('button', { name: /gold check/i }))
  await screen.findByText('stromnetz-berlin:2')
}

const card = (key: string) => screen.getByText(key).closest('article') as HTMLElement

/** MKC-30.17: one item at a time; select an item in the sidebar list. */
async function select(key: string) {
  const nav = screen.getByRole('navigation', { name: /items/i })
  await userEvent.click(nav.querySelector(`[data-key="${key}"]`) as HTMLElement)
}

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => 'blob:region')
  URL.revokeObjectURL = vi.fn()
})

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('Gold check (MKC-30.11)', () => {
  it('lists the drafted gold items with their drafter, unverified first, and no extractor draft', async () => {
    serve()
    await openGold()
    expect(calls((p) => p === '/api/review/gold')).toHaveLength(1)
    expect(screen.queryByText(EXTRACTOR_TITLE)).not.toBeInTheDocument()
    // MKC-30.17: one item at a time; the order is the sidebar's
    const nav = screen.getByRole('navigation', { name: /items/i })
    const keys = [...nav.querySelectorAll('[data-key]')].map((n) => n.getAttribute('data-key'))
    expect(keys).toEqual(['stromnetz-berlin:2', 'stromnetz-berlin:1'])
    const first = card('stromnetz-berlin:2')
    expect(within(first).getByText(new RegExp(DRAFTER))).toBeInTheDocument()
    expect(within(first).getByText(/not verified/i)).toBeInTheDocument()
    expect((within(first).getByLabelText(/^title$/i) as HTMLInputElement).value).toBe('Bezug ohne Erzeugung')
    expect(calls((p) => p === '/api/review/blind/stromnetz-berlin%3A2/region')).toHaveLength(1)
    await select('stromnetz-berlin:1')
    expect(within(card('stromnetz-berlin:1')).getByText(/verified by another reviewer/i)).toBeInTheDocument()
  })

  it('saves the edited payload with its version and marks it verified', async () => {
    serve()
    await openGold()
    const first = card('stromnetz-berlin:2')
    const title = within(first).getByLabelText(/^title$/i)
    await userEvent.clear(title)
    await userEvent.type(title, 'Bezug, korrigiert')
    await userEvent.click(within(first).getByRole('button', { name: /save and verify/i }))

    const sent = calls((p) => p === '/api/review/gold/stromnetz-berlin%3A2')
    expect(sent).toHaveLength(1)
    const [, init] = sent[0]
    expect(init?.method).toBe('POST')
    expect(new Headers(init?.headers).get('If-Match')).toBe('"v2"')
    expect(JSON.parse(String(init?.body))).toEqual({ payload: payload('2', 'Bezug, korrigiert') })
    expect(await within(first).findByText(/verified/i, { selector: '[role="status"]' })).toBeInTheDocument()
  })

  it('checks the form before sending', async () => {
    serve()
    await openGold()
    const first = card('stromnetz-berlin:2')
    await userEvent.clear(within(first).getByLabelText(/^title$/i))
    await userEvent.click(within(first).getByRole('button', { name: /save and verify/i }))
    expect(calls((p) => p.startsWith('/api/review/gold/'))).toHaveLength(0)
    expect(within(first).getByLabelText(/^title$/i)).toHaveAttribute('aria-invalid', 'true')
  })

  it('shows a 422 at its field and a 412 as changed elsewhere', async () => {
    serve((path) =>
      path === '/api/review/gold/stromnetz-berlin%3A2'
        ? Response.json({ detail: [{ loc: ['body', 'payload', 'title'], msg: 'title refused' }] }, { status: 422 })
        : path === '/api/review/gold/stromnetz-berlin%3A1'
          ? Response.json({ detail: 'the item changed since it was read' }, { status: 412 })
          : undefined,
    )
    await openGold()
    const first = card('stromnetz-berlin:2')
    await userEvent.click(within(first).getByRole('button', { name: /save and verify/i }))
    expect(await within(first).findByText('title refused')).toBeInTheDocument()
    expect(within(first).getByLabelText(/^title$/i)).toHaveAccessibleDescription('title refused')

    await select('stromnetz-berlin:1')
    const second = card('stromnetz-berlin:1')
    await userEvent.click(within(second).getByRole('button', { name: /save and verify/i }))
    expect(await within(second).findByText(/changed .*reload/i)).toBeInTheDocument()
  })
})
