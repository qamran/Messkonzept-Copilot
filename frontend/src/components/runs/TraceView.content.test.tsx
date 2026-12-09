import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { TraceView } from '@/components/runs/TraceView'
import { apiFetch } from '@/lib/api'
import type { RunTrace } from '@/lib/runs'

// MKC-618, decision 292 (the user, 09.12.2026: "which call was made, what prompt was sent, what
// was received back"): opening a concept loads its steps' content from
// `GET /api/runs/{run}/items/{item}/steps`: the task and prompt version on top (the version links
// to the prompt on the Models page), and per step the model's reply, its tool calls with
// arguments and their results. A kept large result and a rendered image load on demand. All of
// it is plain text, never HTML.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const IMAGE = 'blob:sha256:' + 'a'.repeat(64)
const BIG = 'blob:sha256:' + 'b'.repeat(64)

const TRACE = {
  run_id: 5,
  trace_id: null,
  langfuse_url: null,
  items: [
    {
      item_id: 54, concept_key: '2-5a', state: 'failed', failure_reason: 'tool_retries: read_diagram',
      model_calls: 2, tool_calls: 2, failed_calls: 1, cost_eur: '0.030000', latency_ms: 3000, stop: 'tool_retries',
    },
  ],
  events: [
    { kind: 'model', name: 'meta:muse', ok: true, item_id: 54, step: 1, cost_eur: '0.010000', at: '2026-12-09T10:10:21+00:00' },
    { kind: 'tool', name: 'render_region', ok: true, item_id: 54, step: 1, cost_eur: null, at: '2026-12-09T10:10:22+00:00' },
    { kind: 'model', name: 'meta:muse', ok: true, item_id: 54, step: 2, cost_eur: '0.020000', at: '2026-12-09T10:10:23+00:00' },
    { kind: 'tool', name: 'extract_text', ok: false, error: 'tool_failed', item_id: 54, step: 2, cost_eur: null, at: '2026-12-09T10:10:24+00:00' },
  ],
} as unknown as RunTrace

const STEPS = {
  item_id: 54,
  concept_key: '2-5a',
  task: 'Extract the Messkonzept described by this item task.\n<item_task>{"page":6}</item_task>',
  prompt_version: 'extract_system.v1',
  prompt_id: 'extract_system',
  steps: [
    {
      step: 1,
      text: 'Reading the <b>region</b>.',
      calls: [{ id: 'c1', name: 'render_region', args: { page: 6, dpi: 200 } }],
      results: [{ tool_call_id: 'c1', name: 'render_region', ok: true, result: { ok: true, data: { image_ref: IMAGE } }, result_ref: null }],
      cost_eur: '0.010000',
    },
    {
      step: 2,
      text: '',
      calls: [{ id: 'c2', name: 'extract_text', args: { page: 7 } }],
      results: [{ tool_call_id: 'c2', name: 'extract_text', ok: false, result: null, result_ref: { ref: BIG, bytes: 9000 } }],
      cost_eur: '0.020000',
    },
  ],
}

function serve() {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/runs/5/items/54/steps') return Response.json(STEPS)
    if (path === `/api/runs/5/items/54/results/${'b'.repeat(64)}`) return Response.json({ ok: false, error: 'page 7 has no text layer' })
    if (path === `/api/runs/5/items/54/images/${'a'.repeat(64)}`) return new Response(new Blob(['png'], { type: 'image/png' }))
    return new Response(null, { status: 404 })
  })
}

async function openConcept() {
  render(
    <MemoryRouter>
      <TraceView trace={TRACE} />
    </MemoryRouter>,
  )
  await userEvent.click(screen.getByRole('button', { name: /Concept 2-5a/ }))
  return screen.findByRole('region', { name: 'Content of concept 2-5a' })
}

beforeEach(() => {
  serve()
  URL.createObjectURL = vi.fn(() => 'blob:local/1')
  URL.revokeObjectURL = vi.fn()
})
afterEach(() => vi.resetAllMocks())

describe('TraceView: a step shows its content (MKC-618, decision 292)', () => {
  it('shows what was sent: the task and the prompt version, linked to the prompt', async () => {
    const content = await openConcept()
    expect(content).toHaveTextContent('<item_task>{"page":6}</item_task>')
    expect(within(content).getByRole('link', { name: 'extract_system.v1' })).toHaveAttribute(
      'href',
      '/admin/models?tab=prompts&prompt=extract_system',
    )
  })

  it("shows each step's reply, its tool calls with arguments and their results, as plain text", async () => {
    await openConcept()
    const one = await screen.findByRole('group', { name: 'Step 1' })
    expect(one).toHaveTextContent('Reading the <b>region</b>.')
    expect(one.querySelector('b')).toBeNull()
    expect(one).toHaveTextContent('render_region')
    expect(one).toHaveTextContent('"dpi": 200')
    expect(one).toHaveTextContent(IMAGE)
    expect(one).toHaveTextContent('meta:muse')
  })

  it('loads a kept large result on demand', async () => {
    await openConcept()
    const two = await screen.findByRole('group', { name: 'Step 2' })
    expect(two).not.toHaveTextContent('page 7 has no text layer')
    await userEvent.click(within(two).getByRole('button', { name: /load the result/i }))
    await waitFor(() => expect(two).toHaveTextContent('page 7 has no text layer'))
  })

  it('shows a rendered image on demand', async () => {
    await openConcept()
    const one = await screen.findByRole('group', { name: 'Step 1' })
    await userEvent.click(within(one).getByRole('button', { name: /show the image/i }))
    expect(await within(one).findByRole('img', { name: /rendered region/i })).toHaveAttribute('src', 'blob:local/1')
  })

  it('says so when the content cannot load', async () => {
    vi.mocked(apiFetch).mockImplementation(async () => new Response(null, { status: 500 }))
    const content = await openConcept()
    expect(await within(content).findByText(/could not load/i)).toBeInTheDocument()
    expect(screen.getByText('render_region')).toBeInTheDocument()
  })
})
