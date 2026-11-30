import { useId, useRef, useState } from 'react'

import { RegionImage } from '@/components/review/RegionImage'
import { Button } from '@/components/ui/button'
import {
  type DecisionRequest,
  type Finding,
  type LbsEntry,
  type QueueEntry,
  newKey,
  refusalFindings,
  refusalMessage,
  sendDecision,
} from '@/lib/review'

// MKC-29: one draft beside its source region, with its findings and the decision controls.
// An inferred LBS code is marked (it was never printed by the operator); flagged text and
// checks that did not run are shown, never hidden (decision 97).

function Findings({ title, findings }: { title: string; findings: Finding[] }) {
  if (findings.length === 0) return null
  return (
    <div className="space-y-1">
      <h3 className="font-medium">{title}</h3>
      <ul className="list-disc space-y-1 pl-5 text-sm">
        {findings.map((finding, index) => (
          <li key={index}>
            <code className="font-mono">{finding.code}</code> {finding.message}
          </li>
        ))}
      </ul>
    </div>
  )
}

function LbsCodes({ codes }: { codes: LbsEntry[] }) {
  if (codes.length === 0) return <p className="text-sm text-muted-foreground">No LBS code.</p>
  return (
    <ul className="space-y-1 text-sm">
      {codes.map((entry, index) => (
        <li key={index} className={entry.provenance === 'inferred' ? 'rounded-md bg-amber-100 p-1 dark:bg-amber-900/40' : 'p-1'}>
          <span className="font-mono">{entry.code}</span>{' '}
          {entry.provenance === 'inferred' ? (
            <mark className="rounded bg-amber-300 px-1 font-semibold text-black">inferred</mark>
          ) : (
            <span className="text-muted-foreground">stated</span>
          )}
          {entry.condition ? <span> ({entry.condition})</span> : null}
          {entry.rationale ? <span className="block text-muted-foreground">{entry.rationale}</span> : null}
        </li>
      ))}
    </ul>
  )
}

