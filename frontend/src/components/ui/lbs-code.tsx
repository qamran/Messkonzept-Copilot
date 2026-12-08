import { cn } from '@/lib/utils'

export type LbsProvenance = 'stated' | 'inferred'

export interface LbsCodeProps {
  /** The 13-character LBS code. */
  code: string
  provenance: LbsProvenance
  className?: string
}

/**
 * MKC-595.2: an LBS code in mono. A stated code has a solid "stated" tag. An inferred code shows
 * its digits in brackets with a dashed underline and a dashed "inferred" tag; the dashed mark is
 * used for nothing else in the app, and amber is never used for it.
 */
export function LbsCode({ code, provenance, className }: LbsCodeProps) {
  const inferred = provenance === 'inferred'
  return (
    <span
      data-slot="lbs-code"
      data-provenance={provenance}
      className={cn('inline-flex items-baseline gap-2 font-mono text-sm', className)}
    >
      <span className="tabular-nums">
        {inferred && (
          <span aria-hidden="true" className="text-muted-foreground">
            [
          </span>
        )}
        <span className={inferred ? 'underline decoration-dashed decoration-1 underline-offset-4' : undefined}>
          {code}
        </span>
        {inferred && (
          <span aria-hidden="true" className="text-muted-foreground">
            ]
          </span>
        )}
      </span>
      <span
        className={cn(
          'border px-1 font-mono text-[10px] leading-4 tracking-wider uppercase',
          inferred ? 'border-dashed border-control text-muted-foreground' : 'border-control text-ink-2',
        )}
      >
        {provenance}
      </span>
    </span>
  )
}
