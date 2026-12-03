import { useUser } from '@clerk/react'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, SECOND, openRule, serve, verifyPosts } from './AdvisorRulesPage.fixtures'

// MKC-311 red tests (test agent): a double click on "Verify" must verify one rule, not two.
//
// Pinned for the development agent (names and texts):
// - Buttons: "Verify" (exact name), "Edit", "Next rule" (exactly one button of that name in the
//   page at any time: the arrow of the progress row, or a text button that replaces it).
// - After a verify the page stays on the verified rule. Its region (named by the title) shows
//   "Verified by <who>". No button named "Verify" exists anywhere on the page until the user
//   clicks "Next rule", which opens the next rule (still "needs review", not verified).
// - "Verify" is disabled while its request is in flight.
// - <who>: the stored id is the signed-in user's Clerk id -> `user.fullName`, else
//   `user.primaryEmailAddress.emailAddress`, else "you". Another id -> "another admin" followed
//   by the id's last 4 characters (the text holds them, e.g. "another admin (in_1)"), never the
//   whole id. The page reads the user with `useUser()` from '@clerk/react'; no backend lookup.
// - The verify mock (fixtures `serve`) stores `verified_by: 'user_admin_1'`.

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

beforeEach(() => signIn({ id: 'user_admin_1', fullName: 'Ada Admin' }))
afterEach(() => vi.resetAllMocks())

const verifyButton = () => screen.queryAllByRole('button', { name: /^verify$/i })

describe('AdvisorRulesPage, verify once (MKC-311)', () => {
  it('sends exactly one verify request on a double click and leaves the next rule unverified', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    await userEvent.dblClick(rule.getByRole('button', { name: 'Verify' }))

    expect(await rule.findByText(/verified by/i)).toBeInTheDocument()
    await waitFor(() => expect(verifyPosts()).toHaveLength(1))
    expect(String(verifyPosts()[0][0])).toContain(FIRST.id)
    expect(verifyPosts().some(([path]) => String(path).includes(SECOND.id))).toBe(false)
    const list = within(screen.getByRole('list', { name: /rules to review/i }))
    expect(list.getByRole('button', { name: new RegExp(`^${SECOND.title}`) }).closest('li')).toHaveTextContent(/needs review/i)
  })

  it('disables "Verify" while the request is in flight', async () => {
    serve()
    const ok = vi.mocked(apiFetch).getMockImplementation()!
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => (release = resolve))
    vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
      if (init?.method === 'POST' && /^\/api\/advisor\/rules\/[^/]+$/.test(path)) await gate
      return ok(path, init)
    })
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    await waitFor(() => expect(rule.getByRole('button', { name: 'Verify' })).toBeDisabled())
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    expect(verifyPosts()).toHaveLength(1)

    release()
    expect(await rule.findByText(/verified by/i)).toBeInTheDocument()
    expect(verifyPosts()).toHaveLength(1)
  })

  it('shows no "Verify" button after a verify and opens the next rule only on "Next rule"', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    expect(await rule.findByText(/verified by/i)).toBeInTheDocument()

    expect(screen.getByRole('region', { name: FIRST.title })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: SECOND.title })).toBeNull()
    expect(verifyButton()).toHaveLength(0)

    await userEvent.click(screen.getByRole('button', { name: 'Next rule' }))
    const next = within(await openRule(SECOND))
    expect(next.getByRole('button', { name: 'Verify' })).toBeEnabled()
    expect(next.queryByText(/verified by/i)).toBeNull()
    expect(verifyPosts()).toHaveLength(1)
  })

  it('keeps the next rule unverified when "Verify" is clicked again right after a verify', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    await rule.findByText(/verified by/i)
    for (const button of verifyButton()) await userEvent.click(button)

    expect(verifyPosts()).toHaveLength(1)
  })
})

describe('AdvisorRulesPage, "Verified by" (MKC-311)', () => {
  async function verifyFirst() {
    serve()
    render(<AdvisorRulesPage />)
    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    return (await rule.findByText(/verified by/i)).textContent ?? ''
  }

  it('shows the full name for the signed-in user\'s own id', async () => {
    const text = await verifyFirst()
    expect(text).toMatch(/verified by Ada Admin/i)
    expect(text).not.toContain('user_admin_1')
  })

  it('falls back to the primary email, then to "you"', async () => {
    signIn({ id: 'user_admin_1', fullName: null, email: 'ada@example.org' })
    expect(await verifyFirst()).toMatch(/verified by ada@example\.org/i)
  })

  it('says "you" when the own user has neither name nor email', async () => {
    signIn({ id: 'user_admin_1', fullName: null, email: null })
    expect(await verifyFirst()).toMatch(/verified by you\b/i)
  })

  it('shows "another admin" and the id\'s last 4 characters for another id', async () => {
    signIn({ id: 'user_someone_else', fullName: 'Bob Other' })
    const text = await verifyFirst()
    expect(text).toMatch(/verified by another admin/i)
    expect(text).toContain('in_1')
    expect(text).not.toContain('user_admin_1')
    expect(text).not.toContain('Bob Other')
  })
})
