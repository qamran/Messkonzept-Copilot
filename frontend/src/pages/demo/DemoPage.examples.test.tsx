import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { DemoPage } from './DemoPage'
import { CATALOGUE, COMPARISON, EXAMPLES } from './DemoPage.fixtures'

// MKC-438 red test (test agent), item 5 (coordinator ruling 6): the page loads the examples
// separately from the catalogue and the comparison. A failed or slow examples route still
// shows the catalogue and the comparison; the region "Advisor examples" then holds a short
// message (an alert inside the region) and no example.

vi.mock('@clerk/react', () => ({ getToken: vi.fn(async () => 'tok_signed_in') }))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const fetchMock = vi.fn<typeof fetch>()

function serve(examples: () => Promise<Response>) {
  fetchMock.mockImplementation(async (input) => {
    const url = String(input)
    if (url.endsWith('/api/public/catalogue')) return Response.json(CATALOGUE)
    if (url.endsWith('/api/public/comparison')) return Response.json(COMPARISON)
    if (url.endsWith('/api/public/examples')) return examples()
    return new Response('{}', { status: 404 })
  })
}

beforeEach(() => vi.stubGlobal('fetch', fetchMock))

afterEach(() => {
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

function renderPage() {
  render(
    <MemoryRouter initialEntries={['/demo']}>
      <DemoPage />
    </MemoryRouter>,
  )
}

async function expectCatalogueAndComparison() {
  expect(await screen.findByRole('table', { name: /lbs comparison/i })).toBeInTheDocument()
  const catalogue = screen.getByRole('region', { name: /^catalogue/i })
  const [first] = CATALOGUE.operators[0].concepts
  expect(within(catalogue).getAllByText(new RegExp(first.title)).length).toBeGreaterThan(0)
}

describe('DemoPage examples apart from the catalogue (MKC-438)', () => {
  it('shows the catalogue and the comparison when the examples route fails', async () => {
    serve(async () => new Response('database down', { status: 500 }))
    renderPage()

    await expectCatalogueAndComparison()
    const region = screen.getByRole('region', { name: /advisor examples/i })
    expect(await within(region).findByRole('alert')).toBeInTheDocument()
    expect(within(region).queryAllByRole('article')).toHaveLength(0)
  })

  it('shows the catalogue and the comparison while the examples are still loading', async () => {
    serve(() => new Promise<Response>(() => {}))
    renderPage()

    await expectCatalogueAndComparison()
  })

  it('still shows the examples when every route answers', async () => {
    serve(async () => Response.json(EXAMPLES))
    renderPage()

    await expectCatalogueAndComparison()
    const region = await screen.findByRole('region', { name: /advisor examples/i })
    // MKC-595.11: the examples are chips, one per example; the chosen one's article shows.
    const chips = await within(region).findByRole('group', { name: /example site/i })
    expect(within(chips).getAllByRole('button')).toHaveLength(EXAMPLES.examples.length)
    expect(within(region).getAllByRole('article')).toHaveLength(1)
    expect(within(region).queryByRole('alert')).not.toBeInTheDocument()
  })
})
