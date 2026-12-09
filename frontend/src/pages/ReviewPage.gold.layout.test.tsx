import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { GOLD_ITEM } from '@/test/goldFixture'

import { ReviewPage } from './ReviewPage'

// MKC-30.17 (the user's verdict on the live page, 01.12.2026): a readable Gold check card. The
// drawing beside the form and in view, one grid per section with its column headings once, a
// short rule line with a disclosure, ghost lines without strike-through.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/review/gold') return Response.json([GOLD_ITEM])
    if (path.endsWith('/region')) return new Response(new Blob([new Uint8Array([137, 80, 78, 71])], { type: 'image/png' }))
    return new Response(null, { status: 404 })
  })
}

async function openGold() {
  render(<ReviewPage />)
  await screen.findByText(/no drafts wait/i)
  await userEvent.click(screen.getByRole('button', { name: /gold check/i }))
  await screen.findByText('stromnetz-berlin:1.1')
  return screen.getByText('stromnetz-berlin:1.1').closest('article') as HTMLElement
}

const section = (card: HTMLElement, name: string) =>
  within(card).getByRole('heading', { name }).closest('section') as HTMLElement

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => 'blob:region')
  URL.revokeObjectURL = vi.fn()
  serve()
})

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('Gold check card layout (MKC-30.17)', () => {
  // MKC-595.6 (canvas B): the source page and the fields share the width equally; the drawing
  // sits on the calm reading surface and stays in view.
  it('puts the drawing beside the form, sticky, from 1024 px', async () => {
    const card = await openGold()
    expect(card.className).toMatch(/lg:grid-cols-\[minmax\(0,1fr\)_minmax\(0,1fr\)\]/)
    const drawing = within(card).getByTestId('drawing-column')
    expect(drawing.className).toMatch(/lg:sticky/)
    expect(drawing.className).toMatch(/lg:top-/)
    expect(drawing.querySelector('[class*="bg-read"]')).not.toBeNull()
  })

  it('opens the drawing full size and closes it again', async () => {
    const card = await openGold()
    await userEvent.click(await within(card).findByRole('button', { name: /open the drawing full size/i }))
    const dialog = screen.getByRole('dialog', { name: /drawing/i })
    expect(within(dialog).getByRole('img')).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('lays out each section as one grid with its column headings once', async () => {
    const card = await openGold()
    const components = section(card, 'Components')
    expect(within(components).getAllByText('Kind', { exact: true })).toHaveLength(1)
    expect(within(components).getAllByText('Attached to', { exact: true })).toHaveLength(1)
    const rows = components.querySelectorAll('[data-row="components"]')
    expect(rows).toHaveLength(4)
    const grids = new Set([...rows].map((row) => row.className))
    expect(grids.size).toBe(1)
    expect([...grids][0]).toMatch(/grid-cols-/)
    const remove = within(components).getByRole('button', { name: 'Remove component 4' })
    // an icon button: its only text is the screen-reader name
    expect(remove.querySelector('svg')).not.toBeNull()
    expect(remove.querySelector('.sr-only')).toHaveTextContent('Remove component 4')
    const meters = section(card, 'Meters')
    for (const heading of ['Label', 'Purpose', 'Upstream']) {
      expect(within(meters).getAllByText(heading, { exact: true })).toHaveLength(1)
    }
  })

  it('shows the "not in" note under its row, not beside it', async () => {
    const card = await openGold()
    const row = within(card).getByLabelText(/component 1 kind/i).closest('[data-row]') as HTMLElement
    const note = within(card).getAllByText("not in claude-haiku-5.5's reading")[0]
    expect(row.contains(note)).toBe(false)
    expect(row.nextElementSibling?.contains(note)).toBe(true)
  })

  it('gives each rule one short line and the full text in a disclosure', async () => {
    const card = await openGold()
    for (const name of ['Applications', 'Components', 'Footnotes']) {
      const box = section(card, name)
      const details = box.querySelector('details') as HTMLDetailsElement
      expect(details).not.toBeNull()
      expect(within(details).getByText('Rule', { selector: 'summary' })).toBeInTheDocument()
      expect(details.open).toBe(false)
    }
  })

  // MKC-595.6: red is the theme's destructive token now (both themes).
  it('shows ghost lines in red, without strike-through or tint', async () => {
    const card = await openGold()
    const value = within(card).getByText('meter S Abgrenzung (Einspeisung), upstream Z1')
    expect(value.closest('del')).toBeNull()
    expect(value.className).not.toMatch(/line-through|bg-/)
    expect(value.className).toMatch(/text-destructive/)
    const line = value.closest('[data-diff="missing"]') as HTMLElement
    expect(line.className).not.toMatch(/bg-red|line-through/)
    expect(within(line).getByRole('button', { name: /add/i })).toBeInTheDocument()
  })
})
