import { euros, linkTarget, type RunTrace, when } from '@/lib/runs'

// MKC-40 (feature 58): a run's timeline, one entry per `run_log` row (model call attempt,
// tool call, stop, outage, retrieval), and the link to its trace in Langfuse.

const KIND: Record<string, string> = {
  model: 'text-blue-800',
  tool: 'text-emerald-800',
  stop: 'text-red-800',
  outage: 'text-amber-800',
}

export function TraceView({ trace }: { trace: RunTrace }) {
  const link = linkTarget(trace.langfuse_url)
  return (
    <section aria-label="Trace" className="space-y-2 rounded-lg border p-3">
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="font-heading text-lg font-semibold">Trace of run {trace.run_id}</h2>
        {link && (
          <a href={link} target="_blank" rel="noreferrer" className="text-sm underline">
            Open in Langfuse
          </a>
        )}
      </div>
      {trace.events.length === 0 ? (
        <p className="text-muted-foreground text-sm">No calls recorded for this run.</p>
      ) : (
        <ol className="space-y-1 text-sm">
          {trace.events.map((event, index) => (
            <li key={index} className="flex flex-wrap gap-x-3 border-l-2 pl-2">
              <span className="text-muted-foreground">{when(event.at)}</span>
              <span className={`font-medium ${KIND[event.kind] ?? ''}`}>{event.kind}</span>
              <span>{event.name}</span>
              {event.cost_eur !== null && <span>{euros(event.cost_eur)}</span>}
              {!event.ok && <span className="text-red-700">failed</span>}
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
