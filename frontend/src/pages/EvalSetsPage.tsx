import { useEffect, useState } from 'react'

import { Button } from '@/components/ui/button'
import { type Disagreement, EvalSetsError, type Label, labelText, loadDisagreements, saveAnswer } from '@/lib/evalSets'

const STALE = 'The set file changed since this page read it. Reload the page, then answer again.'

function message(error: unknown): string {
  if (error instanceof EvalSetsError && error.status === 412) return STALE
  return error instanceof Error ? error.message : String(error)
}

type Save = (item: Disagreement, verified: Label) => Promise<void>

/** One open disagreement: its text, the question, both labels and the user's choice. */
function ItemForm({ item, onSave }: { item: Disagreement; onSave: Save }) {
  const [choice, setChoice] = useState<number | null>(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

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
    <fieldset className="space-y-3 rounded-lg border p-4">
      <legend className="px-1 text-sm font-medium">
        {item.set} · {item.id}
      </legend>
      <p className="whitespace-pre-wrap">{item.text}</p>
      <p className="font-medium">{item.question}</p>
      <p className="text-sm text-muted-foreground">
        <span>Label: {labelText(item.label)}</span>
        {' · '}
        <span>Cross-check: {labelText(item.check)}</span>
      </p>
      <div className="flex flex-wrap gap-4">
        {item.choices.map((label, index) => (
          <label key={labelText(label)} className="flex items-center gap-2">
            <input
              type="radio"
              name={`${item.set}/${item.id}`}
              checked={choice === index}
              onChange={() => setChoice(index)}
            />
            {labelText(label)}
          </label>
        ))}
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <Button size="sm" disabled={choice === null || saving} onClick={() => void save()}>
        Save answer
      </Button>
    </fieldset>
  )
}

/**
 * The eval sets form (MKC-355, admin only, used locally): the user answers only the
 * disagreements of the E8 labelled sets. An answer is written to the set file; the item
 * then leaves the list.
 */
export function EvalSetsPage() {
  const [items, setItems] = useState<Disagreement[] | null>(null)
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
      <h1 className="font-heading text-2xl font-semibold">Eval sets</h1>
      <p className="text-muted-foreground">
        Items whose drafted label and cross-check differ. Pick the right label for each; the answer is written
        to the set file.
      </p>
      {error && <p role="alert">{error}</p>}
      {!error && items === null && <p className="text-muted-foreground">Loading…</p>}
      {items !== null && items.length === 0 && <p>No disagreements to answer.</p>}
      {items?.map((item) => <ItemForm key={`${item.set}/${item.id}`} item={item} onSave={save} />)}
    </section>
  )
}
