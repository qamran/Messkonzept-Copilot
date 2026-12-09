import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { AdminPage } from './AdminPage'

// MKC-595.4: the "Signed in: what the backend sees" card moved from Home to Admin. These are
// Home's identity checks, moved unchanged. The page also calls `/api/admin/ping`, so the mock
// answers by path (the ping passes), and only `/api/me` gives the answer under test.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

function answerMe(me: Response) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) =>
    path === '/api/me' ? me : new Response('{}', { status: 200 }),
  )
}

afterEach(() => vi.resetAllMocks())

// MKC-595.10: the page now links to the admin areas with router links, so it renders in a router.
function renderPage() {
  return render(
    <MemoryRouter>
      <AdminPage />
    </MemoryRouter>,
  )
}

describe('AdminPage: what the backend sees (moved from HomePage)', () => {
  it('shows what the backend says about a signed-in user', async () => {
    answerMe(Response.json({ id: 'user_1', role: 'admin', is_admin: true }))
    renderPage()
    expect(await screen.findByText('user_1')).toBeInTheDocument()
    expect(screen.getByText('admin')).toBeInTheDocument()
    expect(apiFetch).toHaveBeenCalledWith('/api/me')
  })

  it('shows the backend status when the call fails', async () => {
    answerMe(new Response('', { status: 401 }))
    renderPage()
    expect(await screen.findByText(/Backend answered 401/)).toBeInTheDocument()
  })

  it('keeps the admin check', async () => {
    answerMe(Response.json({ id: 'user_1', role: 'admin', is_admin: true }))
    renderPage()
    expect(await screen.findByText('Backend admin check passed')).toBeInTheDocument()
    expect(screen.getByText('Signed in: what the backend sees')).toBeInTheDocument()
  })
})

describe('AdminPage: links to the admin areas (MKC-595.10)', () => {
  it('keeps the identity card and links to every admin area', async () => {
    answerMe(Response.json({ id: 'user_1', role: 'admin', is_admin: true }))
    renderPage()
    expect(await screen.findByText('user_1')).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Signed in: what the backend sees' })).toBeInTheDocument()

    const areas = within(screen.getByRole('region', { name: 'Admin pages' }))
    expect(areas.getAllByRole('link').map((l) => [l.textContent, l.getAttribute('href')])).toEqual([
      ['Review', '/review'],
      ['Runs', '/runs'],
      ['Advisor rules', '/advisor/rules'],
      ['Eval sets', '/eval/sets'],
      ['Eval reports', '/eval/reports'],
      // MKC-595.14 (issue #609): the Models and prompts page is an admin area too.
      ['Models and prompts', '/admin/models'],
    ])
  })
})
