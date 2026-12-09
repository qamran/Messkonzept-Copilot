import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router'

import { listRules } from '@/lib/advisorRules'
import { loadQueue } from '@/lib/review'
import { loadRuns } from '@/lib/runs'

type Counts = { review: number | null; stopped: number | null; rules: number | null }

function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`
}

/**
 * MKC-595.3: a thin bar under the navigation, for admins only (the shell mounts it only for
 * them, so no request goes out for anyone else). It shows the drafts awaiting review and the
 * stopped runs from the existing `/api/review/queue` and `/api/runs`, read again on every page
 * change. A cell whose request fails is left out; with no cell there is no bar.
 * MKC-595.12 (item 24): also the advisor rules that need review, from `/api/advisor/rules` as on
 * Home. The shell leaves the strip off Home, whose panel shows the same work.
 */
export function OpenWorkStrip({ frame }: { frame: string }) {
  const { pathname } = useLocation()
  const [counts, setCounts] = useState<Counts>({ review: null, stopped: null, rules: null })

  useEffect(() => {
    let active = true
    loadQueue().then(
      (queue) => active && setCounts((c) => ({ ...c, review: queue.length })),
      () => active && setCounts((c) => ({ ...c, review: null })),
    )
    loadRuns().then(
      (runs) => active && setCounts((c) => ({ ...c, stopped: runs.filter((r) => r.state === 'stopped').length })),
      () => active && setCounts((c) => ({ ...c, stopped: null })),
    )
    listRules().then(
      (rules) =>
        active &&
        setCounts((c) => ({
          ...c,
          rules: Array.isArray(rules) ? rules.filter((r) => r.status === 'needs_review').length : null,
        })),
      () => active && setCounts((c) => ({ ...c, rules: null })),
    )
    return () => {
      active = false
    }
  }, [pathname])

  if (counts.review === null && counts.stopped === null && counts.rules === null) return null

  const cell =
    'inline-flex items-center gap-1.5 text-ink-2 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring'
  return (
    <section aria-label="Open work" className="border-b border-line bg-raise">
      <div className={`${frame} flex flex-wrap items-center gap-x-6 gap-y-1 py-1.5 text-xs`}>
        <span aria-hidden="true" className="font-mono tracking-wider text-muted-foreground uppercase">
          Open work
        </span>
        {counts.review !== null && (
          <Link to="/review" className={cell}>
            <span
              aria-hidden="true"
              className={counts.review > 0 ? 'size-2 bg-signal' : 'size-2 border border-control'}
            />
            <span className="font-mono">{plural(counts.review, 'draft', 'drafts')} awaiting review</span>
          </Link>
        )}
        {counts.stopped !== null && (
          <Link to="/runs" className={cell}>
            <span
              aria-hidden="true"
              className={counts.stopped > 0 ? 'size-2 bg-inverse' : 'size-2 border border-control'}
            />
            <span className="font-mono">{plural(counts.stopped, 'stopped run', 'stopped runs')}</span>
          </Link>
        )}
        {counts.rules !== null && (
          <Link to="/advisor/rules" className={cell}>
            <span
              aria-hidden="true"
              className={counts.rules > 0 ? 'size-2 bg-signal' : 'size-2 border border-control'}
            />
            <span className="font-mono">{plural(counts.rules, 'rule', 'rules')} to review</span>
          </Link>
        )}
      </div>
    </section>
  )
}
