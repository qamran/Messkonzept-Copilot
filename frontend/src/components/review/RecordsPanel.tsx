import { useContext, useEffect, useRef, useState } from 'react'

import { LbsCodes } from '@/components/review/EntryCard'
import { LabelForm } from '@/components/review/LabelForm'
import { MasterDetail } from '@/components/review/MasterDetail'
import { Button } from '@/components/ui/button'
import { type CatalogueConcept, fetchCatalogue, fetchRecord, type RecordDetail, type RecordHistoryEntry, reviseRecord } from '@/lib/catalogue'
import { CurrentUser, verifierName } from '@/lib/currentUser'
import {
  checkForm,
  type FieldErrors,
  LabelRefused,
  type LabelFormState,
  serverErrors,
  toForm,
  toLabel,
} from '@/lib/messkonzept'
import { type Finding, type LbsEntry, refusalFindings } from '@/lib/review'
import { readParam, writeParams } from '@/lib/urlState'

// MKC-288 (decisions 139 to 141): the committed catalogue records in /review, one at a time
// beside their list. A record is shown read-only with its earlier bodies; "Revise" opens the label
// form filled with it (a form, not JSON) and "Save revision" sends the whole body with `If-Match`
// on the hash that was read. The reviser's submit is the approval; no queue decision is sent.

const CHANGED = 'This record changed elsewhere since it was loaded; reload the page to see it.'

function when(stamp: string): string {
  const date = new Date(stamp)
  return Number.isNaN(date.getTime()) ? stamp : date.toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' })
}

function titleOf(body: unknown): string {
  const title = body && typeof body === 'object' ? (body as { title?: unknown }).title : undefined
  return typeof title === 'string' && title ? title : 'Untitled body'
}

type Fields = Record<string, unknown>
const isFields = (value: unknown): value is Fields => !!value && typeof value === 'object' && !Array.isArray(value)
const fieldsIn = (value: unknown): Fields[] => (Array.isArray(value) ? value.filter(isFields) : [])
const shown = (value: unknown): string => (typeof value === 'string' || typeof value === 'number' ? String(value) : '')

/**
 * A body read-only (review R1): its meters, components and LBS codes, each code with its stated or
 * inferred marker; with `meta`, also its concept, page and operator. Never JSON. A stored body
 * that is not a record (decision 141) is named as such, never a crash.
 */
function RecordBody({ body, meta = false }: { body: unknown; meta?: boolean }) {
  if (!isFields(body)) return <p className="text-sm text-destructive">This body is not a valid record; it is kept as stored.</p>
  const source = isFields(body.source) ? body.source : {}
  const codes = fieldsIn(body.lbs).filter((entry) => typeof entry.code === 'string') as unknown as LbsEntry[]
  return (
    <div className="space-y-2">
      {meta ? (
        <p className="flex flex-wrap gap-x-4 gap-y-0.5 text-sm text-muted-foreground">
          <span>Concept {shown(body.number) || '?'}</span>
          <span>Page {shown(source.page) || '?'}</span>
          <span>{shown(body.operator)}</span>
        </p>
      ) : null}
      <ul className="list-disc pl-5 text-sm">
        {fieldsIn(body.meters).map((meter, index) => (
          <li key={`m${index}`}>
            <span className="font-mono">{shown(meter.label)}</span> {shown(meter.purpose)}
            {Array.isArray(meter.directions) ? ` (${meter.directions.map(shown).join(', ')})` : ''}
            {meter.upstream ? ` under ${shown(meter.upstream)}` : ''}
          </li>
        ))}
        {fieldsIn(body.components).map((component, index) => (
          <li key={`c${index}`}>
            {shown(component.kind)} on {shown(component.attached_to)}
          </li>
        ))}
      </ul>
      <LbsCodes codes={codes} />
    </div>
  )
}

function HistoryEntry({ entry }: { entry: RecordHistoryEntry }) {
  const me = useContext(CurrentUser)
  const [open, setOpen] = useState(false)
  return (
    <li className="space-y-2 rounded-md border p-2">
      <span className="block font-medium">{titleOf(entry.body)}</span>
      <span className="block text-muted-foreground">
        Approved by {verifierName(entry.approved_by, me)} on {when(entry.approved_at)}; revised by{' '}
        {verifierName(entry.revised_by, me)} on {when(entry.revised_at)}
      </span>
      <Button type="button" variant="outline" size="sm" aria-expanded={open} onClick={() => setOpen((was) => !was)}>
        {open ? 'Hide this body' : 'Show this body'}
      </Button>
      {open ? (
        <section aria-label={`Earlier body: ${titleOf(entry.body)}`} className="rounded-md bg-muted/40 p-2">
          <RecordBody body={entry.body} meta />
        </section>
      ) : null}
    </li>
  )
}

function History({ record }: { record: RecordDetail }) {
  if (record.history.length === 0) return <p className="text-sm text-muted-foreground">No earlier bodies.</p>
  return (
    <div className="space-y-1">
      <h3 className="font-medium">Earlier bodies</h3>
      <ol aria-label="History" className="space-y-1 text-sm">
        {record.history.map((entry) => (
          <HistoryEntry key={`${entry.body_hash}-${entry.revised_at}`} entry={entry} />
        ))}
      </ol>
    </div>
  )
}

function Findings({ findings }: { findings: Finding[] }) {
  if (findings.length === 0) return null
  return (
    <ul className="list-disc space-y-1 pl-5 text-sm text-destructive">
      {findings.map((finding, index) => (
        <li key={index}>
          <code className="font-mono">{finding.code}</code> {finding.message}
        </li>
      ))}
    </ul>
  )
}

