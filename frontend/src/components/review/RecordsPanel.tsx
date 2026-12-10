import { Component, type ReactNode, useContext, useEffect, useRef, useState } from 'react'

import { SourceLink } from '@/components/catalogue/SourceLink'
import { LbsCodes } from '@/components/review/EntryCard'
import { LabelForm } from '@/components/review/LabelForm'
import { MasterDetail } from '@/components/review/MasterDetail'
import { Button } from '@/components/ui/button'
import { Panel } from '@/components/ui/panel'
import {
  type Catalogue,
  fetchCatalogue,
  fetchRecord,
  type InvalidBody,
  invalidBodyOf,
  type RecordDetail,
  type RecordHistoryEntry,
  reviseRecord,
} from '@/lib/catalogue'
import { CurrentUser, verifierName } from '@/lib/currentUser'
import {
  checkForm,
  checkKey,
  type FieldErrors,
  type KeyEntry,
  keyEntryOf,
  LabelRefused,
  type LabelFormState,
  serverErrors,
  toForm,
  toLabel,
  withKey,
} from '@/lib/messkonzept'
import { type Finding, type LbsEntry, refusalFindings } from '@/lib/review'
import { isRecordBody } from '@/lib/recordBody'
import { readParam, writeParams } from '@/lib/urlState'

// MKC-288 (decisions 139 to 141): the committed catalogue records in /review, one at a time
// beside their list. A record is shown read-only with its earlier bodies; "Revise" opens the label
// form filled with it (a form, not JSON) and "Save revision" sends the whole body with `If-Match`
// on the hash that was read. The reviser's submit is the approval; no queue decision is sent.
// MKC-595.6 (direction B): the record and its earlier bodies sit in `Panel`s; 2 px radius.
// MKC-657: the card links the record's stored PDF at its page (`SourceLink`, as the review queue
// does, MKC-617), only when the body names a numeric page and the record's document is known.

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
const texts = (value: unknown): string[] => (Array.isArray(value) ? value.map(shown).filter(Boolean) : [])

/** MKC-393 item 4: a stored body that is not a record, with its JSON behind a toggle. */
function NotARecord({ body }: { body: unknown }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="space-y-2">
      <p className="text-sm text-destructive">This body is not a valid record; it is kept as stored.</p>
      <Button type="button" variant="outline" size="sm" aria-expanded={open} onClick={() => setOpen((was) => !was)}>
        {open ? 'Hide the stored JSON' : 'Show the stored JSON'}
      </Button>
      {open ? <pre className="max-h-96 overflow-auto rounded-[2px] border border-line bg-raise p-2 font-mono text-xs whitespace-pre-wrap">{JSON.stringify(body, null, 2)}</pre> : null}
    </div>
  )
}

/** MKC-393 item 4: a body that fails to render shows a short error in its place, never a blank page. */
class BodyBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (this.state.failed) {
      return (
        <p role="alert" className="text-sm text-destructive">
          This body could not be shown.
        </p>
      )
    }
    return this.props.children
  }
}

function Section({ title, items }: { title: string; items: ReactNode[] }) {
  if (items.length === 0) return null
  return (
    <div>
      <h4 className="text-xs font-medium tracking-wide text-muted-foreground">{title}</h4>
      <ul className="list-disc pl-5 text-sm">{items}</ul>
    </div>
  )
}

/**
 * A body read-only (review R1; MKC-393 item 3: the whole body): its applications, meters with
 * their types, components, formulas with their provenance, LBS codes (each with its stated or
 * inferred marker) and footnotes; with `meta`, also its concept, page and operator. Never JSON.
 * A stored body that is not a record (decision 141; MKC-393: decided from the body alone,
 * decision 189), or one the caller knows is invalid, is named as such with its JSON behind a
 * toggle, never shown as a sparse record.
 */
