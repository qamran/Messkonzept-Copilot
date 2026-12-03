import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, SECOND, expectHidden, openRule, serve, verifyPosts } from './AdvisorRulesPage.fixtures'

// MKC-307 mutation pass (test agent): the edit-form survivors. "Any" sends null for the
// feed-in and the battery inverter; the module select shows the drafted module; each toggle
// group writes its own field; the picker searches names case-insensitively, says when nothing
// matches and closes again; a chip shows its Bezeichnung.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

async function edit(row = FIRST) {
  if (row !== FIRST) {
    await userEvent.click(
      within(await screen.findByRole('list', { name: /rules to review/i })).getByRole('button', { name: new RegExp(`^${row.title}`) }),
    )
  }
  const rule = within(await openRule(row))
  await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
  return rule
}

async function sent(rule: ReturnType<typeof within>) {
  await userEvent.click(rule.getByRole('button', { name: /verify/i }))
  await waitFor(() => expect(verifyPosts()).toHaveLength(1))
  return JSON.parse(String(verifyPosts()[0][1]?.body))
}

describe('AdvisorRulesPage mutation pass, edit form (MKC-307)', () => {
  it('sends "Any" as null for the feed-in and the battery inverter', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = await edit()
    await userEvent.selectOptions(rule.getByLabelText('Feed-in'), '')
    await userEvent.selectOptions(rule.getByLabelText('Battery inverter'), '')
    const body = await sent(rule)
    expect(body.when.feed_in).toBeNull()
    expect(body.when.battery_inverter).toBeNull()
  })

  it('shows the drafted module and sends the controllable consumer', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = await edit(SECOND)
    expect(rule.getByLabelText('§14a module')).toHaveValue('2')
    await userEvent.selectOptions(rule.getByLabelText('Controllable consumer'), 'no')
    const body = await sent(rule)
    expect(body.when).toEqual({ ...SECOND.when, sve: false })
  })

  it('writes each toggle group to its own field', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = await edit()
    const group = (name: string) => within(rule.getByRole('group', { name }))
    await userEvent.click(group('Excluded meters').getByRole('checkbox', { name: /^Erzeugung/ }))
    await userEvent.click(group('Required components').getByRole('checkbox', { name: /^B\b/ }))
    const body = await sent(rule)
    expect(body.concept).toEqual({
      meter_purposes: ['Zweirichtung'],
      no_meter_purposes: ['Erzeugung'],
      components: ['G', 'B'],
      no_components: [],
    })
  })

  it('searches the picker by name in any case, says when nothing matches and closes again', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = await edit()
    expect(rule.getByText('Erzeugung ohne getrennt gemessene Erzeugung')).toBeInTheDocument()
    const add = rule.getByRole('button', { name: /add lbs code/i })
    await userEvent.click(add)
    const search = screen.getByLabelText(/^search/i)
    await userEvent.type(search, 'SPEICHER')
    expect(screen.getByRole('checkbox', { name: /^9992000000158/ })).toBeVisible()
    expectHidden(screen.queryByRole('checkbox', { name: /^9992000000133/, hidden: true }))

    await userEvent.clear(search)
    await userEvent.type(search, 'zzz')
    expect(screen.getByText(/no code matches/i)).toBeInTheDocument()

    await userEvent.click(add)
    expectHidden(screen.queryByLabelText(/^search/i))
  })
})
