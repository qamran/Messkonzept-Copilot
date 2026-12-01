import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { compareWithSecond } from '@/lib/compare'
import { toForm, toLabel } from '@/lib/messkonzept'
import { DRAFT, GOLD_ITEM } from '@/test/goldFixture'

import { ReviewPage } from './ReviewPage'

// MKC-30.19 (the user's report and ruling, 01.12.2026): long text keeps the user's line breaks.
// The form sends a textarea value as typed (only the whole value trimmed), a reload shows the
// line breaks, and a reading that differs only in line breaks or spaces shows no mark.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const TYPED =
  '*1) Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei:\n- Anlagenzusammenfassungen nach KWKG\n- Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen'

let stored: typeof DRAFT = DRAFT

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/review/gold') return Response.json([{ ...GOLD_ITEM, payload: stored, second_opinion: null }])
    if (path.startsWith('/api/review/gold/') && init?.method === 'POST') {
      stored = JSON.parse(String(init.body)).payload
      return Response.json({ ...GOLD_ITEM, payload: stored, verified_by: 'user_x', second_opinion: null })
    }
    return new Response(null, { status: 404 })
  })
}

beforeEach(() => {
  stored = DRAFT
  URL.createObjectURL = vi.fn(() => 'blob:region')
  URL.revokeObjectURL = vi.fn()
  serve()
})

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('line breaks in long text (MKC-30.19)', () => {
  it('saves a textarea value as typed, only the whole value trimmed', () => {
    const form = toForm({ ...DRAFT, footnotes: [] })
    form.footnotes = [`  ${TYPED}\n`]
    form.title = 'Erzeugungsanlage mit Speicher,\nÜberschusseinspeisung'
    const label = toLabel(form)
    expect(label.footnotes).toEqual([TYPED])
    expect(label.title).toBe('Erzeugungsanlage mit Speicher,\nÜberschusseinspeisung')
  })

  it('sends the line breaks with Save and verify and shows them after a reload', async () => {
    const view = render(<ReviewPage />)
    await screen.findByText(/no drafts wait/i)
    await userEvent.click(screen.getByRole('button', { name: /gold check/i }))
    const footnote = (await screen.findByLabelText(/^footnote 1$/i)) as HTMLTextAreaElement
    await userEvent.clear(footnote)
    await userEvent.type(footnote, TYPED.replaceAll('\n', '{Enter}'))
    await userEvent.click(within(screen.getByRole('article')).getByRole('button', { name: /save and verify/i }))
    await vi.waitFor(() => expect(stored.footnotes[0]).toBe(TYPED))
    view.unmount()
    render(<ReviewPage />)
    const reloaded = (await screen.findByLabelText(/^footnote 1$/i)) as HTMLTextAreaElement
    expect(reloaded.value).toBe(TYPED)
  }, 20_000) // typing a long footnote key by key is slow when the whole suite runs

  it('shows no mark where the readings differ only in line breaks', () => {
    const form = toForm({ ...DRAFT, footnotes: [TYPED], title: 'Speicher mit\nErzeugung' })
    const found = compareWithSecond(
      form,
      { ...DRAFT, footnotes: [TYPED.replaceAll('\n', ' ')], title: 'Speicher mit Erzeugung' },
      'claude-haiku-5.5',
    )
    expect(found.marks).toEqual({})
    expect(found.ghosts).toEqual({})
  })
})
