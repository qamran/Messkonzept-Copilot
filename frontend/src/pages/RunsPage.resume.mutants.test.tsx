import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

// MKC-333 mutation pass: gaps the resume tests left. The dialog's wording follows the action
// (a resume says "Resume" and "Confirm resume", a start says "Start" and "Confirm start"), a
// run without an operator is named as unknown, a second open of the dialog never shows the
// previous limit while the new one loads, and Start run is off while the resume dialog is open.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const OPERATORS = [
  { id: 'stromnetz-berlin', label: 'Stromnetz Berlin' },
  { id: 'sachsennetze', label: 'SachsenNetze' },
]

function stopped(id: number, operator: string | null) {
  return {
    id,
    operator,
    mode: 'full',
    state: 'stopped',
    stop_reason: 'cost_limit',
    cost_eur: '1.000000',
    steps: 3,
    items: {},
    started_at: '2026-12-01T09:00:00+00:00',
    updated_at: '2026-12-01T09:05:00+00:00',
    trace_id: null,
    langfuse_url: null,
  }
}

function serve(operator: string | null, limits: () => Promise<Response> = async () => Response.json({ max_cost_eur: '1.25' })) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/runs/limits') return limits()
    if (path === '/api/runs' && (init?.method ?? 'GET').toUpperCase() === 'GET') return Response.json([stopped(7, operator)])
    return new Response(null, { status: 404 })
  })
}

async function clickResume() {
  const { RunsPage } = await import('@/pages/RunsPage')
  render(<RunsPage operators={OPERATORS} />)
  const row = (await screen.findByText(/cost[_ ]limit/i)).closest('tr, li') as HTMLElement
  await userEvent.click(within(row).getByRole('button', { name: /resume/i }))
  return screen.findByRole('dialog')
}

afterEach(() => vi.resetAllMocks())

describe('RunsPage: the resume dialog (MKC-333 mutation pass)', () => {
  it('says Resume in its title and on its confirm button', async () => {
    serve('sachsennetze')
    const dialog = await clickResume()
    expect(within(dialog).getByRole('heading')).toHaveTextContent('Resume the run for SachsenNetze?')
    expect(within(dialog).getByRole('button', { name: 'Confirm resume' })).toBeInTheDocument()
  })

  it('still says Start in the start dialog', async () => {
    serve('sachsennetze')
    const { RunsPage } = await import('@/pages/RunsPage')
    render(<RunsPage operators={OPERATORS} />)
    await screen.findByText(/cost[_ ]limit/i)
    await userEvent.selectOptions(screen.getByLabelText(/operator/i), 'sachsennetze')
    await userEvent.click(screen.getByRole('button', { name: /start run/i }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByRole('heading')).toHaveTextContent('Start a run for SachsenNetze?')
    expect(within(dialog).getByRole('button', { name: 'Confirm start' })).toBeInTheDocument()
  })

  it('names a run without an operator as an unknown operator', async () => {
    serve(null)
    const dialog = await clickResume()
    expect(dialog).toHaveTextContent('an unknown operator')
  })

  it('names the raw operator id when the operator is not in the list', async () => {
    serve('some-other-operator')
    const dialog = await clickResume()
    expect(dialog).toHaveTextContent('some-other-operator')
  })

  it('shows loading, not the previous limit, when the dialog opens again', async () => {
    let calls = 0
    let release: (r: Response) => void = () => {}
    serve('sachsennetze', () => {
      calls += 1
      if (calls === 1) return Promise.resolve(Response.json({ max_cost_eur: '1.25' }))
      return new Promise<Response>((resolve) => {
        release = resolve
      })
    })
    const dialog = await clickResume()
    await waitFor(() => expect(dialog).toHaveTextContent(/1\.25\s?EUR/))
    await userEvent.click(within(dialog).getByRole('button', { name: /cancel/i }))
    const row = screen.getByText(/cost[_ ]limit/i).closest('tr, li') as HTMLElement
    await userEvent.click(within(row).getByRole('button', { name: /resume/i }))
    const again = await screen.findByRole('dialog')
    expect(again).not.toHaveTextContent(/1\.25/)
    expect(again).toHaveTextContent(/loading/i)
    release(Response.json({ max_cost_eur: '2.50' }))
    await waitFor(() => expect(again).toHaveTextContent(/2\.50\s?EUR/))
  })

  it('turns Start run off while the dialog is open and back on after cancel', async () => {
    serve('sachsennetze')
    const { RunsPage } = await import('@/pages/RunsPage')
    render(<RunsPage operators={OPERATORS} />)
    await screen.findByText(/cost[_ ]limit/i)
    await userEvent.selectOptions(screen.getByLabelText(/operator/i), 'sachsennetze')
    const start = screen.getByRole('button', { name: /start run/i })
    expect(start).toBeEnabled()
    const row = screen.getByText(/cost[_ ]limit/i).closest('tr, li') as HTMLElement
    await userEvent.click(within(row).getByRole('button', { name: /resume/i }))
    const dialog = await screen.findByRole('dialog')
    expect(start).toBeDisabled()
    await userEvent.click(within(dialog).getByRole('button', { name: /cancel/i }))
    expect(start).toBeEnabled()
  })
})
