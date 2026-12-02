import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

// MKC-40 red tests (test agent), features 57 and 58. Until `@/pages/RunsPage` exists, Vite
// fails this whole file on the import. Pinned (handoff/lane-e.md, "Red tests"):
// `RunsPage` from `@/pages/RunsPage`, props `{ operators: { id, label }[] }` as AdvisorPage.
// It reads `GET /api/runs`, `GET /api/admin/backup-status` and `GET /api/admin/usage`
// through `apiFetch`; it starts a run with `POST /api/runs` `{operator}`, resumes one with
// `POST /api/runs/{id}/resume`, and opens a run's trace from `GET /api/runs/{id}/trace`.
// A value the backend can't give shows "unknown", never a made-up number (ruling 6).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const OPERATORS = [
  { id: 'stromnetz-berlin', label: 'Stromnetz Berlin' },
  { id: 'sachsennetze', label: 'SachsenNetze' },
]
const LANGFUSE = 'https://langfuse.example/trace/0af7651916cd43dd8448eb211c80319c'

const STATES = ['queued', 'running', 'draft_saved', 'pending_approval', 'approved', 'committed', 'rejected', 'failed']

function items(counts: Record<string, number>) {
  return Object.fromEntries(STATES.map((s) => [s, counts[s] ?? 0]))
}

function run(id: number, overrides: Record<string, unknown> = {}) {
  return {
    id,
    operator: 'stromnetz-berlin',
    mode: 'full',
    state: 'running',
    stop_reason: null,
    cost_eur: '0.000000',
    steps: 0,
    items: items({ queued: 1 }),
    started_at: '2026-12-01T09:00:00+00:00',
    updated_at: '2026-12-01T09:05:00+00:00',
    trace_id: null,
    langfuse_url: null,
    ...overrides,
  }
}

const RUNS = [
  run(4713, { state: 'done', items: items({ committed: 3 }), cost_eur: '0.250000', steps: 9 }),
  run(4712, { state: 'running' }),
  run(4711, {
    state: 'stopped',
    stop_reason: 'cost_limit',
    cost_eur: '1.234500',
    steps: 17,
    items: items({ committed: 2, queued: 4, failed: 1 }),
    trace_id: '0af7651916cd43dd8448eb211c80319c',
    langfuse_url: LANGFUSE,
  }),
]

const TRACE = {
  run_id: 4711,
  trace_id: '0af7651916cd43dd8448eb211c80319c',
  langfuse_url: LANGFUSE,
  events: [
    { kind: 'model', name: 'vendor/llm-a', at: '2026-12-01T09:00:01+00:00', cost_eur: '0.004100', ok: true },
    { kind: 'tool', name: 'extract_text', at: '2026-12-01T09:00:02+00:00', cost_eur: null, ok: true },
    { kind: 'tool', name: 'save_draft', at: '2026-12-01T09:00:03+00:00', cost_eur: null, ok: true },
    { kind: 'stop', name: 'step_limit', at: '2026-12-01T09:00:04+00:00', cost_eur: null, ok: false },
  ],
}

const BACKUP_OK = {
  state: 'ok',
  last_run: { started_at: '2026-12-01T02:00:00+00:00', finished_at: '2026-12-01T02:01:00+00:00', state: 'ok' },
  last_success: { started_at: '2026-12-01T02:00:00+00:00', finished_at: '2026-12-01T02:01:00+00:00', state: 'ok' },
  stale: false,
}

type Route = (path: string, init?: RequestInit) => Response | undefined

/** apiFetch answers by path; `extra` first. */
function serve({
  runs = RUNS,
  backup = Response.json(BACKUP_OK) as Response,
  usage = Response.json({ database_bytes: 50_000_000, storage_bytes: 2_000_000 }) as Response,
  trace = TRACE as unknown,
  extra,
}: { runs?: unknown[]; backup?: Response; usage?: Response; trace?: unknown; extra?: Route } = {}) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    const special = extra?.(path, init)
    if (special) return special
    const method = (init?.method ?? 'GET').toUpperCase()
    if (path === '/api/runs' && method === 'GET') return Response.json(runs)
    if (path === '/api/runs' && method === 'POST') return Response.json({ id: 4714, state: 'running', mode: 'full' }, { status: 201 })
    if (path === '/api/admin/backup-status') return backup.clone()
    if (path === '/api/admin/usage') return usage.clone()
    if (/^\/api\/runs\/\d+\/trace$/.test(path)) return Response.json(trace)
    if (/^\/api\/runs\/\d+\/resume$/.test(path)) return Response.json({ id: 4711, state: 'running' })
    return new Response(null, { status: 404 })
  })
}

function calls(match: (path: string, init?: RequestInit) => boolean) {
  return vi.mocked(apiFetch).mock.calls.filter(([path, init]) => match(String(path), init))
}

async function renderPage() {
  const { RunsPage } = await import('@/pages/RunsPage')
  return render(<RunsPage operators={OPERATORS} />)
}

