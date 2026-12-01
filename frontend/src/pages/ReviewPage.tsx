import { useEffect, useState } from 'react'

import { BlindPanel } from '@/components/review/BlindPanel'
import { EntryCard } from '@/components/review/EntryCard'
import { GoldPanel } from '@/components/review/GoldPanel'
import { Button } from '@/components/ui/button'
import { type QueueEntry, loadQueue } from '@/lib/review'

// MKC-29: the review queue (admin only; the route sits behind `RequireAdmin` and the backend
// checks the role on every request). Each draft is shown beside its rendered source region;
// blind mode hides every draft and saves the user's own labels as gold. MKC-30.11: the gold
// check verifies the drafted gold items in the label form; it never shows the extractor's drafts.

type Mode = 'queue' | 'blind' | 'gold'

const MODES: Array<{ mode: Mode; name: string }> = [
  { mode: 'queue', name: 'Back to the drafts' },
  { mode: 'blind', name: 'Blind labelling' },
  { mode: 'gold', name: 'Gold check' },
]

export function ReviewPage() {
  const [entries, setEntries] = useState<QueueEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [mode, setMode] = useState<Mode>('queue')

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

  function onDecided(draftId: number) {
    setEntries((current) => current?.filter((entry) => entry.draft_id !== draftId) ?? null)
  }

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-heading text-2xl font-semibold">Review queue</h1>
        <div className="flex flex-wrap gap-2">
          {MODES.filter((m) => m.mode !== mode).map((m) => (
            <Button key={m.mode} type="button" variant="outline" onClick={() => setMode(m.mode)}>
              {m.name}
            </Button>
          ))}
        </div>
      </div>
      {mode === 'blind' ? (
        <BlindPanel />
      ) : mode === 'gold' ? (
        <GoldPanel />
      ) : error ? (
        <p className="text-destructive">{error}</p>
      ) : !entries ? (
        <p className="text-muted-foreground">Loading the queue…</p>
      ) : entries.length === 0 ? (
        <p className="text-muted-foreground">No drafts wait for a decision.</p>
      ) : (
        <div className="space-y-4">
          {entries.map((entry) => (
            <EntryCard key={entry.draft_id} entry={entry} onDecided={onDecided} />
          ))}
        </div>
      )}
    </section>
  )
}
