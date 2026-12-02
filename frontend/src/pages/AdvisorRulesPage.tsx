import { useEffect, useId, useState, type ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import {
  listLbs,
  listRules,
  sendToReview,
  verifyRule,
  type LbsOption,
  type RuleBody,
  type RuleRow,
  type RuleWhen,
} from '@/lib/advisorRules'
import { COMPONENT_KINDS, PURPOSES } from '@/lib/messkonzept'

// MKC-37 (new ruling 1, decisions 108 to 110): the user reviews only the rule rows the two
// models disagree on (`needs_review`), in a form, never as JSON. Derived rows follow the
// catalogue; a machine-verified row can be sent to review, and is then verified here too.

function message(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}

type YesNo = '' | 'yes' | 'no'

function yesNo(value: boolean | null): YesNo {
  return value === null ? '' : value ? 'yes' : 'no'
}

function fromYesNo(value: string): boolean | null {
  return value === '' ? null : value === 'yes'
}

function toggle(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value]
}

function bodyOf(row: RuleRow): RuleBody {
  const w = row.when
  return {
    title: row.title,
    when: {
      pv: w.pv ?? null,
      feed_in: w.feed_in ?? null,
      generation_metered: w.generation_metered ?? null,
      battery: w.battery ?? null,
      battery_inverter: w.battery_inverter ?? null,
      sve: w.sve ?? null,
      sve_modul14a: w.sve_modul14a ?? null,
      extra_households: w.extra_households ?? null,
    },
    lbs: [...row.lbs],
    concept: {
      meter_purposes: [...(row.concept.meter_purposes ?? [])],
      no_meter_purposes: [...(row.concept.no_meter_purposes ?? [])],
      components: [...(row.concept.components ?? [])],
      no_components: [...(row.concept.no_components ?? [])],
    },
  }
}

function Field({ label, children }: { label: string; children: (id: string) => ReactNode }) {
  const id = useId()
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-medium">
        {label}
      </label>
      {children(id)}
    </div>
  )
}

const SELECT = 'rounded-md border bg-background px-2 py-1'

function Choice({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string
  options: Array<[string, string]>
  onChange: (value: string) => void
}) {
  return (
    <Field label={label}>
      {(id) => (
        <select id={id} value={value} onChange={(event) => onChange(event.target.value)} className={SELECT}>
          <option value="">Any</option>
          {options.map(([optionValue, text]) => (
            <option key={optionValue} value={optionValue}>
              {text}
            </option>
          ))}
        </select>
      )}
    </Field>
  )
}

const YES_NO: Array<[string, string]> = [
  ['yes', 'Yes'],
  ['no', 'No'],
]

function Checks({
  legend,
  options,
  checked,
  onToggle,
}: {
  legend: string
  options: Array<[string, string]>
  checked: string[]
  onToggle: (value: string) => void
}) {
  return (
    <fieldset className="space-y-1">
      <legend className="text-sm font-medium">{legend}</legend>
      {options.map(([value, text]) => (
        <label key={value} className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={checked.includes(value)} onChange={() => onToggle(value)} />
          {text}
        </label>
      ))}
    </fieldset>
  )
}

const PURPOSE_OPTIONS: Array<[string, string]> = PURPOSES.map((p) => [p, p])
const KIND_OPTIONS: Array<[string, string]> = COMPONENT_KINDS.map((k) => [k.value, `${k.value} ${k.name}`])

function Provenance({ row }: { row: RuleRow }) {
  const p = row.provenance
  return (
    <div className="space-y-1 text-sm text-muted-foreground">
      <p>Sources: {p.sources.join(', ')}</p>
      {p.drafted_by && <p>Drafted by {p.drafted_by}</p>}
      {p.checked_by && <p>Checked by {p.checked_by}</p>}
      {row.review_requested_by && <p>Sent to review by {row.review_requested_by}</p>}
      {row.review_reason && <p>Why it needs review: {row.review_reason}</p>}
      {p.citation && (
        <>
          <p>Cited text, page {p.citation.page}</p>
          <blockquote className="border-l-2 pl-2 italic">{p.citation.quote}</blockquote>
        </>
      )}
    </div>
  )
}

