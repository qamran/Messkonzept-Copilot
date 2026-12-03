import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, openRule, serve } from './AdvisorRulesPage.fixtures'

// MKC-307 (review note on PR #308): a toggle's `aria-controls` names only an element that is
// rendered; while closed the toggle has no `aria-controls`.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

async function expectControlsOnlyWhenOpen(toggle: HTMLElement) {
  expect(toggle).toHaveAttribute('aria-expanded', 'false')
  expect(toggle).not.toHaveAttribute('aria-controls')
  await userEvent.click(toggle)
  expect(toggle).toHaveAttribute('aria-expanded', 'true')
  const id = toggle.getAttribute('aria-controls')
  expect(id).toBeTruthy()
  expect(document.getElementById(id!)).not.toBeNull()
}

describe('AdvisorRulesPage, toggles (MKC-307)', () => {
  it('"Checked by two models" controls the rows only while they are shown', async () => {
    serve()
    render(<AdvisorRulesPage />)

    await expectControlsOnlyWhenOpen(await screen.findByRole('button', { name: /checked by two models/i }))
  })

  it('"Add LBS code" controls the picker only while it is shown', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
    await expectControlsOnlyWhenOpen(rule.getByRole('button', { name: /add lbs code/i }))
  })
})
