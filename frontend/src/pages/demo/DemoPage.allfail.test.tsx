import { render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { DemoPage } from './DemoPage'
import { CATALOGUE, COMPARISON } from './DemoPage.fixtures'

// MKC-485 red test (test agent), item 5 (coordinator ruling 6): when every public route fails,
// the examples alert must not say that the catalogue and the comparison "still show"; they
// don't. The replacement wording is the development agent's choice. Also pinned (MKC-438's
// behaviour): two alerts then, the page's and one inside the "Advisor examples" region. The two
// fetches settle apart, so the test waits for both alerts first.

vi.mock('@clerk/react', () => ({ getToken: vi.fn(async () => 'tok_signed_in') }))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const fetchMock = vi.fn<typeof fetch>()

function serve(ok: { catalogue: boolean; examples: boolean }) {
  fetchMock.mockImplementation(async (input) => {
    const url = String(input)
    const down = () => new Response('database down', { status: 500 })
    if (url.endsWith('/api/public/catalogue')) return ok.catalogue ? Response.json(CATALOGUE) : down()
    if (url.endsWith('/api/public/comparison')) return ok.catalogue ? Response.json(COMPARISON) : down()
    if (url.endsWith('/api/public/examples')) return ok.examples ? Response.json({ examples: [] }) : down()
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

describe('DemoPage examples alert when every route fails (MKC-485)', () => {
  it('does not say the catalogue and the comparison still show', async () => {
    serve({ catalogue: false, examples: false })
    renderPage()

    await waitFor(() => expect(screen.getAllByRole('alert')).toHaveLength(2))
    const region = screen.getByRole('region', { name: /advisor examples/i })
    expect(within(region).getByRole('alert')).toBeInTheDocument()
    expect(screen.queryByText(/still show/i)).not.toBeInTheDocument()
    expect(screen.queryByRole('table', { name: /lbs comparison/i })).not.toBeInTheDocument()
  })

  it('still names the examples failure when only the examples route fails', async () => {
    // Guard: the MKC-438 behaviour stays; the catalogue and the comparison show.
    serve({ catalogue: true, examples: false })
    renderPage()

    expect(await screen.findByRole('table', { name: /lbs comparison/i })).toBeInTheDocument()
    const region = screen.getByRole('region', { name: /advisor examples/i })
    expect(await within(region).findByRole('alert')).toBeInTheDocument()
  })
})
