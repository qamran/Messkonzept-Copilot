import { useId, type ReactNode } from 'react'

import { cn } from '@/lib/utils'

export interface PanelProps {
  /** The panel header's label. */
  label: ReactNode
  /** Optional content on the right of the header (a count, a badge, a button). */
  right?: ReactNode
  /** Heading level of the label; 2 by default. */
  headingLevel?: 2 | 3 | 4
  className?: string
  bodyClassName?: string
  children?: ReactNode
}

/** MKC-595.2: a section with a `.panel-header` (label + optional right slot) and a body. */
export function Panel({ label, right, headingLevel = 2, className, bodyClassName, children }: PanelProps) {
  const headingId = useId()
  const Heading = `h${headingLevel}` as const
  return (
    <section
      aria-labelledby={headingId}
      data-slot="panel"
      className={cn('border border-line bg-card text-card-foreground', className)}
    >
      <div className="panel-header">
        <Heading id={headingId} className="font-mono text-xs font-medium tracking-wider text-ink-2 uppercase">
          {label}
        </Heading>
        {right != null && <div className="flex items-center gap-2">{right}</div>}
      </div>
      <div className={cn('p-3', bodyClassName)}>{children}</div>
    </section>
  )
}
