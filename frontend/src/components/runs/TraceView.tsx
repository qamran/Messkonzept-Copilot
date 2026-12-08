import { euros, linkTarget, type RunTrace, when } from '@/lib/runs'

// MKC-40 (feature 58): a run's timeline, one entry per `run_log` row (model call attempt,
// tool call, stop, outage, retrieval), and the link to its trace in Langfuse.
// MKC-595.8: steps on hairlines, no side stripes; the kind is a mono tag, theme tokens only.

const KIND: Record<string, string> = {
  model: 'border-control text-foreground',
  tool: 'border-line text-ink-2',
  stop: 'border-inverse bg-inverse text-inverse-foreground',
  outage: 'border-signal bg-signal text-on-signal',
}

export function TraceView({ trace }: { trace: RunTrace }) {
  const link = linkTarget(trace.langfuse_url)
  return (
    <section aria-label="Trace" className="border border-line bg-card text-card-foreground">
      <div className="panel-header">
        <h2 className="text-base font-semibold text-foreground">Trace of run {trace.run_id}</h2>
        {link && (
          <a href={link} target="_blank" rel="noreferrer" className="text-sm underline underline-offset-2">
            Open in Langfuse
          </a>
        )}
      </div>
      {trace.events.length === 0 ? (
        <p className="p-3 text-sm text-muted-foreground">No calls recorded for this run.</p>
      ) : (
        <ol className="divide-y divide-line text-sm">
          {trace.events.map((event, index) => (
            <li key={index} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2">
              <span className="font-mono text-xs text-muted-foreground">{when(event.at)}</span>
              <span
                className={`inline-flex h-5 items-center border px-1.5 font-mono text-[11px] font-medium tracking-wider uppercase ${KIND[event.kind] ?? 'border-line text-muted-foreground'}`}
              >
                {event.kind}
              </span>
              <span className="font-mono">{event.name}</span>
              {event.cost_eur !== null && <span className="font-mono text-ink-2">{euros(event.cost_eur)}</span>}
              {!event.ok && <span className="font-medium text-destructive">failed</span>}
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
