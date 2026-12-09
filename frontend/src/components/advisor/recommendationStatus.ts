import type { StatusVariant } from '@/components/ui/status-badge'
import type { Recommendation } from '@/lib/advisor'

/**
 * MKC-595.11/595.12: a recommendation's outcome as a status badge, the same on the public demo
 * and the advisor: one fit is done, several need review, an open answer awaits, none stops.
 */
export const RECOMMENDATION_STATUS: Record<Recommendation['status'], { text: string; variant: StatusVariant }> = {
  match: { text: 'One concept fits', variant: 'done' },
  ambiguous: { text: 'Several concepts fit', variant: 'needsReview' },
  conditional: { text: 'Depends on an open answer', variant: 'awaiting' },
  none: { text: 'No approved concept fits', variant: 'stopped' },
}
