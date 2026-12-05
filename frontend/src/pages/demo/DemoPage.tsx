import { useEffect, useId, useState } from 'react'

import { ComparisonTable } from '@/components/catalogue/ComparisonTable'
import { OperatorConcepts } from '@/components/catalogue/OperatorConcepts'
import type { RecommendedConcept, RecordCitation } from '@/lib/advisor'
import { marker, type Catalogue, type Comparison } from '@/lib/catalogue'
import {
  fetchPublicCatalogue,
  fetchPublicComparison,
  fetchPublicExamples,
  type DemoExample,
} from '@/lib/publicApi'

// MKC-43 (feature 61, decisions 155 to 157): the public demo. No sign-in, no model call: the
// page reads only `/api/public/*` through `publicApi` (never `apiFetch`, which attaches the
// Clerk token). The examples are the backend's deterministic recommendations for synthetic sites.

const STEPS: { name: string; text: string }[] = [
  { name: 'Fetch', text: "The operator's Messkonzept PDF is fetched from an allow-listed address." },
  { name: 'Extract', text: 'An agent reads each concept and drafts a structured record with its LBS codes.' },
  { name: 'Approval', text: 'A human reviewer checks every draft against the PDF page and approves or corrects it.' },
  { name: 'Catalogue', text: 'Only approved records enter the catalogue you see below.' },
  { name: 'Advisor', text: 'The advisor matches a site to a concept by fixed rules and cites the PDF page.' },
]

const STATUS: Record<DemoExample['recommendation']['status'], string> = {
  match: 'One concept fits',
  ambiguous: 'Several concepts fit',
  conditional: 'Depends on an open answer',
  none: 'No approved concept fits',
}

interface Loaded {
  catalogue: Catalogue
  comparison: Comparison
}

/**
 * MKC-438 (decision 183): the examples load apart, so their failure never hides the catalogue.
 * MKC-485 (decision 199): their alert names only their own failure, never what else shows.
 */
type Examples = { status: 'loading' } | { status: 'ok'; list: DemoExample[] } | { status: 'error'; message: string }

function message(caught: unknown): string {
  return caught instanceof Error ? caught.message : String(caught)
}

/** One concept of an example: number, title, each code with its own marker, and its PDF page. */
function Concept({
  concept,
  citations,
  note,
}: {
  concept: RecommendedConcept
  citations: RecordCitation[]
  note?: string
}) {
  const citation = citations.find((c) => c.concept_id === concept.concept_id)
  return (
    <li>
      <span className="font-medium">Messkonzept {concept.number}</span> {concept.title}{' '}
      {citation && <span className="text-muted-foreground">page {citation.page}</span>}
      <span className="block text-xs">
        {concept.lbs.length > 0
          ? concept.lbs.map((mark, index) => (
              <span key={`${mark.code}-${index}`}>
                {index > 0 && ', '}
                <span className="font-mono">{mark.code}</span> {marker(mark.provenance)}
              </span>
            ))
          : 'no LBS code'}
      </span>
      {note && <span className="block text-xs italic">{note}</span>}
    </li>
  )
}

function Example({ example }: { example: DemoExample }) {
  const heading = useId()
  const rec = example.recommendation
  return (
    <article aria-labelledby={heading} className="space-y-2 rounded-lg border p-4">
      <h3 id={heading} className="font-heading font-semibold">
        {example.title}
      </h3>
      <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{STATUS[rec.status]}</p>
      <p className="text-sm">{rec.explanation}</p>
      {rec.concepts.length + rec.conditional.length > 0 && (
        <ul className="space-y-2 text-sm">
          {rec.concepts.map((concept) => (
            <Concept key={concept.record_key} concept={concept} citations={rec.citations} />
          ))}
          {rec.conditional.map((concept) => (
            <Concept
              key={concept.record_key}
              concept={concept}
              citations={rec.citations}
              note={`Fits only if: ${concept.depends_on.map((d) => `${d.field} = ${d.value}`).join(', ')}`}
            />
          ))}
        </ul>
      )}
      {rec.questions.map((question, index) => (
        <p key={index} className="text-sm text-muted-foreground">
          Open question: {question.text}
        </p>
      ))}
    </article>
  )
}

export function DemoPage() {
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [shown, setShown] = useState<Examples>({ status: 'loading' })
  const how = useId()
  const examples = useId()
  const byCode = useId()
  const perOperator = useId()

  useEffect(() => {
    let live = true
    Promise.all([fetchPublicCatalogue(), fetchPublicComparison()])
      .then(([catalogue, comparison]) => {
        if (live) setLoaded({ catalogue, comparison })
      })
      .catch((caught: unknown) => {
        if (live) setError(message(caught))
      })
    fetchPublicExamples()
      .then((list) => {
        if (live) setShown({ status: 'ok', list })
      })
      .catch((caught: unknown) => {
        if (live) setShown({ status: 'error', message: message(caught) })
      })
    return () => {
      live = false
    }
  }, [])

  return (
    <section className="space-y-8">
      <div className="space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Messkonzept-Copilot demo</h1>
        <p className="text-sm text-muted-foreground">
          A read-only look at the product, without signing in. Everything here comes from the approved catalogue and
          fixed rules; no AI model runs when you open this page. The example sites are synthetic.
        </p>
      </div>
      <section aria-labelledby={how} className="space-y-3">
        <h2 id={how} className="font-heading text-lg font-semibold">
          How it works
        </h2>
        <ol className="list-decimal space-y-1 pl-5 text-sm">
          {STEPS.map((step) => (
            <li key={step.name}>
              <span className="font-medium">{step.name}.</span> {step.text}
            </li>
          ))}
        </ol>
      </section>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {shown.status === 'loading' ? (
        <p className="text-sm text-muted-foreground">Loading the examples…</p>
      ) : (
        <section aria-labelledby={examples} className="space-y-3">
          <h2 id={examples} className="font-heading text-lg font-semibold">
            Advisor examples
          </h2>
          <p className="text-sm text-muted-foreground">
            What the advisor recommends for a few synthetic houses. Each concept names the page of the
            operator&rsquo;s PDF it is printed on.
          </p>
          {shown.status === 'error' ? (
            <p role="alert" className="text-sm text-destructive">
              The examples could not be loaded ({shown.message}).
            </p>
          ) : shown.list.length > 0 ? (
            shown.list.map((example) => <Example key={example.id} example={example} />)
          ) : (
            <p className="text-sm">No examples yet.</p>
          )}
        </section>
      )}
      {!loaded && !error && <p className="text-sm text-muted-foreground">Loading the demo…</p>}
      {loaded && (
        <>
          <section aria-labelledby={byCode} className="space-y-3">
            <h2 id={byCode} className="font-heading text-lg font-semibold">
              Comparison by LBS code
            </h2>
            <p className="text-sm text-muted-foreground">
              &ldquo;(stated)&rdquo;: the operator prints the code; &ldquo;(inferred)&rdquo;: the code is inferred from
              the concept, the operator does not print it.
            </p>
            {loaded.comparison.rows.length > 0 ? (
              <ComparisonTable comparison={loaded.comparison} />
            ) : (
              <p className="text-sm">No approved concept carries an LBS code yet.</p>
            )}
          </section>
          <section aria-labelledby={perOperator} className="space-y-4">
            <h2 id={perOperator} className="font-heading text-lg font-semibold">
              Catalogue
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
