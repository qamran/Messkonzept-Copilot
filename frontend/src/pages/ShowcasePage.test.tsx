import { useAuth, useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { apiFetch } from '@/lib/api'
import { parseReport, type EvalReport } from '@/lib/evalReports'

// MKC-615 red tests (test agent): the sections of the showcase page at `/about`, rendered
// through App, signed out. Pinned names (regions are `<section>`s named by their heading):
// - "Feature map" region: a list named "Features" whose direct `<li>` children are the cards
//   (one per entry of `FEATURES` in `@/pages/showcase/content`). Each card has a heading (the
//   entry's `title`), exactly one status badge reading "Live", "Partial" or "Planned", its
//   `tag` (what it answers, e.g. "Case 5 step 3"), each of its `source` refs, and one link
//   "Try it" or "See it" (an arrow may follow). Beside the list, a group named "Feature
//   counts" reads "<n> Live", "<n> Partial", "<n> Planned" (zero counts shown too).
// - A region whose name matches /what it is/i.
// - A region matching /brief/i naming the Case 5 steps: define the workflow, the execution
//   loop, save (progress) and resume, control execution, record and evaluate (runs).
// - A region matching /course topics/i with one heading per topic (six).
// - A table named /criteria/i: one body row per criterion, in the brief's order, each with its
//   weight as "<n>%" and exactly one status cell reading "Done", "Partial" or "Planned".
// - A region matching /eval results/i built from `committedReports()` of `@/lib/evalReports`
//   (mocked here, so its numbers cannot be hard-coded); a weak score is shown as it is.
// - A region matching /tech stack/i with one heading per group.

const data = vi.hoisted(() => ({ reports: [] as unknown[] }))

vi.mock('@clerk/react', () => ({
  useAuth: vi.fn(),
  useUser: vi.fn(),
  getToken: vi.fn(async () => null),
  Show: ({ when, children }: { when: string; children: ReactNode }) => (when === 'signed-out' ? children : null),
  SignInButton: ({ children }: { children: ReactNode }) => children,
  UserButton: () => null,
  SignIn: () => <p>clerk sign-in</p>,
}))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
vi.mock('@/lib/evalReports', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/evalReports')>()),
  committedReports: () => data.reports,
}))

type UserState = ReturnType<typeof useUser>
type AuthState = ReturnType<typeof useAuth>
type Feature = { title: string; status: string; tag: string; source: string[] }

const contents = import.meta.glob('./showcase/content.ts')

async function criteriaNames(): Promise<{ name: string }[]> {
  const mod = (await contents['./showcase/content.ts']()) as Record<string, unknown>
  return mod.CRITERIA as { name: string }[]
}

async function features(): Promise<Feature[]> {
  const load = contents['./showcase/content.ts']
  expect(load, 'src/pages/showcase/content.ts exists').toBeDefined()
  const list = ((await load()) as Record<string, unknown>).FEATURES as Feature[]
  expect(list, '`FEATURES` is exported').toBeDefined()
  return list
}

/** A weak E1 score: no other number on the page should read like it. */
function e1Report(exactMatch: number): EvalReport {
  return parseReport('05122026100000-e1.json', {
    suite: 'e1',
    split: 'test',
    models: ['openrouter:vendor/model'],
    spend_eur: '0.5',
    set_sizes: { gold: 24 },
    metrics: { exact_match: exactMatch, count: 24 },
  })
}

beforeEach(() => {
  vi.mocked(useAuth).mockReturnValue({ isLoaded: true, isSignedIn: false } as unknown as AuthState)
  vi.mocked(useUser).mockReturnValue({ isLoaded: true, isSignedIn: false, user: null } as unknown as UserState)
  vi.mocked(apiFetch).mockImplementation(async () => Response.json([]))
  data.reports = [e1Report(0.0417)]
})

afterEach(() => vi.resetAllMocks())

