import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, MACHINE_A, MACHINE_B, SECOND, THIRD, expectHidden, openRule, serve, verifyPosts } from './AdvisorRulesPage.fixtures'

// MKC-307 mutation pass (test agent): the page survivors. Previous and next move through the
// rules; a verify closes the form, clears an old error and frees the buttons after a failure;
// "Cancel" drops the edits; the needs sentence shows; the list marks the open rule; the
// machine section is absent without rows, closes again and opens a sent row; switching rules
// leaves edit mode.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

const listButton = (title: string) =>
  within(screen.getByRole('list', { name: /rules to review/i })).getByRole('button', { name: new RegExp(`^${title}`) })

describe('AdvisorRulesPage mutation pass, page (MKC-307)', () => {
  it('moves through the rules with "Previous rule" and "Next rule"', async () => {
    serve()
    render(<AdvisorRulesPage />)

    await openRule(FIRST)
    expect(screen.getByRole('button', { name: 'Previous rule' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Next rule' }))
    await openRule(SECOND)
    await userEvent.click(screen.getByRole('button', { name: 'Previous rule' }))
    await openRule(FIRST)
    await userEvent.click(screen.getByRole('button', { name: 'Next rule' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Next rule' }))
    await openRule(THIRD)
    expect(screen.getByRole('button', { name: 'Next rule' })).toBeDisabled()
  })

  it('closes the form after a verify from edit mode', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
    await userEvent.click(rule.getByRole('button', { name: /verify/i }))

    expect(await rule.findByText(/verified by Ada Admin/i)).toBeInTheDocument()
    expect(rule.queryByLabelText('Title')).toBeNull()
  })

  it('frees the buttons after a failed verify and clears the error on a retry', async () => {
    serve()
    const ok = vi.mocked(apiFetch).getMockImplementation()!
    let first = true
    vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
      if (init?.method === 'POST' && first) {
        first = false
        return new Response('', { status: 500 })
      }
      return ok(path, init)
    })
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    expect(await rule.findByRole('alert')).toHaveTextContent(/500/)
    expect(rule.getByRole('button', { name: 'Verify' })).toBeEnabled()

    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    expect(await rule.findByText(/verified by Ada Admin/i)).toBeInTheDocument()
    expect(rule.queryByRole('alert')).toBeNull()
  })

  it('drops the edits on "Cancel"', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
    await userEvent.type(rule.getByLabelText('Title'), ' changed')
    await userEvent.click(rule.getByRole('button', { name: 'Cancel' }))
    expect(rule.queryByLabelText('Title')).toBeNull()

    await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
    expect(rule.getByLabelText('Title')).toHaveValue(FIRST.title)
  })

  it('shows the needs sentence and marks the open rule in the list', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    expect(rule.getByText(/meters: Zweirichtung; components: G/i)).toBeInTheDocument()
    expect(listButton(FIRST.title)).toHaveAttribute('aria-current', 'true')
    expect(listButton(SECOND.title)).not.toHaveAttribute('aria-current')
  })

  it('leaves edit mode when another rule opens', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
    await userEvent.click(listButton(SECOND.title))

    const second = within(await openRule(SECOND))
    expect(second.queryByLabelText('Title')).toBeNull()
    expect(second.getByRole('button', { name: 'Edit' })).toBeInTheDocument()
  })

  it('has no machine section without machine-verified rows', async () => {
    serve([FIRST])
    render(<AdvisorRulesPage />)

    await openRule(FIRST)
    expect(screen.queryByRole('button', { name: /checked by two models/i })).toBeNull()
  })

  it('closes the machine section again and opens a sent row', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const toggle = await screen.findByRole('button', { name: /checked by two models/i })
    await userEvent.click(toggle)
    await userEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expectHidden(screen.queryByRole('button', { name: `Send to review: ${MACHINE_B.title}`, hidden: true }))

    await userEvent.click(toggle)
    await userEvent.click(screen.getByRole('button', { name: `Send to review: ${MACHINE_A.title}` }))
    expect(await openRule(MACHINE_A)).toBeInTheDocument()
    expect(verifyPosts()).toHaveLength(0)
  })
})