function RecordBody({ body, meta = false, invalid = false }: { body: unknown; meta?: boolean; invalid?: boolean }) {
  if (invalid || !isFields(body) || !isRecordBody(body)) return <NotARecord body={body} />
  const source = isFields(body.source) ? body.source : {}
  return (
    <div className="space-y-2">
      {meta ? (
        <p className="flex flex-wrap gap-x-4 gap-y-0.5 text-sm text-muted-foreground">
          <span>Concept {shown(body.number)}</span>
          <span>Page {shown(source.page)}</span>
          <span>{shown(body.operator)}</span>
        </p>
      ) : null}
      <Section title="Applications" items={texts(body.applications).map((text, index) => <li key={index}>{text}</li>)} />
      <Section
        title="Meters and components"
        items={[
          ...fieldsIn(body.meters).map((meter, index) => (
            <li key={`m${index}`}>
              <span className="font-mono">{shown(meter.label)}</span> {shown(meter.purpose)}
              {Array.isArray(meter.directions) ? ` (${meter.directions.map(shown).join(', ')})` : ''}
              {meter.upstream ? ` under ${shown(meter.upstream)}` : ''}
              {fieldsIn(meter.types).length > 0
                ? `; types: ${fieldsIn(meter.types)
                    .map((t) => `${shown(t.band)}: ${shown(t.type)}`)
                    .join('; ')}`
                : ''}
            </li>
          )),
          ...fieldsIn(body.components).map((component, index) => (
            <li key={`c${index}`}>
              {shown(component.kind)} on {shown(component.attached_to)}
            </li>
          )),
        ]}
      />
      <Section
        title="Formulas"
        items={fieldsIn(body.formulas).map((formula, index) => (
          <li key={index}>
            <span className="font-mono">{shown(formula.expression)}</span> ({shown(formula.provenance)})
          </li>
        ))}
      />
      <LbsCodes codes={fieldsIn(body.lbs) as unknown as LbsEntry[]} />
      <Section title="Footnotes" items={texts(body.footnotes).map((text, index) => <li key={index}>{text}</li>)} />
    </div>
  )
}

function HistoryEntry({ entry }: { entry: RecordHistoryEntry }) {
  const me = useContext(CurrentUser)
  const [open, setOpen] = useState(false)
  return (
    <li className="space-y-2 rounded-[2px] border border-line p-2">
      <span className="block font-medium">{titleOf(entry.body)}</span>
      <span className="block text-muted-foreground">
        Approved by {verifierName(entry.approved_by, me)} on {when(entry.approved_at)}; revised by{' '}
        {verifierName(entry.revised_by, me)} on {when(entry.revised_at)}
      </span>
      <Button type="button" variant="outline" size="sm" aria-expanded={open} onClick={() => setOpen((was) => !was)}>
        {open ? 'Hide this body' : 'Show this body'}
      </Button>
      {open ? (
        <section aria-label={`Earlier body: ${titleOf(entry.body)}`} className="rounded-[2px] border border-line bg-read p-2 text-read-foreground">
          <BodyBoundary>
            <RecordBody body={entry.body} meta />
          </BodyBoundary>
        </section>
      ) : null}
    </li>
  )
}

