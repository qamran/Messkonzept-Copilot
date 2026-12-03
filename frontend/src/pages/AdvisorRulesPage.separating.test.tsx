import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { conditionSentence, type RuleBody, type RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, openRule, serve, verifyPosts } from './AdvisorRulesPage.fixtures'

// MKC-317: the rule table's two new conditions (backend `RuleWhen.several_plants` and
// `RuleWhen.delimitation`, booleans). In the frontend `RuleWhen` both are optional
// (`several_plants?: boolean | null`, `delimitation?: boolean | null`), so the older
// fixtures need not change.
//
// Pinned:
// - `conditionSentence` writes them after "generation metered", in form order:
//   "several generation plants: yes|no", then "delimitation measurement: yes|no".
// - The review form keeps them: "Verify" (and "Edit", then "Verify") sends them as they are;
//   the form has selects "Several generation plants" and "Delimitation measurement" (yes /
//   no / any, as "Generation metered").

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

const WHEN = { ...FIRST.when, generation_metered: true, several_plants: true, delimitation: false }
const ROW: RuleRow = { ...FIRST, when: WHEN }

describe('conditionSentence (MKC-317)', () => {
  it('writes the new conditions after the generation meter', () => {
    const rule = { when: WHEN, lbs: ['9992000000167'] } as unknown as Pick<RuleBody, 'when' | 'lbs'>

    expect(conditionSentence(rule)).toBe(
      'Feed-in: full; generation metered: yes; several generation plants: yes; delimitation measurement: no; battery inverter: its own; LBS 9992000000167',
    )
  })
})

describe('AdvisorRulesPage keeps the new conditions (MKC-317)', () => {
  it('sends them as they are when the rule is verified', async () => {
    serve([ROW])
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(ROW))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))

    await waitFor(() => expect(verifyPosts()).toHaveLength(1))
    const body = JSON.parse(String(verifyPosts()[0][1]?.body)) as { when: Record<string, unknown> }
    expect(body.when).toMatchObject({ several_plants: true, delimitation: false })
  })

  it('shows them in the form and sends a changed one', async () => {
    serve([ROW])
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(ROW))
    await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
    expect(rule.getByLabelText('Several generation plants')).toHaveValue('yes')
    expect(rule.getByLabelText('Delimitation measurement')).toHaveValue('no')

    await userEvent.selectOptions(rule.getByLabelText('Delimitation measurement'), 'yes')
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))

    await waitFor(() => expect(verifyPosts()).toHaveLength(1))
    const body = JSON.parse(String(verifyPosts()[0][1]?.body)) as { when: Record<string, unknown> }
    expect(body.when).toMatchObject({ several_plants: true, delimitation: true })
  })
})

it('keeps the page quiet about rows without the new conditions', async () => {
  // A pin: an MKC-37 row (no new keys) reads as before.
  serve([FIRST])
  render(<AdvisorRulesPage />)

  const rule = await openRule(FIRST)
  expect(rule.textContent).not.toMatch(/several generation plants|delimitation measurement/i)
  expect(screen.queryByText(/undefined/)).not.toBeInTheDocument()
})
