import { useUser } from '@clerk/react'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, MACHINE_A, ROWS, SECOND, THIRD, openRule, serve, verifyPosts } from './AdvisorRulesPage.fixtures'

// MKC-311 gap tests (test agent, mutation pass): the URL keeps only the open rule and only a
// verified rule named in it; history is replaced, not extended; the name chain and the id suffix
// are exact; the buttons are disabled while a request is in flight, also in edit mode.

vi.mock('@clerk/react', () => ({ useUser: vi.fn(), getToken: vi.fn(async () => null) }))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type UserState = ReturnType<typeof useUser>

function signIn(user: { id: string; fullName?: string | null; email?: string | null }) {
  vi.mocked(useUser).mockReturnValue({
    isLoaded: true,
    isSignedIn: true,
    user: {
      id: user.id,
      fullName: user.fullName ?? null,
      primaryEmailAddress: user.email ? { emailAddress: user.email } : null,
      publicMetadata: { role: 'admin' },
    },
  } as unknown as UserState)
}

const HV: RuleRow = {
  ...FIRST,
  id: 'already-verified',
  title: 'Already verified rule',
  status: 'human_verified',
  verified_by: 'user_other_77',
  verified_at: '2026-12-01T09:00:00Z',
}

beforeEach(() => signIn({ id: 'user_admin_1', fullName: 'Ada Admin' }))
afterEach(() => {
  vi.resetAllMocks()
  window.history.replaceState(null, '', '/')
})

const list = () => within(screen.getByRole('list', { name: /rules to review/i }))

describe('AdvisorRulesPage, the open rule in the URL (MKC-311 gaps)', () => {
  it('replaces the history entry on every move instead of adding one', async () => {
    serve()
    render(<AdvisorRulesPage />)
    await openRule(FIRST)
    const before = window.history.length
    await userEvent.click(screen.getByRole('button', { name: 'Next rule' }))
    await openRule(SECOND)
    await userEvent.click(screen.getByRole('button', { name: 'Next rule' }))
    await openRule(THIRD)
    expect(window.location.search).toBe(`?rule=${THIRD.id}`)
    expect(window.history.length).toBe(before)
  })

  it('opens the rule named in the URL at mount, also when it is not the first', async () => {
    window.history.replaceState(null, '', `/?rule=${THIRD.id}`)
    serve()
    render(<AdvisorRulesPage />)
    expect(await openRule(THIRD)).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: FIRST.title })).toBeNull()
  })

  it('lists a verified rule only when the URL names it', async () => {
    serve([...ROWS, HV])
    render(<AdvisorRulesPage />)
    await openRule(FIRST)
    expect(list().queryByText(HV.title)).toBeNull()
  })

  it('shows a verified rule named in the URL as verified', async () => {
    window.history.replaceState(null, '', `/?rule=${HV.id}`)
    serve([...ROWS, HV])
    render(<AdvisorRulesPage />)
    expect(await within(await openRule(HV)).findByText(/verified by/i)).toBeInTheDocument()
  })

  it('does not list a machine-verified rule that the URL names', async () => {
    window.history.replaceState(null, '', `/?rule=${MACHINE_A.id}`)
    serve()
    render(<AdvisorRulesPage />)
    await openRule(FIRST)
    expect(list().queryByText(MACHINE_A.title)).toBeNull()
  })
})

describe('AdvisorRulesPage, "Verified by" text (MKC-311 gaps)', () => {
  async function textOf(rows: RuleRow[]) {
    window.history.replaceState(null, '', `/?rule=${HV.id}`)
    serve(rows)
    render(<AdvisorRulesPage />)
    return (await within(await openRule(HV)).findByText(/verified by/i)).textContent ?? ''
  }

  it('prefers the full name over the email for the own id', async () => {
    signIn({ id: 'user_other_77', fullName: 'Ada Admin', email: 'ada@example.org' })
    const text = await textOf([...ROWS, HV])
    expect(text).toMatch(/^Verified by Ada Admin at /)
    expect(text).not.toContain('ada@example.org')
  })

  it('shows the last 4 characters of another id, exactly', async () => {
    const text = await textOf([...ROWS, HV])
    expect(text).toMatch(/^Verified by another admin \(…r_77\) at /)
    expect(text).not.toContain('user_other_77')
  })

  it('says only "another admin" when the stored id is missing', async () => {
    const text = await textOf([...ROWS, { ...HV, verified_by: null }])
    expect(text).toMatch(/^Verified by another admin at /)
  })

  it('offers "Verify" again for a verified row without a time', async () => {
    window.history.replaceState(null, '', `/?rule=${HV.id}`)
    serve([...ROWS, { ...HV, verified_at: null }])
    render(<AdvisorRulesPage />)
    const rule = within(await openRule(HV))
    expect(rule.queryByText(/verified by/i)).toBeNull()
    expect(rule.getByRole('button', { name: 'Verify' })).toBeInTheDocument()
  })
})

describe('AdvisorRulesPage, buttons while a request is in flight (MKC-311 gaps)', () => {
  function hold() {
    serve()
    const ok = vi.mocked(apiFetch).getMockImplementation()!
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => (release = resolve))
    vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
      if (init?.method === 'POST' && /^\/api\/advisor\/rules\/[^/]+$/.test(path)) await gate
      return ok(path, init)
    })
    return release
  }

  it('disables "Edit" while a verify is in flight', async () => {
    const release = hold()
    render(<AdvisorRulesPage />)
    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    await waitFor(() => expect(rule.getByRole('button', { name: 'Edit' })).toBeDisabled())
    release()
    await rule.findByText(/verified by/i)
  })

  it('disables "Verify" and "Cancel" while a verify from the form is in flight', async () => {
    const release = hold()
    render(<AdvisorRulesPage />)
    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    await waitFor(() => expect(rule.getByRole('button', { name: 'Verify' })).toBeDisabled())
    expect(rule.getByRole('button', { name: 'Cancel' })).toBeDisabled()
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    expect(verifyPosts()).toHaveLength(1)
    release()
    await rule.findByText(/verified by/i)
  })
})
