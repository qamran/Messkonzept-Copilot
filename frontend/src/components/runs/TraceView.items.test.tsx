import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { TraceView } from '@/components/runs/TraceView'
import type { RunTrace } from '@/lib/runs'

// MKC-618 (the user, 09.12.2026: the flat trace "provides no value"): the trace is one row per
// concept, problems first (failed, stopped, then with failed calls), each with its state, calls,
// failed calls, cost and failure reason; a run summary on top; an "Only problems" filter; a row
// opens its steps (error codes, cached and refused marks). Events without an item are the run's
// own and are listed apart under "Run events".

const at = (s: number) => `2026-12-09T10:00:${String(s).padStart(2, '0')}+00:00`

function event(item_id: number | null, kind: string, name: string, ok = true, extra: object = {}) {
  return { kind, name, ok, error: ok ? null : 'TransientModelError', item_id, cost_eur: null, at: at(1), cached: false, refused: false, ...extra }
}

function item(item_id: number, concept_key: string, extra: object = {}) {
  return {
    item_id,
    concept_key,
    state: 'pending_approval',
    failure_reason: null,
    model_calls: 1,
    tool_calls: 1,
    failed_calls: 0,
    cost_eur: '0.010000',
    latency_ms: 1200,
    stop: null,
    ...extra,
  }
}

const TRACE = {
  run_id: 4,
  trace_id: null,
  langfuse_url: null,
  items: [
    item(1, '1', { cost_eur: '0.012000' }),
    item(2, '1.1', { failed_calls: 1, model_calls: 2, cost_eur: '0.030000' }),
    item(3, '2', { state: 'failed', failure_reason: 'diagram unreadable after 3 tries', failed_calls: 3, stop: 'item_failed', cost_eur: '0.025000' }),
  ],
  events: [
    event(1, 'model', 'meta:muse-wonder-1.0', true, { cost_eur: '0.012000' }),
    event(1, 'tool', 'extract_text', true, { cached: true }),
    event(2, 'model', 'meta:muse-wonder-1.0', false),
    event(2, 'tool', 'read_diagram', true),
    event(3, 'tool', 'read_diagram', false, { error: 'unreadable', refused: true }),
    event(null, 'stop', 'cost_limit', false, { error: 'the run reached its cost limit' }),
  ],
} as unknown as RunTrace

function concepts(): HTMLElement[] {
  return within(screen.getByRole('list', { name: 'Concepts' })).getAllByRole('listitem')
}

const label = (row: HTMLElement) => within(row).getAllByRole('button')[0].textContent ?? ''

describe('TraceView: per concept (MKC-618)', () => {
  it('lists one row per concept, problems first, with the failure reason', () => {
    render(<TraceView trace={TRACE} />)
    const rows = concepts()
    expect(rows.map(label).map((t) => /Concept ([\d.]+)/.exec(t)?.[1])).toEqual(['2', '1.1', '1'])
    expect(rows[0]).toHaveTextContent(/failed/i)
    expect(rows[0]).toHaveTextContent('diagram unreadable after 3 tries')
    expect(rows[1]).toHaveTextContent(/1 failed call/)
    expect(rows[2]).toHaveTextContent(/0[.,]012/)
  })

  it('sums the run up: concepts, problems, total cost, the most expensive concept', () => {
    render(<TraceView trace={TRACE} />)
    const summary = screen.getByRole('group', { name: 'Run summary' })
    expect(summary).toHaveTextContent(/3 concepts/)
    expect(summary).toHaveTextContent(/2 with problems/)
    expect(summary).toHaveTextContent(/0[.,]067/)
    expect(summary).toHaveTextContent(/most expensive: concept 1\.1/i)
  })

  it('shows only the concepts with problems when asked', async () => {
    render(<TraceView trace={TRACE} />)
    await userEvent.click(screen.getByRole('checkbox', { name: 'Only problems' }))
    expect(concepts().map(label).map((t) => /Concept ([\d.]+)/.exec(t)?.[1])).toEqual(['2', '1.1'])
  })

  it("opens a concept's steps, with error codes and cached or refused marks", async () => {
    render(<TraceView trace={TRACE} />)
    const [failed, , fine] = concepts()
    const toggle = within(failed).getAllByRole('button')[0]
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(within(failed).queryByText('read_diagram')).not.toBeInTheDocument()
    await userEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    const step = within(failed).getByText('read_diagram').closest('li') as HTMLElement
    expect(step).toHaveTextContent('unreadable')
    expect(step).toHaveTextContent(/refused/i)
    await userEvent.click(within(fine).getAllByRole('button')[0])
    expect(within(fine).getByText('extract_text').closest('li')).toHaveTextContent(/cached/i)
  })

  it("lists the run's own events apart", () => {
    render(<TraceView trace={TRACE} />)
    const own = screen.getByRole('region', { name: 'Run events' })
    expect(own).toHaveTextContent('cost_limit')
    expect(within(screen.getByRole('list', { name: 'Concepts' })).queryByText('cost_limit')).not.toBeInTheDocument()
  })
})
