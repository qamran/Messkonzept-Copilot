import { getToken } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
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
// - a region "How it works": an ordered list of the pipeline steps in order (fetch, extract,
//   human approval, catalogue, advisor), in plain English;
// - the comparison table (named "LBS comparison", as on the catalogue page);
// - a region "Catalogue" listing every approved concept's title;
// - a region "Advisor examples" with one article per example, named by its title, showing each
//   shown or conditional concept as "Messkonzept <number>", its code with "(stated)" or
//   "(inferred)" (an inferred code never reads "(stated)"), its citation's page as
//   "page <page>", the explanation and the open questions;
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
    const steps = within(within(panel).getByRole('list')).getAllByRole('listitem')
    const order = [/fetch/i, /extract/i, /approv/i, /catalogue/i, /advisor/i]
    const positions = order.map((step) => steps.findIndex((item) => step.test(item.textContent ?? '')))

    expect(positions.every((p) => p >= 0)).toBe(true)
    expect([...positions].sort((a, b) => a - b)).toEqual(positions)
    expect(within(panel).getByText(/human|person|reviewer/i)).toBeInTheDocument()
  })

  it('shows the comparison and the catalogue', async () => {
    renderPage()
    const table = await screen.findByRole('table', { name: /lbs comparison/i })
    expect(within(table).getByText(new RegExp(`Messkonzept ${B44.number.replace('.', '\\.')}`))).toBeInTheDocument()

    const catalogue = screen.getByRole('region', { name: /^catalogue/i })
    for (const operator of CATALOGUE.operators) {
      for (const concept of operator.concepts) {
        expect(within(catalogue).getAllByText(new RegExp(concept.title)).length).toBeGreaterThan(0)
      }
    }
    expect(within(table).getAllByText(/\(inferred\)/).length).toBeGreaterThan(0)
  })

  it('shows each precomputed example with its concept, code marker and citation', async () => {
    renderPage()
    const region = await examples()

    const match = within(region).getByRole('article', { name: MATCH.title })
    expect(within(match).getByText(/Messkonzept 3\b/)).toBeInTheDocument()
    expect(within(match).getByText(/page 17\b/)).toBeInTheDocument()
    expect(within(match).getByText(MATCH.recommendation.explanation)).toBeInTheDocument()
    const codes = within(match).getAllByText(new RegExp(INFERRED_CODE))
    for (const code of codes) {
      expect(code.textContent).toMatch(/\(inferred\)/)
      expect(code.textContent).not.toMatch(/\(stated\)/)
    }
    expect(match.textContent).not.toMatch(/\(stated\)/)

    const conditional = within(region).getByRole('article', { name: CONDITIONAL.title })
    expect(within(conditional).getByText(/Messkonzept 2\b/)).toBeInTheDocument()
    expect(within(conditional).getByText(/page 21\b/)).toBeInTheDocument()
    expect(within(conditional).getByText(CONDITIONAL.recommendation.questions[0].text)).toBeInTheDocument()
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

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})
