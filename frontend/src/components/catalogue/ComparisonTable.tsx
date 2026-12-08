import { CodeMark } from '@/components/catalogue/CodeMark'
import { type Comparison, type RowEntry } from '@/lib/catalogue'

// MKC-595.7: direction B. The code is the row header (mono); each entry carries the provenance
// tag of `LbsCode`, so the inferred mark matches Review and Advisor. The table scrolls inside
// its own box when the operators do not fit.

/** One concept in a cell: number, title, page, the condition if any, and this code's marker. */
function Entry({ entry }: { entry: RowEntry }) {
  return (
    <li className="space-y-0.5">
      <span className="font-medium">Messkonzept {entry.number}</span> <span>{entry.title}</span>{' '}
      <span className="font-mono text-xs whitespace-nowrap text-muted-foreground">page {entry.page}</span>
      {entry.condition && <span className="block text-xs text-ink-2 italic">{entry.condition}</span>}{' '}
      <span className="block pt-0.5">
        <CodeMark provenance={entry.provenance} />
      </span>
    </li>
  )
}

/** The approved concepts side by side: one row per LBS code, one column per operator. */
export function ComparisonTable({ comparison }: { comparison: Comparison }) {
  const { operators, rows } = comparison
  return (
    <div className="max-w-full overflow-x-auto">
      <table className="w-full border-collapse text-sm">
        <caption className="sr-only">LBS comparison</caption>
        <thead>
          <tr className="border-b border-line bg-raise text-left">
            <th scope="col" className="px-3 py-2 font-mono text-xs font-medium tracking-wider text-ink-2 uppercase">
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
              <th scope="row" className="px-3 py-2.5 text-left font-mono font-normal tabular-nums">
                {row.code}
              </th>
              {operators.map((operator) => (
                <td key={operator} className="max-w-80 min-w-56 px-3 py-2.5">
                  <ul className="space-y-3">
                    {(row.by_operator[operator] ?? []).map((entry) => (
                      <Entry key={entry.record_id} entry={entry} />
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