/** The row (table row or list item) of run `id`; the ids are chosen to be unique text. */
async function rowOf(id: number): Promise<HTMLElement> {
  let found: HTMLElement | undefined
  await waitFor(() => {
    const rows = [...screen.queryAllByRole('row'), ...screen.queryAllByRole('listitem')]
    found = rows.find((r) => r.textContent?.includes(String(id)))
    expect(found).toBeDefined()
  })
  return found as HTMLElement
}

afterEach(() => vi.resetAllMocks())

describe('RunsPage: the run list (feature 57)', () => {
  it('lists the runs with state, stop reason, cost and steps', async () => {
    serve()
    await renderPage()
    expect(await screen.findByRole('heading', { level: 1, name: /runs/i })).toBeInTheDocument()
    const stopped = await rowOf(4711)
    expect(within(stopped).getByText(/stopped/i)).toBeInTheDocument()
    expect(within(stopped).getByText(/cost[_ ]limit/i)).toBeInTheDocument()
    expect(stopped).toHaveTextContent(/1[.,]23/)
    // steps: an element whose own text holds 17 as a number (not inside 4711 or 1.2345)
    expect(within(stopped).getAllByText(/(^|\D)17(\D|$)/).length).toBeGreaterThan(0)
    const done = await rowOf(4713)
    expect(within(done).getByText(/done/i)).toBeInTheDocument()
    expect(done).toHaveTextContent(/0[.,]25/)
    expect(within(done).getAllByText(/(^|[^\d.,:])9(\D|$)/).length).toBeGreaterThan(0)
    expect(within(await rowOf(4712)).getByText(/running/i)).toBeInTheDocument()
  })

  it('keeps the newest first, as the API sends them', async () => {
    serve()
    await renderPage()
    const [newest, middle, oldest] = [await rowOf(4713), await rowOf(4712), await rowOf(4711)]
    expect(newest.compareDocumentPosition(middle) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(middle.compareDocumentPosition(oldest) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('shows each state as a badge with its own look', async () => {
    serve()
    await renderPage()
    const badge = (id: number, state: RegExp) => within(rowOfSync(id)).getByText(state)
    await rowOf(4711)
    const stopped = badge(4711, /^stopped$/i)
    const running = badge(4712, /^running$/i)
    const done = badge(4713, /^done$/i)
    expect(new Set([stopped.className, running.className, done.className]).size).toBe(3)
  })

  it('links a traced run to Langfuse, and an untraced run nowhere', async () => {
    serve()
    await renderPage()
    const link = within(await rowOf(4711)).getByRole('link', { name: /langfuse/i })
    expect(link).toHaveAttribute('href', LANGFUSE)
    expect(within(await rowOf(4712)).queryByRole('link', { name: /langfuse/i })).not.toBeInTheDocument()
  })
})

function rowOfSync(id: number): HTMLElement {
  const rows = [...screen.queryAllByRole('row'), ...screen.queryAllByRole('listitem')]
  const found = rows.find((r) => r.textContent?.includes(String(id)))
  if (!found) throw new Error(`no row for run ${id}`)
  return found
}

describe('RunsPage: backup status and usage (ruling 6)', () => {
  it('shows a fresh backup and the database and storage usage', async () => {
    serve()
    await renderPage()
    expect(await screen.findByText(/backup/i)).toBeInTheDocument()
    await waitFor(() => expect(document.body).toHaveTextContent(/50(\.0+)?\s?MB|47\.7\s?MiB/))
    expect(document.body).toHaveTextContent(/2(\.0+)?\s?MB|1\.9\s?MiB/)
    expect(screen.queryByText(/stale/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/unknown/i)).not.toBeInTheDocument()
  })

  it('says when the backup is stale', async () => {
    serve({ backup: Response.json({ ...BACKUP_OK, stale: true }) })
    await renderPage()
    expect(await screen.findByText(/stale/i)).toBeInTheDocument()
  })

  it('shows "unknown" for usage the backend could not read, never a number', async () => {
    serve({ usage: Response.json({ database_bytes: null, storage_bytes: null }) })
    await renderPage()
    await rowOf(4711)
    await waitFor(() => expect(screen.getAllByText(/unknown/i).length).toBeGreaterThanOrEqual(2))
    expect(document.body).not.toHaveTextContent(/\b0(\.0+)?\s?(B|KB|kB|MB|MiB|GB)\b/)
  })

  it('shows "unknown" when the backup status and usage requests fail', async () => {
    serve({
      backup: new Response(JSON.stringify({ detail: 'Backup status unavailable' }), { status: 503 }),
      usage: new Response(null, { status: 500 }),
    })
    await renderPage()
    await rowOf(4711)
    await waitFor(() => expect(screen.getAllByText(/unknown/i).length).toBeGreaterThanOrEqual(3))
    expect(document.body).not.toHaveTextContent(/\b0(\.0+)?\s?(B|KB|kB|MB|MiB|GB)\b/)
  })
})

describe('RunsPage: resume (ruling 4)', () => {
  it('offers resume only on a stopped run', async () => {
    serve()
    await renderPage()
    expect(within(await rowOf(4711)).getByRole('button', { name: /resume/i })).toBeInTheDocument()
    expect(within(await rowOf(4712)).queryByRole('button', { name: /resume/i })).not.toBeInTheDocument()
    expect(within(await rowOf(4713)).queryByRole('button', { name: /resume/i })).not.toBeInTheDocument()
  })

  it('posts the resume and reloads the list', async () => {
    serve()
    await renderPage()
    await userEvent.click(within(await rowOf(4711)).getByRole('button', { name: /resume/i }))
    // MKC-333 (the user's decision, 02.12.2026): a resume is confirmed in a dialog first.
    await userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: /confirm/i }))
    await waitFor(() => expect(calls((p) => p === '/api/runs/4711/resume')).toHaveLength(1))
    const [, init] = calls((p) => p === '/api/runs/4711/resume')[0]
    expect(init?.method).toBe('POST')
    await waitFor(() =>
      expect(calls((p, i) => p === '/api/runs' && (i?.method ?? 'GET') === 'GET').length).toBeGreaterThanOrEqual(2),
    )
  })

  it('shows the reason of a refused resume', async () => {
    serve({
      extra: (path) =>
        path === '/api/runs/4711/resume'
          ? new Response(JSON.stringify({ detail: 'run 4711 is done; nothing to resume' }), {
              status: 409,
              headers: { 'Content-Type': 'application/json' },
            })
          : undefined,
    })
    await renderPage()
    await userEvent.click(within(await rowOf(4711)).getByRole('button', { name: /resume/i }))
    // MKC-333 (the user's decision, 02.12.2026): a resume is confirmed in a dialog first.
    await userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: /confirm/i }))
    expect(await screen.findByText(/nothing to resume/i)).toBeInTheDocument()
  })
})

