import { CodeMark } from '@/components/catalogue/CodeMark'
import { SourceLink } from '@/components/catalogue/SourceLink'
import { type Comparison, type RowEntry } from '@/lib/catalogue'
import { compareNumbers } from '@/lib/naturalSort'
import { cn } from '@/lib/utils'

// MKC-595.7: direction B. The code is the row header (mono); each entry carries the provenance
// tag of `LbsCode`, so the inferred mark matches Review and Advisor. The table scrolls inside
// its own box when the operators do not fit.
// MKC-595.12 (items 5 to 7): each cell in concept number order (as numbers); the code column only
// as wide as the code; the provenance tag in the page's line, as in Records.
// MKC-595 (the user, 08.12.2026), for the Catalogue only (the demo passes neither):
// `pageLinks` puts a "p. N ↗" link to the source document in place of the plain "page N";
// `className` bounds the table's box, which then scrolls both ways under a sticky header.

/** One concept in a cell: number, title, page, the condition if any, and this code's marker. */
function Entry({ entry, pageLinks }: { entry: RowEntry; pageLinks: boolean }) {
  return (
    <li className="space-y-0.5">
      <span className="font-medium">Messkonzept {entry.number}</span> <span>{entry.title}</span>{' '}
      <span className="inline-flex items-baseline gap-x-1.5 whitespace-nowrap">
        {pageLinks ? (
          <SourceLink document={entry.document} page={entry.page} sourceUrl={entry.source_url} compact />
        ) : (
          <span className="font-mono text-xs text-muted-foreground">page {entry.page}</span>
        )}
        <CodeMark provenance={entry.provenance} />
      </span>
      {entry.condition && <span className="block text-xs text-ink-2 italic">{entry.condition}</span>}
    </li>
  )
}

/** The approved concepts side by side: one row per LBS code, one column per operator. */
export function ComparisonTable({
  comparison,
  pageLinks = false,
  className,
}: {
  comparison: Comparison
  /** A "p. N ↗" link to the source document in each entry. */
  pageLinks?: boolean
  /** The class of the table's box (the Catalogue bounds it). */
  className?: string
}) {
  const { operators, rows } = comparison
  return (
    <div data-scroll="comparison" className={cn('max-w-full overflow-x-auto', className)}>
      <table className="w-full border-collapse text-sm">
        <caption className="sr-only">LBS comparison</caption>
        <thead className="sticky top-0 z-10">
          <tr className="border-b border-line bg-raise text-left">
            <th
              scope="col"
              className="w-px px-3 py-2 font-mono text-xs font-medium tracking-wider whitespace-nowrap text-ink-2 uppercase"
            >
              LBS code
            </th>
            {operators.map((operator) => (
              <th
                key={operator}
                scope="col"
                className="px-3 py-2 font-mono text-xs font-medium tracking-wider text-ink-2 uppercase"
              >
                {operator}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.code} className="border-b border-line align-top last:border-b-0">
              <th scope="row" className="w-px px-3 py-2.5 text-left font-mono font-normal whitespace-nowrap tabular-nums">
                {row.code}
              </th>
              {operators.map((operator) => (
                <td key={operator} className="max-w-80 min-w-56 px-3 py-2.5">
                  <ul className="space-y-3">
                    {[...(row.by_operator[operator] ?? [])]
                      .sort((a, b) => compareNumbers(a.number, b.number))
                      .map((entry) => (
                      <Entry key={entry.record_id} entry={entry} pageLinks={pageLinks} />
                    ))}
                  </ul>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
