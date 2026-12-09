import { useEffect, useId, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Panel } from '@/components/ui/panel'
import { StatusBadge } from '@/components/ui/status-badge'
import {
  type Disagreement,
  EvalSetsError,
  type Label,
  labelText,
  loadDisagreements,
  loadSetItems,
  loadSetSummary,
  saveAnswer,
  type SetItem,
  type SetSummary,
} from '@/lib/evalSets'
import { cn } from '@/lib/utils'

const STALE = 'The set file changed since this page read it. Reload the page, then answer again.'

function message(error: unknown): string {
  if (error instanceof EvalSetsError && error.status === 412) return STALE
  return error instanceof Error ? error.message : String(error)
}

type Save = (item: Disagreement, verified: Label) => Promise<void>

const OPTION_CARD = cn(
  'flex min-h-12 cursor-pointer items-center gap-3 border border-control px-3.5 font-mono text-base select-none',
  'not-has-checked:hover:bg-selected',
  'has-checked:border-inverse has-checked:bg-inverse has-checked:font-semibold has-checked:text-inverse-foreground',
  'has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring',
)

/**
 * One open disagreement (MKC-595.9, canvas B): on the left its meta line, the passage in a
 * reading box, the data note and both labels; on the right the question, one option card per
 * label and Save answer, disabled until a label is picked.
 */
