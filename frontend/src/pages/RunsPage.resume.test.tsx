import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

// MKC-333 (the user's decision, 02.12.2026): "Resume" asks first, as "Start run" does
// (decision 116). The dialog names the run's operator, says the run makes live model calls
// and names the cost limit, read from `GET /api/runs/limits` (never hard-coded; "unknown"
// when it can't be read). Cancel posts nothing; confirm posts `POST /api/runs/{id}/resume`
// once; a refused resume still shows its `detail`.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const OPERATORS = [
  { id: 'stromnetz-berlin', label: 'Stromnetz Berlin' },
  { id: 'sachsennetze', label: 'SachsenNetze' },
]

const STATES = ['queued', 'running', 'draft_saved', 'pending_approval', 'approved', 'committed', 'rejected', 'failed']

function stopped(id: number, operator: string | null) {
  return {
    id,
    operator,
    mode: 'full',
    state: 'stopped',
    stop_reason: 'cost_limit',
    cost_eur: '1.234500',
    steps: 17,
    items: Object.fromEntries(STATES.map((s) => [s, s === 'queued' ? 2 : 0])),
    started_at: '2026-12-01T09:00:00+00:00',
    updated_at: '2026-12-01T09:05:00+00:00',
    trace_id: null,
    langfuse_url: null,
  }
}

function serve(opts: { limits?: Response; resume?: Response } = {}) {
  const limits = opts.limits ?? Response.json({ max_cost_eur: '1.25' })
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/runs/limits') return limits.clone()
    if (/^\/api\/runs\/\d+\/resume$/.test(path)) {
      return opts.resume?.clone() ?? Response.json({ id: 4711, state: 'running' })
    }
    if (path === '/api/runs' && (init?.method ?? 'GET').toUpperCase() === 'GET') {
      return Response.json([stopped(4711, 'sachsennetze')])
    }
    return new Response(null, { status: 404 })
  })
}

function resumes() {
  return vi.mocked(apiFetch).mock.calls.filter(([p]) => /^\/api\/runs\/\d+\/resume$/.test(String(p)))
}

async function clickResume() {
  const { RunsPage } = await import('@/pages/RunsPage')
  render(<RunsPage operators={OPERATORS} />)
  const row = (await screen.findByText(/cost[_ ]limit/i)).closest('tr, li') as HTMLElement
  await userEvent.click(within(row).getByRole('button', { name: /resume/i }))
  return screen.findByRole('dialog')
}

afterEach(() => vi.resetAllMocks())

describe('RunsPage: confirm before a resume (MKC-333)', () => {
  it('opens a dialog naming the operator, the live calls and the configured cost limit', async () => {
    serve()
    const dialog = await clickResume()
    expect(dialog).toHaveTextContent('SachsenNetze')
    expect(dialog).toHaveTextContent(/live model calls/i)
    await waitFor(() => expect(dialog).toHaveTextContent(/1\.25\s?EUR/))
    expect(resumes()).toHaveLength(0)
  })

  it('says "unknown" when the cost limit cannot be read', async () => {
    serve({ limits: new Response(null, { status: 500 }) })
    const dialog = await clickResume()
    await waitFor(() => expect(dialog).toHaveTextContent(/unknown/i))
    expect(dialog).not.toHaveTextContent(/\d\s?EUR/)
    expect(resumes()).toHaveLength(0)
  })

  it('resumes nothing on cancel', async () => {
    serve()
    const dialog = await clickResume()
    await userEvent.click(within(dialog).getByRole('button', { name: /cancel/i }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(resumes()).toHaveLength(0)
  })

  it('posts the resume once on confirm', async () => {
    serve()
    const dialog = await clickResume()
    await userEvent.click(within(dialog).getByRole('button', { name: /confirm/i }))
    await waitFor(() => expect(resumes()).toHaveLength(1))
    expect(resumes()[0][0]).toBe('/api/runs/4711/resume')
    expect(resumes()[0][1]?.method).toBe('POST')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(resumes()).toHaveLength(1)
  })

  it('still shows the detail of a refused resume (409) after confirm', async () => {
    serve({
      resume: new Response(JSON.stringify({ detail: 'run 4711 is done; nothing to resume' }), {
        status: 409,
        headers: { 'content-type': 'application/json' },
      }),
    })
    const dialog = await clickResume()
    await userEvent.click(within(dialog).getByRole('button', { name: /confirm/i }))
    expect(await screen.findByText(/nothing to resume/i)).toBeInTheDocument()
    expect(resumes()).toHaveLength(1)
  })
})
