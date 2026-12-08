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

/**
 * MKC-595.2: key and value rows on hairlines; keys in muted mono. MKC-595.12: one grid for all
 * rows (each row a subgrid), so the key column is as wide as its longest key and no wider.
 */
export function KeyValueTable({ rows, className }: KeyValueTableProps) {
  return (
    <dl
      data-slot="key-value-table"
      className={cn(
        'grid grid-cols-1 divide-y divide-line border-y border-line text-sm sm:grid-cols-[max-content_minmax(0,1fr)]',
        className,
      )}
    >
      {rows.map((row) => (
        <div key={row.key} className="grid grid-cols-1 gap-x-4 gap-y-0.5 py-2 sm:col-span-2 sm:grid-cols-subgrid">
          <dt className="font-mono text-xs whitespace-nowrap text-muted-foreground sm:pt-0.5">{row.key}</dt>
          <dd className="m-0 min-w-0 break-words text-foreground">{row.value}</dd>
        </div>
      ))}
    </dl>
  )
}