function RuleForm({ row, lbs, onVerified }: { row: RuleRow; lbs: LbsOption[]; onVerified: (row: RuleRow) => void }) {
  const headingId = useId()
  const [body, setBody] = useState<RuleBody>(() => bodyOf(row))
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const done = row.status === 'human_verified'

  function setWhen<K extends keyof RuleWhen>(key: K, value: RuleWhen[K]) {
    setBody((current) => ({ ...current, when: { ...current.when, [key]: value } }))
  }

  function toggleNeed(key: keyof RuleBody['concept'], value: string) {
    setBody((current) => ({ ...current, concept: { ...current.concept, [key]: toggle(current.concept[key], value) } }))
  }

  async function onVerify() {
    setBusy(true)
    setError(null)
    try {
      onVerified(await verifyRule(row.id, body))
    } catch (caught) {
      setError(message(caught))
    } finally {
      setBusy(false)
    }
  }

  const w = body.when
  return (
    <section aria-labelledby={headingId} className="space-y-4 rounded-lg border p-4">
      <h2 id={headingId} className="font-heading text-lg font-semibold">
        {row.title}
      </h2>
      <Provenance row={row} />
      <Field label="Title">
        {(id) => (
          <input
            id={id}
            value={body.title}
            onChange={(event) => setBody((current) => ({ ...current, title: event.target.value }))}
            className="w-full rounded-md border bg-background px-2 py-1"
          />
        )}
      </Field>
      <div className="grid gap-3 sm:grid-cols-2">
        <Choice label="PV" value={yesNo(w.pv)} options={YES_NO} onChange={(v) => setWhen('pv', fromYesNo(v))} />
        <Choice
          label="Feed-in"
          value={w.feed_in ?? ''}
          options={[
            ['surplus', 'Surplus'],
            ['full', 'Full'],
          ]}
          onChange={(v) => setWhen('feed_in', v === '' ? null : (v as 'surplus' | 'full'))}
        />
        <Choice
          label="Generation metered"
          value={yesNo(w.generation_metered)}
          options={YES_NO}
          onChange={(v) => setWhen('generation_metered', fromYesNo(v))}
        />
        <Choice label="Battery" value={yesNo(w.battery)} options={YES_NO} onChange={(v) => setWhen('battery', fromYesNo(v))} />
        <Choice
          label="Battery inverter"
          value={w.battery_inverter ?? ''}
          options={[
            ['shared', 'Shared with the PV'],
            ['separate', 'Its own'],
          ]}
          onChange={(v) => setWhen('battery_inverter', v === '' ? null : (v as 'shared' | 'separate'))}
        />
        <Choice
          label="Controllable consumer"
          value={yesNo(w.sve)}
          options={YES_NO}
          onChange={(v) => setWhen('sve', fromYesNo(v))}
        />
        <Choice
          label="§14a module"
          value={w.sve_modul14a === null ? '' : String(w.sve_modul14a)}
          options={[
            ['1', 'Modul 1'],
            ['2', 'Modul 2'],
          ]}
          onChange={(v) => setWhen('sve_modul14a', v === '' ? null : (Number(v) as 1 | 2))}
        />
        <Choice
          label="Extra households"
          value={yesNo(w.extra_households)}
          options={YES_NO}
          onChange={(v) => setWhen('extra_households', fromYesNo(v))}
        />
      </div>
      <Checks
        legend="LBS codes"
        options={lbs.map((o) => [o.code, `${o.code} ${o.bezeichnung}`])}
        checked={body.lbs}
        onToggle={(code) => setBody((current) => ({ ...current, lbs: toggle(current.lbs, code) }))}
      />
      <div className="grid gap-3 sm:grid-cols-2">
        <Checks
          legend="Required meters"
          options={PURPOSE_OPTIONS}
          checked={body.concept.meter_purposes}
          onToggle={(v) => toggleNeed('meter_purposes', v)}
        />
        <Checks
          legend="Excluded meters"
          options={PURPOSE_OPTIONS}
          checked={body.concept.no_meter_purposes}
          onToggle={(v) => toggleNeed('no_meter_purposes', v)}
        />
        <Checks
          legend="Required components"
          options={KIND_OPTIONS}
          checked={body.concept.components}
          onToggle={(v) => toggleNeed('components', v)}
        />
        <Checks
          legend="Excluded components"
          options={KIND_OPTIONS}
          checked={body.concept.no_components}
          onToggle={(v) => toggleNeed('no_components', v)}
        />
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {done && row.verified_at ? (
        <p className="text-sm">
          Verified by {row.verified_by} at <time dateTime={row.verified_at}>{row.verified_at}</time>
        </p>
      ) : (
        <Button type="button" onClick={onVerify} disabled={busy}>
          Verify
        </Button>
      )}
    </section>
  )
}

function MachineRows({ rows, onSent }: { rows: RuleRow[]; onSent: (row: RuleRow) => void }) {
  const [error, setError] = useState<string | null>(null)

  async function onSend(id: string) {
    setError(null)
    try {
      onSent(await sendToReview(id))
    } catch (caught) {
      setError(message(caught))
    }
  }

  if (rows.length === 0) return null
  return (
    <div className="space-y-2">
      <h2 className="font-heading text-lg font-semibold">Checked by two models</h2>
      <p className="text-sm text-muted-foreground">
        Both models agreed and the quote is on the cited page. Send a row to review to check it yourself.
      </p>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <ul className="space-y-2">
        {rows.map((row) => (
          <li key={row.id} className="flex flex-wrap items-center gap-3 rounded-md border p-2 text-sm">
            <span className="font-medium">{row.title}</span>
            <Button type="button" variant="outline" onClick={() => onSend(row.id)} aria-label={`Send to review: ${row.title}`}>
              Send to review
            </Button>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function AdvisorRulesPage() {
  const [rows, setRows] = useState<RuleRow[] | null>(null)
  const [lbs, setLbs] = useState<LbsOption[]>([])
  const [reviewed, setReviewed] = useState<string[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let live = true
    Promise.all([listRules(), listLbs()])
      .then(([loadedRows, options]) => {
        if (!live) return
        setRows(loadedRows)
        setLbs(options)
      })
      .catch((caught: unknown) => {
        if (live) setError(message(caught))
      })
    return () => {
      live = false
    }
  }, [])

  function replace(updated: RuleRow) {
    setRows((current) => (current ?? []).map((row) => (row.id === updated.id ? updated : row)))
  }

  const shown = (rows ?? []).filter((row) => row.status === 'needs_review' || reviewed.includes(row.id))
  const machine = (rows ?? []).filter((row) => row.status === 'machine_verified')
  return (
    <section className="space-y-6">
      <h1 className="font-heading text-2xl font-semibold">Rule table</h1>
      <p className="text-sm text-muted-foreground">
        Rows derived from the approved catalogue need no review. Only the rows the two models disagree on, or whose quote
        is not on the cited page, are verified here.
      </p>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {rows !== null && shown.length === 0 && <p>No rows need review.</p>}
      {shown.map((row) => (
        <RuleForm
          key={row.id}
          row={row}
          lbs={lbs}
          onVerified={(verified) => {
            setReviewed((ids) => [...ids, verified.id])
            replace(verified)
          }}
        />
      ))}
      {rows !== null && <MachineRows rows={machine} onSent={replace} />}
    </section>
  )
}
