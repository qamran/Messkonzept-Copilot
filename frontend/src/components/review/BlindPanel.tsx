import { useEffect, useId, useState } from 'react'

import { RegionImage } from '@/components/review/RegionImage'
import { Button } from '@/components/ui/button'
import { type BlindItem, loadBlind, saveBlindLabel } from '@/lib/review'

// MKC-29 (MKC-24, decision 89): blind labelling. The user labels a concept from its source
// region alone; no drafted value is loaded or shown. The label is a whole draft as JSON.

function BlindCard({ item }: { item: BlindItem }) {
  const fieldId = useId()
  const [text, setText] = useState(item.label ? JSON.stringify(item.label, null, 2) : '')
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
        Label each concept from its source region alone. Paste the whole draft as JSON.
      </p>
      {items.map((item) => (
        <BlindCard key={item.key} item={item} />
      ))}
    </div>
  )
}
