import { useEffect, useState } from 'react'

import { LabelForm } from '@/components/review/LabelForm'
import { RegionImage } from '@/components/review/RegionImage'
import { Button } from '@/components/ui/button'
import { checkForm, type FieldErrors, serverErrors, toForm, toLabel } from '@/lib/messkonzept'
import { type BlindItem, loadBlind, saveBlindLabel } from '@/lib/review'

// MKC-29 (MKC-24, decision 89): blind labelling. The user labels a concept from its source
// region alone; no drafted value is loaded or shown.
// MKC-30.9: an unlabelled key opens with the API's template (no drafted value either).
// MKC-30.10: the label is a form (`LabelForm`), checked before it is sent; the API's 422 is
// shown at its field.

function BlindCard({ item }: { item: BlindItem }) {
  const [form, setForm] = useState(() => toForm(item.label ?? item.template, item.key))
  const [errors, setErrors] = useState<FieldErrors>({})
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSave() {
    const found = checkForm(form)
    setErrors(found)
    if (Object.keys(found).length > 0) {
      setMessage('Fix the marked fields first.')
      return
    }
    setBusy(true)
    setMessage(null)
    try {
      await saveBlindLabel(item.key, toLabel(form))
      setMessage('Saved as gold.')
    } catch (error) {
      setErrors(serverErrors(error))
      setMessage('The server refused the label; see the marked fields.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="grid gap-4 rounded-xl border p-4 md:grid-cols-2">
      <div className="md:sticky md:top-4 md:self-start">
        <RegionImage
          path={`/api/review/blind/${encodeURIComponent(item.key)}/region`}
          alt={`Source region of ${item.key}`}
        />
      </div>
      <div className="min-w-0 space-y-2">
        <h2 className="font-mono text-lg font-semibold">{item.key}</h2>
        <p className="text-sm text-muted-foreground">
          {item.split} split · {item.label ? 'labelled' : 'not labelled yet'}
        </p>
        {form.source === null ? (
          <p className="text-sm text-muted-foreground">
            No source document is stored for this key, so the label has no source; the server will refuse it until
            the document is fetched.
          </p>
        ) : null}
        <LabelForm value={form} onChange={setForm} errors={errors} />
        {message ? (
          <p className="text-sm" role="status">
            {message}
          </p>
        ) : null}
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
        Label each concept from its source region alone: fill in the form; the hints show what to read off the drawing.
      </p>
      {items.map((item) => (
        <BlindCard key={item.key} item={item} />
      ))}
    </div>
  )
}
