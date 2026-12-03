import { render, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'

import { conditionSentence, type RuleBody, type RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, openRule, serve, verifyPosts } from './AdvisorRulesPage.fixtures'

// MKC-317 mutation pass (test agent): each new select of the rules form writes its own
// condition. A mutant where "Several generation plants" wrote the delimitation survived.
// The sentence puts the new conditions before the battery, in form order (a mutant that
// moved them after the battery survived: the pinned row had no battery condition).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

const ROW: RuleRow = {
  ...FIRST,
  when: { ...FIRST.when, generation_metered: true, several_plants: true, delimitation: true },
}

it('writes the plant count from its own select and leaves the delimitation', async () => {
  serve([ROW])
  render(<AdvisorRulesPage />)

  const rule = within(await openRule(ROW))
  await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
  await userEvent.selectOptions(rule.getByLabelText('Several generation plants'), 'no')
  await userEvent.click(rule.getByRole('button', { name: 'Verify' }))

  await waitFor(() => expect(verifyPosts()).toHaveLength(1))
  const body = JSON.parse(String(verifyPosts()[0][1]?.body)) as { when: Record<string, unknown> }
  expect(body.when).toMatchObject({ several_plants: false, delimitation: true })
})

it('writes the new conditions before the battery', () => {
  const rule = {
    when: { ...FIRST.when, generation_metered: true, several_plants: false, battery: true },
    lbs: [],
  } as unknown as Pick<RuleBody, 'when' | 'lbs'>

  expect(conditionSentence(rule)).toMatch(/generation metered: yes; several generation plants: no; battery: yes/i)
})
