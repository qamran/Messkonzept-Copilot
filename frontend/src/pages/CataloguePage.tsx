import { useEffect, useId, useState } from 'react'

import { ComparisonTable } from '@/components/catalogue/ComparisonTable'
import { OperatorConcepts } from '@/components/catalogue/OperatorConcepts'
import { fetchCatalogue, fetchComparison, type Catalogue, type Comparison } from '@/lib/catalogue'

// MKC-41 (feature 59, decisions 118 and 119): the approved catalogue side by side by LBS code,
// then per operator. Columns, rows and operators come from the data; nothing is hard-coded.

interface Loaded {
  catalogue: Catalogue
  comparison: Comparison
}

export function CataloguePage() {
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [error, setError] = useState<string | null>(null)
  const byCode = useId()
  const apart = useId()
  const perOperator = useId()

  useEffect(() => {
    let live = true
    Promise.all([fetchCatalogue(), fetchComparison()])
      .then(([catalogue, comparison]) => {
        if (live) setLoaded({ catalogue, comparison })
      })
      .catch((caught: unknown) => {
        if (live) setError(caught instanceof Error ? caught.message : String(caught))
      })
    return () => {
      live = false
    }
  }, [])

  return (
    <section className="space-y-8">
      <div className="space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Catalogue</h1>
        <p className="text-sm text-muted-foreground">
          The approved Messkonzepte, side by side by LBS code. &ldquo;(stated)&rdquo;: the operator prints the code;
          &ldquo;(inferred)&rdquo;: the code is inferred from the concept, the operator does not print it.
        </p>
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {!loaded && !error && <p className="text-sm text-muted-foreground">Loading the catalogue…</p>}
      {loaded && (
        <>
          <section aria-labelledby={byCode} className="space-y-3">
            <h2 id={byCode} className="font-heading text-lg font-semibold">
              By LBS code
            </h2>
            {loaded.comparison.rows.length > 0 ? (
              <ComparisonTable comparison={loaded.comparison} />
            ) : (
              <p className="text-sm">No approved concept carries an LBS code yet.</p>
            )}
          </section>
          {loaded.comparison.no_lbs.length > 0 && (
            <section aria-labelledby={apart} className="space-y-3">
              <h2 id={apart} className="font-heading text-lg font-semibold">
                No LBS code
              </h2>
              <ul className="space-y-1 text-sm">
                {loaded.comparison.no_lbs.map((concept) => (
                  <li key={concept.record_id}>
                    <span className="font-medium">Messkonzept {concept.number}</span> {concept.title}{' '}
                    <span className="text-muted-foreground">
                      {concept.operator_id}, page {concept.page}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section aria-labelledby={perOperator} className="space-y-4">
            <h2 id={perOperator} className="font-heading text-lg font-semibold">
              Concepts per operator
            </h2>
            {loaded.catalogue.operators.length > 0 ? (
              loaded.catalogue.operators.map((entry) => (
                <OperatorConcepts key={entry.operator_id} operator={entry.operator_id} concepts={entry.concepts} />
              ))
            ) : (
              <p className="text-sm">No approved records yet.</p>
            )}
          </section>
        </>
      )}
    </section>
  )
}
