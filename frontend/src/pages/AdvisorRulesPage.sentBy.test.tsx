import { useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, openRule, serve } from './AdvisorRulesPage.fixtures'

// MKC-393 item 1, red tests (test agent; coordinator ruling 2, decision 138's name rule):
// "Sent to review by" on the rule review page never shows the raw Clerk id. It names the sender
// as "Verified by" does (MKC-311.2): the signed-in user's own id -> `fullName`, else the
// primary email, else "you"; another id -> "another admin" and the id's last 4 characters
// ("another admin (…r_77)"); no backend lookup.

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

function sentBy(id: string): RuleRow {
  return { ...FIRST, review_requested_by: id, review_requested_at: '2026-12-01T12:00:00Z' }
}

async function sentLine(row: RuleRow): Promise<string> {
  serve([row])
  render(<AdvisorRulesPage />)
  const region = await openRule(row)
  return within(region).getByText(/sent to review by/i).textContent ?? ''
}

beforeEach(() => signIn({ id: 'user_admin_1', fullName: 'Ada Admin' }))
afterEach(() => {
  vi.resetAllMocks()
  window.history.replaceState(null, '', '/')
})

describe('"Sent to review by" names the sender, never the Clerk id (MKC-393 item 1)', () => {
  it('names the signed-in sender by their full name', async () => {
    const text = await sentLine(sentBy('user_admin_1'))
    expect(text).toMatch(/^Sent to review by Ada Admin/)
    expect(text).not.toContain('user_admin_1')
  })

  it('falls back to the email for the signed-in sender without a name', async () => {
    signIn({ id: 'user_admin_1', email: 'ada@example.test' })
    expect(await sentLine(sentBy('user_admin_1'))).toMatch(/^Sent to review by ada@example\.test/)
  })

  it('says "you" for the signed-in sender without a name or email', async () => {
    signIn({ id: 'user_admin_1' })
    expect(await sentLine(sentBy('user_admin_1'))).toMatch(/^Sent to review by you\b/)
  })

  it('names another sender "another admin" with the id\'s last 4 characters only', async () => {
    const text = await sentLine(sentBy('user_other_77'))
    expect(text).toMatch(/^Sent to review by another admin \(…r_77\)/)
    expect(text).not.toContain('user_other_77')
  })

  it('shows no raw Clerk id anywhere on the open rule', async () => {
    serve([sentBy('user_other_77')])
    render(<AdvisorRulesPage />)
    const region = await openRule(FIRST)
    expect(region.textContent).not.toMatch(/user_\w+/)
    expect(screen.getByRole('region', { name: FIRST.title })).toBe(region)
    expect(document.body.textContent).not.toMatch(/user_\w+/)
  })
})