describe('RunsPage: start (ruling 3)', () => {
  it('starts a run for the chosen operator and reloads the list', async () => {
    serve()
    await renderPage()
    await rowOf(4711)
    await userEvent.selectOptions(screen.getByLabelText(/operator/i), 'sachsennetze')
    await userEvent.click(screen.getByRole('button', { name: /start run/i }))
    // The user's decision (02.12.2026): a start is confirmed in a dialog first.
    await userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: /confirm/i }))
    await waitFor(() => expect(calls((p, i) => p === '/api/runs' && i?.method === 'POST')).toHaveLength(1))
    const [, init] = calls((p, i) => p === '/api/runs' && i?.method === 'POST')[0]
    expect(JSON.parse(String(init?.body))).toEqual({ operator: 'sachsennetze' })
    await waitFor(() =>
      expect(calls((p, i) => p === '/api/runs' && (i?.method ?? 'GET') === 'GET').length).toBeGreaterThanOrEqual(2),
    )
  })
})

describe('RunsPage: the trace view (feature 58)', () => {
  async function openTrace(id = 4711) {
    await userEvent.click(within(await rowOf(id)).getByRole('button', { name: /trace/i }))
    await waitFor(() => expect(calls((p) => p === `/api/runs/${id}/trace`)).toHaveLength(1))
  }

  it('shows the model and tool calls in order, with kind and cost', async () => {
    serve()
    await renderPage()
    await openTrace()
    const names = ['vendor/llm-a', 'extract_text', 'save_draft', 'step_limit']
    const nodes = await Promise.all(names.map((n) => screen.findByText(n)))
    for (let i = 1; i < nodes.length; i++) {
      expect(nodes[i - 1].compareDocumentPosition(nodes[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    }
    const event = (name: string) => screen.getByText(name).closest('li, tr') as HTMLElement
    expect(event('vendor/llm-a')).toHaveTextContent(/model/i)
    expect(event('vendor/llm-a')).toHaveTextContent(/0[.,]0041/)
    expect(event('extract_text')).toHaveTextContent(/tool/i)
    expect(event('step_limit')).toHaveTextContent(/stop/i)
  })

  it('links the trace to Langfuse when the run has a link', async () => {
    serve({ runs: [run(4711, { state: 'stopped', stop_reason: 'cost_limit' })] })
    await renderPage()
    await openTrace()
    await screen.findByText('extract_text')
    expect(screen.getByRole('link', { name: /langfuse/i })).toHaveAttribute('href', LANGFUSE)
  })

  it('shows no Langfuse link without one', async () => {
    serve({
      runs: [run(4711, { state: 'stopped', stop_reason: 'cost_limit' })],
      trace: { ...TRACE, trace_id: null, langfuse_url: null },
    })
    await renderPage()
    await openTrace()
    await screen.findByText('extract_text')
    expect(screen.queryByRole('link', { name: /langfuse/i })).not.toBeInTheDocument()
  })
})
