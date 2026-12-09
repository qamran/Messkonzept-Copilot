import { type ReactNode, useId, useRef, useState } from 'react'

import { SourceLink } from '@/components/catalogue/SourceLink'
import { LabelForm } from '@/components/review/LabelForm'
import { ReviewCard } from '@/components/review/ReviewCard'
import { Button } from '@/components/ui/button'
import { LbsCode, type LbsProvenance } from '@/components/ui/lbs-code'
import { Panel } from '@/components/ui/panel'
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
  fetchDraftDocument,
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
// MKC-595.6 (direction B): each code an `LbsCode`; an inferred one is unmistakable (brackets, a
// dashed underline, a dashed "inferred" mark, a dashed box and "The operator does not print this
// code."). Approve is the amber primary; Reject still needs its reason. No side stripes.

function Findings({ title, findings }: { title: string; findings: Finding[] }) {
  if (findings.length === 0) return null
  return (
    <div className="space-y-1">
      <h4 className="text-sm font-semibold">{title}</h4>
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
function provenanceOf(value: unknown): LbsProvenance | null {
  return value === 'stated' || value === 'inferred' ? value : null
}

export function LbsCodes({ codes }: { codes: LbsEntry[] }) {
  if (codes.length === 0) return <p className="text-sm text-muted-foreground">No LBS code.</p>
  return (
    <ul className="space-y-1.5 text-sm">
      {codes.map((entry, index) => {
        const code = asText(entry.code)
        const provenance = provenanceOf(entry.provenance)
        const condition = asText(entry.condition)
        const rationale = asText(entry.rationale)
        return (
          <li
            key={index}
            className={`space-y-1 rounded-[2px] border p-2 ${provenance === 'inferred' ? 'border-dashed border-control' : 'border-transparent'}`}
          >
            <span className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              {provenance ? (
                <LbsCode code={code} provenance={provenance} tagAs={provenance === 'inferred' ? 'mark' : 'span'} />
              ) : (
                <>
                  <span className="font-mono text-sm">{code}</span>
                  <span className="font-medium text-destructive">provenance missing</span>
                </>
              )}
              {condition ? <span>({condition})</span> : null}
            </span>
            {provenance ? (
              <span className="block text-xs text-muted-foreground">
                {provenance === 'inferred' ? 'The operator does not print this code.' : 'The operator prints this code.'}
              </span>
            ) : null}
            {rationale ? <span className="block text-muted-foreground">{rationale}</span> : null}
          </li>
        )
      })}
    </ul>
  )
}

/** A small label above a group of read-only values (canvas B's field labels). */
function FieldLabel({ children }: { children: ReactNode }) {
  return <p className="text-xs font-medium tracking-wide text-muted-foreground">{children}</p>
}

const INPUT =
  'w-full rounded-[2px] border border-control bg-background p-2 text-sm text-foreground caret-signal-ink outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/40'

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
          {/* MKC-617 (the user, 09.12.2026): our stored copy first, the operator's PDF beside it. */}
          {typeof body.source?.page === 'number' ? (
            <>
              <SourceLink
                document={entry.document_hash}
                page={body.source.page}
                fetchStored={() => fetchDraftDocument(entry.draft_id)}
              />
              {entry.source_url ? (
                <SourceLink document={entry.document_hash} page={body.source.page} sourceUrl={entry.source_url} />
              ) : null}
            </>
          ) : null}
        </p>
      }
    >
      <Panel label="Draft record" headingLevel={3} bodyClassName="space-y-3 p-3 sm:p-4">
        {entry.flagged ? (
          <div role="alert" className="space-y-2 rounded-[2px] border border-foreground p-3 text-sm">
            <p className="font-semibold">Flagged: the source text may hold instructions aimed at an AI. Check it before you decide.</p>
            <blockquote className="whitespace-pre-wrap rounded-[2px] border border-line bg-raise p-2 text-muted-foreground">{entry.flagged.text}</blockquote>
          </div>
        ) : null}
        {entry.unchecked && entry.unchecked.length > 0 ? (
          <p className="rounded-[2px] border border-line bg-raise px-3 py-2 text-sm text-ink-2">
            Not checked: {entry.unchecked.join(', ')}
          </p>
        ) : null}
        <FieldLabel>Meters and components</FieldLabel>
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
        <FieldLabel>LBS codes</FieldLabel>
        <LbsCodes codes={body.lbs} />
        <Findings title="Errors" findings={entry.errors ?? []} />
        <Findings title="Warnings" findings={entry.warnings ?? []} />

        <div className="space-y-1 border-t border-line pt-3">
          <label htmlFor={reasonId} className="block text-sm font-medium">
            Reason (needed to reject)
          </label>
          <textarea
            id={reasonId}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            rows={2}
            className={INPUT}
          />
        </div>
        {refused.length > 0 ? (
          <div className="space-y-2 rounded-[2px] border border-destructive p-3">
            <Findings title="Refused for these errors" findings={refused} />
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4 accent-primary"
                checked={override}
                onChange={(event) => setOverride(event.target.checked)}
              />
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
                  className={INPUT}
                />
              </div>
            ) : null}
          </div>
        ) : null}
        {message && !editing ? <p className="text-sm text-destructive">{message}</p> : null}
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            className="min-w-30 border-signal-edge"
            onClick={() => void decide(withOverride({ action: 'approve' }))}
            disabled={busy}
          >
            Approve
          </Button>
          <Button type="button" variant="outline" className="border-control" onClick={onEdit} disabled={busy}>
            Edit
          </Button>
          <Button
            type="button"
            variant="outline"
            className="ml-auto border-control hover:border-inverse hover:bg-inverse hover:text-inverse-foreground dark:hover:border-inverse dark:hover:bg-inverse"
            onClick={onReject}
            disabled={busy}
          >
            Reject
          </Button>
        </div>
        {editing && form ? (
          <div className="space-y-4 rounded-[2px] border border-control p-3">
            <h4 className="text-base font-semibold">Edit the draft</h4>
            <LabelForm value={form} onChange={setForm} errors={fieldErrors} />
            <div className="flex flex-wrap items-center gap-3 border-t border-line pt-3">
              <Button type="button" onClick={onSaveEdit} disabled={busy}>
                Save edit
              </Button>
              {message ? <p className="text-sm text-destructive">{message}</p> : null}
            </div>
          </div>
        ) : null}
      </Panel>
    </ReviewCard>
  )
}
