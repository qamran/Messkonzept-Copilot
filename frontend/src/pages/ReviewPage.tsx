import { useEffect, useState } from 'react'

import { BlindPanel } from '@/components/review/BlindPanel'
import { EntryCard } from '@/components/review/EntryCard'
import { GoldPanel } from '@/components/review/GoldPanel'
import { MasterDetail } from '@/components/review/MasterDetail'
import { RecordsPanel } from '@/components/review/RecordsPanel'
import { Button } from '@/components/ui/button'
import { type QueueEntry, loadQueue } from '@/lib/review'
import { readMode, readParam, type ReviewMode, writeParams } from '@/lib/urlState'

// MKC-29: the review queue (admin only; the route sits behind `RequireAdmin` and the backend
// checks the role on every request). Each draft is shown beside its rendered source region;
// blind mode hides every draft and saves the user's own labels as gold. MKC-30.11: the gold
// check verifies the drafted gold items in the label form; it never shows the extractor's drafts.
// MKC-30.17 (the user's amendment): every mode shows one item at a time beside the list of its
// items; the mode and the item are in the URL, so a reload returns to them.
// MKC-288: "Catalogue records" lists the committed records; "Revise" corrects one in the label form.

type Mode = ReviewMode

const HEADINGS: Record<Mode, string> = {
  queue: 'Review queue',
  blind: 'Blind labelling',
  gold: 'Gold check',
  records: 'Catalogue records',
}

// MKC-617 (the user, 09.12.2026): "add hints explaining each view". The open view's hint is a
// line under its heading; each view button carries its view's hint on hover.
const HINTS: Record<Mode, string> = {
  queue:
    'Drafts from extraction runs, each beside its source. Approve, edit or reject each one: only an approved draft enters the catalogue.',
  blind:
    "Label a concept yourself, without the model's draft. Your labels are the answer key the evals score extraction against.",
  gold: 'A second model drafted these eval labels. Check and correct them: quicker than labelling blind, and the answer key the evals use.',
  records: 'Records already in the catalogue. Revise one that turned out wrong, with a reason; its old version stays in its history.',
}

const MODES: Array<{ mode: Mode; name: string }> = [
  { mode: 'queue', name: 'Back to the drafts' },
  { mode: 'blind', name: 'Blind labelling' },
  { mode: 'gold', name: 'Gold check' },
  { mode: 'records', name: 'Catalogue records' },
]

export function ReviewPage() {
  const [entries, setEntries] = useState<QueueEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [mode, setMode] = useState<Mode>(readMode)
  const [selected, setSelected] = useState<string | null>(() => (readMode() === 'queue' ? readParam('key') : null))

  useEffect(() => {
    let active = true
    loadQueue()
      .then((loaded) => {
        if (active) setEntries(loaded)
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : String(caught))
      })
    return () => {
      active = false
    }
  }, [])

  function choose(next: Mode) {
    setMode(next)
    writeParams({ mode: next, key: null })
  }

  function selectDraft(key: string) {
    setSelected(key)
    writeParams({ mode: 'queue', key })
  }

  function onDecided(draftId: number) {
    setEntries((current) => {
      if (!current) return null
      const at = current.findIndex((entry) => entry.draft_id === draftId)
      const rest = current.filter((entry) => entry.draft_id !== draftId)
      const next = rest[Math.min(at, rest.length - 1)]
      if (next) selectDraft(String(next.draft_id))
      return rest
    })
  }

  const entry = entries?.find((e) => String(e.draft_id) === selected) ?? entries?.[0]

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="max-w-prose space-y-1">
          <h1 className="font-heading text-2xl font-semibold">{HEADINGS[mode]}</h1>
          <p className="text-sm text-muted-foreground">{HINTS[mode]}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {MODES.filter((m) => m.mode !== mode).map((m) => (
            <Button key={m.mode} type="button" variant="outline" title={HINTS[m.mode]} onClick={() => choose(m.mode)}>
              {m.name}
            </Button>
          ))}
        </div>
      </div>
      {mode === 'blind' ? (
        <BlindPanel />
      ) : mode === 'gold' ? (
        <GoldPanel />
      ) : mode === 'records' ? (
        <RecordsPanel />
      ) : error ? (
        <p className="text-destructive">{error}</p>
      ) : !entries ? (
        <p className="text-muted-foreground">Loading the queue…</p>
      ) : entries.length === 0 || !entry ? (
        <p className="text-muted-foreground">No drafts wait for a decision.</p>
      ) : (
        <MasterDetail
          name="Draft items"
          items={entries.map((e) => ({
            key: String(e.draft_id),
            label: `Concept ${e.concept_key}`,
            detail: `Draft ${e.draft_id}`,
            status: 'waiting',
            done: false,
            variant: 'awaiting',
          }))}
          selected={String(entry.draft_id)}
          onSelect={selectDraft}
          progress={`${entries.length} ${entries.length === 1 ? 'draft waits' : 'drafts wait'} for a decision`}
        >
          <EntryCard key={entry.draft_id} entry={entry} onDecided={onDecided} />
        </MasterDetail>
      )}
    </section>
  )
}
