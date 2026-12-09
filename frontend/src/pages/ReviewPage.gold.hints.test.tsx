import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-30.12: the Gold check shows where a second gold drafter read a field differently; a
// second value never fills a field by itself, and Blind labelling shows nothing of it.
// MKC-30.15 (the user's request, 01.12.2026) coloured whole fields; the user's amendment in
// MKC-30.16 took that out: plain lines under a field, the differing words or value coloured,
// a ghost line with "Add" for what only the second reading has, computed from the current form.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const WONDER = 'meta:muse-wonder-1.0'
const HAIKU = 'openrouter:anthropic/claude-haiku-5.5'

function payload(number: string, title: string, changes: Record<string, unknown> = {}) {
  return {
    operator: 'stromnetz-berlin',
    number,
    title,
    applications: ['PV-Anlagen'],
    meters: [
      { label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] },
      { label: 'Z2', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
    ],
    components: [{ kind: 'G', attached_to: 'Z2' }],
    formulas: [],
    lbs: [{ code: '9992000000034', condition: null, provenance: 'stated', rationale: 'printed' }],
    footnotes: [],
    source: { document: DOC, page: 3 },
    ...changes,
  }
}

const SECOND = payload('2', 'Haiku Titel', {
  meters: [
    { label: 'Z1', purpose: 'Einspeisung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] },
    { label: 'Z2', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
  ],
  components: [
    { kind: 'G', attached_to: 'Z2' },
    { kind: 'S', attached_to: 'Z1' },
  ],
  lbs: [],
})

const GOLD = [
  {
    key: 'stromnetz-berlin:2',
    split: 'test',
    drafted_by: WONDER,
    verified_by: null,
    payload: payload('2', 'Wonder Titel'),
    version: 'v2',
    second_opinion: { drafted_by: HAIKU, differences: [], payload: SECOND },
  },
  {
    key: 'stromnetz-berlin:5',
    split: 'test',
    drafted_by: WONDER,
    verified_by: null,
    payload: payload('5', 'Ohne zweite Meinung'),
    version: 'v5',
    second_opinion: null,
  },
]

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/review/gold') return Response.json(GOLD)
    if (path === '/api/review/blind') {
      return Response.json([{ key: 'stromnetz-berlin:2', split: 'test', label: null, template: payload('2', 'x') }])
    }
    if (path.startsWith('/api/review/gold/')) return Response.json({ ...GOLD[0], verified_by: 'user_admin' })
    return new Response(null, { status: 404 })
  })
}

const card = (key: string) => screen.getByText(key).closest('article') as HTMLElement
/** The highlighted box around a field, row or ghost row: the nearest ancestor with `data-diff`. */
const box = (node: HTMLElement) => node.closest('[data-diff]') as HTMLElement | null

