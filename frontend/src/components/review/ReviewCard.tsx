import type { ReactNode } from 'react'

import { RegionImage } from '@/components/review/RegionImage'

// MKC-30.17: one review item: the drawing beside the form from 1024 px, stacked below; the
// drawing stays in view while the form scrolls and opens full size.
// MKC-595.6 (canvas B): the source page and the fields share the width equally. The source page
// sits on the calm reading surface in its own panel (one region per draft, as the backend serves
// it); the fields sit beside it, in the caller's `Panel`. 2 px radius, no side stripes.

interface Props {
  heading: string
  meta: ReactNode
  regionPath: string
  regionAlt: string
  children: ReactNode
}

export function ReviewCard({ heading, meta, regionPath, regionAlt, children }: Props) {
  return (
    <article className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <div
        data-testid="drawing-column"
        className="min-w-0 border border-line bg-card lg:sticky lg:top-4 lg:max-h-[calc(100svh-2rem)] lg:self-start lg:overflow-auto"
      >
        <div className="panel-header">
          <p className="font-mono text-xs font-medium tracking-wider text-ink-2 uppercase">Source page</p>
        </div>
        <div className="bg-background p-3">
          <div className="border border-line bg-read p-3 text-read-foreground">
            <RegionImage path={regionPath} alt={regionAlt} zoomable />
          </div>
        </div>
      </div>
      <div className="min-w-0 space-y-3">
        <header className="space-y-1">
          <h2 className="text-xl leading-tight font-semibold break-words">{heading}</h2>
          {meta}
        </header>
        {children}
      </div>
    </article>
  )
}
