import { useEffect, useId, useState } from 'react'

import { RECOMMENDATION_STATUS } from '@/components/advisor/recommendationStatus'
import { CodeMark } from '@/components/catalogue/CodeMark'
import { ComparisonTable } from '@/components/catalogue/ComparisonTable'
import { OperatorConcepts } from '@/components/catalogue/OperatorConcepts'
import { SourceLink } from '@/components/catalogue/SourceLink'
import { ChipGroup } from '@/components/ui/chip-group'
import { Panel } from '@/components/ui/panel'
import { StatusBadge } from '@/components/ui/status-badge'
import type { RecommendedConcept, RecordCitation } from '@/lib/advisor'
import type { Catalogue, Comparison } from '@/lib/catalogue'
import {
  fetchPublicCatalogue,
  fetchPublicComparison,
  fetchPublicExamples,
  type DemoExample,
} from '@/lib/publicApi'

// MKC-43 (feature 61, decisions 155 to 157): the public demo. No sign-in, no model call: the
// page reads only `/api/public/*` through `publicApi` (never `apiFetch`, which attaches the
// Clerk token). The examples are the backend's deterministic recommendations for synthetic sites.
// MKC-595.11 (direction B): each part is a Panel; the examples are chips, one example shown at a
// time; each code an `LbsCode` (through `CodeMark`, which keeps "(stated|inferred)" for screen
// readers) and each citation's page a mono tag.
// MKC-595: a citation with the operator's URL links that PDF at its page (`SourceLink`); the
// stored copy is never offered here (it needs a signed-in user, and this page never uses
// `apiFetch`).

const STEPS: { name: string; text: string }[] = [
  { name: 'Fetch', text: "The operator's Messkonzept PDF is fetched from an allow-listed address." },
  { name: 'Extract', text: 'An agent reads each concept and drafts a structured record with its LBS codes.' },
  { name: 'Approval', text: 'A human reviewer checks every draft against the PDF page and approves or corrects it.' },
  { name: 'Catalogue', text: 'Only approved records enter the catalogue you see below.' },
  { name: 'Advisor', text: 'The advisor matches a site to a concept by fixed rules and cites the PDF page.' },
]

/**
 * MKC-595.12 (item 1): the "<prefix>: " every title starts with (e.g. "Synthetic house in
 * Berlin: "), or "" when there is none, only one title, or a title would be left empty.
 */
function sharedPrefix(titles: string[]): string {
  if (titles.length < 2) return ''
  const end = titles[0].indexOf(': ')
  if (end < 0) return ''
  const prefix = titles[0].slice(0, end + 2)
  return titles.every((title) => title.startsWith(prefix) && title.length > prefix.length) ? prefix : ''
}

/** The title without the shared prefix; a shortened label starts with a capital letter. */
function chipLabel(title: string, prefix: string): string {
  if (!prefix) return title
  const rest = title.slice(prefix.length)
  return rest.charAt(0).toUpperCase() + rest.slice(1)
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
    <li className="space-y-1 bg-card px-3 py-2.5">
      <span className="block">
        <span className="font-semibold">Messkonzept {concept.number}</span> {concept.title}
      </span>
      <span className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-sm">
        {concept.lbs.length > 0 ? (
          concept.lbs.map((mark, index) => (
            <span key={`${mark.code}-${index}`}>
              <CodeMark code={mark.code} provenance={mark.provenance} />
            </span>
          ))
        ) : (
          <span className="text-muted-foreground">no LBS code</span>
        )}
        {citation && (
          <span className="border border-control bg-raise px-1.5 font-mono text-xs font-medium whitespace-nowrap text-foreground">
            page {citation.page}
          </span>
        )}
        {citation && (
          <SourceLink document={citation.document} page={citation.page} sourceUrl={citation.source_url} stored={false} />
        )}
      </span>
      {note && <span className="block font-mono text-xs text-signal-ink">{note}</span>}
    </li>
  )
}

