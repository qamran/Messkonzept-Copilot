import { useId } from 'react'

import { RECOMMENDATION_STATUS } from '@/components/advisor/recommendationStatus'
import { SourceLink } from '@/components/catalogue/SourceLink'
import { LbsCode } from '@/components/ui/lbs-code'
import { Panel } from '@/components/ui/panel'
import { StatusBadge } from '@/components/ui/status-badge'
import type { Dependency, FactKey, LbsMark, OpenQuestion, Recommendation, RecommendedConcept } from '@/lib/advisor'

// MKC-38 (feature 55, decision 111): the recommendation with its LBS codes (stated or
// inferred), the explanation, the citations to approved records and their PDF pages, and the
// open questions. A concept without a citation is never shown as a recommendation: if one
// comes (the backend's check_citations never sends one), nothing of the recommendation is shown.
// MKC-315 (decision 112): concepts that fit only depending on an open fact are shown apart,
// under "Depends on your answer", each with its condition; an open question says which
// concept each answer leads to.
// MKC-595.5: a Panel; each code an `LbsCode` (its "<code> (stated|inferred)" text stays for
// screen readers), and each citation's page as a mono tag.
// MKC-365.2 (decision 329): a record with two codes shows both, each with the record's condition
// for it (printed by the operator for a stated code, written at extraction for an inferred one,
// shown beside its `inferred` mark); the advisor picks none. Keyed by code and position: one
// code may be stored twice with two conditions.
// MKC-595.12 (the user's browser check, items 11 to 13): a status badge on top for every outcome
// (the demo's mapping), the page tag next to each concept's heading, the explanation folded into
// a "Full explanation" disclosure, and a "none" result's open questions in the demo's dashed box.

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
    <ul aria-label="LBS codes" className="space-y-1">
      {marks.map((mark, index) => (
        <li key={`${mark.code}-${index}`}>
          <span aria-hidden="true">
            <LbsCode code={mark.code} provenance={mark.provenance} />
            {mark.condition && <span className="ml-2 text-xs text-muted-foreground">if {mark.condition}</span>}
          </span>
          <span className="sr-only">
            {mark.condition
              ? `${mark.code} (${mark.provenance}), if ${mark.condition}`
              : `${mark.code} (${mark.provenance})`}
          </span>
        </li>
      ))}
    </ul>
  )
}

const PAGE_TAG = 'border border-control bg-raise px-1.5 font-mono text-xs font-medium whitespace-nowrap text-foreground'

/** The concept's heading; its cited page as a tag beside it, outside the heading's name. */
function ConceptHeading({ concept, rec }: { concept: RecommendedConcept; rec: Recommendation }) {
  const citation = rec.citations.find(
    (c) => c.record_key === concept.record_key && c.concept_id === concept.concept_id,
  )
  return (
    <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
      <h3 className="font-medium">
        Messkonzept {concept.number}: {concept.title}
      </h3>
      {citation && <span className={PAGE_TAG}>page {citation.page}</span>}
    </div>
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
      <Panel label="Recommendation" className="border-destructive" bodyClassName="p-4">
        <p role="alert">The recommendation is not shown: it named a concept without a citation.</p>
      </Panel>
    )
  }

  const status = RECOMMENDATION_STATUS[rec.status]
  return (
    <Panel label="Recommendation" bodyClassName="space-y-4 p-4">
      <StatusBadge variant={status.variant}>{status.text}</StatusBadge>
      {rec.status === 'none' && <p className="font-medium">No matching concept for this site.</p>}
      {rec.concepts.map((concept) => (
        <article key={concept.record_key} className="space-y-1">
          <ConceptHeading concept={concept} rec={rec} />
          <LbsList marks={concept.lbs} />
        </article>
      ))}
      {conditional.length > 0 && (
        <section aria-labelledby={conditionalId} className="space-y-3 border border-line bg-raise p-3">
          <h3 id={conditionalId} className="font-medium">
            Depends on your answer
          </h3>
          {conditional.map((concept) => (
            <article key={concept.record_key} className="space-y-1">
              <ConceptHeading concept={concept} rec={rec} />
              <p className="text-sm">{condition(concept.depends_on)}</p>
              <LbsList marks={concept.lbs} />
            </article>
          ))}
        </section>
      )}
      <details className="text-sm">
        <summary className="cursor-pointer font-medium text-ink-2 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring">
          Full explanation
        </summary>
        <p className="mt-2 max-w-[75ch]">{rec.explanation}</p>
      </details>
      {rec.citations.length > 0 && (
        <div className="space-y-1">
          <h3 id={citationsId} className="font-medium">
            Citations
          </h3>
          <ul aria-labelledby={citationsId} className="space-y-1 text-sm">
            {rec.citations.map((citation) => (
              <li key={citation.record_key}>
                {rec.operator_id}, Messkonzept {citation.number},{' '}
                <span className={PAGE_TAG}>page {citation.page}</span>{' '}
                <SourceLink document={citation.document} page={citation.page} sourceUrl={citation.source_url} />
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
          <ul
            aria-labelledby={questionsId}
            className={rec.status === 'none' ? 'space-y-2 text-sm' : 'list-disc pl-5 text-sm'}
          >
            {rec.questions.map((question, index) => {
              const leads = outcomes(question, rec)
              return (
                <li
                  key={index}
                  className={
                    rec.status === 'none'
                      ? 'border border-dashed border-control bg-raise px-3 py-2 text-ink-2'
                      : undefined
                  }
                >
                  {question.text}
                  {leads !== null && <span className="text-muted-foreground"> ({leads})</span>}
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </Panel>
  )
}
