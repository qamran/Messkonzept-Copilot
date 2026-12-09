import { useEffect, useState } from 'react'

import { LabelForm } from '@/components/review/LabelForm'
import { MasterDetail } from '@/components/review/MasterDetail'
import { ReviewCard } from '@/components/review/ReviewCard'
import { Button } from '@/components/ui/button'
import { Panel } from '@/components/ui/panel'
import { checkForm, type FieldErrors, type LabelFormState, serverErrors, toForm, toLabel } from '@/lib/messkonzept'
import { type BlindItem, loadBlind, saveBlindLabel } from '@/lib/review'
import { readParam, writeParams } from '@/lib/urlState'

// MKC-29 (MKC-24, decision 89): blind labelling. The user labels a concept from its source
// region alone; no drafted value is loaded or shown.
// MKC-30.9: an unlabelled key opens with the API's template (no drafted value either).
// MKC-30.10: the label is a form (`LabelForm`), checked before it is sent; the API's 422 is
// shown at its field.
// MKC-30.17 (the user's amendment): one item at a time beside the list; the forms live here, so
// moving between items keeps unsaved edits; after saving, the next unlabelled item. Every
// section starts open: a blind label is filled in from scratch.
// MKC-595.6 (direction B): the form and "Save label" sit in a `Panel`.

const numberOf = (key: string) => key.slice(key.indexOf(':') + 1)

interface Detail {
  item: BlindItem
  labelled: boolean
  form: LabelFormState
  onForm: (form: LabelFormState) => void
  errors: FieldErrors
  message: string | null
  busy: boolean
  onSave: () => void
}

function BlindCard({ item, labelled, form, onForm, errors, message, busy, onSave }: Detail) {
  return (
    <ReviewCard
      heading={item.key}
      regionPath={`/api/review/blind/${encodeURIComponent(item.key)}/region`}
      regionAlt={`Source region of ${item.key}`}
      meta={
        <>
          <p className="flex flex-wrap gap-x-4 gap-y-0.5 text-sm text-muted-foreground">
            <span>{item.split === 'test' ? 'Test split' : 'Dev split'}</span>
            <span>{labelled ? 'Labelled' : 'Not labelled yet'}</span>
          </p>
          {form.source === null ? (
            <p className="text-sm text-muted-foreground">
              No source document is stored for this key, so the label has no source; the server will refuse it until
              the document is fetched.
            </p>
          ) : null}
        </>
      }
    >
      <Panel label="Your label" headingLevel={3} bodyClassName="space-y-4 p-3 sm:p-4">
        <LabelForm key={item.key} value={form} onChange={onForm} errors={errors} />
        <div className="flex flex-wrap items-center gap-3 border-t border-line pt-4">
          <Button type="button" className="border-signal-edge" onClick={onSave} disabled={busy}>
            Save label
          </Button>
          {message ? (
            <p className="text-sm" role="status">
              {message}
            </p>
          ) : null}
        </div>
      </Panel>
    </ReviewCard>
  )
}

export function BlindPanel() {
  const [items, setItems] = useState<BlindItem[] | null>(null)
  const [forms, setForms] = useState<Record<string, LabelFormState>>({})
  const [labelled, setLabelled] = useState<Set<string>>(new Set())
  const [errors, setErrors] = useState<Record<string, FieldErrors>>({})
  const [messages, setMessages] = useState<Record<string, string | null>>({})
  const [busy, setBusy] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    loadBlind()
      .then((loaded) => {
        if (!active) return
        setItems(loaded)
        setForms(Object.fromEntries(loaded.map((item) => [item.key, toForm(item.label ?? item.template, item.key)])))
        setLabelled(new Set(loaded.filter((item) => item.label).map((item) => item.key)))
        const wanted = readParam('key')
        const start = loaded.find((item) => item.key === wanted) ?? loaded.find((item) => !item.label) ?? loaded[0]
        if (start) select(start.key)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : String(caught))
      })
    return () => {
      active = false
    }
  }, [])

  function select(key: string) {
    setSelected(key)
    writeParams({ mode: 'blind', key })
  }

  if (error) return <p className="text-destructive">{error}</p>
  if (!items) return <p className="text-muted-foreground">Loading the blind items…</p>
  if (items.length === 0 || !selected) return <p className="text-muted-foreground">No keys to label.</p>

  const item = items.find((i) => i.key === selected) ?? items[0]

  async function onSave(current: BlindItem) {
    const found = checkForm(forms[current.key])
    setErrors((all) => ({ ...all, [current.key]: found }))
    if (Object.keys(found).length > 0) {
      setMessages((all) => ({ ...all, [current.key]: 'Fix the marked fields first.' }))
      return
    }
    setBusy(true)
    setMessages((all) => ({ ...all, [current.key]: null }))
    try {
      await saveBlindLabel(current.key, toLabel(forms[current.key]))
      const done = new Set(labelled).add(current.key)
      setLabelled(done)
      setMessages((all) => ({ ...all, [current.key]: 'Saved as gold.' }))
      const list = items ?? []
      const at = list.findIndex((i) => i.key === current.key)
      const after = [...list.slice(at + 1), ...list.slice(0, at)].find((i) => !done.has(i.key))
      if (after) select(after.key)
    } catch (caught) {
      setErrors((all) => ({ ...all, [current.key]: serverErrors(caught) }))
      setMessages((all) => ({ ...all, [current.key]: 'The server refused the label; see the marked fields.' }))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        Label each concept from its source region alone: fill in the form; the hints show what to read off the drawing.
      </p>
      <MasterDetail
        name="Blind labelling items"
        items={items.map((i) => ({
          key: i.key,
          label: numberOf(i.key),
          status: labelled.has(i.key) ? 'labelled' : 'not labelled',
          done: labelled.has(i.key),
          variant: labelled.has(i.key) ? 'done' : 'awaiting',
        }))}
        selected={item.key}
        onSelect={select}
        progress={`${labelled.size} of ${items.length} labelled`}
      >
        <BlindCard
          item={item}
          labelled={labelled.has(item.key)}
          form={forms[item.key]}
          onForm={(next) => setForms((all) => ({ ...all, [item.key]: next }))}
          errors={errors[item.key] ?? {}}
          message={messages[item.key] ?? null}
          busy={busy}
          onSave={() => void onSave(item)}
        />
      </MasterDetail>
    </div>
  )
}
