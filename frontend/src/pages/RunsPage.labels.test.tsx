import { render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

// MKC-40.3 (development agent): what the test agent's tests leave open.
// Ruling 8: a run with no `started_at` shows its created time labelled "created", or
// "not started" without one; never a blank or a made-up time.
// Ruling 4: storage is labelled as stored blobs (operator PDFs are never stored).
// A link from the backend that is not http(s) is never put in an href.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

function run(id: number, overrides: Record<string, unknown>) {
  return {
    id, operator: null, mode: 'full', state: 'running', stop_reason: null, cost_eur: '0', steps: 0,
    items: { queued: 1 }, started_at: null, updated_at: '2026-12-01T09:05:00+00:00', trace_id: null,
    langfuse_url: null, ...overrides,
  }
}

function serve(runs: unknown[]) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/runs') return Response.json(runs)
    if (path === '/api/admin/usage') return Response.json({ database_bytes: 1_000_000, storage_bytes: 2_000_000 })
    return new Response(null, { status: 503 })
  })
}

function rowOf(id: number): HTMLElement {
  const found = screen.queryAllByRole('row').find((r) => r.textContent?.includes(String(id)))
  if (!found) throw new Error(`no row for run ${id}`)
  return found
}

afterEach(() => vi.resetAllMocks())

describe('RunsPage labels (MKC-40.3)', () => {
  it('shows the created time when a run has not started, else "not started"', async () => {
    serve([run(5002, { created_at: '2026-12-01T09:00:00+00:00' }), run(5001, {})])
    const { RunsPage } = await import('@/pages/RunsPage')
    render(<RunsPage operators={[]} />)
    await waitFor(() => rowOf(5001))
    expect(within(rowOf(5002)).getByText(/created/i)).toBeInTheDocument()
    expect(within(rowOf(5001)).getByText(/not started/i)).toBeInTheDocument()
  })

  it('labels storage as stored blobs', async () => {
    serve([])
    const { RunsPage } = await import('@/pages/RunsPage')
    render(<RunsPage operators={[]} />)
    expect(await screen.findByText(/stored blobs/i)).toBeInTheDocument()
  })

  it('links only http(s) URLs', async () => {
    serve([run(5004, { langfuse_url: 'javascript:alert(1)' }), run(5003, { langfuse_url: 'https://langfuse.example/trace/x' })])
    const { RunsPage } = await import('@/pages/RunsPage')
    render(<RunsPage operators={[]} />)
    await waitFor(() => rowOf(5003))
    expect(within(rowOf(5004)).queryByRole('link')).not.toBeInTheDocument()
    expect(within(rowOf(5003)).getByRole('link', { name: /langfuse/i })).toHaveAttribute('href', 'https://langfuse.example/trace/x')
  })
})