// MKC-615 (the user, 09.12.2026): the feature map and the brief are two tabs; `?tab=brief` opens
// the brief. Tests that read the brief open it by URL.
async function renderPage(url = '/about') {
  render(
    <MemoryRouter initialEntries={[url]}>
      <App />
    </MemoryRouter>,
  )
  return screen.findByRole('heading', { level: 1 })
}

function region(name: RegExp): HTMLElement {
  return screen.getByRole('region', { name })
}

function cards(): HTMLElement[] {
  const list = within(region(/feature map/i)).getByRole('list', { name: 'Features' })
  return Array.from(list.children).filter((child): child is HTMLElement => child.tagName === 'LI')
}

const STATUS = /^(Live|Partial|Planned)$/

const TAB_NAMES = [
  "How it's built",
  'The brief',
  'Feature map',
  'Course topics',
  'Evaluation criteria',
  'Eval results',
  'Tech stack',
]
const SECTIONS: (RegExp | null)[] = [
  null,
  /brief/i,
  /feature map/i,
  /course topics/i,
  /evaluation criteria/i,
  /eval results/i,
  /tech stack/i,
]

describe('the showcase page (MKC-615)', () => {
  // The user (09.12.2026): every panel is one tab.
  it('has the sections as seven tabs, each showing its own section', async () => {
    await renderPage()
    const tabs = within(screen.getByRole('tablist')).getAllByRole('tab')
    expect(tabs.map((tab) => tab.textContent?.trim())).toEqual(TAB_NAMES)
    for (const [i, section] of SECTIONS.entries()) {
      await userEvent.click(tabs[i])
      expect(tabs[i]).toHaveAttribute('aria-selected', 'true')
      const panel = screen.getByRole('tabpanel')
      if (section != null) expect(panel).toContainElement(region(section))
    }
    await userEvent.click(tabs[TAB_NAMES.indexOf('Evaluation criteria')])
    expect(screen.getByRole('table', { name: /criteria/i })).toBeInTheDocument()
  })

  it('shows one card per feature, each with a heading, one status, its tag, its sources and a link', async () => {
    await renderPage('/about?tab=map')
    const entries = await features()
    const criteria = await criteriaNames()

    const shown = cards()
    expect(shown.length).toBeGreaterThan(0)
    expect(shown).toHaveLength(entries.length)
    for (const card of shown) {
      const heading = within(card).getByRole('heading')
      const entry = entries.find((f) => f.title === heading.textContent?.trim())
      expect(entry, `card "${heading.textContent}" is an entry of FEATURES`).toBeDefined()
      expect(within(card).getAllByText(STATUS)).toHaveLength(1)
      // A criterion tag shows the criterion's name (the user, 09.12.2026).
      const n = /^Criterion ([1-8])$/.exec(entry!.tag)?.[1]
      expect(card).toHaveTextContent(n == null ? entry!.tag : criteria[Number(n) - 1].name)
      for (const ref of entry!.source) expect(card).toHaveTextContent(ref)
      const links = within(card).getAllByRole('link', { name: /^(Try it|See it)/ })
      expect(links).toHaveLength(1)
    }
  })

  it('counts Live, Partial and Planned from the cards shown', async () => {
    await renderPage('/about?tab=map')

    const statuses = cards().map((card) => within(card).getByText(STATUS).textContent)
    const counts = within(region(/feature map/i)).getByRole('group', { name: 'Feature counts' })
    for (const status of ['Live', 'Partial', 'Planned']) {
      const match = new RegExp(`(\\d+)\\s*${status}`).exec(counts.textContent ?? '')
      expect(match, `the counters show "<n> ${status}"`).not.toBeNull()
      expect(Number(match![1])).toBe(statuses.filter((s) => s === status).length)
    }
  })

  it("names the five steps of Case 5's brief", async () => {
    await renderPage('/about?tab=brief')

    const brief = region(/brief/i)
    for (const step of [
      /define the workflow/i,
      /execution loop/i,
      /save (progress )?and resume/i,
      /control execution/i,
      /record and evaluate/i,
    ]) {
      expect(brief).toHaveTextContent(step)
    }
  })

  it('has a heading for each of the six course topics', async () => {
    await renderPage('/about?tab=topics')

    const topics = region(/course topics/i)
    for (const topic of [
      /^deployment$/i,
      /^ai evaluations$/i,
      /^llm observability$/i,
      /^ai safeguards$/i,
      /^agentic workflows$/i,
      /^agentic coding techniques$/i,
    ]) {
      expect(within(topics).getByRole('heading', { name: topic })).toBeInTheDocument()
    }
  })

  it('lists the eight criteria with their weights in order, each with one status', async () => {
    await renderPage('/about?tab=criteria')

    const table = screen.getByRole('table', { name: /criteria/i })
    const rows = Array.from(table.querySelectorAll('tbody tr')) as HTMLElement[]
    const weights = [20, 13, 7, 13, 13, 13, 13, 7]
    expect(rows).toHaveLength(weights.length)
    rows.forEach((row, i) => {
      expect(row).toHaveTextContent(new RegExp(`\\b${weights[i]}\\s?%`))
      expect(within(row).getAllByText(/^(Done|Partial|Planned)$/)).toHaveLength(1)
    })
  })

  it('shows the eval scores from the report data, a weak one as it is', async () => {
    await renderPage('/about?tab=results')
    expect(region(/eval results/i)).toHaveTextContent(/0\.04(2|17)|4\.17?\s?%/)
  })

  it('changes with the report data (not hard-coded)', async () => {
    data.reports = [e1Report(0.0583)]
    await renderPage('/about?tab=results')

    const results = region(/eval results/i)
    expect(results).toHaveTextContent(/0\.058(3)?|5\.83?\s?%/)
    expect(results).not.toHaveTextContent(/0\.04(2|17)|4\.17?\s?%/)
  })

  it('groups the tech stack', async () => {
    await renderPage('/about?tab=stack')

    const stack = region(/tech stack/i)
    for (const group of [/^backend$/i, /^models$/i, /^data$/i, /^frontend$/i, /^infra/i, /^coding workflow$/i]) {
      expect(within(stack).getByRole('heading', { name: group })).toBeInTheDocument()
    }
  })
})

