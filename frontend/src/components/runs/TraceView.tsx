import { useEffect, useId, useState } from 'react'

import { StepBody } from '@/components/runs/StepContent'

import {
  euros,
  type ItemSteps,
  linkTarget,
  loadSteps,
  type RunTrace,
  type TraceEvent,
  type TraceItem,
  when,
} from '@/lib/runs'

// MKC-40 (feature 58): a run's timeline, one entry per `run_log` row (model call attempt,
// tool call, stop, outage, retrieval), and the link to its trace in Langfuse.
// MKC-595.8: steps on hairlines, no side stripes; the kind is a mono tag, theme tokens only.
// MKC-618 (the user, 09.12.2026: the flat trace "provides no value"): one row per concept,
// problems first, with a run summary and an "Only problems" filter; a row opens its steps.
// Rows without an item are the run's own and stay a flat list under "Run events". The run log
// holds no content (decision 59); a step's content comes from the item's checkpoints (decision 292).

const KIND: Record<string, string> = {
  model: 'border-control text-foreground',
  tool: 'border-line text-ink-2',
  stop: 'border-inverse bg-inverse text-inverse-foreground',
  outage: 'border-signal bg-signal text-on-signal',
}

/** A concept with a problem: failed, stopped, or with a failed call. */
function hasProblem(item: TraceItem): boolean {
  return item.state === 'failed' || item.stop !== null || item.failed_calls > 0
}

