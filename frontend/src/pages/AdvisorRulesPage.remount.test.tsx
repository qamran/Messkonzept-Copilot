import { useUser } from '@clerk/react'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { RequireAdmin } from '@/components/RequireAdmin'
import { apiFetch } from '@/lib/api'
import type { RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, LBS, ROWS, SECOND, openRule, verifyPosts } from './AdvisorRulesPage.fixtures'

// MKC-311.1 (development agent, decision 138): the one page path that matches the production
// report (one click on "Verify" for rule 1.2, the page moved to rule 1 and rule 1 was verified
// too). The page's state (`reviewed`, `openId`) is lost when the page is mounted again: the admin
// guard renders nothing while Clerk is not loaded, and a reload does the same. The rows are read
// again, the verified rule is no longer `needs_review` and drops out, and the first remaining
// rule opens with an armed "Verify" at the same spot. The open rule must survive a remount.

vi.mock('@clerk/react', () => ({ useUser: vi.fn(), getToken: vi.fn(async () => null) }))
vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type UserState = ReturnType<typeof useUser>

const ADMIN = {
  isLoaded: true,
  isSignedIn: true,
  user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null, publicMetadata: { role: 'admin' } },
} as unknown as UserState

/** Like the fixtures' `serve`, but the database keeps the verify: a later list shows it. */
function serveStored() {
  const rows: RuleRow[] = ROWS.map((row) => ({ ...row }))
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/advisor/rules' && !init?.method) return Response.json(rows)
    if (path === '/api/advisor/lbs') return Response.json(LBS)
    const verify = /^\/api\/advisor\/rules\/([^/]+)$/.exec(path)
    if (verify && init?.method === 'POST') {
      const i = rows.findIndex((r) => r.id === decodeURIComponent(verify[1]))
      rows[i] = {
        ...rows[i],
        ...JSON.parse(String(init.body)),
        status: 'human_verified',
        verified_by: 'user_admin_1',
        verified_at: '2026-12-02T10:19:19Z',
      }
      return Response.json(rows[i])
    }
    return new Response(null, { status: 404 })
  })
}

function page() {
  return (
    <MemoryRouter initialEntries={['/advisor/rules']}>
      <RequireAdmin>
        <AdvisorRulesPage />
      </RequireAdmin>
    </MemoryRouter>
  )
}

beforeEach(() => vi.mocked(useUser).mockReturnValue(ADMIN))
afterEach(() => vi.resetAllMocks())

describe('AdvisorRulesPage, a remount after a verify (MKC-311.1)', () => {
  it('stays on the verified rule when the admin guard unloads and loads again', async () => {
    serveStored()
    const view = render(page())

    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    await rule.findByText(/verified by/i)

    vi.mocked(useUser).mockReturnValue({ isLoaded: false, isSignedIn: undefined, user: undefined } as unknown as UserState)
    view.rerender(page())
    expect(screen.queryByRole('region')).toBeNull()
    vi.mocked(useUser).mockReturnValue(ADMIN)
    view.rerender(page())

    const again = within(await openRule(FIRST))
    expect(await again.findByText(/verified by/i)).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: SECOND.title })).toBeNull()
    expect(screen.queryAllByRole('button', { name: /^verify$/i })).toHaveLength(0)
    expect(verifyPosts()).toHaveLength(1)
  })

  it('stays on the verified rule after a reload of the page', async () => {
    serveStored()
    const first = render(page())
    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))
    await rule.findByText(/verified by/i)
    first.unmount()

    render(page())
    const again = within(await openRule(FIRST))
    expect(await again.findByText(/verified by/i)).toBeInTheDocument()
    expect(screen.queryAllByRole('button', { name: /^verify$/i })).toHaveLength(0)

    await userEvent.click(screen.getByRole('button', { name: 'Next rule' }))
    const next = within(await openRule(SECOND))
    expect(next.getByRole('button', { name: 'Verify' })).toBeEnabled()
    expect(verifyPosts()).toHaveLength(1)
  })
})
