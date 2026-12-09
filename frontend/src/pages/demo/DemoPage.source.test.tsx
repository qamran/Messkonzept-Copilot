import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { DemoPage } from './DemoPage'
import { CATALOGUE, COMPARISON, MATCH } from './DemoPage.fixtures'

// MKC-595 (the coordinator, 08.12.2026), red tests: the public demo's citations link the
// operator's PDF when the example carries `source_url` ("Open the operator's PDF, page N",
// `<source_url>#page=N`, new tab). The demo is public, so it never offers the stored copy
// (that route needs a signed-in user and the demo never uses `apiFetch`), and never shows the
// bare document hash.

vi.mock('@clerk/react', () => ({ getToken: vi.fn(async () => null) }))
vi.mock('@/lib/api', () => ({
  apiFetch: vi.fn(async () => {
    throw new Error('the demo page must not use apiFetch (it attaches the Clerk token)')
  }),
}))

const OPERATOR_URL = 'https://www.stromnetz.berlin/files/synthetic.pdf'
const fetchMock = vi.fn<typeof fetch>()

function example(sourceUrl: string | null) {
  const copy = structuredClone(MATCH)
  copy.recommendation.citations = copy.recommendation.citations.map((c) => ({ ...c, source_url: sourceUrl }))
  return copy
}

function serve(sourceUrl: string | null) {
  fetchMock.mockImplementation(async (input) => {
    const url = String(input)
    if (url.endsWith('/api/public/catalogue')) return Response.json(CATALOGUE)
    if (url.endsWith('/api/public/comparison')) return Response.json(COMPARISON)
    if (url.endsWith('/api/public/examples')) return Response.json({ examples: [example(sourceUrl)] })
    return new Response('{}', { status: 404 })
  })
}

async function article(): Promise<HTMLElement> {
  render(
    <MemoryRouter initialEntries={['/demo']}>
      <DemoPage />
    </MemoryRouter>,
  )
  const region = await screen.findByRole('region', { name: /advisor examples/i })
  return within(region).findByRole('article', { name: MATCH.title })
}

beforeEach(() => vi.stubGlobal('fetch', fetchMock))

afterEach(() => {
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('DemoPage citations link the source document (MKC-595)', () => {
  it("links the operator's PDF at the cited page", async () => {
    serve(OPERATOR_URL)
    const shown = await article()
    const [citation] = MATCH.recommendation.citations

    const link = within(shown).getByRole('link', { name: `Open the operator's PDF, page ${citation.page}` })
    expect(link).toHaveAttribute('href', `${OPERATOR_URL}#page=${citation.page}`)
    expect(link).toHaveAttribute('target', '_blank')
    expect(link.getAttribute('rel')?.split(' ').sort()).toEqual(['noopener', 'noreferrer'])
    expect(shown.textContent).not.toContain(citation.document.slice(0, 12))
  })

  it('offers no stored copy on the public page', async () => {
    serve(null)
    const shown = await article()

    expect(within(shown).getByText(`page ${MATCH.recommendation.citations[0].page}`)).toBeInTheDocument() // anchor
    expect(within(shown).queryByRole('link', { name: /pdf/i })).not.toBeInTheDocument()
    expect(within(shown).queryByRole('button', { name: /stored pdf/i })).not.toBeInTheDocument()
  })
})
