import { useEffect, useState } from 'react'

import { KeyValueTable } from '@/components/ui/key-value-table'
import { Panel } from '@/components/ui/panel'
import { StateBlock } from '@/components/ui/state-block'
import { formatLocalDateTime } from '@/lib/dateTime'
import { loadOperators, type OperatorEntry } from '@/lib/operators'

// MKC-595.15 (issue #610, decision 288): the "Operators and sources" page, for any signed-in
// user. One panel per operator of `operators.yaml` (`GET /api/operators`): where its
// Messkonzepte come from (the PDF link, opened in a new tab, and the allowed hosts), the
// edition the file names, whether a segmenter exists, the approved records in the catalogue,
// the latest fetched document and the last run. Read only: adding an operator is a code change
// (runbook). Direction B: panels with hairline key-value rows.

const LINK =
  'text-signal-ink underline underline-offset-2 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring break-all'

function Flag({ yes }: { yes: boolean }) {
  return (
    <span
      className={`inline-block border-l-2 px-1.5 font-mono text-xs ${yes ? 'border-success text-success' : 'border-line text-ink-2'}`}
    >
      {yes ? 'yes' : 'no'}
    </span>
  )
}

function editionText(entry: OperatorEntry): string {
  const parts = [
    entry.edition,
    entry.pages != null ? `${entry.pages} pages` : null,
    entry.concepts != null ? `${entry.concepts} concepts` : null,
  ].filter((part): part is string => part != null && part !== '')
  return parts.length > 0 ? parts.join(' · ') : 'not stated'
}

function OperatorPanel({ entry }: { entry: OperatorEntry }) {
  const rows = [
    {
      key: 'Source',
      value: (
        <a href={entry.source_url} target="_blank" rel="noopener noreferrer" className={LINK}>
          Operator&rsquo;s PDF<span className="sr-only"> (opens in a new tab)</span>
        </a>
      ),
    },
    { key: 'Host', value: <span className="font-mono text-xs">{entry.allowed_hosts.join(', ')}</span> },
    { key: 'Edition', value: editionText(entry) },
    ...(entry.checked_by ? [{ key: 'Checked by', value: entry.checked_by }] : []),
    ...(entry.note ? [{ key: 'Note', value: entry.note }] : []),
    { key: 'Segmenter', value: <Flag yes={entry.segmenter} /> },
    { key: 'Records', value: <span className="font-mono tabular-nums">{entry.records}</span> },
    {
      key: 'Latest document',
      value: entry.latest_document ? (
        <span>
          fetched {formatLocalDateTime(entry.latest_document.fetched_at)}
          <span className="block font-mono text-xs text-muted-foreground" title={entry.latest_document.document_hash}>
            {entry.latest_document.document_hash.slice(0, 12)}…
          </span>
        </span>
      ) : (
        <span className="text-muted-foreground">None fetched</span>
      ),
    },
    {
      key: 'Last run',
      value: entry.last_run ? (
        <span>
          <span className="font-mono">Run {entry.last_run.id}</span> · {entry.last_run.state}
          {entry.last_run.started_at && (
            <span className="text-muted-foreground"> · {formatLocalDateTime(entry.last_run.started_at)}</span>
          )}
        </span>
      ) : (
        <span className="text-muted-foreground">No run</span>
      ),
    },
  ]
  return (
    <Panel label={entry.name} right={<span className="font-mono text-xs text-ink-2">{entry.voltage_level}</span>}>
      <KeyValueTable rows={rows} />
    </Panel>
  )
}

export function OperatorsPage() {
  const [operators, setOperators] = useState<OperatorEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let live = true
    loadOperators()
      .then((data) => live && setOperators(data))
      .catch((caught: unknown) => live && setError(caught instanceof Error ? caught.message : String(caught)))
    return () => {
      live = false
    }
  }, [attempt])

  return (
    <section className="space-y-4">
      <h1 className="font-heading text-2xl font-semibold">Operators and sources</h1>
      <p className="max-w-3xl text-sm text-ink-2">
        The grid operators the app supports and where each one&rsquo;s Messkonzepte come from. A run fetches only the
        listed PDF, and only from the listed host. Adding an operator is a code change (see the runbook).
      </p>
      {error != null && operators == null && (
        <StateBlock
          state="error"
          what="operators"
          message={error}
          onRetry={() => {
            setError(null)
            setAttempt((n) => n + 1)
          }}
        />
      )}
      {error == null && operators == null && <StateBlock state="loading" what="operators" />}
      {operators != null && operators.length === 0 && (
        <StateBlock state="empty" message="No operators are configured." />
      )}
      {operators != null && operators.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-2">
          {operators.map((entry) => (
            <OperatorPanel key={entry.id} entry={entry} />
          ))}
        </div>
      )}
    </section>
  )
}
