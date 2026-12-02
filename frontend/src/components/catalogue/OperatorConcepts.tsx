import { useId } from 'react'

import { marker, type CatalogueConcept } from '@/lib/catalogue'

/** One operator's approved concepts, each code with its own stated or inferred marker. */
export function OperatorConcepts({ operator, concepts }: { operator: string; concepts: CatalogueConcept[] }) {
  const heading = useId()
  return (
    <section aria-labelledby={heading} className="space-y-2">
      <h3 id={heading} className="font-heading font-semibold">
        {operator}
      </h3>
      <ul className="space-y-2 text-sm">
        {concepts.map((concept) => (
          <li key={concept.record_id}>
            <span className="font-medium">Messkonzept {concept.number}</span> {concept.title}{' '}
            <span className="text-muted-foreground">page {concept.page}</span>
            {concept.lbs.length > 0 ? (
              <span className="block text-xs">
                {concept.lbs.map((mark, index) => (
                  <span key={`${mark.code}-${index}`}>
                    {index > 0 && ', '}
                    <span className="font-mono">{mark.code}</span> {marker(mark.provenance)}
                    {mark.condition && ` (${mark.condition})`}
                  </span>
                ))}
              </span>
            ) : (
              <span className="block text-xs text-muted-foreground">no LBS code</span>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