function Example({ example }: { example: DemoExample }) {
  const heading = useId()
  const rec = example.recommendation
  const status = RECOMMENDATION_STATUS[rec.status]
  return (
    <article aria-labelledby={heading} className="space-y-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h3 id={heading} className="font-heading text-base font-semibold">
          {example.title}
        </h3>
        <StatusBadge variant={status.variant}>{status.text}</StatusBadge>
      </div>
      <p className="max-w-[65ch] text-sm">{rec.explanation}</p>
      {rec.concepts.length + rec.conditional.length > 0 && (
        <ul className="flex flex-col gap-px border border-line bg-line">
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
        <p key={index} className="border border-dashed border-control bg-raise px-3 py-2 text-sm text-ink-2">
          Open question: {question.text}
        </p>
      ))}
    </article>
  )
}

/** The examples as chips; the chosen one's result below (the first by default). */
function Examples({ list }: { list: DemoExample[] }) {
  const [chosen, setChosen] = useState<string | null>(null)
  if (list.length === 0) return <p className="text-sm">No examples yet.</p>
  const example = list.find((x) => x.id === chosen) ?? list[0]
  const prefix = sharedPrefix(list.map((x) => x.title))
  return (
    <div className="space-y-4">
      <ChipGroup
        label="Start from an example site"
        name="demo-example"
        options={list.map((x) => ({ value: x.id, label: chipLabel(x.title, prefix) }))}
        value={example.id}
        onChange={setChosen}
      />
      <div aria-live="polite">
        <Example key={example.id} example={example} />
      </div>
    </div>
  )
}

export function DemoPage() {
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [shown, setShown] = useState<Examples>({ status: 'loading' })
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
    <section className="space-y-4">
      <div className="max-w-[75ch] space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Messkonzept-Copilot demo</h1>
        <p className="text-sm text-muted-foreground">
          A read-only look at the product, without signing in. Everything here comes from the approved catalogue and
          fixed rules; no AI model runs when you open this page. The example sites are synthetic.
        </p>
      </div>
      <Panel label="How it works" bodyClassName="p-0">
        <ol className="grid grid-cols-[repeat(auto-fit,minmax(min(190px,100%),1fr))] gap-px bg-line">
          {STEPS.map((step, index) => (
            <li key={step.name} className="space-y-1 bg-card p-3">
              <p className="font-semibold">
                <span aria-hidden="true" className="mr-1.5 font-mono text-muted-foreground">
                  {index + 1}
                </span>
                {step.name}.
              </p>
              <p className="text-sm text-muted-foreground">{step.text}</p>
            </li>
          ))}
        </ol>
      </Panel>
      {error && (
        <p role="alert" className="border border-destructive bg-card p-3 text-sm text-destructive">
          {error}
        </p>
      )}
      {shown.status === 'loading' ? (
        <p className="text-sm text-muted-foreground">Loading the examples…</p>
      ) : (
        <Panel
          label="Advisor examples"
          right={<span className="text-xs text-muted-foreground">Synthetic houses, precomputed</span>}
          bodyClassName="space-y-3 p-3"
        >
          <p className="text-sm text-muted-foreground">
            What the advisor recommends for a few synthetic houses. Each concept names the page of the
            operator&rsquo;s PDF it is printed on.
          </p>
          {shown.status === 'error' ? (
            <p role="alert" className="text-sm text-destructive">
              The examples could not be loaded ({shown.message}).
            </p>
          ) : (
            <Examples list={shown.list} />
          )}
        </Panel>
      )}
      {!loaded && !error && <p className="text-sm text-muted-foreground">Loading the demo…</p>}
      {loaded && (
        <>
          <Panel label="Comparison by LBS code" bodyClassName="p-0">
            <p className="border-b border-line p-3 text-sm text-muted-foreground">
              &ldquo;(stated)&rdquo;: the operator prints the code; &ldquo;(inferred)&rdquo;: the code is inferred from
              the concept, the operator does not print it.
            </p>
            {loaded.comparison.rows.length > 0 ? (
              <ComparisonTable comparison={loaded.comparison} />
            ) : (
              <p className="p-3 text-sm">No approved concept carries an LBS code yet.</p>
            )}
          </Panel>
          {/* Each operator is its own panel (OperatorConcepts), so the region is a plain section. */}
          <section aria-labelledby={perOperator} className="space-y-3">
            <h2 id={perOperator} className="font-mono text-xs font-medium tracking-wider text-ink-2 uppercase">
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
