import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

// MKC-40 (the user's decision, 02.12.2026): "Start run" asks first. The dialog names the
// operator, says the run makes live model calls and names the run's cost limit, read from
// `GET /api/runs/limits` (never hard-coded; "unknown" when it can't be read). Cancel starts
// nothing; confirm posts `POST /api/runs` `{operator}` once.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const OPERATORS = [
  { id: 'stromnetz-berlin', label: 'Stromnetz Berlin' },
  { id: 'sachsennetze', label: 'SachsenNetze' },
]

function serve(limits: Response = Response.json({ max_cost_eur: '1.25' })) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase()
    if (path === '/api/runs' && method === 'POST') return Response.json({ id: 1, state: 'running' }, { status: 201 })
    if (path === '/api/runs') return Response.json([])
    if (path === '/api/runs/limits') return limits.clone()
    return new Response(null, { status: 404 })
  })
}

function posts() {
  return vi.mocked(apiFetch).mock.calls.filter(([p, i]) => p === '/api/runs' && i?.method === 'POST')
}

async function openDialog(operator = 'sachsennetze') {
  const { RunsPage } = await import('@/pages/RunsPage')
  render(<RunsPage operators={OPERATORS} />)
  await screen.findByText(/no runs yet/i)
  await userEvent.selectOptions(screen.getByLabelText(/operator/i), operator)
  await userEvent.click(screen.getByRole('button', { name: /start run/i }))
  return screen.findByRole('dialog')
}

afterEach(() => vi.resetAllMocks())

describe('RunsPage: confirm before a start (MKC-40)', () => {
  it('names the operator, the live calls and the configured cost limit', async () => {
    serve()
    const dialog = await openDialog()
    expect(dialog).toHaveTextContent('SachsenNetze')
    expect(dialog).toHaveTextContent(/live model calls/i)
    await waitFor(() => expect(dialog).toHaveTextContent(/1\.25\s?EUR/))
    expect(posts()).toHaveLength(0)
  })

  it('says "unknown" when the cost limit cannot be read', async () => {
    serve(new Response(null, { status: 500 }))
    const dialog = await openDialog()
    await waitFor(() => expect(dialog).toHaveTextContent(/unknown/i))
    expect(dialog).not.toHaveTextContent(/\d\s?EUR/)
  })

  it('starts nothing on cancel', async () => {
    serve()
    const dialog = await openDialog()
    await userEvent.click(within(dialog).getByRole('button', { name: /cancel/i }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(posts()).toHaveLength(0)
  })

  it('posts the start once on confirm', async () => {
    serve()
    const dialog = await openDialog('stromnetz-berlin')
    await userEvent.click(within(dialog).getByRole('button', { name: /confirm/i }))
    await waitFor(() => expect(posts()).toHaveLength(1))
    expect(JSON.parse(String(posts()[0][1]?.body))).toEqual({ operator: 'stromnetz-berlin' })
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(posts()).toHaveLength(1)
  })
})
