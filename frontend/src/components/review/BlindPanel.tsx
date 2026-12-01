import { useEffect, useId, useState } from 'react'

import { RegionImage } from '@/components/review/RegionImage'
import { Button } from '@/components/ui/button'
import { type BlindItem, loadBlind, saveBlindLabel } from '@/lib/review'

// MKC-29 (MKC-24, decision 89): blind labelling. The user labels a concept from its source
// region alone; no drafted value is loaded or shown. The label is a whole draft as JSON.
// MKC-30.9: an unlabelled key opens with the API's template (no drafted value either); the
// `TODO:` placeholders must be replaced before the label is sent.

/** Starts every placeholder of a blind template (the API's `TEMPLATE_MARK`); the API refuses
 * a label holding one. */
const TEMPLATE_MARK = 'TODO:'

function startText(item: BlindItem): string {
  const start = item.label ?? item.template
  return start ? JSON.stringify(start, null, 2) : ''
}

function BlindCard({ item }: { item: BlindItem }) {
  const fieldId = useId()
  const [text, setText] = useState(() => startText(item))
  const noSource = !item.label && item.template != null && !('source' in item.template)
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSave() {
    let label: unknown
    try {
      label = JSON.parse(text)
    } catch {
      setMessage('The label is not valid JSON.')
      return
    }
    if (text.includes(TEMPLATE_MARK)) {
      setMessage(`Replace every ${TEMPLATE_MARK} placeholder before saving.`)
      return
    }
    setBusy(true)
    setMessage(null)
    try {
      await saveBlindLabel(item.key, label)
      setMessage('Saved as gold.')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : String(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="grid gap-4 rounded-xl border p-4 md:grid-cols-2">
      <div>
        <RegionImage
          path={`/api/review/blind/${encodeURIComponent(item.key)}/region`}
          alt={`Source region of ${item.key}`}
        />
      </div>
      <div className="space-y-2">
        <h2 className="font-mono text-lg font-semibold">{item.key}</h2>
        <p className="text-sm text-muted-foreground">
          {item.split} split · {item.label ? 'labelled' : 'not labelled yet'}
        </p>
        {noSource ? (
          <p className="text-sm text-muted-foreground">
            No source document is stored for this key: add `source` (document hash and page) by hand.
          </p>
        ) : null}
        <label htmlFor={fieldId} className="block text-sm font-medium">
          Label (JSON)
        </label>
        <textarea
          id={fieldId}
          value={text}
          onChange={(event) => setText(event.target.value)}
          rows={12}
          className="w-full rounded-md border p-2 font-mono text-xs"
        />
        {message ? <p className="text-sm">{message}</p> : null}
        <Button type="button" onClick={() => void onSave()} disabled={busy}>
          Save label
        </Button>
      </div>
    </article>
  )
}

export function BlindPanel() {
  const [items, setItems] = useState<BlindItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    loadBlind()
      .then((loaded) => {
        if (active) setItems(loaded)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : String(caught))
      })
    return () => {
      active = false
    }
  }, [])

  if (error) return <p className="text-destructive">{error}</p>
  if (!items) return <p className="text-muted-foreground">Loading the blind items…</p>
  if (items.length === 0) return <p className="text-muted-foreground">No keys to label.</p>
  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        Label each concept from its source region alone. Each box opens with a template; fill in its TODO: fields.
      </p>
      {items.map((item) => (
        <BlindCard key={item.key} item={item} />
      ))}
    </div>
  )
}
