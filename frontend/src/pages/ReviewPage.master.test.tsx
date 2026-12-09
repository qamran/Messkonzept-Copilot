import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { CurrentUser } from '@/lib/currentUser'
import { DRAFT, GOLD_ITEM, WONDER_FOOTNOTE } from '@/test/goldFixture'

import { ReviewPage } from './ReviewPage'

// MKC-30.17, the user's amendment (01.12.2026: "one extremely long page"): one item at a time.
// A sidebar list (key, short title, status; unverified first; a progress line), the selected
// item beside it, Previous/Next and j/k, the next unverified item after "Save and verify",
// the mode and key in the URL; long text in growing textareas; sections collapsible with a
// one-line summary, open where the second reading differs; "verified by you".

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const ME = 'user_3MavGFngQwErTy'
const second = (key: string, verified: string | null = null) => ({
  ...GOLD_ITEM,
  key,
  verified_by: verified,
  payload: { ...DRAFT, number: key.split(':')[1] },
  second_opinion: null,
})
const GOLD = [GOLD_ITEM, second('stromnetz-berlin:4.1'), second('stromnetz-berlin:1', ME)]

function serve(gold: unknown[] = GOLD) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/review/gold') return Response.json(gold)
    if (path === '/api/review/blind') {
      return Response.json([
        { key: 'stromnetz-berlin:3', split: 'dev', label: null, template: { ...DRAFT, number: '3' } },
        { key: 'stromnetz-berlin:5', split: 'dev', label: null, template: { ...DRAFT, number: '5' } },
      ])
    }
    if (path.startsWith('/api/review/blind/') && init?.method === 'POST') return Response.json({ ok: true })
    if (path.startsWith('/api/review/gold/')) {
      const key = decodeURIComponent(path.split('/').at(-1) ?? '')
      return Response.json({ ...GOLD_ITEM, key, verified_by: ME })
    }
    return new Response(null, { status: 404 })
  })
}

const nav = () => screen.getByRole('navigation', { name: /items/i })
const listed = () => [...nav().querySelectorAll('[data-key]')].map((n) => n.getAttribute('data-key'))
const shown = () => screen.getAllByRole('article').map((a) => within(a).getByRole('heading', { level: 2 }).textContent)

