import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ComponentType } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

// MKC-394 item 1 (coordinator ruling 4): a legal-reasons passage shows its short `excerpt`,
// with the full Absatz (`quote`) behind a "Show all" toggle.
//
// Pinned, inside the "Legal reasons" region:
// - A passage whose `excerpt` differs from its `quote`: its blockquote shows the excerpt, not
//   the full quote, and a button named "Show all" with `aria-expanded="false"`. Clicking it
//   shows the full quote and sets `aria-expanded="true"` (its label may change, e.g. to
//   "Show less"); clicking again shows the excerpt. Each passage toggles on its own.
// - A passage with no `excerpt` (an older backend) or an excerpt equal to its quote shows the
//   quote and no "Show all" button.
// Whether "ask why" answer passages get the same toggle is left to the development agent.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

type Props = { recommendation: unknown }

const modules = import.meta.glob('./WhyPanel.tsx')

async function show(recommendation: unknown) {
  const load = modules['./WhyPanel.tsx']
  expect(load, 'src/components/advisor/WhyPanel.tsx exists').toBeDefined()
  const module = (await load()) as Record<string, unknown>
  const WhyPanel = module.WhyPanel as ComponentType<Props>
  render(<WhyPanel recommendation={recommendation} />)
}

const FULL_1 =
  '§ 14a Steuerbare Verbrauchseinrichtungen\n(2) Betreiber schließen Vereinbarungen. ' +
  'Für eine Wärmepumpe nach Modul 2 gilt ein reduziertes Netzentgelt. Die Messung erfolgt getrennt.'
const EXCERPT_1 = 'Für eine Wärmepumpe nach Modul 2 gilt ein reduziertes Netzentgelt.'
const FULL_2 = '§ 9 Messung bei Stromspeichern\n(1) Ein Stromspeicher wird getrennt gemessen. Die Daten gehen an den Netzbetreiber.'
const EXCERPT_2 = '(1) Ein Stromspeicher wird getrennt gemessen.'

const PASSAGE = {
  chunk_id: 11,
  source_id: 'enwg-14a',
  title: 'EnWG § 14a',
  url: 'https://www.gesetze-im-internet.de/enwg_2005/__14a.html',
  source_ref: '§ 14a Abs. 2',
  quote: FULL_1,
  excerpt: EXCERPT_1,
  guard: 'clean',
}
const SECOND = {
  ...PASSAGE,
  chunk_id: 12,
  source_id: 'msbg',
  title: 'MsbG § 9',
  source_ref: '§ 9 Abs. 1',
  quote: FULL_2,
  excerpt: EXCERPT_2,
}

function rec(passages: unknown[]) {
  return {
    operator_id: 'musterstadt-netz',
    status: 'match',
    concepts: [],
    explanation: 'Messkonzept 3 fits.',
    citations: [],
    questions: [],
    conditional: [],
    legal_reasons: { status: 'found', passages },
  }
}

function region() {
  return screen.getByRole('region', { name: /legal reasons/i })
}

function quotes(): string[] {
  return Array.from(region().querySelectorAll('blockquote')).map((q) => q.textContent ?? '')
}

function toggles() {
  return within(region()).queryAllByRole('button', { name: /show (all|less)/i })
}

describe('WhyPanel legal reasons: excerpt and "Show all" (MKC-394)', () => {
  it('shows the excerpt, not the full Absatz, with a collapsed "Show all"', async () => {
    await show(rec([PASSAGE]))

    expect(quotes()).toEqual([EXCERPT_1])
    expect(region()).not.toHaveTextContent('Die Messung erfolgt getrennt.')
    const button = within(region()).getByRole('button', { name: /show all/i })
    expect(button).toHaveAttribute('aria-expanded', 'false')
  })

  it('"Show all" shows the full Absatz, and a second click the excerpt again', async () => {
    await show(rec([PASSAGE]))

    await userEvent.click(within(region()).getByRole('button', { name: /show all/i }))
    expect(quotes()[0].replace(/\s+/g, ' ')).toBe(FULL_1.replace(/\s+/g, ' '))
    const [button] = toggles()
    expect(button).toHaveAttribute('aria-expanded', 'true')

    await userEvent.click(button)
    expect(quotes()).toEqual([EXCERPT_1])
  })

  it('toggles each passage on its own', async () => {
    await show(rec([PASSAGE, SECOND]))
    expect(toggles()).toHaveLength(2)

    await userEvent.click(toggles()[1])

    expect(quotes()[0]).toBe(EXCERPT_1)
    expect(quotes()[1].replace(/\s+/g, ' ')).toBe(FULL_2.replace(/\s+/g, ' '))
  })

  it('an excerpt equal to the quote shows the quote and no toggle', async () => {
    const short = { ...PASSAGE, quote: EXCERPT_1, excerpt: EXCERPT_1 }
    await show(rec([short]))

    expect(quotes()).toEqual([EXCERPT_1])
    expect(toggles()).toHaveLength(0)
  })

  it('a passage from an older backend (no excerpt) shows the full quote and no toggle', async () => {
    const old: Record<string, unknown> = { ...PASSAGE }
    delete old.excerpt
    await show(rec([old]))

    expect(quotes()[0].replace(/\s+/g, ' ')).toBe(FULL_1.replace(/\s+/g, ' '))
    expect(toggles()).toHaveLength(0)
  })
})
