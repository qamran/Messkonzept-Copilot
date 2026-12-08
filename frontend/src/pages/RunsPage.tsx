import { useEffect, useState } from 'react'

import { RunTable } from '@/components/runs/RunTable'
import { StartDialog } from '@/components/runs/StartDialog'
import { StatusPanel } from '@/components/runs/StatusPanel'
import { TraceView } from '@/components/runs/TraceView'
import { Button } from '@/components/ui/button'
import {
  type BackupStatus,
  loadBackup,
  loadCostLimit,
  loadRuns,
  loadTrace,
  loadUsage,
  resumeRun,
  type RunSummary,
  type RunTrace,
  startRun,
  type Usage,
} from '@/lib/runs'

// MKC-40 (features 57 and 58): the runs page (admin only; the route sits behind `RequireAdmin`
// and the backend checks the role on every request). It lists the runs with state, stop reason,
// cost and steps, starts a run for an operator, resumes a stopped run, and opens a run's trace.
// The worker runs every run; this page never runs one itself.

type Operator = { id: string; label: string }

export function RunsPage({ operators }: { operators: Operator[] }) {
  const [runs, setRuns] = useState<RunSummary[] | null>(null)
  const [backup, setBackup] = useState<BackupStatus | null | undefined>(undefined)
  const [usage, setUsage] = useState<Usage | undefined>(undefined)
  const [trace, setTrace] = useState<RunTrace | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  // MKC-595.15: the operators arrive from the API after the first render, so the chosen one
  // is the user's choice while it is listed, else the first listed.
  const [chosen, setOperator] = useState(operators[0]?.id ?? '')
  const operator = operators.some((o) => o.id === chosen) ? chosen : (operators[0]?.id ?? '')
  const [busy, setBusy] = useState(false)
  const [reloads, setReloads] = useState(0)
  // The start waiting for confirmation (the user's decision, 02.12.2026) and the cost limit
  // it names: undefined while loading, null when unreadable.
  const [confirming, setConfirming] = useState<string | null>(null)
  const [resuming, setResuming] = useState<RunSummary | null>(null)
  const [costLimit, setCostLimit] = useState<string | null | undefined>(undefined)

  useEffect(() => {
    let active = true
    loadRuns()
      .then((loaded) => {
        if (active) setRuns(loaded)
      })
      .catch((caught: unknown) => {
        if (active) setMessage(caught instanceof Error ? caught.message : String(caught))
      })
    loadBackup().then((loaded) => {
      if (active) setBackup(loaded)
    })
    loadUsage().then((loaded) => {
      if (active) setUsage(loaded)
    })
    return () => {
      active = false
    }
  }, [reloads])

  async function act(action: () => Promise<string | null>) {
    setBusy(true)
    setMessage(null)
    try {
      setMessage(await action())
    } catch (caught) {
      setMessage(caught instanceof Error ? caught.message : String(caught))
    } finally {
      setBusy(false)
      setReloads((n) => n + 1)
    }
  }

  function askToStart(operatorId: string) {
    setConfirming(operatorId)
    setCostLimit(undefined)
    void loadCostLimit().then(setCostLimit)
  }

  function askToResume(run: RunSummary) {
    setResuming(run)
    setCostLimit(undefined)
    void loadCostLimit().then(setCostLimit)
  }

  function confirmResume() {
    const run = resuming
    setResuming(null)
    if (run) void act(() => resumeRun(run.id))
  }

  function confirmStart() {
    const operatorId = confirming
    setConfirming(null)
    if (operatorId) void act(() => startRun(operatorId))
  }

  async function openTrace(runId: number) {
    setMessage(null)
    try {
      setTrace(await loadTrace(runId))
    } catch (caught) {
      setTrace(null)
      setMessage(caught instanceof Error ? caught.message : String(caught))
    }
  }

  return (
    <section className="space-y-4">
      <h1 className="font-heading text-2xl font-semibold">Runs</h1>
      <StatusPanel backup={backup} usage={usage} />
      <form
        className="flex flex-wrap items-end gap-2 border border-line bg-card p-3"
        onSubmit={(event) => {
          event.preventDefault()
          if (operator) askToStart(operator)
        }}
      >
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          Operator
          <select
            className="h-9 min-w-48 rounded-[2px] border border-control bg-background px-2 text-sm font-normal text-foreground outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/40"
            value={operator}
            onChange={(event) => setOperator(event.target.value)}
          >
            {operators.map((o) => (
              <option key={o.id} value={o.id}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <Button type="submit" disabled={busy || !operator || confirming !== null || resuming !== null}>
          Start run
        </Button>
      </form>
      {confirming && (
        <StartDialog
          operator={operators.find((o) => o.id === confirming)?.label ?? confirming}
          costLimit={costLimit}
          onCancel={() => setConfirming(null)}
          onConfirm={confirmStart}
        />
      )}
      {resuming && (
        <StartDialog
          action="resume"
          operator={operators.find((o) => o.id === resuming.operator)?.label ?? resuming.operator ?? 'an unknown operator'}
          costLimit={costLimit}
          onCancel={() => setResuming(null)}
          onConfirm={confirmResume}
        />
      )}
      {message && (
        <p role="alert" className="text-sm text-destructive">
          {message}
        </p>
      )}
      {runs === null ? (
        <p className="text-muted-foreground">Loading runs…</p>
      ) : (
        <RunTable runs={runs} onResume={(id) => {
            const run = runs.find((r) => r.id === id)
            if (run) askToResume(run)
          }} onTrace={(id) => void openTrace(id)} />
      )}
      {trace && <TraceView trace={trace} />}
    </section>
  )
}