// The user (09.12.2026): "Case 5" was on every card. The case is named once, under the title;
// a card's tag names its brief step by number and name ("Step 3 · Save and resume").
describe("ShowcasePage: What it is at the top, no case line", () => {
  // The user (09.12.2026): the "Example case 5" line goes; "What it is" moves up to the top, above
  // the tabs, and is no longer a tab. The case stays named in the brief tab's title.
  it('shows "What it is" above the tabs, with no "Example case 5" line', async () => {
    await renderPage()
    const what = region(/what it is/i)
    const tablist = screen.getByRole('tablist')
    expect(what.compareDocumentPosition(tablist) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(screen.getByRole('tabpanel')).not.toContainElement(what)
    expect(document.body).not.toHaveTextContent(/example case 5/i)
    expect(screen.queryByRole('tab', { name: 'What it is' })).not.toBeInTheDocument()
  })

  // The user (09.12.2026): "now everything has word brief". A step card's tag is the step's name
  // alone ("Save progress and resume"), without "Brief" or a step number.
  it('has no "Case 5" or "Brief step" on any card; step cards name their step only', async () => {
    await renderPage('/about?tab=map')
    for (const card of cards()) {
      expect(card).not.toHaveTextContent(/case 5/i)
      expect(card).not.toHaveTextContent(/brief step/i)
    }
    expect(cards().some((card) => within(card).queryByRole('link', { name: 'Save progress and resume' }))).toBe(true)
  })

  // The user (09.12.2026): the tag opens the brief tab at its step, with the brief's sentence as a
  // hint; the brief quotes that sentence.
  it("opens the brief tab at a step tag's step, with the brief's sentence as a hint", async () => {
    await renderPage('/about?tab=map')
    const tag = cards()
      .map((card) => within(card).queryByRole('link', { name: 'Save progress and resume' }))
      .find((link) => link != null) as HTMLElement
    expect(tag).toHaveAttribute('href', '/about?tab=brief#brief-step-3')
    expect(tag).toHaveAttribute('title', expect.stringMatching(/save completed steps, tool results, and pending work/i))

    await userEvent.click(tag)
    expect(screen.getByRole('tab', { name: 'The brief' })).toHaveAttribute('aria-selected', 'true')
    const target = region(/brief/i).querySelector('#brief-step-3') as HTMLElement
    expect(target, 'the brief has an element with id brief-step-3').not.toBeNull()
    expect(target).toHaveTextContent(/save completed steps, tool results, and pending work at checkpoints/i)
  })
})

// The user (09.12.2026): the feature map in one tab, the brief in a second.
// The user (09.12.2026): the page's panels are seven tabs, in this order; the first is an
// overview. Only the chosen tab's panel is rendered; `?tab=<key>` opens a tab.
describe('ShowcasePage: the sections are tabs', () => {
  it('opens on "How it\'s built", an overview with the counts and links to the tabs', async () => {
    await renderPage()
    const [first] = within(screen.getByRole('tablist')).getAllByRole('tab')
    expect(first).toHaveAttribute('aria-selected', 'true')
    const panel = screen.getByRole('tabpanel')
    expect(panel).toHaveTextContent(/\d+ Live/)
    expect(panel).toHaveTextContent(/\d+ Partial/)
    expect(within(panel).getByRole('link', { name: /feature map/i })).toHaveAttribute('href', '/about?tab=map')
    expect(screen.queryByRole('region', { name: /feature map/i })).not.toBeInTheDocument()
  })

  it('moves between the tabs with the arrow keys, Home and End', async () => {
    await renderPage()
    const tabs = within(screen.getByRole('tablist')).getAllByRole('tab')
    tabs[0].focus()
    await userEvent.keyboard('{ArrowRight}')
    expect(tabs[1]).toHaveFocus()
    expect(tabs[1]).toHaveAttribute('aria-selected', 'true')
    await userEvent.keyboard('{End}')
    expect(tabs[tabs.length - 1]).toHaveAttribute('aria-selected', 'true')
    await userEvent.keyboard('{ArrowRight}')
    expect(tabs[0]).toHaveAttribute('aria-selected', 'true')
  })

  it.each([
    ['brief', 'The brief'],
    ['map', 'Feature map'],
    ['topics', 'Course topics'],
    ['criteria', 'Evaluation criteria'],
    ['results', 'Eval results'],
    ['stack', 'Tech stack'],
  ])('opens ?tab=%s on "%s"', async (key, name) => {
    await renderPage(`/about?tab=${key}`)
    expect(screen.getByRole('tab', { name })).toHaveAttribute('aria-selected', 'true')
  })

  it('opens the overview for an unknown ?tab=', async () => {
    await renderPage('/about?tab=nonsense')
    expect(screen.getByRole('tab', { name: "How it's built" })).toHaveAttribute('aria-selected', 'true')
  })
})

describe('ShowcasePage: source codes are links with their titles', () => {
  it('links a card source code to its issue, with its title', async () => {
    await renderPage('/about?tab=map')
    const card = cards().find((c) => within(c).queryByRole('heading', { name: 'Extraction runs' })) as HTMLElement
    const code = within(card).getByRole('link', { name: 'MKC-21' })
    expect(code).toHaveAttribute('href', 'https://github.com/qamran/Messkonzept-Copilot/issues/21')
    expect(code).toHaveAttribute('title', 'MKC-21: Fetch and segment (Berlin)')
  })

  it('links a brief step decision to the decision log, with its title', async () => {
    await renderPage('/about?tab=brief')
    const step = region(/brief/i).querySelector('#brief-step-1') as HTMLElement
    const code = within(step).getByRole('link', { name: 'D93' })
    expect(code.getAttribute('href')).toMatch(/messkonzept-copilot-design\.md#18-decision-log$/)
    expect(code.getAttribute('title')).toMatch(/^Decision 93: /)
  })

  it('says once what MKC, D and ADR mean', async () => {
    await renderPage()
    const intro = screen.getByRole('tabpanel')
    expect(intro).toHaveTextContent(/MKC-<n> is a ticket/i)
    expect(intro).toHaveTextContent(/D<n> a decision/i)
    expect(intro).toHaveTextContent(/ADR/)
  })
})

// The user (09.12.2026): the big title above the tabs is not needed; the first tab already says
// "How it's built". It stays as the page's level-1 heading for screen readers only.
describe('ShowcasePage: no visible title above the tabs', () => {
  it("keeps the level-1 heading for screen readers only", async () => {
    const h1 = await renderPage()
    expect(h1).toHaveClass('sr-only')
  })
})

// The user (09.12.2026): "make what it is panel collapsable". Open by default; a button in its
// header hides and shows its content and says which it does.
describe('ShowcasePage: "What it is" collapses', () => {
  it('hides and shows its content from a button in its header', async () => {
    await renderPage()
    const what = region(/what it is/i)
    const toggle = within(what).getByRole('button', { name: /hide/i })
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(within(what).getByRole('list', { name: 'The workflow' })).toBeInTheDocument()

    await userEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(toggle).toHaveAccessibleName(/show/i)
    expect(within(what).queryByRole('list', { name: 'The workflow' })).not.toBeInTheDocument()
    expect(what).not.toHaveTextContent(/German grid operators/)

    await userEvent.click(toggle)
    expect(within(what).getByRole('list', { name: 'The workflow' })).toBeInTheDocument()
  })
})

// The user (09.12.2026): the feature map's intro line is not needed; hovering a Partial (or
// Planned) badge says what is built and what is missing.
describe('ShowcasePage: feature map badges explain Partial', () => {
  it('has no intro line above the cards', async () => {
    await renderPage('/about?tab=map')
    expect(region(/feature map/i)).not.toHaveTextContent(/built and running in the product/i)
  })

  it("shows a Partial card's gap on hover of its badge, and none on a Live badge", async () => {
    await renderPage('/about?tab=map')
    const card = (title: string) =>
      cards().find((c) => within(c).queryByRole('heading', { name: title })) as HTMLElement
    const partial = within(card('Read-only MCP server')).getByText(/^partial$/i).closest('[title]')
    expect(partial?.getAttribute('title')).toMatch(/missing: .*deployed/i)
    expect(within(card('Extraction runs')).getByText(/^live$/i).closest('[title]')).toBeNull()
  })
})

// The user (09.12.2026): "what are the criterion?". A criterion tag shows the criterion's name,
// says its number, weight and status on hover, and opens its row in the criteria tab.
describe('ShowcasePage: criterion tags', () => {
  it('names the criterion, with its number, weight and status on hover', async () => {
    await renderPage('/about?tab=map')
    expect(screen.queryByText(/^Criterion \d$/)).not.toBeInTheDocument()
    const card = cards().find((c) => within(c).queryByRole('heading', { name: 'CI eval gate' })) as HTMLElement
    const tag = within(card).getByRole('link', { name: 'Evals for core AI functionality' })
    expect(tag).toHaveAttribute('href', '/about?tab=criteria#criterion-6')
    expect(tag).toHaveAttribute('title', 'Criterion 6 · 13 % · Partial')
  })

  it("opens the criteria tab at the tag's row", async () => {
    await renderPage('/about?tab=map')
    const card = cards().find((c) => within(c).queryByRole('heading', { name: 'CI eval gate' })) as HTMLElement
    await userEvent.click(within(card).getByRole('link', { name: 'Evals for core AI functionality' }))
    expect(screen.getByRole('tab', { name: 'Evaluation criteria' })).toHaveAttribute('aria-selected', 'true')
    const row = document.getElementById('criterion-6') as HTMLElement
    expect(row).toHaveTextContent('Evals for core AI functionality')
  })
})
