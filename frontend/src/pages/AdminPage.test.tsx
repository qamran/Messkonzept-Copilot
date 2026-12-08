import { render, screen } from '@testing-library/react'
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

describe('AdminPage: what the backend sees (moved from HomePage)', () => {
  it('shows what the backend says about a signed-in user', async () => {
    answerMe(Response.json({ id: 'user_1', role: 'admin', is_admin: true }))
    render(<AdminPage />)
    expect(await screen.findByText('user_1')).toBeInTheDocument()
    expect(screen.getByText('admin')).toBeInTheDocument()
    expect(apiFetch).toHaveBeenCalledWith('/api/me')
  })

  it('shows the backend status when the call fails', async () => {
    answerMe(new Response('', { status: 401 }))
    render(<AdminPage />)
    expect(await screen.findByText(/Backend answered 401/)).toBeInTheDocument()
  })

  it('keeps the admin check', async () => {
    answerMe(Response.json({ id: 'user_1', role: 'admin', is_admin: true }))
    render(<AdminPage />)
    expect(await screen.findByText('Backend admin check passed')).toBeInTheDocument()
    expect(screen.getByText('Signed in: what the backend sees')).toBeInTheDocument()
  })
})
