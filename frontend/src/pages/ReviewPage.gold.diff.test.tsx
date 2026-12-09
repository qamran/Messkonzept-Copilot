import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-30.16 (the user's request, 01.12.2026, Berlin 1.1): inside a differing text field the
// Gold check marks the differing words: this draft's own tokens as `ins` ("only here"), the
// second opinion's missing tokens as `del` ("missing here"), shared words plain; whitespace is
// no difference; the diff follows the user's edits; Blind labelling shows none of it.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const WONDER =
  '*1) Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei: - Anlagenzusammenfassungen nach KWKG - Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen'
const HAIKU =
  'Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei Anlagenzusammenfassungen nach KWKG, Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen.'

function payload(title: string, footnotes: string[]) {
  return {
    operator: 'stromnetz-berlin',
    number: '1.1',
    title,
    applications: ['PV-Anlagen'],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
    components: [],
    formulas: [],
    lbs: [],
    footnotes,
    source: { document: 'a'.repeat(64), page: 5 },
  }
}

const GOLD = [
  {
    key: 'stromnetz-berlin:1.1',
    split: 'test',
    drafted_by: 'meta:muse-wonder-1.0',
    verified_by: null,
    payload: payload('Speicher  mit Erzeugung', [WONDER]),
    version: 'v1',
    second_opinion: {
      drafted_by: 'openrouter:anthropic/claude-haiku-5.5',
      differences: [],
      payload: payload('Speicher mit\nErzeugung', [HAIKU]),
    },
  },
]

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/review/gold') return Response.json(GOLD)
    if (path === '/api/review/blind') {
      return Response.json([{ key: 'stromnetz-berlin:1.1', split: 'test', label: payload('x', [WONDER]), template: null }])
    }
    return new Response(null, { status: 404 })
  })
}

const tokensOf = (diff: HTMLElement, tag: 'ins' | 'del') =>
  [...diff.querySelectorAll(tag)].map((node) => node.getAttribute('data-token'))

async function openGold() {
  render(<ReviewPage />)
  await screen.findByText(/no drafts wait/i)
  await userEvent.click(screen.getByRole('button', { name: /gold check/i }))
  await screen.findByText('stromnetz-berlin:1.1')
  return screen.getByText('stromnetz-berlin:1.1').closest('article') as HTMLElement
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

describe('Gold check word diff (MKC-30.16)', () => {
  it("shows the user's footnote example word by word, as one differing item", async () => {
    const first = await openGold()
    const field = within(first).getByLabelText(/^footnote 1$/i) as HTMLInputElement
    expect(field.value).toBe(WONDER)
    const item = field.closest('[data-diff]') as HTMLElement
    expect(item).toHaveAttribute('data-diff', 'differs')
    const diff = within(item).getByTestId('inline-diff')
    expect(tokensOf(diff, 'ins')).toEqual(['*1)', ':', '-', '-'])
    expect(tokensOf(diff, 'del')).toEqual([',', '.'])
    // MKC-595.6: a deletion stays struck through, in the destructive token; this draft's own
    // words are marked on the amber wash; tokens cover both themes, and no side stripe anywhere
    expect(diff.querySelector('del')?.className).toMatch(/line-through/)
    expect(diff.querySelector('del')?.className).toMatch(/text-destructive/)
    expect(diff.querySelector('ins')?.className).toMatch(/bg-wash/)
    expect(diff.querySelector('ins')?.className).not.toMatch(/line-through/)
    expect(document.body.querySelector('[class*="border-l-"]')).toBeNull()
    expect(within(diff).getAllByText(/^added:/i).length).toBe(4)
    expect(within(diff).getAllByText(/^removed:/i).length).toBe(2)
    expect(within(item).getByText('claude-haiku-5.5 read:')).toBeInTheDocument()
    expect(item.className).not.toMatch(/bg-|border-l/)
    expect(diff).toHaveTextContent(/Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei/)
    expect(within(first).queryByText(/also read:/)).not.toBeInTheDocument()
  })

  it('finds no difference in whitespace alone', async () => {
    const first = await openGold()
    expect(within(first).getByLabelText(/^title$/i).closest('[data-diff]')).toBeNull()
  })

  it('follows the user’s edits', async () => {
    const first = await openGold()
    const field = within(first).getByLabelText(/^footnote 1$/i)
    await userEvent.clear(field)
    await userEvent.type(field, HAIKU.replace('.', ''))
    const diff = within(field.closest('[data-diff]') as HTMLElement).getByTestId('inline-diff')
    expect(tokensOf(diff, 'ins')).toEqual([])
    expect(tokensOf(diff, 'del')).toEqual(['.'])
    await userEvent.type(field, '.')
    expect(field.closest('[data-diff]')).toBeNull()
  })

  it('shows nothing of it in blind labelling', async () => {
    render(<ReviewPage />)
    await screen.findByText(/no drafts wait/i)
    await userEvent.click(screen.getByRole('button', { name: /blind labelling/i }))
    await screen.findByText('stromnetz-berlin:1.1')
    expect(screen.queryByTestId('inline-diff')).not.toBeInTheDocument()
    expect(document.querySelector('[data-diff]')).toBeNull()
  })
})