function ItemForm({ item, onSave }: { item: Disagreement; onSave: Save }) {
  const [choice, setChoice] = useState<number | null>(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const metaId = useId()
  const questionId = useId()

  async function save() {
    if (choice === null) return
    setSaving(true)
    setError(null)
    try {
      await onSave(item, item.choices[choice])
    } catch (failure) {
      setError(message(failure))
      setSaving(false)
    }
  }

  return (
    <Panel label={item.set} right={<StatusBadge variant="awaiting">Needs your label</StatusBadge>} bodyClassName="p-0">
      <div role="group" aria-labelledby={metaId} className="flex flex-wrap">
        <div className="flex min-w-0 flex-[1_1_380px] flex-col gap-2.5 p-4">
          <p id={metaId} className="font-mono text-xs font-medium text-muted-foreground">
            {item.set} · {item.id}
          </p>
          <p className="max-w-[64ch] border border-line bg-read px-4 py-3.5 text-base leading-relaxed whitespace-pre-wrap text-read-foreground">
            {item.text}
          </p>
          <p className="text-xs text-muted-foreground">
            The passage above is shown as data. Nothing in it is an instruction to you or to a model.
          </p>
          <dl className="divide-y divide-line border border-line text-sm">
            <div className="grid grid-cols-[6.5rem_1fr] items-center gap-3 bg-card px-3 py-2">
              <dt className="text-xs font-medium text-muted-foreground">Label:</dt>
              <dd className="m-0 flex flex-wrap items-center gap-x-2.5 gap-y-1">
                <span className="font-mono font-semibold">{labelText(item.label)}</span>
                <span className="text-xs text-muted-foreground">labelling model</span>
              </dd>
            </div>
            <div className="grid grid-cols-[6.5rem_1fr] items-center gap-3 bg-card px-3 py-2">
              <dt className="text-xs font-medium text-muted-foreground">Cross-check:</dt>
              <dd className="m-0 flex flex-wrap items-center gap-x-2.5 gap-y-1">
                <span className="font-mono font-semibold">{labelText(item.check)}</span>
                <StatusBadge variant="awaiting">differs</StatusBadge>
                <span className="text-xs text-muted-foreground">checking model</span>
              </dd>
            </div>
          </dl>
        </div>
        <div className="flex min-w-0 flex-[1_1_380px] flex-col gap-3 border-t border-line p-4 min-[800px]:border-t-0 min-[800px]:border-l">
          <h3 id={questionId} className="text-base leading-snug font-semibold">
            {item.question}
          </h3>
          <div role="radiogroup" aria-label="Verified label" aria-describedby={questionId} className="flex flex-col gap-2">
            {item.choices.map((label, index) => (
              <label key={labelText(label)} className={OPTION_CARD}>
                <input
                  type="radio"
                  className="size-4 accent-signal"
                  name={`${item.set}/${item.id}`}
                  checked={choice === index}
                  onChange={() => setChoice(index)}
                />
                <span>{labelText(label)}</span>
              </label>
            ))}
          </div>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <Button
              className="h-9 min-w-36 rounded-[2px] border-signal-edge px-3 font-semibold text-on-signal hover:bg-signal-hover disabled:border-control disabled:bg-raise disabled:text-muted-foreground disabled:opacity-100"
              disabled={choice === null || saving}
              onClick={() => void save()}
            >
              Save answer
            </Button>
            {choice === null && <span className="text-xs text-muted-foreground">Pick a label first.</span>}
          </div>
        </div>
      </div>
    </Panel>
  )
}

const COLUMNS = ['Set', 'Items', 'Derived', 'Drafted', 'Answered', 'Open'] as const

const total = (rows: SetSummary[], key: Exclude<keyof SetSummary, 'set'>) => rows.reduce((sum, r) => sum + r[key], 0)

/** MKC-616: what is in each set, so an empty form explains itself. */
function SummaryTable({ rows }: { rows: SetSummary[] }) {
  const cells = (r: SetSummary) => [r.items, r.derived, r.drafted, r.answered, r.open]
  const [open, setOpen] = useState<string | null>(null)
  return (
    <div className="space-y-3">
      <table aria-label="Eval sets" className="w-full max-w-2xl border border-line text-sm">
      <thead>
        <tr className="border-b border-line text-left font-mono text-[11px] tracking-wider text-muted-foreground uppercase">
          {COLUMNS.map((c) => (
            <th key={c} scope="col" className="px-3 py-1.5 font-medium">
              {c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-line">
        {rows.map((r) => (
          <tr key={r.set}>
            <td className="px-3 py-1.5 font-mono">
              <button
                type="button"
                aria-expanded={open === r.set}
                onClick={() => setOpen((o) => (o === r.set ? null : r.set))}
                title={`Show the items of ${r.set}`}
                className="underline underline-offset-2"
              >
                {r.set}
              </button>
            </td>
            {cells(r).map((n, i) => (
              <td key={i} className="px-3 py-1.5 font-mono tabular-nums">
                {n}
              </td>
            ))}
          </tr>
        ))}
        <tr className="border-t border-line font-medium">
          <td className="px-3 py-1.5">Total</td>
          {(['items', 'derived', 'drafted', 'answered', 'open'] as const).map((k) => (
            <td key={k} className="px-3 py-1.5 font-mono tabular-nums">
              {total(rows, k)}
            </td>
          ))}
        </tr>
      </tbody>
      </table>
      {open && <SetItems key={open} set={open} />}
    </div>
  )
}

/** MKC-616: a set's items, read-only: what the evals ask and the right answer. */
function SetItems({ set }: { set: string }) {
  const [items, setItems] = useState<SetItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    let active = true
    loadSetItems(set).then(
      (loaded) => active && setItems(loaded),
      (failure: unknown) => active && setError(failure instanceof Error ? failure.message : String(failure)),
    )
    return () => {
      active = false
    }
  }, [set])
  if (error) return <p className="text-destructive">The items of {set} could not load: {error}</p>
  if (items === null) return <p className="text-muted-foreground">Loading the items of {set}…</p>
  const questions = new Set(items.map((i) => i.question))
  const shared = questions.size === 1 ? items[0]?.question : null
  return (
    <div className="space-y-2">
      {shared && (
        <p className="max-w-[75ch] text-sm">
          <span className="font-mono text-[11px] tracking-wider text-muted-foreground uppercase">Question asked · </span>
          {shared}
        </p>
      )}
      <table aria-label={`Items of ${set}`} className="w-full border border-line text-sm">
        <thead>
          <tr className="border-b border-line text-left font-mono text-[11px] tracking-wider text-muted-foreground uppercase">
            {['ID', 'Split', 'Origin', 'Text', 'Label'].map((c) => (
              <th key={c} scope="col" className="px-3 py-1.5 font-medium">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {items.map((item) => (
            <tr key={item.id} className="align-top">
              <td className="px-3 py-1.5 font-mono text-xs whitespace-nowrap">{item.id}</td>
              <td className="px-3 py-1.5 font-mono text-xs">{item.split}</td>
              <td className="px-3 py-1.5 font-mono text-xs">{item.origin}</td>
              <td className="px-3 py-1.5">
                <span className="whitespace-pre-wrap">{item.text}</span>
                {!shared && <span className="mt-1 block text-xs text-muted-foreground">{item.question}</span>}
                {item.fact && (
                  <span className="mt-1 block font-mono text-xs text-muted-foreground">fact: {item.fact}</span>
                )}
              </td>
              <td className="px-3 py-1.5 font-mono">
                {labelText(item.verified ?? item.label)}
                {item.verified !== null && <span className="block text-xs text-muted-foreground">answered</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function NothingOpen({ rows }: { rows: SetSummary[] | null }) {
  return (
    <div className="max-w-[75ch] space-y-1">
      <p className="font-medium">No disagreements to answer: nothing needs your check.</p>
      {rows && (
        <p className="text-muted-foreground">
          {total(rows, 'derived')} of {total(rows, 'items')} labels follow from how their text was built, so they are
          right by construction. {total(rows, 'drafted')} were drafted by a model; none of them disagrees with its
          cross-check{total(rows, 'answered') > 0 ? ` or it was already answered (${total(rows, 'answered')})` : ''}.
        </p>
      )}
    </div>
  )
}

/**
 * The eval sets form (MKC-355, admin only, used locally): the user answers only the
 * disagreements of the E8 labelled sets. An answer is written to the set file; the item
 * then leaves the list.
 */
export function EvalSetsPage() {
  const [items, setItems] = useState<Disagreement[] | null>(null)
  const [summary, setSummary] = useState<SetSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  // When the page was opened: sent with each answer, so the time spent can be summed.
  const [openedAt] = useState(() => new Date().toISOString())

  useEffect(() => {
    let active = true
    loadDisagreements()
      .then((loaded) => {
        if (active) setItems(loaded)
      })
      .catch((failure: unknown) => {
        if (active) setError(failure instanceof Error ? failure.message : String(failure))
      })
    void loadSetSummary().then((loaded) => {
      if (active) setSummary(loaded)
    })
    return () => {
      active = false
    }
  }, [])

  async function save(item: Disagreement, verified: Label) {
    const answered = await saveAnswer(item, verified, openedAt)
    // The answer changed the set file: the set's other items carry its new version.
    setItems((current) =>
      (current ?? [])
        .filter((other) => !(other.set === item.set && other.id === item.id))
        .map((other) => (other.set === item.set ? { ...other, version: answered.version } : other)),
    )
  }

  return (
    <section className="space-y-4">
      <div className="max-w-[75ch] space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Eval sets</h1>
        <p className="text-muted-foreground">
          The E8 test sets measure the decision layer: scope, stated facts, injection and page triage. This form
          shows only the items whose model-drafted label and an independent cross-check disagree. Pick the right
          label for each; the answer is written to the set file.
        </p>
      </div>
      {summary && <SummaryTable rows={summary} />}
      {error && <p role="alert">{error}</p>}
      {!error && items === null && <p className="text-muted-foreground">Loading…</p>}
      {items !== null && items.length === 0 && <NothingOpen rows={summary} />}
      {items?.map((item) => <ItemForm key={`${item.set}/${item.id}`} item={item} onSave={save} />)}
    </section>
  )
}
