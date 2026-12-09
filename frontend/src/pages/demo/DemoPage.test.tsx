import { getToken } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { B44 } from '@/pages/CataloguePage.fixtures'

import { DemoPage } from './DemoPage'
import { CATALOGUE, COMPARISON, CONDITIONAL, EXAMPLES, INFERRED_CODE, MATCH } from './DemoPage.fixtures'

// MKC-43 red test (test agent): the public demo page (feature 61, coordinator ruling 3).
// Pinned: `DemoPage` (no props) in `src/pages/demo/DemoPage.tsx` reads only the public routes
// (through the public helper: no token, never `apiFetch`) and shows
// - a level-1 heading naming the demo;
// - a region "How it works": exactly five list items, the pipeline steps in order (fetch,
//   extract, approval by a human, catalogue, advisor), in plain English;
// - the comparison table (named "LBS comparison", as on the catalogue page);
// - a region "Catalogue" listing every approved concept's title;
// - a region "Advisor examples" with one article per example, named by its title, showing each
//   shown or conditional concept as one list item with its title, "Messkonzept <number>", its
//   code and the code's "(stated)" or "(inferred)" (an inferred code never reads "(stated)"),
//   its citation's page as "page <page>", the explanation and the open questions;
// - MKC-595.11: the examples as chips (one toggle button per example, named by its title, the
//   first chosen); only the chosen example's article shows, its codes as `LbsCode`;
// - an alert, and no table, when a request fails.

vi.mock('@clerk/react', () => ({ getToken: vi.fn(async () => 'tok_signed_in') }))
vi.mock('@/lib/api', () => ({
  apiFetch: vi.fn(async () => {
    throw new Error('the demo page must not use apiFetch (it attaches the Clerk token)')
  }),
}))

const fetchMock = vi.fn<typeof fetch>()

function serve(status = 200) {
  fetchMock.mockImplementation(async (input) => {
    const url = String(input)
    if (status !== 200) return new Response('error', { status })
    if (url.endsWith('/api/public/catalogue')) return Response.json(CATALOGUE)
    if (url.endsWith('/api/public/comparison')) return Response.json(COMPARISON)
    if (url.endsWith('/api/public/examples')) return Response.json(EXAMPLES)
    return new Response('{}', { status: 404 })
  })
}

beforeEach(() => {
  serve()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

function renderPage() {
  return render(
    <MemoryRouter initialEntries={['/demo']}>
      <DemoPage />
    </MemoryRouter>,
  )
}

/** The one list item that shows a concept, found by its title (no explanation repeats it). */
function conceptItem(article: HTMLElement, title: string): HTMLElement {
  const items = within(article)
    .getAllByRole('listitem')
    .filter((li) => li.textContent?.includes(title))
  expect(items).toHaveLength(1)
  return items[0]
}

async function examples() {
  return screen.findByRole('region', { name: /advisor examples/i })
}

describe('DemoPage (MKC-43)', () => {
  it('names the demo', async () => {
    renderPage()
    expect(await screen.findByRole('heading', { level: 1, name: /demo/i })).toBeInTheDocument()
  })

  it('explains how it works, step by step', async () => {
    renderPage()
    const panel = await screen.findByRole('region', { name: /how it works/i })
    const steps = within(panel).getAllByRole('listitem')
    const order = [/fetch/i, /extract/i, /approv/i, /catalogue/i, /advisor/i]

    expect(steps).toHaveLength(order.length)
    order.forEach((step, i) => expect(steps[i].textContent).toMatch(step))
    expect(panel.textContent).toMatch(/human|person|reviewer/i)
  })

  it('shows the comparison and the catalogue', async () => {
    renderPage()
    const table = await screen.findByRole('table', { name: /lbs comparison/i })
    const b44 = new RegExp(`Messkonzept ${B44.number.replace('.', '\\.')}`)
    expect(within(table).getAllByText(b44).length).toBeGreaterThan(0)

    const catalogue = screen.getByRole('region', { name: /^catalogue/i })
    for (const operator of CATALOGUE.operators) {
      for (const concept of operator.concepts) {
        expect(within(catalogue).getAllByText(new RegExp(concept.title)).length).toBeGreaterThan(0)
      }
    }
    expect(within(table).getAllByText(/\(inferred\)/).length).toBeGreaterThan(0)
  })

  it('offers each example as a chip, the first one chosen (MKC-595.11)', async () => {
    renderPage()
    const region = await examples()

    const chips = within(region).getByRole('group', { name: /example site/i })
    const buttons = within(chips).getAllByRole('button')
    expect(buttons.map((b) => b.textContent)).toEqual([MATCH.title, CONDITIONAL.title])
    expect(within(chips).getByRole('button', { name: MATCH.title })).toHaveAttribute('aria-pressed', 'true')
    expect(within(chips).getByRole('button', { name: CONDITIONAL.title })).toHaveAttribute('aria-pressed', 'false')
    expect(within(region).getAllByRole('article')).toHaveLength(1)
  })

  it('shows each precomputed example with its concept, code marker and citation', async () => {
    const user = userEvent.setup()
    renderPage()
    const region = await examples()

    const match = within(region).getByRole('article', { name: MATCH.title })
    const [shown] = MATCH.recommendation.concepts
    const item = conceptItem(match, shown.title)
    expect(item.textContent).toMatch(/Messkonzept 3\b/)
    expect(item.textContent).toContain(INFERRED_CODE)
    expect(item.textContent).toMatch(/\(inferred\)/)
    expect(match.textContent).not.toMatch(/\(stated\)/)
    expect(within(match).getAllByText(/page 17\b/).length).toBeGreaterThan(0)
    expect(match.textContent).toContain(MATCH.recommendation.explanation)
    // MKC-595.11: the code is the shared `LbsCode`, still marked inferred.
    expect(item.querySelector('[data-slot="lbs-code"]')).toHaveAttribute('data-provenance', 'inferred')

    // MKC-595.11: the examples are chips; the second shows after its chip is chosen.
    await user.click(within(region).getByRole('button', { name: CONDITIONAL.title }))
    expect(within(region).queryByRole('article', { name: MATCH.title })).not.toBeInTheDocument()
    const conditional = within(region).getByRole('article', { name: CONDITIONAL.title })
    const [open] = CONDITIONAL.recommendation.conditional
    expect(conceptItem(conditional, open.title).textContent).toMatch(/Messkonzept 2\b/)
    expect(within(conditional).getAllByText(/page 21\b/).length).toBeGreaterThan(0)
    expect(conditional.textContent).toContain(CONDITIONAL.recommendation.questions[0].text)
  })

  it('reads only the public routes, with no token', async () => {
    renderPage()
    await examples()

    const urls = fetchMock.mock.calls.map(([url]) => String(url))
    expect(new Set(urls)).toEqual(
      new Set([
        'http://api.test/api/public/catalogue',
        'http://api.test/api/public/comparison',
        'http://api.test/api/public/examples',
      ]),
    )
    for (const [, init] of fetchMock.mock.calls) {
      expect(new Headers(init?.headers).has('Authorization')).toBe(false)
    }
    expect(apiFetch).not.toHaveBeenCalled()
    expect(getToken).not.toHaveBeenCalled()
  })

  it('shows an alert, and no table, when a request fails', async () => {
    serve(429)
    renderPage()

    expect((await screen.findAllByRole('alert')).length).toBeGreaterThan(0)
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})
