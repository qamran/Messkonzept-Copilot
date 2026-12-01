import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-30.12: the Gold check shows a second gold drafter's differing values as hints next to the
// fields ("claude-haiku-5.5 read: …") and a count at the top of the card. A hint never fills a
// field: saving sends the user's values. Blind labelling shows no hint.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const WONDER = 'meta:muse-wonder-1.0'
const HAIKU = 'openrouter:anthropic/claude-haiku-5.5'

function payload(number: string, title: string) {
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
  }
}

const GOLD = [
  {
    key: 'stromnetz-berlin:2',
    split: 'test',
    drafted_by: WONDER,
    verified_by: null,
    payload: payload('2', 'Wonder Titel'),
    version: 'v2',
    second_opinion: {
      drafted_by: HAIKU,
      differences: [
        { path: 'title', value: 'Haiku Titel' },
        { path: 'meters[Z1].purpose', value: 'Einspeisung' },
        { path: 'components', value: [{ kind: 'S', attached_to: 'Z1' }] },
        { path: 'lbs', value: ['9992000000026'] },
      ],
    },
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
      return Response.json([{ key: 'stromnetz-berlin:2', split: 'test', label: null, template: null }])
    }
    if (path.startsWith('/api/review/gold/')) return Response.json({ ...GOLD[0], verified_by: 'user_admin' })
    return new Response(null, { status: 404 })
  })
}

const card = (key: string) => screen.getByText(key).closest('article') as HTMLElement

async function openGold() {
  render(<ReviewPage />)
  await screen.findByText(/no drafts wait/i)
  await userEvent.click(screen.getByRole('button', { name: /gold check/i }))
  await screen.findByText('stromnetz-berlin:2')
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

describe('Gold check hints (MKC-30.12)', () => {
  it('shows the second drafter’s values next to the contested fields', async () => {
    await openGold()
    const first = card('stromnetz-berlin:2')
    expect(within(first).getByText('4 fields differ from claude-haiku-5.5')).toBeInTheDocument()
    expect(within(first).getByText('claude-haiku-5.5 read: Haiku Titel')).toBeInTheDocument()
    expect(within(first).getByText('claude-haiku-5.5 read: Einspeisung')).toBeInTheDocument()
    expect(within(first).getByText('claude-haiku-5.5 read: S on Z1')).toBeInTheDocument()
    expect(within(first).getByText('claude-haiku-5.5 read: 9992000000026')).toBeInTheDocument()
    expect((within(first).getByLabelText(/^title$/i) as HTMLInputElement).value).toBe('Wonder Titel')
    expect((within(first).getByLabelText(/meter 1 purpose/i) as HTMLSelectElement).value).toBe('Zweirichtung')
    expect(within(card('stromnetz-berlin:5')).queryByText(/ read: /)).not.toBeInTheDocument()
    expect(within(card('stromnetz-berlin:5')).queryByText(/fields? differs? from/)).not.toBeInTheDocument()
  })

  it('saves the user’s values, never a hint', async () => {
    await openGold()
    const first = card('stromnetz-berlin:2')
    await userEvent.click(within(first).getByRole('button', { name: /save and verify/i }))
    const sent = vi.mocked(apiFetch).mock.calls.filter(([path]) => path === '/api/review/gold/stromnetz-berlin%3A2')
    expect(sent).toHaveLength(1)
    expect(JSON.parse(String(sent[0][1]?.body))).toEqual({ payload: payload('2', 'Wonder Titel') })
  })

  it('shows no hint in blind labelling', async () => {
    render(<ReviewPage />)
    await screen.findByText(/no drafts wait/i)
    await userEvent.click(screen.getByRole('button', { name: /blind labelling/i }))
    await screen.findByText('stromnetz-berlin:2')
    expect(screen.queryByText(/ read: /)).not.toBeInTheDocument()
    expect(screen.queryByText(/differ from/)).not.toBeInTheDocument()
  })
})
