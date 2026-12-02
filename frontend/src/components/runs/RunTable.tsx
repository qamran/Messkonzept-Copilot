import { Button } from '@/components/ui/button'
import { euros, linkTarget, type RunSummary, when } from '@/lib/runs'

// MKC-40 (feature 57): one row per run, newest first as the API sends them.

const BADGE: Record<string, string> = {
  running: 'bg-blue-100 text-blue-900',
  waiting_for_database: 'bg-amber-100 text-amber-900',
  awaiting_approval: 'bg-violet-100 text-violet-900',
  stopped: 'bg-red-100 text-red-900',
  done: 'bg-green-100 text-green-900',
}

export function StateBadge({ state }: { state: string }) {
  const look = BADGE[state] ?? 'bg-muted text-foreground'
  return <span className={`rounded px-1.5 py-0.5 text-xs font-medium ${look}`}>{state}</span>
}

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

export function RunTable({ runs, onResume, onTrace }: Props) {
  if (runs.length === 0) return <p className="text-muted-foreground">No runs yet.</p>
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="text-muted-foreground">
          <tr>
            <th className="py-1 pr-3">Run</th>
            <th className="pr-3">Operator</th>
            <th className="pr-3">Mode</th>
            <th className="pr-3">State</th>
            <th className="pr-3">Stop reason</th>
            <th className="pr-3">Items</th>
            <th className="pr-3">Cost</th>
            <th className="pr-3">Steps</th>
            <th className="pr-3">Started</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => (
            <tr key={run.id} className="border-t align-top">
              <td className="py-1.5 pr-3 font-medium">{run.id}</td>
              <td className="pr-3">{run.operator ?? '–'}</td>
              <td className="pr-3">{run.mode}</td>
              <td className="pr-3">
                <StateBadge state={run.state} />
              </td>
              <td className="pr-3">{run.stop_reason ?? '–'}</td>
              <td className="pr-3">{itemCounts(run.items)}</td>
              <td className="pr-3 whitespace-nowrap">{euros(run.cost_eur)}</td>
              <td className="pr-3">{run.steps}</td>
              <td className="pr-3">
                <Started run={run} />
              </td>
              <td className="flex flex-wrap gap-2">
                <Button size="xs" variant="outline" onClick={() => onTrace(run.id)}>
                  Trace
                </Button>
                {run.state === 'stopped' && (
                  <Button size="xs" onClick={() => onResume(run.id)}>
                    Resume
                  </Button>
                )}
                {linkTarget(run.langfuse_url) && (
                  <a href={linkTarget(run.langfuse_url)} target="_blank" rel="noreferrer" className="text-xs underline">
                    Langfuse
                  </a>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
