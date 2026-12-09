import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { publicFetch } from '@/lib/publicApi'

import { DemoPage } from './DemoPage'
import { CATALOGUE, COMPARISON, CONDITIONAL, MATCH, STATED_CODE } from './DemoPage.fixtures'

// MKC-43 (development agent): what the red tests leave open. A site nothing fits, no examples
// at all, the conditional concept's own marker and condition, and a path that leaves the
// public prefix after URL parsing.

vi.mock('@clerk/react', () => ({ getToken: vi.fn(async () => 'tok_signed_in') }))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const NONE = {
  ...MATCH,
  id: 'nothing-fits',
  title: 'Synthetic house nothing fits',
  recommendation: {
    ...MATCH.recommendation,
    status: 'none',
    concepts: [],
    citations: [],
    explanation: 'Synthetic explanation: no approved concept fits this site.',
    questions: [{ kind: 'no_match', text: 'Synthetic question: ask the operator.', record_keys: [], field: null, answers: [] }],
  },
}

const fetchMock = vi.fn<typeof fetch>()

function serve(examples: unknown[]) {
  fetchMock.mockImplementation(async (input) => {
    const url = String(input)
    if (url.endsWith('/api/public/catalogue')) return Response.json(CATALOGUE)
    if (url.endsWith('/api/public/comparison')) return Response.json(COMPARISON)
    return Response.json({ examples })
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
  return screen.findByRole('region', { name: /advisor examples/i })
}

describe('DemoPage gaps (MKC-43)', () => {
  it('shows a site nothing fits with its explanation and question, and no concept', async () => {
    serve([NONE])
    const region = await renderPage()

    const article = within(region).getByRole('article', { name: NONE.title })
    expect(article.textContent).toContain('No approved concept fits')
    expect(article.textContent).toContain(NONE.recommendation.explanation)
    expect(article.textContent).toContain('Synthetic question: ask the operator.')
    expect(within(article).queryAllByRole('listitem')).toHaveLength(0)
    expect(article.textContent).not.toMatch(/\((stated|inferred)\)/)
  })

  it('says so when there is no example, and still shows the catalogue', async () => {
    serve([])
    const region = await renderPage()

    expect(within(region).queryAllByRole('article')).toHaveLength(0)
    expect(region.textContent).toContain('No examples yet.')
    expect(within(region).queryAllByRole('button')).toHaveLength(0)
    expect(screen.getByRole('table', { name: /lbs comparison/i })).toBeInTheDocument()
  })

  it('shows a conditional concept with its own marker and what it depends on', async () => {
    serve([CONDITIONAL])
    const region = await renderPage()

    // MKC-595.11: a single example is one chip, chosen at once.
    expect(within(region).getByRole('button', { name: CONDITIONAL.title })).toHaveAttribute('aria-pressed', 'true')
    const article = within(region).getByRole('article', { name: CONDITIONAL.title })
    const [item] = within(article).getAllByRole('listitem')
    expect(item.textContent).toContain(STATED_CODE)
    expect(item.textContent).toMatch(/\(stated\)/)
    expect(item.textContent).toContain('pv.generation_metered = no')
    expect(article.textContent).toContain('Depends on an open answer')
  })
})

describe('publicFetch gaps (MKC-43)', () => {
  it.each(['/api/public/../catalogue', '/api/public/%2e%2e/me', '/api/public/\\x', '/api/public/a\nb'])(
    'refuses %j, which leaves the public prefix or carries an unsafe character',
    async (path) => {
      await expect(publicFetch(path)).rejects.toThrow()
      expect(fetchMock).not.toHaveBeenCalled()
    },
  )

  it('sends no cookies', async () => {
    serve([])
    await publicFetch('/api/public/examples')

    expect(fetchMock.mock.calls[0][1]).toEqual({ credentials: 'omit' })
  })
})
