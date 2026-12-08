import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { chooseOption, expectChosen } from '@/test/chooseOption'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { DERIVED, FIRST, MACHINE_A, SECOND, THIRD, openRule, serve } from './AdvisorRulesPage.fixtures'

// MKC-595.10 (canvas B): filter tabs over the "Rules to review" list, an `OptionGroup` named
// "Filter rules". "All" is chosen at first and shows the list as before (the rules that need
// review plus the ones verified in this session); "Needs review" and "Verified" narrow it.
// The tabs sit outside the open rule, so the open rule still holds no form control.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

const FILTER = 'Filter rules'

async function ruleList() {
  return within(await screen.findByRole('list', { name: /rules to review/i }))
}

function titles(list: ReturnType<typeof within>) {
  return list.queryAllByRole('listitem').map((item: HTMLElement) => within(item).getByRole('button').textContent ?? '')
}

describe('AdvisorRulesPage, filter tabs (MKC-595.10)', () => {
  it('starts on "All" and shows the rules to review as before', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const list = await ruleList()
    expectChosen(FILTER, 'All (3)')
    expect(titles(list)).toHaveLength(3)
    expect(screen.queryByText(DERIVED.title)).toBeNull()
    expect(list.queryByRole('button', { name: new RegExp(`^${MACHINE_A.title}`) })).toBeNull()
  })

  it('narrows the list to the rules that need review or to the verified ones', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    expect(await rule.findByText(/verified by/i)).toBeInTheDocument()

    await chooseOption(FILTER, 'Needs review (2)')
    const list = await ruleList()
    await waitFor(() => expect(titles(list)).toHaveLength(2))
    expect(titles(list).join(' ')).toContain(SECOND.title)
    expect(titles(list).join(' ')).toContain(THIRD.title)

    await chooseOption(FILTER, 'Verified (1)')
    await waitFor(() => expect(titles(list)).toHaveLength(1))
    expect(titles(list)[0]).toContain(FIRST.title)
    expect(list.getByRole('listitem')).toHaveTextContent(/verified/i)

    await chooseOption(FILTER, 'All (3)')
    await waitFor(() => expect(titles(list)).toHaveLength(3))
  })

  it('says so when a filter matches no rule', async () => {
    serve()
    render(<AdvisorRulesPage />)

    await ruleList()
    await chooseOption(FILTER, 'Verified (0)')
    expect(screen.getByText(/no rule is in this state/i)).toBeInTheDocument()
  })

  it('keeps the tabs outside the open rule', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const region = await openRule(FIRST)
    expect(within(region).queryAllByRole('radio')).toHaveLength(0)
    expect(screen.getByRole('group', { name: FILTER })).toBeInTheDocument()
  })

  it('shows no tabs when no rule needs review', async () => {
    serve([DERIVED, MACHINE_A])
    render(<AdvisorRulesPage />)

    expect(await screen.findByText(/no rows need review/i)).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: FILTER })).toBeNull()
  })
})
