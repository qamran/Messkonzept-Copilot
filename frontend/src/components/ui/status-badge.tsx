import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

export type StatusVariant = 'awaiting' | 'needsReview' | 'stopped' | 'running' | 'done' | 'failed'

type Mark = 'hollow' | 'filled' | 'bar' | 'half' | 'cross'

/**
 * Each variant differs by its badge fill and the shape of its leading square, never by colour
 * alone: amber fill (awaiting: hollow square, needsReview: solid square), inverse fill
 * (stopped: square with a bar), outline (running: half-filled square, done: solid square,
 * failed: crossed square). MKC-595.12: done is outlined and written in the theme's green.
 */
const VARIANTS: Record<StatusVariant, { label: string; mark: Mark; badge: string }> = {
  awaiting: { label: 'Awaiting', mark: 'hollow', badge: 'border-signal bg-signal text-on-signal' },
  needsReview: { label: 'Needs review', mark: 'filled', badge: 'border-signal bg-signal text-on-signal' },
  stopped: { label: 'Stopped', mark: 'bar', badge: 'border-inverse bg-inverse text-inverse-foreground' },
  running: { label: 'Running', mark: 'half', badge: 'border-control bg-transparent text-ink-2' },
  done: { label: 'Done', mark: 'filled', badge: 'border-success bg-transparent text-success' },
  failed: { label: 'Failed', mark: 'cross', badge: 'border-destructive bg-transparent text-destructive' },
}

function StatusMark({ mark }: { mark: Mark }) {
  return (
    <svg viewBox="0 0 8 8" width="8" height="8" aria-hidden="true" className="shrink-0" data-mark={mark}>
      {mark === 'filled' ? (
        <rect x="0" y="0" width="8" height="8" fill="currentColor" />
      ) : (
        <rect x="0.5" y="0.5" width="7" height="7" fill="none" stroke="currentColor" strokeWidth="1" />
      )}
      {mark === 'half' && <rect x="0" y="0" width="4" height="8" fill="currentColor" />}
      {mark === 'bar' && <rect x="2" y="3" width="4" height="2" fill="currentColor" />}
      {mark === 'cross' && <path d="M1.5 1.5 6.5 6.5 M6.5 1.5 1.5 6.5" stroke="currentColor" strokeWidth="1.2" />}
    </svg>
  )
}

export interface StatusBadgeProps {
  variant: StatusVariant
  /** Overrides the variant's default text. */
  children?: ReactNode
  className?: string
}

/** MKC-595.2: a mono uppercase status badge with a leading square. */
export function StatusBadge({ variant, children, className }: StatusBadgeProps) {
  const { label, mark, badge } = VARIANTS[variant]
  return (
    <span
      data-slot="status-badge"
      data-variant={variant}
      className={cn(
        'inline-flex h-6 items-center gap-1.5 border px-2 font-mono text-[11px] font-medium tracking-wider whitespace-nowrap uppercase',
        badge,
        className,
      )}
    >
      <StatusMark mark={mark} />
      {children ?? label}
    </span>
  )
}
