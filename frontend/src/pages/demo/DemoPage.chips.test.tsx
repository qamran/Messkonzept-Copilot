import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { DemoPage } from './DemoPage'
import { CATALOGUE, COMPARISON, CONDITIONAL, MATCH } from './DemoPage.fixtures'

// MKC-595.12 (the user's browser check, item 1): when every example title starts with the same
// "<prefix>: " (e.g. "Synthetic house in Berlin: "), the chips drop it; the chosen example's
// heading keeps the full title. With one example, or no shared prefix, the chips show the titles.

vi.mock('@clerk/react', () => ({ getToken: vi.fn(async () => null) }))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const PREFIX = 'Synthetic house in Berlin: '
const fetchMock = vi.fn<typeof fetch>()

function serve(examples: unknown[]) {
  fetchMock.mockImplementation(async (input) => {
    const url = String(input)
    if (url.endsWith('/api/public/catalogue')) return Response.json(CATALOGUE)
    if (url.endsWith('/api/public/comparison')) return Response.json(COMPARISON)
    if (url.endsWith('/api/public/examples')) return Response.json({ examples })
    return new Response('{}', { status: 404 })
  })
}

beforeEach(() => vi.stubGlobal('fetch', fetchMock))
afterEach(() => {
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

async function chips() {
  render(
    <MemoryRouter initialEntries={['/demo']}>
      <DemoPage />
    </MemoryRouter>,
  )
  const region = await screen.findByRole('region', { name: /advisor examples/i })
  return { region, group: await within(region).findByRole('group', { name: /example site/i }) }
}

describe('DemoPage example chips (MKC-595.12)', () => {
  it('drops the shared title prefix from the chips and keeps the full title as the heading', async () => {
    serve([
      { ...MATCH, title: `${PREFIX}PV with its own generation meter` },
      { ...CONDITIONAL, title: `${PREFIX}PV, generation meter not yet known` },
    ])
    const { region, group } = await chips()

    expect(within(group).getAllByRole('button').map((b) => b.textContent)).toEqual([
      'PV with its own generation meter',
      'PV, generation meter not yet known',
    ])
    expect(within(region).getByRole('heading', { name: `${PREFIX}PV with its own generation meter` })).toBeInTheDocument()

    await userEvent.click(within(group).getByRole('button', { name: 'PV, generation meter not yet known' }))
    expect(within(region).getByRole('article', { name: `${PREFIX}PV, generation meter not yet known` })).toBeInTheDocument()
  })

  it('starts a shortened chip with a capital letter, the heading unchanged', async () => {
    serve([
      { ...MATCH, title: `${PREFIX}a heat pump under Paragraph 14a, Modul 2` },
      { ...CONDITIONAL, title: `${PREFIX}PV, generation meter not yet known` },
    ])
    const { region, group } = await chips()

    expect(within(group).getAllByRole('button').map((b) => b.textContent)).toEqual([
      'A heat pump under Paragraph 14a, Modul 2',
      'PV, generation meter not yet known',
    ])
    expect(
      within(region).getByRole('heading', { name: `${PREFIX}a heat pump under Paragraph 14a, Modul 2` }),
    ).toBeInTheDocument()
  })

  it('keeps the full titles when they share no "<prefix>: "', async () => {
    serve([
      { ...MATCH, title: 'Synthetic house in Berlin: PV' },
      { ...CONDITIONAL, title: 'Synthetic house in Dresden: PV' },
    ])
    const { group } = await chips()

    expect(within(group).getAllByRole('button').map((b) => b.textContent)).toEqual([
      'Synthetic house in Berlin: PV',
      'Synthetic house in Dresden: PV',
    ])
  })

  it('keeps the full title of a single example', async () => {
    serve([{ ...MATCH, title: `${PREFIX}PV` }])
    const { group } = await chips()

    expect(within(group).getByRole('button').textContent).toBe(`${PREFIX}PV`)
  })
})
