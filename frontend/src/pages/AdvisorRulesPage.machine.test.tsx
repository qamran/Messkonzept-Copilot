import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { DERIVED, MACHINE_A, MACHINE_B, expectHidden, serve } from './AdvisorRulesPage.fixtures'

// MKC-307 (test agent): machine-verified rows sit in a collapsed section.
//
// Pinned for the development agent:
// - A toggle button whose name holds "Checked by two models", with `aria-expanded`; it starts
//   collapsed. Collapsed, the rows and their buttons are not in the DOM or not visible
//   (unmounted, `hidden`, `display: none` or a closed `<details>`).
// - Expanded, each row keeps its MKC-37 button "Send to review: <title>", which makes the
//   same call as before: POST `/api/advisor/rules/<id>/review`. The sent row joins the
//   "Rules to review" list.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

const SEND_A = { name: `Send to review: ${MACHINE_A.title}` }
const SEND_B = { name: `Send to review: ${MACHINE_B.title}` }

async function section() {
  return screen.findByRole('button', { name: /checked by two models/i })
}

describe('AdvisorRulesPage, machine-verified rows (MKC-307)', () => {
  it('collapses the machine-verified rows by default', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const toggle = await section()
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expectHidden(screen.queryByRole('button', { ...SEND_A, hidden: true }))
    expectHidden(screen.queryByRole('button', { ...SEND_B, hidden: true }))
    expectHidden(screen.queryByText(MACHINE_A.title))
  })

  it('shows the rows with "Send to review" when expanded', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const toggle = await section()
    await userEvent.click(toggle)

    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('button', SEND_A)).toBeVisible()
    expect(screen.getByRole('button', SEND_B)).toBeVisible()
    expect(screen.queryByText(DERIVED.title)).toBeNull()
  })

  it('sends a row to review with the same API call and adds it to the list', async () => {
    serve()
    render(<AdvisorRulesPage />)

    await userEvent.click(await section())
    await userEvent.click(screen.getByRole('button', SEND_A))

    await waitFor(() =>
      expect(vi.mocked(apiFetch)).toHaveBeenCalledWith('/api/advisor/rules/pv-speicher-gemeinsam/review', { method: 'POST' }),
    )
    const list = within(await screen.findByRole('list', { name: /rules to review/i }))
    await waitFor(() => expect(list.getAllByRole('listitem')).toHaveLength(4))
    expect(list.getByRole('button', { name: new RegExp(`^${MACHINE_A.title}`) })).toBeInTheDocument()
    expect(screen.getByText(/\bof 4\b/)).toBeInTheDocument()
    expect(screen.queryByRole('button', SEND_A)).toBeNull()
  })
})
