import type { ReactNode } from 'react'

import { CodeMark } from '@/components/catalogue/CodeMark'
import { Panel } from '@/components/ui/panel'
import { type CatalogueConcept } from '@/lib/catalogue'
import { compareNumbers } from '@/lib/naturalSort'
import { cn } from '@/lib/utils'

// MKC-595.7: direction B. One panel per operator, named by the operator; each record a row with
// its codes as `LbsCode`. With `onSelect` (the Catalogue's Records view) each row is a button
// that opens the record's detail; without it (the public demo) the rows are plain.
// MKC-595.12 (item 5): the records in concept number order, as numbers (1, 1.2, 2, ... 11, 11.1).

function Row({ concept }: { concept: CatalogueConcept }) {
  return (
    <>
      <span className="block">
        <span className="font-medium">Messkonzept {concept.number}</span> {concept.title}{' '}
        <span className="font-mono text-xs whitespace-nowrap text-muted-foreground">page {concept.page}</span>
      </span>
      {concept.lbs.length > 0 ? (
        <span className="mt-1 flex flex-wrap items-baseline gap-x-4 gap-y-1 text-xs">
          {concept.lbs.map((mark, index) => (
            <span key={`${mark.code}-${index}`} className="inline-flex flex-wrap items-baseline gap-x-1.5">
              <CodeMark code={mark.code} provenance={mark.provenance} />
              {mark.condition && <span className="text-ink-2">({mark.condition})</span>}
            </span>
          ))}
        </span>
      ) : (
        <span className="mt-1 block text-xs text-muted-foreground">no LBS code</span>
      )}
    </>
  )
}

/** One operator's approved concepts, each code with its own stated or inferred marker. */
export function OperatorConcepts({
  operator,
  concepts,
  selected,
  onSelect,
  right,
}: {
  operator: string
  concepts: CatalogueConcept[]
  /** The chosen record's id, shown pressed. */
  selected?: number | null
  /** Makes each row a button that chooses its record. */
  onSelect?: (concept: CatalogueConcept) => void
  right?: ReactNode
}) {
  return (
    <Panel label={operator} headingLevel={3} right={right} bodyClassName="p-0">
      <ul className="divide-y divide-line text-sm">
        {[...concepts].sort((a, b) => compareNumbers(a.number, b.number)).map((concept) => (
          <li key={concept.record_id}>
            {onSelect ? (
              <button
                type="button"
                aria-pressed={selected === concept.record_id}
                onClick={() => onSelect(concept)}
                className={cn(
                  'block w-full px-3 py-2.5 text-left transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring',
                  selected === concept.record_id ? 'bg-selected' : 'hover:bg-raise',
                )}
              >
                <Row concept={concept} />
              </button>
            ) : (
              <div className="px-3 py-2.5">
                <Row concept={concept} />
              </div>
            )}
          </li>
        ))}
      </ul>
    </Panel>
  )
}
