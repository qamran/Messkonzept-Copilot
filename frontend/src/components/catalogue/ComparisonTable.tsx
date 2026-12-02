import { marker, type Comparison, type RowEntry } from '@/lib/catalogue'

/** One concept in a cell: number, title, page, the condition if any, and this code's marker. */
function Entry({ entry }: { entry: RowEntry }) {
  return (
    <li className="space-y-0.5">
      <span className="font-medium">Messkonzept {entry.number}</span>{' '}
      <span>{entry.title}</span>{' '}
      <span className="text-muted-foreground">page {entry.page}</span>
      {entry.condition && <span className="block text-xs italic">{entry.condition}</span>}{' '}
      <span className="text-xs font-semibold">{marker(entry.provenance)}</span>
    </li>
  )
}

/** The approved concepts side by side: one row per LBS code, one column per operator. */
export function ComparisonTable({ comparison }: { comparison: Comparison }) {
  const { operators, rows } = comparison
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-sm">
        <caption className="sr-only">LBS comparison</caption>
        <thead>
          <tr className="border-b text-left">
            <th scope="col" className="py-2 pr-4 font-medium">
              LBS code
            </th>
            {operators.map((operator) => (
              <th key={operator} scope="col" className="py-2 pr-4 font-medium">
                {operator}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.code} className="border-b align-top">
              <th scope="row" className="py-2 pr-4 text-left font-mono font-normal">
                {row.code}
              </th>
              {operators.map((operator) => (
                <td key={operator} className="py-2 pr-4">
                  <ul className="space-y-2">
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