export function EntryCard({ entry, onDecided }: { entry: QueueEntry; onDecided: (draftId: number) => void }) {
  const reasonId = useId()
  const editId = useId()
  const overrideId = useId()
  const keys = useRef(new Map<string, string>())
  const [reason, setReason] = useState('')
  const [editing, setEditing] = useState(false)
  const [editText, setEditText] = useState('')
  const [override, setOverride] = useState(false)
  const [overrideReason, setOverrideReason] = useState('')
  const [refused, setRefused] = useState<Finding[]>([])
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const { body } = entry

  function withOverride<T extends DecisionRequest>(request: T): T | null {
    if (!override) return request
    if (!overrideReason.trim()) {
      setMessage('Say why you approve despite the errors.')
      return null
    }
    return { ...request, override: true, override_reason: overrideReason }
  }

  async function decide(request: DecisionRequest | null) {
    if (!request) return
    // The same request reuses its key until the server answers, so a retry is never taken twice.
    const fingerprint = JSON.stringify([request, entry.body_hash ?? null])
    const key = keys.current.get(fingerprint) ?? newKey()
    keys.current.set(fingerprint, key)
    setBusy(true)
    setMessage(null)
    try {
      const answer = await sendDecision(entry.draft_id, request, key, entry.body_hash)
      if (!answer.retry) keys.current.delete(fingerprint)
      if (answer.ok) {
        onDecided(entry.draft_id)
        return
      }
      setRefused(refusalFindings(answer.detail))
      setMessage(refusalMessage(answer))
    } finally {
      setBusy(false)
    }
  }

  function onReject() {
    if (!reason.trim()) {
      setMessage('A reject needs a reason.')
      return
    }
    void decide({ action: 'reject', reason })
  }

  function onSaveEdit() {
    let edited: unknown
    try {
      edited = JSON.parse(editText)
    } catch {
      setMessage('The edited draft is not valid JSON.')
      return
    }
    void decide(withOverride({ action: 'edit', edited }))
  }

  function onEdit() {
    setEditText(JSON.stringify(body, null, 2))
    setEditing((open) => !open)
  }

  return (
    <article className="grid gap-4 rounded-xl border p-4 md:grid-cols-2">
      <div>
        <RegionImage path={`/api/review/${entry.draft_id}/region`} alt={`Source region of draft ${entry.draft_id}`} />
      </div>
      <div className="space-y-3">
        <div>
          <h2 className="font-heading text-lg font-semibold">{body.title}</h2>
          <p className="text-sm text-muted-foreground">
            Concept {body.number} · page {body.source?.page} · {body.operator}
            {entry.priority !== null && entry.priority !== undefined ? ` · priority ${entry.priority.toFixed(2)}` : ''}
          </p>
        </div>
        {entry.flagged ? (
          <div role="alert" className="space-y-1 rounded-md border border-destructive p-2 text-sm">
            <p className="font-medium">Flagged: the source text may hold instructions aimed at an AI. Check it before you decide.</p>
            <blockquote className="whitespace-pre-wrap border-l-2 pl-2 text-muted-foreground">{entry.flagged.text}</blockquote>
          </div>
        ) : null}
        {entry.unchecked && entry.unchecked.length > 0 ? (
          <p className="text-sm text-muted-foreground">Not checked: {entry.unchecked.join(', ')}</p>
        ) : null}
        <ul className="list-disc pl-5 text-sm">
          {body.meters.map((meter) => (
            <li key={meter.label}>
              <span className="font-mono">{meter.label}</span> {meter.purpose} ({meter.directions.join(', ')})
              {meter.upstream ? ` under ${meter.upstream}` : ''}
            </li>
          ))}
          {body.components.map((component, index) => (
            <li key={`c${index}`}>
              {component.kind} on {component.attached_to}
            </li>
          ))}
        </ul>
        <LbsCodes codes={body.lbs} />
        <Findings title="Errors" findings={entry.errors ?? []} />
        <Findings title="Warnings" findings={entry.warnings ?? []} />

        <div className="space-y-1">
          <label htmlFor={reasonId} className="block text-sm font-medium">
            Reason (needed to reject)
          </label>
          <textarea
            id={reasonId}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            rows={2}
            className="w-full rounded-md border p-2 text-sm"
          />
        </div>
        {editing ? (
          <div className="space-y-1">
            <label htmlFor={editId} className="block text-sm font-medium">
              Edited draft (JSON)
            </label>
            <textarea
              id={editId}
              value={editText}
              onChange={(event) => setEditText(event.target.value)}
              rows={12}
              className="w-full rounded-md border p-2 font-mono text-xs"
            />
            <Button type="button" size="sm" onClick={onSaveEdit} disabled={busy}>
              Save edit
            </Button>
          </div>
        ) : null}
        {refused.length > 0 ? (
          <div className="space-y-2 rounded-md border border-destructive p-2">
            <Findings title="Refused for these errors" findings={refused} />
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={override} onChange={(event) => setOverride(event.target.checked)} />
              Override the errors
            </label>
            {override ? (
              <div className="space-y-1">
                <label htmlFor={overrideId} className="block text-sm font-medium">
                  Why approve anyway?
                </label>
                <textarea
                  id={overrideId}
                  value={overrideReason}
                  onChange={(event) => setOverrideReason(event.target.value)}
                  rows={2}
                  className="w-full rounded-md border p-2 text-sm"
                />
              </div>
            ) : null}
          </div>
        ) : null}
        {message ? <p className="text-sm text-destructive">{message}</p> : null}
        <div className="flex flex-wrap gap-2">
          <Button type="button" onClick={() => void decide(withOverride({ action: 'approve' }))} disabled={busy}>
            Approve
          </Button>
          <Button type="button" variant="outline" onClick={onEdit} disabled={busy}>
            Edit
          </Button>
          <Button type="button" variant="destructive" onClick={onReject} disabled={busy}>
            Reject
          </Button>
        </div>
      </div>
    </article>
  )
}
