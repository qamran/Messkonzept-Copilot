import { useId } from 'react'

import type { Dependency, FactKey, LbsMark, OpenQuestion, Recommendation, RecommendedConcept } from '@/lib/advisor'

// MKC-38 (feature 55, decision 111): the recommendation with its LBS codes (stated or
// inferred), the explanation, the citations to approved records and their PDF pages, and the
// open questions. A concept without a citation is never shown as a recommendation: if one
// comes (the backend's check_citations never sends one), nothing of the recommendation is shown.
// MKC-315 (decision 112): concepts that fit only depending on an open fact are shown apart,
// under "Depends on your answer", each with its condition; an open question says which
// concept each answer leads to.

const FACT_NAMES: Record<FactKey, string> = {
  'pv.kwp': 'PV size',
  'pv.feed_in': 'PV feed-in',
  'pv.generation_metered': 'own generation meter',
  'pv.several_plants': 'several generation plants',
  'pv.delimitation': 'delimitation measurement',
  'battery.present': 'battery',
  'battery.inverter': 'battery inverter',
  'sve.modul14a': '§14a module',
  extra_households: 'further households',
}

function condition(dependsOn: Dependency[]): string {
  return 'if ' + dependsOn.map((d) => `${FACT_NAMES[d.field]} is ${d.value}`).join(' and ')
}

function uncited(rec: Recommendation): boolean {
  return [...rec.concepts, ...(rec.conditional ?? [])].some(
    (concept) =>
      !rec.citations.some(
        (citation) => citation.record_key === concept.record_key && citation.concept_id === concept.concept_id,
      ),
  )
}

function LbsList({ marks }: { marks: LbsMark[] }) {
  return (
    <ul aria-label="LBS codes" className="text-sm">
      {marks.map((mark) => (
        <li key={mark.code}>
          {mark.code} ({mark.provenance})
        </li>
      ))}
    </ul>
  )
}

function ConceptHeading({ concept }: { concept: RecommendedConcept }) {
  return (
    <h3 className="font-medium">
      Messkonzept {concept.number}: {concept.title}
    </h3>
  )
}

/** "yes: Messkonzept 3.3; no: Messkonzept 2.2", numbers looked up in the citations. */
function outcomes(question: OpenQuestion, rec: Recommendation): string | null {
  const answers = question.answers ?? []
  if (answers.length === 0) return null
  const number = (key: string) => rec.citations.find((c) => c.record_key === key)?.number ?? key
  return answers
    .map((outcome) => `${outcome.answer}: ${outcome.record_keys.map((key) => `Messkonzept ${number(key)}`).join(', ')}`)
    .join('; ')
}

export function RecommendationCard({ recommendation: rec }: { recommendation: Recommendation }) {
  const citationsId = useId()
  const questionsId = useId()
  const conditionalId = useId()
  const conditional = rec.conditional ?? []

  if (uncited(rec)) {
    return (
      <section aria-label="Recommendation" className="space-y-3 rounded-md border border-destructive p-4">
        <h2 className="font-heading text-xl font-semibold">Recommendation</h2>
        <p role="alert">The recommendation is not shown: it named a concept without a citation.</p>
      </section>
    )
  }

  return (
    <section aria-label="Recommendation" className="space-y-4 rounded-md border p-4">
      <h2 className="font-heading text-xl font-semibold">Recommendation</h2>
      {rec.status === 'none' && <p className="font-medium">No matching concept for this site.</p>}
      {rec.concepts.map((concept) => (
        <article key={concept.record_key} className="space-y-1">
          <ConceptHeading concept={concept} />
          <LbsList marks={concept.lbs} />
        </article>
      ))}
      {conditional.length > 0 && (
        <section aria-labelledby={conditionalId} className="space-y-2 rounded-md border border-dashed p-3">
          <h3 id={conditionalId} className="font-medium">
            Depends on your answer
          </h3>
          {conditional.map((concept) => (
            <article key={concept.record_key} className="space-y-1">
              <ConceptHeading concept={concept} />
              <p className="text-sm">{condition(concept.depends_on)}</p>
              <LbsList marks={concept.lbs} />
            </article>
          ))}
        </section>
      )}
      <p>{rec.explanation}</p>
      {rec.citations.length > 0 && (
        <div className="space-y-1">
          <h3 id={citationsId} className="font-medium">
            Citations
          </h3>
          <ul aria-labelledby={citationsId} className="text-sm">
            {rec.citations.map((citation) => (
              <li key={citation.record_key}>
                {rec.operator_id}, Messkonzept {citation.number}, page {citation.page} (document{' '}
                <span title={citation.document}>{citation.document.slice(0, 12)}…</span>)
              </li>
            ))}
          </ul>
        </div>
      )}
      {rec.questions.length > 0 && (
        <div className="space-y-1">
          <h3 id={questionsId} className="font-medium">
            Open questions
          </h3>
          <ul aria-labelledby={questionsId} className="list-disc pl-5">
            {rec.questions.map((question, index) => {
              const leads = outcomes(question, rec)
              return (
                <li key={index}>
                  {question.text}
                  {leads !== null && <span className="text-muted-foreground"> ({leads})</span>}
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </section>
  )
}
