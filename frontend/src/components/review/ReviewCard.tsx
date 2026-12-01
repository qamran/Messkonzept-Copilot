import type { ReactNode } from 'react'

import { RegionImage } from '@/components/review/RegionImage'

// MKC-30.17: one review item: the drawing (about 45 %) beside the form (about 55 %) from
// 1024 px, stacked below; the drawing stays in view while the form scrolls and opens full size.

interface Props {
  heading: string
  meta: ReactNode
  regionPath: string
  regionAlt: string
  children: ReactNode
}

export function ReviewCard({ heading, meta, regionPath, regionAlt, children }: Props) {
  return (
    <article className="grid gap-6 rounded-xl border bg-card p-3 sm:p-5 lg:grid-cols-[minmax(0,45fr)_minmax(0,55fr)]">
      <div
        data-testid="drawing-column"
        className="min-w-0 lg:sticky lg:top-4 lg:max-h-[calc(100svh-2rem)] lg:self-start lg:overflow-auto"
      >
        <RegionImage path={regionPath} alt={regionAlt} zoomable />
      </div>
      <div className="min-w-0 space-y-4">
        <header className="space-y-1">
          <h2 className="text-lg font-semibold break-words">{heading}</h2>
          {meta}
        </header>
        {children}
      </div>
    </article>
  )
}
