import { render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, openRule, serve } from './AdvisorRulesPage.fixtures'

// MKC-595.12 (the user's browser check, items 17 and 19): the rules to review are listed by the
// concept number their title starts with, as numbers (1, 1.2, 2.2, 11, 11.1; as text 11.1 came
// first), and the first of that order opens. "Verified by ... at" reads local "dd.MM.yyyy HH:mm";
// the `<time>` keeps the ISO value.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => {
  vi.resetAllMocks()
  window.history.replaceState(null, '', '/')
})

const TITLES = ['11.1 Elf eins', '11 Elf', '1.2 Eins zwei', '1 Eins', '2.2 Zwei zwei']

function rows(): RuleRow[] {
  return TITLES.map((title, i) => ({ ...FIRST, id: `rule-${i}`, title }))
}

describe('AdvisorRulesPage order and time (MKC-595.12)', () => {
  it('lists the rules by concept number and opens the first of them', async () => {
    serve(rows())
    render(<AdvisorRulesPage />)

    const list = within(await screen.findByRole('list', { name: /rules to review/i }))
    const titles = list.getAllByRole('listitem').map((item) => within(item).getByRole('button').textContent ?? '')
    expect(titles.map((t) => t.split(' ')[0])).toEqual(['1', '1.2', '2.2', '11', '11.1'])
    expect(await screen.findByRole('region', { name: '1 Eins' })).toBeInTheDocument()
  })

  it('writes the verification time as local dd.MM.yyyy HH:mm', async () => {
    const at = new Date(2026, 11, 8, 17, 49).toISOString()
    const verified: RuleRow = { ...FIRST, status: 'human_verified', verified_by: 'user_admin_1', verified_at: at }
    window.history.replaceState(null, '', `/?rule=${verified.id}`)
    serve([verified])
    render(<AdvisorRulesPage />)

    const region = await openRule(verified)
    const time = region.querySelector('time')
    expect(time).toHaveAttribute('dateTime', at)
    expect(time).toHaveTextContent('08.12.2026 17:49')
  })
})
