import { useEffect, useState } from 'react'

import { LabelForm } from '@/components/review/LabelForm'
import { RegionImage } from '@/components/review/RegionImage'
import { Button } from '@/components/ui/button'
import {
  checkForm,
  type FieldErrors,
  hintsFor,
  LabelRefused,
  serverErrors,
  shortDrafter,
  toForm,
  toLabel,
} from '@/lib/messkonzept'
import { type GoldItem, loadGold, verifyGold } from '@/lib/review'

// MKC-30.11 (the user's ruling, 01.12.2026): the gold check. Each drafted gold item (drafted by
// the `gold_draft` model, never the extractor) opens in the label form beside its source region;
// "Save and verify" stores the checked payload and marks it verified by the signed-in admin.
// MKC-30.12: where a second gold drafter read a field differently, its value shows as a hint
// next to the field; a hint never fills the field.

const CHANGED = 'This item was changed elsewhere since it was loaded; reload the page to see it.'

function GoldCard({ item }: { item: GoldItem }) {
  const [current, setCurrent] = useState(item)
  const [form, setForm] = useState(() => toForm(item.payload, item.key))
  const [errors, setErrors] = useState<FieldErrors>({})
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const second = current.second_opinion
  const drafter = shortDrafter(second?.drafted_by)
  const differing = second?.differences ?? []
  const notes = second ? hintsFor(differing, form, drafter) : {}

  async function onVerify() {
    const found = checkForm(form)
    setErrors(found)
    if (Object.keys(found).length > 0) {
      setMessage('Fix the marked fields first.')
      return
    }
    setBusy(true)
    setMessage(null)
    try {
      setCurrent(await verifyGold(item.key, toLabel(form), current.version))
      setMessage('Saved and verified.')
    } catch (error) {
      if (error instanceof LabelRefused && error.status === 412) {
        setMessage(CHANGED)
      } else {
        setErrors(serverErrors(error))
        setMessage('The server refused the payload; see the marked fields.')
      }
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
          {item.split} split · drafted by {current.drafted_by ?? 'unknown'} ·{' '}
          {current.verified_by ? `verified by ${current.verified_by}` : 'not verified yet'}
        </p>
        {differing.length > 0 ? (
          <p className="text-sm font-medium text-amber-700 dark:text-amber-400">
            {differing.length} {differing.length === 1 ? 'field differs' : 'fields differ'} from {drafter}
          </p>
        ) : null}
        <LabelForm value={form} onChange={setForm} errors={errors} notes={notes} />
        {message ? (
          <p className="text-sm" role="status">
            {message}
          </p>
        ) : null}
        <Button type="button" onClick={() => void onVerify()} disabled={busy}>
          Save and verify
        </Button>
      </div>
    </article>
  )
}

export function GoldPanel() {
  const [items, setItems] = useState<GoldItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    loadGold()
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
  if (!items) return <p className="text-muted-foreground">Loading the gold drafts…</p>
  if (items.length === 0) return <p className="text-muted-foreground">No drafted gold items yet.</p>
  const open = items.filter((item) => !item.verified_by).length
  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        Check each gold draft against its source region, correct it in the form and save it as verified.{' '}
        {open} of {items.length} not verified yet.
      </p>
      {items.map((item) => (
        <GoldCard key={item.key} item={item} />
      ))}
    </div>
  )
}
