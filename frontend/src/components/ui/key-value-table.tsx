import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

export interface KeyValueRow {
  key: string
  value: ReactNode
}

export interface KeyValueTableProps {
  rows: KeyValueRow[]
  className?: string
}

/** MKC-595.2: key and value rows on hairlines; keys in muted mono. */
export function KeyValueTable({ rows, className }: KeyValueTableProps) {
  return (
    <dl data-slot="key-value-table" className={cn('divide-y divide-line border-y border-line text-sm', className)}>
      {rows.map((row) => (
        <div key={row.key} className="grid grid-cols-1 gap-x-4 gap-y-0.5 py-2 sm:grid-cols-[minmax(8rem,14rem)_1fr]">
          <dt className="font-mono text-xs text-muted-foreground sm:pt-0.5">{row.key}</dt>
          <dd className="m-0 min-w-0 break-words text-foreground">{row.value}</dd>
        </div>
      ))}
    </dl>
  )
}