async function open(mode = /gold check/i, user = { id: ME, name: 'Qamran' }) {
  const view = render(
    <CurrentUser.Provider value={user}>
      <ReviewPage />
    </CurrentUser.Provider>,
  )
  await screen.findByText(/no drafts wait/i)
  await userEvent.click(screen.getByRole('button', { name: mode }))
  await screen.findAllByRole('article')
  return view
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

describe('Gold check, one item at a time (MKC-30.17)', () => {
  it('shows one item beside a list with status, unverified first, and the progress', async () => {
    await open()
    expect(shown()).toEqual(['stromnetz-berlin:1.1'])
    expect(listed()).toEqual(['stromnetz-berlin:1.1', 'stromnetz-berlin:4.1', 'stromnetz-berlin:1'])
    expect(within(nav()).getByText('1 of 3 verified')).toBeInTheDocument()
    const current = nav().querySelector('[data-key="stromnetz-berlin:1.1"]') as HTMLElement
    expect(current).toHaveAttribute('aria-current', 'true')
    expect(current).toHaveTextContent(/not verified/i)
    expect(nav().querySelector('[data-key="stromnetz-berlin:1"]')).toHaveTextContent(/verified/i)
  })

  it('moves with Previous and Next and with j and k, but not while typing', async () => {
    await open()
    await userEvent.click(screen.getByRole('button', { name: /^next/i }))
    expect(shown()).toEqual(['stromnetz-berlin:4.1'])
    await userEvent.keyboard('j')
    expect(shown()).toEqual(['stromnetz-berlin:1'])
    await userEvent.keyboard('k')
    await userEvent.click(screen.getByRole('button', { name: /^previous/i }))
    expect(shown()).toEqual(['stromnetz-berlin:1.1'])
    expect(screen.getByText(/press j or k/i)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText(/^title$/i), 'j')
    expect(shown()).toEqual(['stromnetz-berlin:1.1'])
  })

  it('keeps the mode and key in the URL and returns to them after a reload', async () => {
    const view = await open()
    await userEvent.click(nav().querySelector('[data-key="stromnetz-berlin:4.1"]') as HTMLElement)
    const params = new URLSearchParams(window.location.search)
    expect(params.get('mode')).toBe('gold')
    expect(params.get('key')).toBe('stromnetz-berlin:4.1')
    view.unmount()
    render(<ReviewPage />)
    await screen.findAllByRole('article')
    expect(shown()).toEqual(['stromnetz-berlin:4.1'])
  })

  it('goes to the next unverified item after Save and verify', async () => {
    await open()
    const card = screen.getByRole('article')
    await userEvent.click(within(card).getByRole('button', { name: /save and verify/i }))
    await vi.waitFor(() => expect(shown()).toEqual(['stromnetz-berlin:4.1']))
    expect(within(nav()).getByText('2 of 3 verified')).toBeInTheDocument()
  })

  it('keeps unsaved edits when the user moves away and back', async () => {
    await open()
    const title = screen.getByLabelText(/^title$/i)
    await userEvent.clear(title)
    await userEvent.type(title, 'Mein Titel')
    await userEvent.click(screen.getByRole('button', { name: /^next/i }))
    await userEvent.click(screen.getByRole('button', { name: /^previous/i }))
    expect((screen.getByLabelText(/^title$/i) as HTMLTextAreaElement).value).toBe('Mein Titel')
  })

  it('says "you" for the signed-in verifier', async () => {
    await open()
    await userEvent.click(nav().querySelector('[data-key="stromnetz-berlin:1"]') as HTMLElement)
    expect(within(screen.getByRole('article')).getByText(/verified by you/i)).toBeInTheDocument()
    expect(screen.queryByText(new RegExp(ME))).not.toBeInTheDocument()
  })

  it('shows long text in growing textareas, the whole value visible', async () => {
    await open()
    const footnote = screen.getByLabelText(/^footnote 1$/i)
    expect(footnote.tagName).toBe('TEXTAREA')
    expect((footnote as HTMLTextAreaElement).value).toBe(WONDER_FOOTNOTE)
    expect(footnote.className).toMatch(/field-sizing-content/)
    // MKC-595.6: B's 32 px control height and control edge
    expect(footnote.className).toMatch(/min-h-8/)
    expect(footnote.className).toMatch(/border-control/)
    for (const name of [/^title$/i, /^application 1$/i, /lbs 1 rationale/i]) {
      expect(screen.getByLabelText(name).tagName).toBe('TEXTAREA')
    }
  })

  it('opens the sections that differ and sums up the others in one line', async () => {
    serve([{ ...GOLD_ITEM, second_opinion: { ...GOLD_ITEM.second_opinion, payload: { ...DRAFT, title: 'Anders' } } }])
    await open()
    const card = screen.getByRole('article')
    const toggle = (name: string) => within(card).getByRole('button', { name: new RegExp(`^${name}`) })
    expect(toggle('Title')).toHaveAttribute('aria-expanded', 'true')
    expect(toggle('Components')).toHaveAttribute('aria-expanded', 'false')
    expect(within(card).getByText('S on Z1, G on Z2, B on Z2, WR on Z2')).toBeInTheDocument()
    expect(within(card).getByText('Z1 Zweirichtung, Z2 Erzeugung')).toBeInTheDocument()
    await userEvent.click(toggle('Components'))
    expect(toggle('Components')).toHaveAttribute('aria-expanded', 'true')
  })
})

describe('Blind labelling and the queue, one item at a time (MKC-30.17)', () => {
  it('shows one blind item and moves to the next after saving', async () => {
    await open(/blind labelling/i)
    expect(shown()).toEqual(['stromnetz-berlin:3'])
    expect(listed()).toEqual(['stromnetz-berlin:3', 'stromnetz-berlin:5'])
    const card = screen.getByRole('article')
    await userEvent.clear(within(card).getByLabelText(/^title$/i))
    await userEvent.type(within(card).getByLabelText(/^title$/i), 'Mein Titel')
    await userEvent.click(within(card).getByRole('button', { name: /save label/i }))
    await vi.waitFor(() => expect(shown()).toEqual(['stromnetz-berlin:5']))
    expect(within(nav()).getByText('1 of 2 labelled')).toBeInTheDocument()
  })
})