/** Problems first: failed, then stopped, then with failed calls; else the run's order. */
function rank(item: TraceItem): number {
  if (item.state === 'failed') return 0
  if (item.stop !== null) return 1
  return item.failed_calls > 0 ? 2 : 3
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

function seconds(ms: number): string {
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`
}

function Step({ event }: { event: TraceEvent }) {
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2">
      <span className="font-mono text-xs text-muted-foreground">{when(event.at)}</span>
      <span
        className={`inline-flex h-5 items-center border px-1.5 font-mono text-[11px] font-medium tracking-wider uppercase ${KIND[event.kind] ?? 'border-line text-muted-foreground'}`}
      >
        {event.kind}
      </span>
      <span className="font-mono">{event.name}</span>
      {event.cost_eur !== null && <span className="font-mono text-ink-2">{euros(event.cost_eur)}</span>}
      {event.latency_ms != null && (
        <span className="font-mono text-xs text-muted-foreground">{seconds(event.latency_ms)}</span>
      )}
      {event.cached && <span className="font-mono text-xs text-muted-foreground">cached</span>}
      {event.refused && <span className="font-mono text-xs text-signal-ink">refused</span>}
      {!event.ok && (
        <span className="font-medium text-destructive">
          failed{event.error ? <span className="font-mono text-xs">: {event.error}</span> : null}
        </span>
      )}
    </li>
  )
}

function Concept({ runId, item, events }: { runId: number; item: TraceItem; events: TraceEvent[] }) {
  const [open, setOpen] = useState(false)
  const stepsId = useId()
  const problem = hasProblem(item)
  return (
    <li className={problem ? 'bg-raise' : undefined}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={open ? stepsId : undefined}
        onClick={() => setOpen((o) => !o)}
        className="flex w-full flex-wrap items-baseline gap-x-4 gap-y-1 px-3 py-2 text-left text-sm hover:bg-selected focus-visible:outline-2 focus-visible:outline-ring"
      >
        <span aria-hidden="true" className="font-mono text-xs text-muted-foreground">
          {open ? '▾' : '▸'}
        </span>
        <span className="font-medium text-foreground">Concept {item.concept_key}</span>
        <span className={`font-mono text-xs uppercase ${item.state === 'failed' ? 'text-destructive' : 'text-ink-2'}`}>
          {item.state}
        </span>
        <span className="text-ink-2">
          {plural(item.model_calls, 'model call')} · {plural(item.tool_calls, 'tool call')}
        </span>
        {item.failed_calls > 0 && <span className="text-destructive">{plural(item.failed_calls, 'failed call')}</span>}
        {item.stop && <span className="font-mono text-xs text-signal-ink">stop: {item.stop}</span>}
        <span className="font-mono text-ink-2">{euros(item.cost_eur)}</span>
        <span className="font-mono text-xs text-muted-foreground">{seconds(item.latency_ms)}</span>
      </button>
      {item.failure_reason && <p className="px-3 pb-2 pl-9 text-sm text-destructive">{item.failure_reason}</p>}
      {open && (
        <div id={stepsId} className="border-t border-line pl-6">
          <ConceptContent runId={runId} item={item} events={events} />
        </div>
      )}
    </li>
  )
}

type Loaded = { state: 'loading' } | { state: 'error'; message: string } | { state: 'ok'; data: ItemSteps }

/** MKC-618, decision 292: the concept's steps with their content, loaded when it is opened. */
function ConceptContent({ runId, item, events }: { runId: number; item: TraceItem; events: TraceEvent[] }) {
  const [loaded, setLoaded] = useState<Loaded>({ state: 'loading' })
  useEffect(() => {
    let live = true
    loadSteps(runId, item.item_id).then(
      (data) => live && setLoaded({ state: 'ok', data }),
      (error: Error) => live && setLoaded({ state: 'error', message: error.message }),
    )
    return () => {
      live = false
    }
  }, [runId, item.item_id])
  const content = loaded.state === 'ok' ? loaded.data : null
  const numbers = [...new Set([...events.map((e) => e.step), ...(content?.steps.map((s) => s.step) ?? [])])]
    .filter((n): n is number => typeof n === 'number')
    .sort((a, b) => a - b)
  const loose = events.filter((e) => typeof e.step !== 'number')
  return (
    <section aria-label={`Content of concept ${item.concept_key}`} className="text-sm">
      {loaded.state === 'loading' && <p className="px-3 py-2 text-muted-foreground">Loading the steps…</p>}
      {loaded.state === 'error' && (
        <p className="px-3 py-2 text-destructive">The step content could not load: {loaded.message}</p>
      )}
      {content && (
        <div className="space-y-1 border-b border-line px-3 py-2">
          <p className="font-mono text-[11px] tracking-wider text-muted-foreground uppercase">
            Sent to the model
            {content.prompt_version && (
              <>
                {' · prompt '}
                {content.prompt_id ? (
                  <a
                    href={`/admin/models?tab=prompts&prompt=${encodeURIComponent(content.prompt_id)}`}
                    className="text-foreground normal-case underline underline-offset-2"
                  >
                    {content.prompt_version}
                  </a>
                ) : (
                  <span className="text-foreground normal-case">{content.prompt_version}</span>
                )}
              </>
            )}
          </p>
          <pre className="max-h-48 overflow-auto border border-line bg-raise p-2 font-mono text-xs whitespace-pre-wrap break-words text-ink-2">
            {content.task}
          </pre>
          <p className="text-xs text-muted-foreground">
            Each step also sends the earlier steps' replies and results, shown below.
          </p>
        </div>
      )}
      {events.length === 0 && !content?.steps.length && (
        <p className="px-3 py-2 text-muted-foreground">No calls recorded for this concept.</p>
      )}
      {loose.length > 0 && (
        <ol aria-label={`Steps of concept ${item.concept_key}`} className="divide-y divide-line">
          {loose.map((event, index) => (
            <Step key={index} event={event} />
          ))}
        </ol>
      )}
      {numbers.map((n) => {
        const step = content?.steps.find((s) => s.step === n)
        return (
          <div key={n} role="group" aria-label={`Step ${n}`} className="border-b border-line">
            <p className="px-3 pt-2 font-mono text-[11px] tracking-wider text-muted-foreground uppercase">Step {n}</p>
            <ol className="divide-y divide-line">
              {events
                .filter((e) => e.step === n)
                .map((event, index) => (
                  <Step key={index} event={event} />
                ))}
            </ol>
            {step && <StepBody step={step} runId={runId} itemId={item.item_id} />}
          </div>
        )
      })}
    </section>
  )
}

function Summary({ items }: { items: TraceItem[] }) {
  const problems = items.filter(hasProblem).length
  const total = items.reduce((sum, i) => sum + Number(i.cost_eur ?? 0), 0)
  const top = items.reduce<TraceItem | null>(
    (best, i) => (best === null || Number(i.cost_eur ?? 0) > Number(best.cost_eur ?? 0) ? i : best),
    null,
  )
  return (
    <div role="group" aria-label="Run summary" className="flex flex-wrap gap-x-4 gap-y-1 px-3 py-2 text-sm text-ink-2">
      <span>{plural(items.length, 'concept')}</span>
      <span className={problems > 0 ? 'text-destructive' : undefined}>{problems} with problems</span>
      <span className="font-mono">{euros(total.toFixed(6))} in total</span>
      {top && top.cost_eur !== null && (
        <span>
          most expensive: concept {top.concept_key} ({euros(top.cost_eur)})
        </span>
      )}
    </div>
  )
}

export function TraceView({ trace }: { trace: RunTrace }) {
  const link = linkTarget(trace.langfuse_url)
  const [onlyProblems, setOnlyProblems] = useState(false)
  const items = trace.items ?? []
  const known = new Set(items.map((i) => i.item_id))
  const own = trace.events.filter((e) => e.item_id == null || !known.has(e.item_id))
  const sorted = [...items].sort((a, b) => rank(a) - rank(b) || a.item_id - b.item_id)
  const shown = onlyProblems ? sorted.filter(hasProblem) : sorted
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
      {trace.events.length === 0 && items.length === 0 ? (
        <p className="p-3 text-sm text-muted-foreground">No calls recorded for this run.</p>
      ) : (
        <>
          {items.length > 0 && (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line">
                <Summary items={items} />
                <label className="flex items-center gap-2 px-3 py-2 text-sm text-ink-2">
                  <input type="checkbox" checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} />
                  Only problems
                </label>
              </div>
              <ul aria-label="Concepts" className="divide-y divide-line">
                {shown.map((item) => (
                  <Concept
                    key={item.item_id}
                    runId={trace.run_id}
                    item={item}
                    events={trace.events.filter((e) => e.item_id === item.item_id)}
                  />
                ))}
              </ul>
            </>
          )}
          {own.length > 0 && (
            <section aria-label="Run events" className={items.length > 0 ? 'border-t border-line' : undefined}>
              {items.length > 0 && (
                <h3 className="px-3 pt-2 font-mono text-xs tracking-wider text-muted-foreground uppercase">
                  Run events
                </h3>
              )}
              <ol className="divide-y divide-line text-sm">
                {own.map((event, index) => (
                  <Step key={index} event={event} />
                ))}
              </ol>
            </section>
          )}
        </>
      )}
    </section>
  )
}
