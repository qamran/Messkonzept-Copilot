import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { RunsPage } from '@/pages/RunsPage'

// MKC-40 mutation pass (test agent): tests that kill the survivors with a real gap.
// F2, F4: without a Langfuse link, no "Langfuse" text at all (an <a> without href is no link
// but still reads as one). F27: a failed call is marked "failed" in the timeline.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const STATES = ['queued', 'running', 'draft_saved', 'pending_approval', 'approved', 'committed', 'rejected', 'failed']

const RUN = {
  id: 6001,
  operator: 'stromnetz-berlin',
  mode: 'full',
  state: 'stopped',
  stop_reason: 'cost_limit',
  cost_eur: '0.000000',
  steps: 0,
  items: Object.fromEntries(STATES.map((s) => [s, 0])),
  created_at: '2026-12-01T09:00:00+00:00',
  started_at: null,
  updated_at: '2026-12-01T09:05:00+00:00',
  trace_id: null,
  langfuse_url: null,
}

const TRACE = {
  run_id: 6001,
  trace_id: null,
  langfuse_url: null,
  events: [
    { kind: 'tool', name: 'extract_text', at: '2026-12-01T09:00:02+00:00', cost_eur: null, ok: true },
    { kind: 'model', name: 'vendor/llm-b', at: '2026-12-01T09:00:03+00:00', cost_eur: null, ok: false },
  ],
}

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/runs') return Response.json([RUN])
    if (path === '/api/admin/backup-status') return Response.json({ state: 'ok', last_success: null, stale: false })
    if (path === '/api/admin/usage') return Response.json({ database_bytes: 1_000_000, storage_bytes: 0 })
    if (path === '/api/runs/6001/trace') return Response.json(TRACE)
    return new Response(null, { status: 404 })
  })
}

async function row(): Promise<HTMLElement> {
  let found: HTMLElement | undefined
  await waitFor(() => {
    found = screen.queryAllByRole('row').find((r) => r.textContent?.includes('6001'))
    expect(found).toBeDefined()
  })
  return found as HTMLElement
}

afterEach(() => vi.resetAllMocks())

describe('RunsPage: mutation-pass gaps', () => {
  it('shows no Langfuse text in a row without a link (F2)', async () => {
    serve()
    render(<RunsPage operators={[]} />)
    expect(within(await row()).queryByText(/langfuse/i)).not.toBeInTheDocument()
  })

  it('shows no Langfuse text in a trace without a link, and marks a failed call (F4, F27)', async () => {
    serve()
    render(<RunsPage operators={[]} />)
    await userEvent.click(within(await row()).getByRole('button', { name: /trace/i }))
    const trace = await screen.findByRole('region', { name: /trace/i })
    await within(trace).findByText('extract_text')
    expect(within(trace).queryByText(/langfuse/i)).not.toBeInTheDocument()
    const event = (name: string) => within(trace).getByText(name).closest('li') as HTMLElement
    expect(event('vendor/llm-b')).toHaveTextContent(/failed/i)
    expect(event('extract_text')).not.toHaveTextContent(/failed/i)
  })
})