function History({ history }: { history: RecordHistoryEntry[] }) {
  if (history.length === 0) return <p className="text-sm text-muted-foreground">No earlier bodies.</p>
  return (
    <Panel label="Earlier bodies" headingLevel={3}>
      <ol aria-label="History" className="space-y-1 text-sm">
        {history.map((entry) => (
          <HistoryEntry key={`${entry.body_hash}-${entry.revised_at}`} entry={entry} />
        ))}
      </ol>
    </Panel>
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

/** One record as the card shows it: a committed record (`GET /api/catalogue/{id}`), or one whose
 * stored body is invalid (MKC-393 item 5: the 409's `body` and `body_hash`; no approval or history). */
interface Shown {
  record_id: number
  concept_key: string
  /** The record's document hash ('' when unknown); fills an entered key (MKC-488 item 1). */
  document: string
  body: unknown
  body_hash: string
  invalid: boolean
  approval: { by: string; at: string } | null
  history: RecordHistoryEntry[]
}

function fromRecord(record: RecordDetail): Shown {
  return {
    record_id: record.record_id,
    concept_key: record.concept_key,
    document: record.document_hash,
    body: record.body,
    body_hash: record.body_hash,
    invalid: false,
    approval: { by: record.approved_by, at: record.approved_at },
    history: record.history,
  }
}

function fromInvalid(listed: Pick<Listed, 'record_id' | 'concept_key' | 'document'>, invalid: InvalidBody): Shown {
  return {
    record_id: listed.record_id,
    concept_key: listed.concept_key,
    document: listed.document,
    body: invalid.body,
    body_hash: invalid.body_hash,
    invalid: true,
    approval: null,
    history: [],
  }
}

function RecordCard({ record, onRevised }: { record: Shown; onRevised: (record: RecordDetail) => void }) {
  const me = useContext(CurrentUser)
  const [form, setForm] = useState<LabelFormState | null>(null)
  const [key, setKey] = useState<KeyEntry | null>(null)
  const [errors, setErrors] = useState<FieldErrors>({})
  const [findings, setFindings] = useState<Finding[]>([])
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const { body } = record
  const fields = isFields(body) ? body : {}
  const source = isFields(fields.source) ? fields.source : {}
  // MKC-488 item 1 (decision 207; review round 1 F1, ruling B11): an invalid record's key is
  // entered in the form, filled from the stored key where it can be read (a readable key can still
  // hold a wrong page); the server checks it against the record's key. Every record is revisable.
  const keyed = record.invalid

  function close() {
    setForm(null)
    setKey(null)
  }

  async function onSave() {
    if (!form) return
    const found = { ...checkForm(form), ...(key ? checkKey(key) : {}) }
    setErrors(found)
    setFindings([])
    if (Object.keys(found).length > 0) {
      setMessage('Fix the marked fields first.')
      return
    }
    setBusy(true)
    setMessage(null)
    try {
      const label = key ? withKey(toLabel(form), key) : toLabel(form)
      const saved = await reviseRecord(record.record_id, label, record.body_hash)
      close()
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
    <article className="space-y-3">
      <header className="space-y-1">
        <h2 className="text-xl leading-tight font-semibold break-words">{titleOf(body)}</h2>
        <p className="flex flex-wrap gap-x-4 gap-y-0.5 text-sm text-muted-foreground">
          <span>Concept {record.concept_key}</span>
          <span>Page {shown(source.page) || '?'}</span>
          <span>{shown(fields.operator)}</span>
          {typeof source.page === 'number' && record.document ? <SourceLink document={record.document} page={source.page} /> : null}
          {record.approval ? (
            <span>
              Approved by {verifierName(record.approval.by, me)} on {when(record.approval.at)}
            </span>
          ) : null}
        </p>
      </header>
      <Panel label="Current body" headingLevel={3} bodyClassName="space-y-4 p-3 sm:p-4">
        <BodyBoundary key={record.body_hash}>
          <RecordBody body={body} invalid={record.invalid} />
        </BodyBoundary>
        {form ? (
          <div className="space-y-4 rounded-[2px] border border-control p-3">
            <h4 className="text-base font-semibold">Revise the record</h4>
            <LabelForm value={form} onChange={setForm} errors={errors} keyEntry={key ? { value: key, onChange: setKey } : undefined} />
          </div>
        ) : null}
        <div className="flex flex-wrap items-center gap-3">
          {form ? (
            <>
              <Button type="button" className="border-signal-edge" onClick={() => void onSave()} disabled={busy}>
                Save revision
              </Button>
              <Button type="button" variant="outline" onClick={close} disabled={busy}>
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
                setKey(keyed ? keyEntryOf(body, record.concept_key, record.document) : null)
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
      </Panel>
      {record.invalid ? null : <History history={record.history} />}
    </article>
  )
}

interface Listed {
  record_id: number
  concept_key: string
  label: string
  title: string
  operator: string
  /** The document hash of an invalid record (from the catalogue's `invalid`); '' otherwise. */
  document: string
  /** MKC-393 item 5: named in the catalogue's `invalid`, so not in the lists. */
  invalid: boolean
}

function listedOf(catalogue: Catalogue): Listed[] {
  const valid = catalogue.operators.flatMap((o) =>
    o.concepts.map((c) => ({ record_id: c.record_id, concept_key: c.concept_key, label: c.number, title: c.title, operator: o.operator_id, document: '', invalid: false })),
  )
  const invalid = (catalogue.invalid ?? []).map((r) => ({
    record_id: r.record_id,
    concept_key: r.concept_key,
    label: r.concept_key,
    title: 'Stored body not readable as a record',
    operator: '',
    document: r.document,
    invalid: true,
  }))
  return [...valid, ...invalid]
}

export function RecordsPanel() {
  const [records, setRecords] = useState<Listed[] | null>(null)
  const [details, setDetails] = useState<Record<string, Shown>>({})
  const [selected, setSelected] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [failed, setFailed] = useState<Record<string, string>>({})
  const requested = useRef(new Set<string>())

  useEffect(() => {
    let active = true
    fetchCatalogue()
      .then((catalogue) => {
        if (!active) return
        const listed = listedOf(catalogue)
        setRecords(listed)
        const wanted = readParam('key')
        const start = listed.find((r) => String(r.record_id) === wanted) ?? listed[0]
        if (start) setSelected(String(start.record_id))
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
    const listed = records?.find((r) => String(r.record_id) === selected)
    const known = { record_id: Number(selected), concept_key: listed?.concept_key ?? '', document: listed?.document ?? '' }
    fetchRecord(Number(selected))
      .then((detail) => setDetails((all) => ({ ...all, [selected]: fromRecord(detail) })))
      .catch((caught: unknown) => {
        // MKC-393 item 5: an invalid stored body is a known state, shown with its body.
        const invalid = invalidBodyOf(caught)
        if (invalid) {
          setDetails((all) => ({ ...all, [selected]: fromInvalid(known, invalid) }))
          return
        }
        // Review N3: the error stands in place of this record only; the list stays.
        requested.current.delete(selected)
        setFailed((all) => ({ ...all, [selected]: caught instanceof Error ? caught.message : String(caught) }))
      })
  }, [selected, records])

  function select(key: string) {
    setSelected(key)
    writeParams({ mode: 'records', key })
  }

  if (error) return <p className="text-destructive">{error}</p>
  if (!records) return <p className="text-muted-foreground">Loading the catalogue records…</p>
  if (records.length === 0 || selected === null) return <p className="text-muted-foreground">No committed records yet.</p>
  const record = details[selected]
  if (!record && !failed[selected] && Object.keys(details).length === 0) return <p className="text-muted-foreground">Loading the record…</p>
  // MKC-488 item 3 (decision 209): a record counts as invalid only while the page holds it as
  // invalid; a revised record's detail is valid, so the count follows without a reload.
  const isInvalid = (listed: Listed) => details[String(listed.record_id)]?.invalid ?? listed.invalid
  const invalidCount = records.filter(isInvalid).length
  const count = records.length - invalidCount

  return (
    <MasterDetail
      name="Catalogue records"
      items={records.map((listed) => {
        const key = String(listed.record_id)
        const detail = details[key]
        const invalid = isInvalid(listed)
        const operator = listed.operator || (detail && isFields(detail.body) ? shown(detail.body.operator) : '')
        return {
          key,
          label: `Concept ${listed.label}`,
          detail: detail ? titleOf(detail.body) : listed.title,
          status: invalid ? 'invalid' : operator,
          done: !invalid,
          variant: invalid ? ('failed' as const) : undefined,
        }
      })}
      selected={selected}
      onSelect={select}
      progress={`${count} ${count === 1 ? 'committed record' : 'committed records'}${invalidCount > 0 ? `, ${invalidCount} invalid` : ''}`}
    >
      {failed[selected] && !record ? (
        <p role="alert" className="text-destructive">
          {failed[selected]}
        </p>
      ) : record ? (
        <RecordCard
          key={record.record_id}
          record={record}
          onRevised={(saved) => setDetails((all) => ({ ...all, [String(saved.record_id)]: fromRecord(saved) }))}
        />
      ) : (
        <p className="text-muted-foreground">Loading the record…</p>
      )}
    </MasterDetail>
  )
}