async function openGold() {
  render(<ReviewPage />)
  await screen.findByText(/no drafts wait/i)
  await userEvent.click(screen.getByRole('button', { name: /gold check/i }))
  await screen.findByText('stromnetz-berlin:2')
  return card('stromnetz-berlin:2')
}

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => 'blob:region')
  URL.revokeObjectURL = vi.fn()
  serve()
})

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('Gold check marks (MKC-30.15, as amended in MKC-30.16)', () => {
  // The user's amendment (01.12.2026): no field tints, borders, badges or legend; only plain
  // lines under a field, with the differing words or value coloured.
  it('marks each kind with a plain line, no field colouring', async () => {
    const first = await openGold()
    const title = box(within(first).getByLabelText(/^title$/i)) as HTMLElement
    expect(title).toHaveAttribute('data-diff', 'differs')
    expect(within(title).getByText('claude-haiku-5.5 read:')).toBeInTheDocument()
    const diff = within(title).getByTestId('inline-diff')
    expect([...diff.querySelectorAll('ins')].map((n) => n.getAttribute('data-token'))).toEqual(['Wonder'])
    expect([...diff.querySelectorAll('del')].map((n) => n.getAttribute('data-token'))).toEqual(['Haiku'])

    const purpose = box(within(first).getByLabelText(/meter 1 purpose/i)) as HTMLElement
    expect(within(purpose).getByText('claude-haiku-5.5 read:')).toBeInTheDocument()
    // MKC-30.17: a differing value is red, not struck through (strike only marks removed words);
    // MKC-595.6: the red is the theme's destructive token
    const value = within(purpose).getByText('Einspeisung', { selector: '[data-second-value]' })
    expect(value.className).toMatch(/text-destructive/)
    expect(value.className).not.toMatch(/line-through/)

    const lbs = box(within(first).getByLabelText(/lbs 1 code/i)) as HTMLElement
    expect(within(lbs).getByText("not in claude-haiku-5.5's reading")).toBeInTheDocument()

    const ghost = box(within(first).getByText('S on Z1', { selector: '[data-second-value]' })) as HTMLElement
    expect(ghost).toHaveAttribute('data-diff', 'missing')
    expect(within(ghost).getByText('claude-haiku-5.5 also read:')).toBeInTheDocument()
    expect(within(ghost).getByRole('button', { name: /add/i })).toBeInTheDocument()

    for (const removed of ['bg-amber', 'bg-emerald-50', 'bg-red-50', 'border-l-4']) {
      expect(first.querySelector(`[class*="${removed}"]`)).toBeNull()
    }
    expect(within(first).queryByText(/^(differs|only here|missing)$/)).not.toBeInTheDocument()
    expect(within(first).queryByText(/ vs /)).not.toBeInTheDocument()
  })

  it('leaves agreeing fields alone', async () => {
    const first = await openGold()
    expect(box(within(first).getByLabelText(/meter 2 purpose/i))).toBeNull()
    expect(box(within(first).getByLabelText(/application 1/i))).toBeNull()
    expect(box(within(first).getByLabelText(/component 1 kind/i))).toBeNull()
    // MKC-30.17: one item at a time
    const nav = screen.getByRole('navigation', { name: /items/i })
    await userEvent.click(nav.querySelector('[data-key="stromnetz-berlin:5"]') as HTMLElement)
    expect(card('stromnetz-berlin:5').querySelector('[data-diff]')).toBeNull()
  })

  it('copies a ghost row into the form only on "Add"', async () => {
    const first = await openGold()
    expect(within(first).queryByLabelText(/component 2 kind/i)).not.toBeInTheDocument()
    const ghost = box(within(first).getByText('S on Z1', { selector: '[data-second-value]' })) as HTMLElement
    await userEvent.click(within(ghost).getByRole('button', { name: /add/i }))
    expect((within(first).getByLabelText(/component 2 kind/i) as HTMLSelectElement).value).toBe('S')
    expect((within(first).getByLabelText(/component 2 attached to/i) as HTMLSelectElement).value).toBe('Z1')
    expect(within(first).queryByText('S on Z1', { selector: '[data-second-value]' })).not.toBeInTheDocument()
  })

  it('clears the marks when the user edits the field to match', async () => {
    const first = await openGold()
    await userEvent.selectOptions(within(first).getByLabelText(/meter 1 purpose/i), 'Einspeisung')
    expect(box(within(first).getByLabelText(/meter 1 purpose/i))).toBeNull()
  })

  it('saves the user’s values, never a second value', async () => {
    const first = await openGold()
    await userEvent.click(within(first).getByRole('button', { name: /save and verify/i }))
    const sent = vi.mocked(apiFetch).mock.calls.filter(([path]) => path === '/api/review/gold/stromnetz-berlin%3A2')
    expect(sent).toHaveLength(1)
    expect(JSON.parse(String(sent[0][1]?.body))).toEqual({ payload: payload('2', 'Wonder Titel') })
  })

  it('shows nothing of it in blind labelling', async () => {
    render(<ReviewPage />)
    await screen.findByText(/no drafts wait/i)
    await userEvent.click(screen.getByRole('button', { name: /blind labelling/i }))
    await screen.findByText('stromnetz-berlin:2')
    expect(document.querySelector('[data-diff]')).toBeNull()
    expect(screen.queryByText(/ read: /)).not.toBeInTheDocument()
    expect(screen.queryByText(/ vs /)).not.toBeInTheDocument()
  })
})
