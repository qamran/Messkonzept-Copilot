import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ToastProvider } from '@/components/ui/toast-provider'
import { apiFetch } from '@/lib/api'

import { ModelsPage } from './ModelsPage'
import { TABS_VIEW } from './ModelsPage.tabs.fixtures'

// MKC-612.1 red tests (test agent), issue #613. Pinned interface:
// - the region "Spend" stays above the tabs, on every tab;
// - one `tablist` with three `tab`s in this order, each name starting with its label and
//   holding its count: "Roles" (roles: 4), "Prompts" (prompts: 5), "Judges and E6" (judges +
//   E6 candidates: 2 + 1 = 3);
// - only the selected tab's `tabpanel` is rendered; the selected tab has
//   `aria-selected="true"` and `aria-controls` = the panel's id, the panel's
//   `aria-labelledby` = the tab's id; the other tabs have `aria-selected="false"`; roving tabindex (selected 0,
//   others -1);
// - ArrowRight / ArrowLeft move focus and selection to the next / previous tab, wrapping;
//   Home and End go to the first and last tab;
// - the tab is read from and written to the URL as `?tab=roles|prompts|judges`. Defaults:
//   no `tab` or an unknown value opens Roles. Not pinned: whether the default tab is written
//   to the URL, push or replace.
// - Roles tab: the table "Roles"; Judges and E6 tab: the regions "Eval judges" and
//   "E6 candidates"; Prompts tab: the prompt list and the selected prompt (ModelsPage.prompts).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

/** Shows the router's query string, so a test can read what the page wrote to the URL. */
function Probe() {
  return <span data-testid="search" hidden>{useLocation().search}</span>
}

const search = () => screen.getByTestId('search').textContent ?? ''

const param = (name: string) => new URLSearchParams(search()).get(name)

async function showAt(url = '/admin/models') {
  vi.mocked(apiFetch).mockImplementation(async (path: string) =>
    path === '/api/admin/models' ? Response.json(TABS_VIEW) : Response.json({ detail: 'unexpected' }, { status: 500 }),
  )
  render(
    <MemoryRouter initialEntries={[url]}>
      <ToastProvider>
        <ModelsPage />
        <Probe />
      </ToastProvider>
    </MemoryRouter>,
  )
  await screen.findByRole('region', { name: 'Spend' })
  return screen.findByRole('tablist')
}

const tab = (name: string) => screen.getByRole('tab', { name: new RegExp(`^${name}\\b`) })

function expectSelected(name: string) {
  for (const t of screen.getAllByRole('tab')) {
    const selected = t === tab(name)
    expect(t, `${t.textContent} selected`).toHaveAttribute('aria-selected', String(selected))
    expect(t).toHaveAttribute('tabindex', selected ? '0' : '-1')
  }
  const panel = screen.getByRole('tabpanel')
  expect(tab(name)).toHaveAttribute('aria-controls', panel.id)
  expect(tab(name).id).not.toBe('')
  expect(panel).toHaveAttribute('aria-labelledby', tab(name).id)
  return panel
}

afterEach(() => vi.resetAllMocks())

describe('ModelsPage tabs (MKC-612.1)', () => {
  it('shows Spend above three tabs with their counts', async () => {
    const list = await showAt()

    const tabs = within(list).getAllByRole('tab')
    expect(tabs).toHaveLength(3)
    expect(tabs[0]).toHaveAccessibleName(/^Roles\b/)
    expect(tabs[0]).toHaveTextContent(/\b4\b/)
    expect(tabs[1]).toHaveAccessibleName(/^Prompts\b/)
    expect(tabs[1]).toHaveTextContent(/\b5\b/)
    expect(tabs[2]).toHaveAccessibleName(/^Judges and E6\b/)
    expect(tabs[2]).toHaveTextContent(/\b3\b/)
    const spend = screen.getByRole('region', { name: 'Spend' })
    expect(spend.compareDocumentPosition(list) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('opens on Roles and renders only its panel', async () => {
    await showAt()

    const panel = expectSelected('Roles')
    expect(within(panel).getByRole('table', { name: 'Roles' })).toBeInTheDocument()
    expect(screen.getAllByRole('tabpanel')).toHaveLength(1)
    expect(screen.queryByRole('region', { name: 'Eval judges' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'E6 candidates' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: /ask_why/ })).not.toBeInTheDocument()
  })

  it('switches to Judges and E6 on a click and writes ?tab=judges', async () => {
    await showAt()
    await userEvent.setup().click(tab('Judges and E6'))

    const panel = expectSelected('Judges and E6')
    expect(within(panel).getByRole('region', { name: 'Eval judges' })).toBeInTheDocument()
    expect(within(panel).getByRole('region', { name: 'E6 candidates' })).toBeInTheDocument()
    expect(screen.queryByRole('table', { name: 'Roles' })).not.toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Spend' })).toBeInTheDocument()
    await waitFor(() => expect(param('tab')).toBe('judges'))
  })

  it('switches to Prompts on a click and writes ?tab=prompts', async () => {
    await showAt()
    await userEvent.setup().click(tab('Prompts'))

    expectSelected('Prompts')
    expect(screen.queryByRole('table', { name: 'Roles' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Eval judges' })).not.toBeInTheDocument()
    await waitFor(() => expect(param('tab')).toBe('prompts'))
  })

  it.each([
    ['judges', 'Judges and E6'],
    ['prompts', 'Prompts'],
    ['roles', 'Roles'],
    ['nonsense', 'Roles'],
  ])('restores ?tab=%s on reload as %s', async (value, name) => {
    await showAt(`/admin/models?tab=${value}`)
    expectSelected(name)
  })
})

describe('ModelsPage tabs: keyboard (MKC-612.1, ARIA tabs pattern)', () => {
  it('moves focus and selection with the arrow keys, wrapping, and Home and End', async () => {
    await showAt()
    const user = userEvent.setup()
    tab('Roles').focus()

    await user.keyboard('{ArrowRight}')
    expect(tab('Prompts')).toHaveFocus()
    expectSelected('Prompts')
    await waitFor(() => expect(param('tab')).toBe('prompts'))

    await user.keyboard('{ArrowRight}')
    expect(tab('Judges and E6')).toHaveFocus()
    expectSelected('Judges and E6')

    await user.keyboard('{ArrowRight}')
    expect(tab('Roles')).toHaveFocus()
    expectSelected('Roles')

    await user.keyboard('{ArrowLeft}')
    expect(tab('Judges and E6')).toHaveFocus()
    expectSelected('Judges and E6')

    await user.keyboard('{Home}')
    expect(tab('Roles')).toHaveFocus()
    expectSelected('Roles')

    await user.keyboard('{End}')
    expect(tab('Judges and E6')).toHaveFocus()
    expectSelected('Judges and E6')
  })

  it('reaches the selected tab with one Tab press (roving tabindex)', async () => {
    await showAt('/admin/models?tab=prompts')
    await userEvent.setup().tab()
    expect(tab('Prompts')).toHaveFocus()
  })
})
