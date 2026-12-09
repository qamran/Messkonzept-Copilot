import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

// MKC-617 (the user, 09.12.2026): "add hints explaining each view on the review page". The open
// view's hint is a line under its heading; each view button says on hover what its view is for.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const HINTS = {
  queue: /drafts from extraction runs.*approve.*catalogue/i,
  blind: /without the model's draft.*answer key/i,
  gold: /second model drafted.*check and correct/i,
  records: /already in the catalogue.*revise/i,
}

async function renderPage() {
  const { ReviewPage } = await import('./ReviewPage')
  render(<ReviewPage />)
  await screen.findByRole('heading', { level: 1, name: 'Review queue' })
}

beforeEach(() => {
  window.history.replaceState(null, '', '/review')
  vi.mocked(apiFetch).mockImplementation(async (path: string) =>
    path.startsWith('/api/review/') ? Response.json([]) : new Response(null, { status: 404 }),
  )
})

afterEach(() => vi.resetAllMocks())

describe('ReviewPage: each view explains itself (MKC-617)', () => {
  it('says under the heading what the review queue is for', async () => {
    await renderPage()
    const heading = screen.getByRole('heading', { level: 1 })
    expect(heading.parentElement).toHaveTextContent(HINTS.queue)
  })

  it('gives each view button its view’s hint on hover', async () => {
    await renderPage()
    expect(screen.getByRole('button', { name: 'Blind labelling' }).getAttribute('title')).toMatch(HINTS.blind)
    expect(screen.getByRole('button', { name: 'Gold check' }).getAttribute('title')).toMatch(HINTS.gold)
    expect(screen.getByRole('button', { name: 'Catalogue records' }).getAttribute('title')).toMatch(HINTS.records)
  })

  it.each([
    ['Blind labelling', HINTS.blind],
    ['Gold check', HINTS.gold],
    ['Catalogue records', HINTS.records],
  ])('shows the hint of %s when it is open', async (name, hint) => {
    await renderPage()
    await userEvent.click(screen.getByRole('button', { name }))
    const heading = await screen.findByRole('heading', { level: 1, name })
    expect(heading.parentElement).toHaveTextContent(hint)
    expect(screen.getByRole('button', { name: 'Back to the drafts' }).getAttribute('title')).toMatch(HINTS.queue)
  })
})
