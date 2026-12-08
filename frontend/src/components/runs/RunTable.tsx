import { useState } from 'react'

import { Button } from '@/components/ui/button'
import { OptionGroup } from '@/components/ui/option-group'
import { StatusBadge, type StatusVariant } from '@/components/ui/status-badge'
import { euros, linkTarget, type RunSummary, when } from '@/lib/runs'

// MKC-40 (feature 57): one row per run, newest first as the API sends them.
// MKC-595.8: the states are StatusBadges (shape and fill, never colour alone) and a "State"
// option group narrows the rows on the client.

/** The badge variant of each run state; `waiting_for_database` is still in progress, so it reads as running. */
const VARIANT: Record<string, StatusVariant> = {
  running: 'running',
  waiting_for_database: 'running',
  awaiting_approval: 'awaiting',
  stopped: 'stopped',
  done: 'done',
}

export function StateBadge({ state }: { state: string }) {
  const variant = VARIANT[state]
  if (variant) return <StatusBadge variant={variant}>{state}</StatusBadge>
  // A state this page does not know: a plain badge that claims no meaning.
  return (
    <span className="inline-flex h-6 items-center border border-line px-2 font-mono text-[11px] font-medium tracking-wider whitespace-nowrap text-muted-foreground uppercase">
      {state}
    </span>
  )
}

/** The filter's choices; "running" also holds the runs waiting for the database. */
const FILTERS = [
  { value: 'all', label: 'All', states: null },
  { value: 'running', label: 'Running', states: ['running', 'waiting_for_database'] },
  { value: 'awaiting_approval', label: 'Awaiting approval', states: ['awaiting_approval'] },
  { value: 'stopped', label: 'Stopped', states: ['stopped'] },
  { value: 'done', label: 'Done', states: ['done'] },
]

/** Only the item states that have items, so the list stays short. */
function itemCounts(items: Record<string, number>): string {
  const parts = Object.entries(items)
    .filter(([, n]) => n > 0)
    .map(([state, n]) => `${state} ${n}`)
  return parts.length ? parts.join(', ') : 'no items'
}

/** Ruling 8: the start time, else the created time labelled so, else "not started". */
function Started({ run }: { run: RunSummary }) {
  if (run.started_at) return <span>{when(run.started_at)}</span>
  if (run.created_at) return <span>created {when(run.created_at)}</span>
  return <span>not started</span>
}

type Props = {
  runs: RunSummary[]
  onResume: (runId: number) => void
  onTrace: (runId: number) => void
}

const HEAD = 'px-3 py-2 font-mono text-[11px] font-medium tracking-wider text-muted-foreground uppercase'

export function RunTable({ runs, onResume, onTrace }: Props) {
  const [filter, setFilter] = useState('all')
  if (runs.length === 0) return <p className="text-muted-foreground">No runs yet.</p>
  const states = FILTERS.find((f) => f.value === filter)?.states ?? null
  const shown = states ? runs.filter((run) => states.includes(run.state)) : runs
  return (
    <div className="space-y-3">
      <OptionGroup
        label="State"
        name="run-state"
        options={FILTERS.map(({ value, label }) => ({ value, label }))}
        value={filter}
        onChange={setFilter}
      />
      {shown.length === 0 ? (
        <p className="text-sm text-muted-foreground">No runs in this state.</p>
      ) : (
        <div className="overflow-x-auto border border-line bg-card">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-raise">
              <tr>
                <th className={HEAD}>Run</th>
                <th className={HEAD}>Operator</th>
                <th className={HEAD}>Mode</th>
                <th className={HEAD}>State</th>
                <th className={HEAD}>Stop reason</th>
                <th className={HEAD}>Items</th>
                <th className={HEAD}>Cost</th>
                <th className={HEAD}>Steps</th>
                <th className={HEAD}>Started</th>
                <th className={HEAD} />
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {shown.map((run) => (
                <tr key={run.id} className="align-top">
                  <td className="px-3 py-2 font-mono font-medium">{run.id}</td>
                  <td className="px-3 py-2">{run.operator ?? '–'}</td>
                  <td className="px-3 py-2">{run.mode}</td>
                  <td className="px-3 py-2">
                    <StateBadge state={run.state} />
                  </td>
                  <td className="px-3 py-2 font-mono text-xs">{run.stop_reason ?? '–'}</td>
                  <td className="px-3 py-2 text-ink-2">{itemCounts(run.items)}</td>
                  <td className="px-3 py-2 font-mono whitespace-nowrap">{euros(run.cost_eur)}</td>
                  <td className="px-3 py-2 font-mono">{run.steps}</td>
                  <td className="px-3 py-2 text-ink-2">
                    <Started run={run} />
                  </td>
                  <td className="flex flex-wrap items-center gap-2 px-3 py-2">
                    <Button size="xs" variant="outline" onClick={() => onTrace(run.id)}>
                      Trace
                    </Button>
                    {run.state === 'stopped' && (
                      <Button size="xs" onClick={() => onResume(run.id)}>
                        Resume
                      </Button>
                    )}
                    {linkTarget(run.langfuse_url) && (
                      <a
                        href={linkTarget(run.langfuse_url)}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-foreground underline underline-offset-2"
                      >
                        Langfuse
                      </a>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
