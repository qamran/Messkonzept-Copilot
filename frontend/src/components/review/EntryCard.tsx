import { useId, useRef, useState } from 'react'

import { LabelForm } from '@/components/review/LabelForm'
import { ReviewCard } from '@/components/review/ReviewCard'
import { Button } from '@/components/ui/button'
import {
  checkForm,
  type FieldErrors,
  LabelRefused,
  type LabelFormState,
  serverErrors,
  toForm,
  toLabel,
} from '@/lib/messkonzept'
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
// MKC-30.20 (the user's approval pass, 01.12.2026): "Edit" opens the label form filled with the
// draft (no raw JSON); "Save edit" checks the form, then sends it as the edit; the decision
// API's 422 shows at its field. No second reading, gold item or blind label is shown here.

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

/** MKC-393 item 4: a condition or rationale as text; an odd stored value is shown as JSON. */
function asText(value: unknown): string {
  if (value === null || value === undefined || value === '') return ''
  return typeof value === 'string' ? value : JSON.stringify(value)
}

/** MKC-393 item 4: only a code that says "stated" reads "stated"; anything but "stated" or
 * "inferred" reads "provenance missing", never "stated". */
function ProvenanceMark({ provenance }: { provenance: unknown }) {
  if (provenance === 'inferred') return <mark className="rounded bg-amber-300 px-1 font-semibold text-black">inferred</mark>
  if (provenance === 'stated') return <span className="text-muted-foreground">stated</span>
  return <span className="font-medium text-destructive">provenance missing</span>
}

export function LbsCodes({ codes }: { codes: LbsEntry[] }) {
  if (codes.length === 0) return <p className="text-sm text-muted-foreground">No LBS code.</p>
  return (
    <ul className="space-y-1 text-sm">
      {codes.map((entry, index) => {
        const condition = asText(entry.condition)
        const rationale = asText(entry.rationale)
        return (
          <li key={index} className={entry.provenance === 'inferred' ? 'rounded-md bg-amber-100 p-1 dark:bg-amber-900/40' : 'p-1'}>
            <span className="font-mono">{asText(entry.code)}</span> <ProvenanceMark provenance={entry.provenance} />
            {condition ? <span> ({condition})</span> : null}
            {rationale ? <span className="block text-muted-foreground">{rationale}</span> : null}
          </li>
        )
      })}
    </ul>
  )
}

export function EntryCard({ entry, onDecided }: { entry: QueueEntry; onDecided: (draftId: number) => void }) {
  const reasonId = useId()
  const overrideId = useId()
  const keys = useRef(new Map<string, string>())
  const [reason, setReason] = useState('')
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState<LabelFormState | null>(null)
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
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
      setFieldErrors(Array.isArray(answer.detail) ? serverErrors(new LabelRefused(answer.status, answer.detail)) : {})
      setMessage(Array.isArray(answer.detail) ? 'The server refused the edit; see the marked fields.' : refusalMessage(answer))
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
    if (!form) return
    const found = checkForm(form)
    setFieldErrors(found)
    if (Object.keys(found).length > 0) {
      setMessage('Fix the marked fields first.')
      return
    }
    void decide(withOverride({ action: 'edit', edited: toLabel(form) }))
  }

  function onEdit() {
    setForm((current) => current ?? toForm(body))
    setEditing((open) => !open)
  }

  return (
    <ReviewCard
      heading={body.title}
      regionPath={`/api/review/${entry.draft_id}/region`}
      regionAlt={`Source region of draft ${entry.draft_id}`}
      meta={
        <p className="flex flex-wrap gap-x-4 gap-y-0.5 text-sm text-muted-foreground">
          <span>Concept {body.number}</span>
          <span>Page {body.source?.page}</span>
          <span>{body.operator}</span>
          {entry.priority !== null && entry.priority !== undefined ? <span>Priority {entry.priority.toFixed(2)}</span> : null}
        </p>
      }
    >
      <div className="space-y-3">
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
        {message && !editing ? <p className="text-sm text-destructive">{message}</p> : null}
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
        {editing && form ? (
          <div className="space-y-4 rounded-lg border p-3">
            <h3 className="text-base font-semibold">Edit the draft</h3>
            <LabelForm value={form} onChange={setForm} errors={fieldErrors} />
            <div className="flex flex-wrap items-center gap-3 border-t pt-3">
              <Button type="button" onClick={onSaveEdit} disabled={busy}>
                Save edit
              </Button>
              {message ? <p className="text-sm text-destructive">{message}</p> : null}
            </div>
          </div>
        ) : null}
      </div>
    </ReviewCard>
  )
}
