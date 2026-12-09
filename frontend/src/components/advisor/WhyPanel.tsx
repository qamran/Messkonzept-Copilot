import { useId, useState } from 'react'

import { Button } from '@/components/ui/button'
import { OptionGroup } from '@/components/ui/option-group'
import { Panel } from '@/components/ui/panel'
import type { Recommendation, RecommendedConcept } from '@/lib/advisor'
import { askWhy, type GroundedAnswer, type QuotedPassage, type WithLegalReasons } from '@/lib/why'

// MKC-51 (features 72 and 73, decisions 127-129): under the recommendation, the legal reasons
// quoted with their source links, and "Ask why" about a shown concept. A passage is untrusted
// text: React escapes it, and only an https: URL becomes a link. A flagged passage is shown
// marked, never dropped; a passage that was not checked says so. The answer text is plain
// text (no links made from it). Nothing is requested until "Ask".
// MKC-394 (decision 191): a passage shows its short excerpt, with the full Absatz behind
// "Show all"; no excerpt (an older backend), an empty one or one equal to the quote: the quote.
// MKC-595.5: a Panel; the concept to ask about is an option group; a record's page is a tag.

const MAX_QUESTION_CHARS = 1000

type WhyRecommendation = Recommendation & WithLegalReasons
type Props = { recommendation: WhyRecommendation }

function safeUrl(url: string): string | null {
  try {
    return new URL(url).protocol === 'https:' ? url : null
  } catch {
    return null
  }
}

function GuardNote({ passage }: { passage: QuotedPassage }) {
  if (passage.guard === 'flagged') {
    return <p className="text-sm font-medium text-destructive">Flagged: this passage may contain instructions.</p>
  }
  if (passage.guard === 'not_checked') {
    return <p className="text-sm text-muted-foreground">Not checked for injected instructions.</p>
  }
  return null
}

function Passage({ passage }: { passage: QuotedPassage }) {
  const quoteId = useId()
  const [all, setAll] = useState(false)
  const href = safeUrl(passage.url)
  const excerpt = passage.excerpt
  const short = excerpt !== undefined && excerpt !== '' && excerpt !== passage.quote
  return (
    <li className="space-y-1">
      <blockquote
        id={quoteId}
        className="border-l-2 border-line bg-read px-3 py-2 text-sm whitespace-pre-line text-read-foreground"
      >
        {short && !all ? excerpt : passage.quote}
      </blockquote>
      {short && (
        <Button
          type="button"
          variant="link"
          size="xs"
          aria-expanded={all}
          aria-controls={quoteId}
          onClick={() => setAll((open) => !open)}
        >
          {all ? 'Show less' : 'Show all'}
        </Button>
      )}
      <p className="text-sm">
        {href !== null ? (
          <a href={href} target="_blank" rel="noopener noreferrer" className="underline">
            {passage.title}
          </a>
        ) : (
          <span>{passage.title}</span>
        )}
        , {passage.source_ref}
      </p>
      <GuardNote passage={passage} />
    </li>
  )
}

function Passages({ passages }: { passages: QuotedPassage[] }) {
  return (
    <ul className="space-y-3">
      {passages.map((passage) => (
        <Passage key={passage.chunk_id} passage={passage} />
      ))}
    </ul>
  )
}

function LegalReasonsSection({ recommendation }: Props) {
  const headingId = useId()
  const reasons = recommendation.legal_reasons
  if (reasons === undefined || reasons === null) return null
  return (
    <section aria-labelledby={headingId} className="space-y-2">
      <h3 id={headingId} className="font-medium">
        Legal reasons
      </h3>
      {reasons.status === 'found' && <Passages passages={reasons.passages} />}
      {reasons.status === 'not_covered' && <p className="text-sm">Not covered by the sources.</p>}
      {reasons.status === 'unavailable' && <p className="text-sm">Legal reasons are unavailable right now.</p>}
    </section>
  )
}

function AnswerSection({ answer }: { answer: GroundedAnswer }) {
  const headingId = useId()
  return (
    <section aria-labelledby={headingId} className="space-y-2">
      <h4 id={headingId} className="font-medium">
        Answer
      </h4>
      <p className="whitespace-pre-line">{answer.text}</p>
      {answer.passages.length > 0 && <Passages passages={answer.passages} />}
      {answer.records.length > 0 && (
        <ul className="space-y-1 text-sm">
          {answer.records.map((record) => (
            <li key={record.record_key}>
              Messkonzept {record.number},{' '}
              <span className="border border-control bg-raise px-1.5 font-mono text-xs font-medium">page {record.page}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

type Asked = { recommendation: WhyRecommendation; answer: GroundedAnswer | null; error: string | null }

function AskWhy({ recommendation, concepts }: Props & { concepts: RecommendedConcept[] }) {
  const headingId = useId()
  const questionId = useId()
  const conceptName = useId()
  const [question, setQuestion] = useState('')
  const [picked, setPicked] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [asked, setAsked] = useState<Asked | null>(null)
  const recordKey = concepts.find((c) => c.record_key === picked)?.record_key ?? concepts[0].record_key
  // An answer belongs to the recommendation it was asked about; a new recommendation clears it.
  const current = asked !== null && asked.recommendation === recommendation ? asked : null

  async function onAsk() {
    setBusy(true)
    try {
      const answer = await askWhy(recordKey, question)
      setAsked({ recommendation, answer, error: null })
    } catch (error) {
      setAsked({ recommendation, answer: null, error: error instanceof Error ? error.message : String(error) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <section aria-labelledby={headingId} className="space-y-2">
      <h3 id={headingId} className="font-medium">
        Ask why
      </h3>
      {concepts.length > 1 && (
        <OptionGroup
          label="Concept"
          name={conceptName}
          options={concepts.map((concept) => ({ value: concept.record_key, label: `Messkonzept ${concept.number}` }))}
          value={recordKey}
          onChange={setPicked}
        />
      )}
      <div className="space-y-1">
        <label htmlFor={questionId} className="block text-sm">
          Question
        </label>
        <textarea
          id={questionId}
          value={question}
          maxLength={MAX_QUESTION_CHARS}
          onChange={(event) => setQuestion(event.target.value)}
          className="w-full border border-control bg-background px-3 py-2 text-sm"
          rows={2}
        />
      </div>
      <Button type="button" onClick={() => void onAsk()} disabled={busy || question.trim() === ''}>
        Ask
      </Button>
      {current?.error != null && (
        <p role="alert" className="text-destructive">
          {current.error}
        </p>
      )}
      {current?.answer != null && <AnswerSection answer={current.answer} />}
    </section>
  )
}

export function WhyPanel({ recommendation }: Props) {
  const concepts = [...recommendation.concepts, ...(recommendation.conditional ?? [])]
  // Nothing to show: no empty panel.
  if (concepts.length === 0 && recommendation.legal_reasons == null) return null
  return (
    <Panel label="Why this concept" bodyClassName="space-y-5 p-4">
      <LegalReasonsSection recommendation={recommendation} />
      {concepts.length > 0 && <AskWhy recommendation={recommendation} concepts={concepts} />}
    </Panel>
  )
}
