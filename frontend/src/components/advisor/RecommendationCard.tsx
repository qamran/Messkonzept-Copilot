import { useId } from 'react'

import type { Recommendation } from '@/lib/advisor'

// MKC-38 (feature 55, decision 111): the recommendation with its LBS codes (stated or
// inferred), the explanation, the citations to approved records and their PDF pages, and the
// open questions. A concept without a citation is never shown as a recommendation: if one
// comes (the backend's check_citations never sends one), nothing of the recommendation is shown.

function uncited(rec: Recommendation): boolean {
  return rec.concepts.some(
    (concept) =>
      !rec.citations.some(
        (citation) => citation.record_key === concept.record_key && citation.concept_id === concept.concept_id,
      ),
  )
}

export function RecommendationCard({ recommendation: rec }: { recommendation: Recommendation }) {
  const citationsId = useId()
  const questionsId = useId()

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
          <h3 className="font-medium">
            Messkonzept {concept.number}: {concept.title}
          </h3>
          <ul aria-label="LBS codes" className="text-sm">
            {concept.lbs.map((mark) => (
              <li key={mark.code}>
                {mark.code} ({mark.provenance})
              </li>
            ))}
          </ul>
        </article>
      ))}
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
            {rec.questions.map((question, index) => (
              <li key={index}>{question.text}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
