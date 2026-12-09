import { useContext, useEffect, useState } from 'react'

import { LabelForm } from '@/components/review/LabelForm'
import { MasterDetail } from '@/components/review/MasterDetail'
import { ReviewCard } from '@/components/review/ReviewCard'
import { Button } from '@/components/ui/button'
import { Panel } from '@/components/ui/panel'
import { compareWithSecond } from '@/lib/compare'
import { CurrentUser, verifierName } from '@/lib/currentUser'
import {
  checkForm,
  type FieldErrors,
  LabelRefused,
  type LabelFormState,
  serverErrors,
  shortDrafter,
  toForm,
  toLabel,
} from '@/lib/messkonzept'
import { type GoldItem, loadGold, verifyGold } from '@/lib/review'
import { type SectionName, SECTIONS, sectionOf } from '@/lib/sections'
import { readParam, writeParams } from '@/lib/urlState'

// MKC-30.11 (the user's ruling, 01.12.2026): the gold check. Each drafted gold item (drafted by
// the `gold_draft` model, never the extractor) opens in the label form beside its source region;
// "Save and verify" stores the checked payload and marks it verified by the signed-in admin.
// MKC-30.12/30.16: where a second gold drafter read a field differently, a plain line under the
// field shows it, the differing words or value coloured; "Add" copies what only it has.
// MKC-30.17 (the user's amendment): one item at a time, the list beside it; the forms live here,
// so moving between items keeps unsaved edits; after "Save and verify" the next unverified item.
// MKC-595.6 (direction B): the form and "Save and verify" sit in a `Panel`.

const CHANGED = 'This item was changed elsewhere since it was loaded; reload the page to see it.'

const numberOf = (key: string) => key.slice(key.indexOf(':') + 1)

interface Detail {
  item: GoldItem
  form: LabelFormState
  onForm: (form: LabelFormState) => void
  errors: FieldErrors
  message: string | null
  busy: boolean
  onVerify: () => void
}

function GoldCard({ item, form, onForm, errors, message, busy, onVerify }: Detail) {
  const me = useContext(CurrentUser)
  const second = item.second_opinion
  const drafter = shortDrafter(second?.drafted_by)
  const comparison = second?.payload ? compareWithSecond(form, second.payload, drafter) : null
  // The sections open when the item is shown: those where the second reading differs, or all
  // of them without a second reading (MKC-30.17). Computed once per item by the form.
  const open: SectionName[] = comparison
    ? SECTIONS.filter(
        (section) =>
          Object.keys(comparison.marks).some((path) => sectionOf(path) === section) || Boolean(comparison.ghosts[section]),
      )
    : SECTIONS

  return (
    <ReviewCard
      heading={item.key}
      regionPath={`/api/review/blind/${encodeURIComponent(item.key)}/region`}
      regionAlt={`Source region of ${item.key}`}
      meta={
        <p className="flex flex-wrap gap-x-4 gap-y-0.5 text-sm text-muted-foreground">
          <span>{item.split === 'test' ? 'Test split' : 'Dev split'}</span>
          <span>Drafted by {item.drafted_by ?? 'unknown'}</span>
          <span>{item.verified_by ? `Verified by ${verifierName(item.verified_by, me)}` : 'Not verified yet'}</span>
        </p>
      }
    >
      <Panel label="Gold label" headingLevel={3} bodyClassName="space-y-4 p-3 sm:p-4">
        <LabelForm
          key={item.key}
          value={form}
          onChange={onForm}
          errors={errors}
          marks={comparison?.marks}
          ghosts={comparison?.ghosts}
          initiallyOpen={open}
        />
        <div className="flex flex-wrap items-center gap-3 border-t border-line pt-4">
          <Button type="button" className="border-signal-edge" onClick={onVerify} disabled={busy}>
            Save and verify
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

export function GoldPanel() {
  const [items, setItems] = useState<GoldItem[] | null>(null)
  const [forms, setForms] = useState<Record<string, LabelFormState>>({})
  const [errors, setErrors] = useState<Record<string, FieldErrors>>({})
  const [messages, setMessages] = useState<Record<string, string | null>>({})
  const [busy, setBusy] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    loadGold()
      .then((loaded) => {
        if (!active) return
        setItems(loaded)
        setForms(Object.fromEntries(loaded.map((item) => [item.key, toForm(item.payload, item.key)])))
        const wanted = readParam('key')
        const start =
          loaded.find((item) => item.key === wanted) ?? loaded.find((item) => !item.verified_by) ?? loaded[0]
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
    writeParams({ mode: 'gold', key })
  }

  if (error) return <p className="text-destructive">{error}</p>
  if (!items) return <p className="text-muted-foreground">Loading the gold drafts…</p>
  if (items.length === 0 || !selected) return <p className="text-muted-foreground">No drafted gold items yet.</p>

  const item = items.find((i) => i.key === selected) ?? items[0]
  const form = forms[item.key]
  const verified = items.filter((i) => i.verified_by).length

  async function onVerify(current: GoldItem) {
    const found = checkForm(forms[current.key])
    setErrors((all) => ({ ...all, [current.key]: found }))
    if (Object.keys(found).length > 0) {
      setMessages((all) => ({ ...all, [current.key]: 'Fix the marked fields first.' }))
      return
    }
    setBusy(true)
    setMessages((all) => ({ ...all, [current.key]: null }))
    try {
      const saved = await verifyGold(current.key, toLabel(forms[current.key]), current.version)
      const next = (items ?? []).map((i) => (i.key === current.key ? { ...i, ...saved, key: current.key } : i))
      setItems(next)
      setMessages((all) => ({ ...all, [current.key]: 'Saved and verified.' }))
      const at = next.findIndex((i) => i.key === current.key)
      const after = [...next.slice(at + 1), ...next.slice(0, at)].find((i) => !i.verified_by)
      if (after) select(after.key)
    } catch (caught) {
      if (caught instanceof LabelRefused && caught.status === 412) {
        setMessages((all) => ({ ...all, [current.key]: CHANGED }))
      } else {
        setErrors((all) => ({ ...all, [current.key]: serverErrors(caught) }))
        setMessages((all) => ({ ...all, [current.key]: 'The server refused the payload; see the marked fields.' }))
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <MasterDetail
      name="Gold check items"
      items={items.map((i) => ({
        key: i.key,
        label: numberOf(i.key),
        detail: forms[i.key]?.title,
        status: i.verified_by ? 'verified' : 'not verified',
        done: Boolean(i.verified_by),
        variant: i.verified_by ? 'done' : 'needsReview',
      }))}
      selected={item.key}
      onSelect={select}
      progress={`${verified} of ${items.length} verified`}
    >
      <GoldCard
        item={item}
        form={form}
        onForm={(next) => setForms((all) => ({ ...all, [item.key]: next }))}
        errors={errors[item.key] ?? {}}
        message={messages[item.key] ?? null}
        busy={busy}
        onVerify={() => void onVerify(item)}
      />
    </MasterDetail>
  )
}
