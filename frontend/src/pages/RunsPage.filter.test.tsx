import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { RunsPage } from '@/pages/RunsPage'
import { chooseOption, expectChosen } from '@/test/chooseOption'

// MKC-595.8: the Runs screen in direction B. The run states are StatusBadges, a "State" option
// group narrows the rows on the client (no new request), the system status sits in a Panel and
// the trace has no side stripes.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const ITEM_STATES = ['queued', 'running', 'draft_saved', 'pending_approval', 'approved', 'committed', 'rejected', 'failed']

function run(id: number, state: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    operator: 'stromnetz-berlin',
    mode: 'full',
    state,
    stop_reason: state === 'stopped' ? 'cost_limit' : null,
    cost_eur: '0.000000',
    steps: 0,
    items: Object.fromEntries(ITEM_STATES.map((s) => [s, 0])),
    started_at: '2026-12-01T09:00:00+00:00',
    updated_at: '2026-12-01T09:05:00+00:00',
    trace_id: null,
    langfuse_url: null,
    ...overrides,
  }
}

const RUNS = [run(4713, 'done'), run(4712, 'running'), run(4711, 'stopped'), run(4710, 'awaiting_approval')]

const TRACE = {
  run_id: 4711,
  trace_id: null,
  langfuse_url: null,
  events: [
    { kind: 'model', name: 'vendor/llm-a', at: '2026-12-01T09:00:01+00:00', cost_eur: '0.004100', ok: true },
    { kind: 'tool', name: 'extract_text', at: '2026-12-01T09:00:02+00:00', cost_eur: null, ok: true },
    { kind: 'stop', name: 'step_limit', at: '2026-12-01T09:00:04+00:00', cost_eur: null, ok: false },
  ],
}

function serve(runs: unknown[] = RUNS) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/runs') return Response.json(runs)
    if (path === '/api/admin/backup-status') return Response.json({ state: 'ok', last_success: null, stale: false })
    if (path === '/api/admin/usage') return Response.json({ database_bytes: 1_000_000, storage_bytes: 2_000_000 })
    if (/^\/api\/runs\/\d+\/trace$/.test(path)) return Response.json(TRACE)
    return new Response(null, { status: 404 })
  })
}

function runRows(): HTMLElement[] {
  return screen.queryAllByRole('row').filter((r) => /(?<!\d)47\d\d(?!\d)/.test(r.textContent ?? ''))
}

function shownIds(): number[] {
  return runRows().map((r) => Number(/(?<!\d)(47\d\d)(?!\d)/.exec(r.textContent ?? '')?.[1]))
}

async function loaded() {
  await waitFor(() => expect(runRows()).toHaveLength(4))
}

afterEach(() => vi.resetAllMocks())

describe('RunsPage: run states as badges (MKC-595.8)', () => {
  it('shows each state as a StatusBadge, with distinct variants', async () => {
    serve()
    render(<RunsPage operators={[]} />)
    await loaded()
    const badge = (id: number, state: string) => {
      const row = runRows().find((r) => r.textContent?.includes(String(id))) as HTMLElement
      return within(row).getByText(state).closest('[data-slot="status-badge"]') as HTMLElement
    }
    const variants = [
      badge(4711, 'stopped'),
      badge(4712, 'running'),
      badge(4713, 'done'),
      badge(4710, 'awaiting_approval'),
    ].map((b) => b?.getAttribute('data-variant'))
    expect(variants).toEqual(['stopped', 'running', 'done', 'awaiting'])
  })
})

describe('RunsPage: the state filter (MKC-595.8)', () => {
  it('starts on All and shows every run', async () => {
    serve()
    render(<RunsPage operators={[]} />)
    await loaded()
    expectChosen('State', 'All')
    expect(shownIds()).toEqual([4713, 4712, 4711, 4710])
  })

  it('narrows the rows to the chosen state, on the client, and All brings them back', async () => {
    serve()
    render(<RunsPage operators={[]} />)
    await loaded()
    const before = vi.mocked(apiFetch).mock.calls.length
    await chooseOption('State', 'Stopped')
    expect(shownIds()).toEqual([4711])
    await chooseOption('State', 'Running')
    expect(shownIds()).toEqual([4712])
    await chooseOption('State', 'Awaiting approval')
    expect(shownIds()).toEqual([4710])
    await chooseOption('State', 'Done')
    expect(shownIds()).toEqual([4713])
    await chooseOption('State', 'All')
    expect(shownIds()).toEqual([4713, 4712, 4711, 4710])
    expect(vi.mocked(apiFetch).mock.calls.length).toBe(before)
  })

  it('counts a run waiting for the database as running', async () => {
    serve([run(4720, 'waiting_for_database'), run(4721, 'done')])
    render(<RunsPage operators={[]} />)
    await waitFor(() => expect(runRows()).toHaveLength(2))
    await chooseOption('State', 'Running')
    expect(shownIds()).toEqual([4720])
  })

  it('says so when no run has the chosen state', async () => {
    serve([run(4713, 'done')])
    render(<RunsPage operators={[]} />)
    await waitFor(() => expect(runRows()).toHaveLength(1))
    await chooseOption('State', 'Stopped')
    expect(runRows()).toHaveLength(0)
    expect(screen.getByText('No runs in this state.')).toBeInTheDocument()
    expect(screen.queryByText(/no runs yet/i)).not.toBeInTheDocument()
  })
})

describe('RunsPage: system status and trace in B (MKC-595.8)', () => {
  it('shows the system status in a Panel', async () => {
    serve()
    render(<RunsPage operators={[]} />)
    const status = await screen.findByRole('region', { name: 'System status' })
    expect(status).toHaveAttribute('data-slot', 'panel')
    expect(within(status).getByText(/backup/i)).toBeInTheDocument()
    expect(within(status).getByText(/stored blobs/i)).toBeInTheDocument()
  })

  it('puts the trace steps on hairlines, with no side stripes', async () => {
    serve()
    render(<RunsPage operators={[]} />)
    await loaded()
    const row = runRows().find((r) => r.textContent?.includes('4711')) as HTMLElement
    await userEvent.click(within(row).getByRole('button', { name: /trace/i }))
    const trace = await screen.findByRole('region', { name: /trace/i })
    await within(trace).findByText('extract_text')
    // a left border of any width (border-l, border-l-2, border-l-[3px]); the token border-line is a colour
    const stripes = [trace, ...trace.querySelectorAll('*')].filter((el) =>
      [...el.classList].some((c) => /^border-l(-\d+|-\[[^\]]+\])?$/.test(c)),
    )
    expect(stripes).toEqual([])
    const steps = within(trace).getAllByRole('listitem')
    expect(steps).toHaveLength(3)
    // the steps are separated by hairlines in the theme's line colour
    expect(within(trace).getByRole('list').className).toMatch(/divide-line/)
  })
})
