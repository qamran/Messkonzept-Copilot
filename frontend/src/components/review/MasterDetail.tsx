import { ChevronLeft, ChevronRight } from 'lucide-react'
import { type ReactNode, useEffect, useId } from 'react'

import { Button } from '@/components/ui/button'

// MKC-30.17 (the user's amendment, 01.12.2026: "one extremely long page"): one item at a time.
// A list of the items beside the selected one (a select above it on narrow screens), a
// progress line, Previous/Next and the keys j and k.

export interface ListItem {
  key: string
  /** The short name in the list (the concept number). */
  label: string
  /** A second line, such as the title. */
  detail?: string
  status: string
  done: boolean
}

interface Props {
  /** The list's accessible name ("Gold check items"). */
  name: string
  items: ListItem[]
  selected: string
  onSelect: (key: string) => void
  progress: string
  children: ReactNode
}

/** Keys typed into a field, or while the drawing is open full size, never move. */
function ignored(event: KeyboardEvent): boolean {
  const target = event.target as HTMLElement | null
  if (event.altKey || event.ctrlKey || event.metaKey) return true
  if (target && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName))) return true
  return document.querySelector('[role="dialog"]') !== null
}

export function MasterDetail({ name, items, selected, onSelect, progress, children }: Props) {
  const selectId = useId()
  const index = items.findIndex((item) => item.key === selected)
  const go = (step: number) => {
    const next = items[index + step]
    if (next) onSelect(next.key)
  }

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (ignored(event)) return
      if (event.key === 'j') go(1)
      else if (event.key === 'k') go(-1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  return (
    <div className="grid gap-6 xl:grid-cols-[16rem_minmax(0,1fr)]">
      <nav aria-label={name} className="min-w-0 space-y-3 xl:sticky xl:top-4 xl:self-start">
        <p className="text-sm font-medium">{progress}</p>
        <div className="max-w-md xl:hidden">
          <label htmlFor={selectId} className="sr-only">
            Item
          </label>
          <select
            id={selectId}
            className="w-full rounded-md border bg-background px-2.5 py-1.5 text-sm"
            value={selected}
            onChange={(event) => onSelect(event.target.value)}
          >
            {items.map((item) => (
              <option key={item.key} value={item.key}>
                {`${item.label}, ${item.status}`}
              </option>
            ))}
          </select>
        </div>
        <ol className="hidden max-h-[calc(100svh-9rem)] space-y-0.5 overflow-y-auto pr-1 xl:block">
          {items.map((item) => {
            const current = item.key === selected
            return (
              <li key={item.key}>
                <button
                  type="button"
                  data-key={item.key}
                  aria-current={current ? 'true' : undefined}
                  className={`w-full rounded-md border-l-2 px-3 py-2 text-left text-sm outline-none focus-visible:ring-3 focus-visible:ring-ring/40 ${
                    current ? 'border-primary bg-muted' : 'border-transparent hover:bg-muted/60'
                  }`}
                  onClick={() => onSelect(item.key)}
                >
                  <span className="flex items-baseline justify-between gap-2">
                    <span className="font-semibold">{item.label}</span>
                    <span className={`text-xs ${item.done ? 'text-muted-foreground' : 'font-medium text-foreground'}`}>
                      {item.status}
                    </span>
                  </span>
                  {item.detail ? <span className="block truncate text-xs text-muted-foreground">{item.detail}</span> : null}
                </button>
              </li>
            )
          })}
        </ol>
      </nav>
      <div className="min-w-0 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex gap-2">
            <Button type="button" variant="outline" size="sm" disabled={index <= 0} onClick={() => go(-1)}>
              <ChevronLeft aria-hidden="true" />
              Previous
            </Button>
            <Button type="button" variant="outline" size="sm" disabled={index < 0 || index >= items.length - 1} onClick={() => go(1)}>
              Next
              <ChevronRight aria-hidden="true" />
            </Button>
          </div>
          <p className="hidden text-xs text-muted-foreground sm:block">Press j or k for the next or previous item.</p>
        </div>
        {children}
      </div>
    </div>
  )
}