function RecordCard({ record, onRevised }: { record: RecordDetail; onRevised: (record: RecordDetail) => void }) {
  const me = useContext(CurrentUser)
  const [form, setForm] = useState<LabelFormState | null>(null)
  const [errors, setErrors] = useState<FieldErrors>({})
  const [findings, setFindings] = useState<Finding[]>([])
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const { body } = record

  async function onSave() {
    if (!form) return
    const found = checkForm(form)
    setErrors(found)
    setFindings([])
    if (Object.keys(found).length > 0) {
      setMessage('Fix the marked fields first.')
      return
    }
    setBusy(true)
    setMessage(null)
    try {
      const saved = await reviseRecord(record.record_id, toLabel(form), record.body_hash)
      setForm(null)
      setErrors({})
      setMessage('Record revised.')
      onRevised(saved)
    } catch (caught) {
      if (caught instanceof LabelRefused && caught.status === 412) {
        setMessage(CHANGED)
      } else if (caught instanceof LabelRefused && Array.isArray(caught.detail)) {
        setErrors(serverErrors(caught))
        setMessage('The server refused the revision; see the marked fields.')
      } else if (caught instanceof LabelRefused && refusalFindings(caught.detail).length > 0) {
        setFindings(refusalFindings(caught.detail))
        setMessage('The server refused the revision for these errors:')
      } else {
        setMessage(serverErrors(caught)[''] ?? 'The revision was not saved.')
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="space-y-4 rounded-xl border bg-card p-3 sm:p-5">
      <header className="space-y-1">
        <h2 className="text-lg font-semibold break-words">{titleOf(body)}</h2>
        <p className="flex flex-wrap gap-x-4 gap-y-0.5 text-sm text-muted-foreground">
          <span>Concept {record.concept_key}</span>
          <span>Page {body.source?.page ?? '?'}</span>
          <span>{body.operator}</span>
          <span>
            Approved by {verifierName(record.approved_by, me)} on {when(record.approved_at)}
          </span>
        </p>
      </header>
      <RecordBody body={body} />
      {form ? (
        <div className="space-y-4 rounded-lg border p-3">
          <h3 className="text-base font-semibold">Revise the record</h3>
          <LabelForm value={form} onChange={setForm} errors={errors} />
        </div>
      ) : null}
      <div className="flex flex-wrap items-center gap-3">
        {form ? (
          <>
            <Button type="button" onClick={() => void onSave()} disabled={busy}>
              Save revision
            </Button>
            <Button type="button" variant="outline" onClick={() => setForm(null)} disabled={busy}>
              Cancel
            </Button>
          </>
        ) : (
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              setErrors({})
              setFindings([])
              setMessage(null)
              setForm(toForm(body))
            }}
          >
            Revise
          </Button>
        )}
        {message ? (
          <p className="text-sm" role="status">
            {message}
          </p>
        ) : null}
      </div>
      <Findings findings={findings} />
      <History record={record} />
    </article>
  )
}

interface Listed {
  concept: CatalogueConcept
  operator: string
}

export function RecordsPanel() {
  const [records, setRecords] = useState<Listed[] | null>(null)
  const [details, setDetails] = useState<Record<string, RecordDetail>>({})
  const [selected, setSelected] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [failed, setFailed] = useState<Record<string, string>>({})
  const requested = useRef(new Set<string>())

  useEffect(() => {
    let active = true
    fetchCatalogue()
      .then((catalogue) => {
        if (!active) return
        const listed = catalogue.operators.flatMap((o) => o.concepts.map((concept) => ({ concept, operator: o.operator_id })))
        setRecords(listed)
        const wanted = readParam('key')
        const start = listed.find((r) => String(r.concept.record_id) === wanted) ?? listed[0]
        if (start) setSelected(String(start.concept.record_id))
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : String(caught))
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (selected === null || requested.current.has(selected)) return
    requested.current.add(selected)
    fetchRecord(Number(selected))
      .then((detail) => setDetails((all) => ({ ...all, [selected]: detail })))
      .catch((caught: unknown) => {
        // Review N3: the error stands in place of this record only; the list stays.
        requested.current.delete(selected)
        setFailed((all) => ({ ...all, [selected]: caught instanceof Error ? caught.message : String(caught) }))
      })
  }, [selected])

  function select(key: string) {
    setSelected(key)
    writeParams({ mode: 'records', key })
  }

  if (error) return <p className="text-destructive">{error}</p>
  if (!records) return <p className="text-muted-foreground">Loading the catalogue records…</p>
  if (records.length === 0 || selected === null) return <p className="text-muted-foreground">No committed records yet.</p>
  const record = details[selected]
  if (!record && !failed[selected] && Object.keys(details).length === 0) return <p className="text-muted-foreground">Loading the record…</p>

  return (
    <MasterDetail
      name="Catalogue records"
      items={records.map(({ concept, operator }) => ({
        key: String(concept.record_id),
        label: `Concept ${concept.number}`,
        detail: details[String(concept.record_id)] ? titleOf(details[String(concept.record_id)].body) : concept.title,
        status: operator,
        done: true,
      }))}
      selected={selected}
      onSelect={select}
      progress={`${records.length} ${records.length === 1 ? 'committed record' : 'committed records'}`}
    >
      {failed[selected] && !record ? (
        <p role="alert" className="text-destructive">
          {failed[selected]}
        </p>
      ) : record ? (
        <RecordCard
          key={record.record_id}
          record={record}
          onRevised={(saved) => setDetails((all) => ({ ...all, [String(saved.record_id)]: saved }))}
        />
      ) : (
        <p className="text-muted-foreground">Loading the record…</p>
      )}
    </MasterDetail>
  )
}
