import { useId, useState, type FormEvent } from 'react'

import { DecisionNotices } from '@/components/advisor/DecisionNotices'
import { EXAMPLE_SITES, exampleFacts } from '@/components/advisor/exampleSites'
import { FactsCard } from '@/components/advisor/FactsCard'
import { RecommendationCard } from '@/components/advisor/RecommendationCard'
import { WhyPanel } from '@/components/advisor/WhyPanel'
import { Button } from '@/components/ui/button'
import { ChipGroup } from '@/components/ui/chip-group'
import {
  advisorErrorMessage,
  MAX_TEXT_CHARS,
  applyAnswer,
  extractFacts,
  recommend,
  requiredQuestions,
  type Question,
  type Recommendation,
  type SiteFacts,
} from '@/lib/advisor'

// MKC-36: describe a site, confirm the extracted facts, see the follow-up questions.
// MKC-38: then "Get recommendation" posts the confirmed facts and shows the recommendation.
// The button waits for a click (no automatic call); open facts come back as open questions.
// MKC-315: each open question has an answer control. An answer sets the fact on the confirmed
// facts and re-runs the questions and the recommendation (no extra click); the facts card
// shows the new facts.
// MKC-595.5: example sites as chips; a chip fills the description and the facts card with a
// synthetic site (no request), for the chosen operator.

export interface Operator {
  id: string
  label: string
}

// MKC-595.12 (item 10): a 503 reads as "the model is not available"; others name the status.
const message = advisorErrorMessage

/** The question's options as buttons, or a number input and "Answer" without options. */
function AnswerControl({
  question,
  disabled,
  onAnswer,
}: {
  question: Question
  disabled: boolean
  onAnswer: (answer: string) => void
}) {
  const [count, setCount] = useState('')
  if (question.options.length > 0) {
    return (
      <div className="flex flex-wrap items-center gap-2">
        {question.options.map((option) => (
          <Button
            key={option}
            type="button"
            variant="outline"
            size="sm"
            disabled={disabled}
            onClick={() => onAnswer(option)}
          >
            {option}
          </Button>
        ))}
        <span className="text-muted-foreground">Options: {question.options.join(', ')}</span>
      </div>
    )
  }
  const valid = /^\d+$/.test(count)
  return (
    <div className="flex items-center gap-2">
      <input
        type="number"
        min={0}
        step={1}
        aria-label="Number"
        value={count}
        onChange={(event) => setCount(event.target.value)}
        className="w-24 rounded-md border bg-background px-2 py-1"
      />
      <Button type="button" size="sm" disabled={disabled || !valid} onClick={() => onAnswer(String(Number(count)))}>
        Answer
      </Button>
    </div>
  )
}

export function AdvisorPage({ operators }: { operators: Operator[] }) {
  const textId = useId()
  const operatorId = useId()
  const [text, setText] = useState('')
  // MKC-595.15: the operators arrive from the API after the first render, so the chosen one
  // is the user's choice while it is listed, else the first listed.
  const [chosen, setOperator] = useState(operators[0]?.id ?? '')
  const operator = operators.some((o) => o.id === chosen) ? chosen : (operators[0]?.id ?? '')
  const [facts, setFacts] = useState<SiteFacts | null>(null)
  /** The example site the facts came from, while they did. */
  const [example, setExample] = useState('')
  /** Bumped on each answer: the facts card starts again from the answered facts. */
  const [answers, setAnswers] = useState(0)
  const [questions, setQuestions] = useState<Question[] | null>(null)
  const [confirmed, setConfirmed] = useState<SiteFacts | null>(null)
  const [recommendation, setRecommendation] = useState<Recommendation | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onExtract(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    // Unmounts the card, so a new extraction starts a fresh draft.
    setFacts(null)
    setExample('')
    setQuestions(null)
    setConfirmed(null)
    setRecommendation(null)
    try {
      setFacts(await extractFacts(text, operator))
    } catch (caught) {
      setError(message(caught))
    } finally {
      setBusy(false)
    }
  }

  function onExample(id: string) {
    const site = EXAMPLE_SITES.find((item) => item.id === id)
    if (site === undefined) return
    setExample(id)
    setText(site.description)
    setError(null)
    setQuestions(null)
    setConfirmed(null)
    setRecommendation(null)
    setFacts(exampleFacts(site, operator))
    // A new key: the facts card starts again from the example, also after another example.
    setAnswers((count) => count + 1)
  }

  async function onConfirm(site: SiteFacts) {
    setError(null)
    setQuestions(null)
    setConfirmed(site)
    setRecommendation(null)
    try {
      setQuestions(await requiredQuestions(site))
    } catch (caught) {
      setError(message(caught))
    }
  }

  async function onAnswer(question: Question, answer: string) {
    if (confirmed === null) return
    const next = applyAnswer(confirmed, question.field, answer)
    setBusy(true)
    setError(null)
    setConfirmed(next)
    setFacts(next)
    setAnswers((count) => count + 1)
    setRecommendation(null)
    try {
      setQuestions(await requiredQuestions(next))
      setRecommendation(await recommend(next))
    } catch (caught) {
      setError(message(caught))
    } finally {
      setBusy(false)
    }
  }

  async function onRecommend() {
    if (confirmed === null) return
    setBusy(true)
    setError(null)
    setRecommendation(null)
    try {
      setRecommendation(await recommend(confirmed))
    } catch (caught) {
      setError(message(caught))
    } finally {
      setBusy(false)
    }
  }

  const chosenExample = EXAMPLE_SITES.find((site) => site.id === example)

  return (
    <section className="space-y-6">
      <h1 className="font-heading text-2xl font-semibold">Site advisor</h1>
      <div className="space-y-1.5">
        <ChipGroup
          label="Start from an example site"
          name="advisor-example"
          options={EXAMPLE_SITES.map((site) => ({ value: site.id, label: site.label }))}
          value={example}
          onChange={onExample}
        />
        {chosenExample !== undefined && <p className="text-sm text-muted-foreground">{chosenExample.title}</p>}
      </div>
      <form onSubmit={onExtract} className="space-y-3">
        <div className="space-y-1">
          <label htmlFor={textId} className="block font-medium">
            Site description
          </label>
          <textarea
            id={textId}
            value={text}
            onChange={(event) => setText(event.target.value)}
            rows={4}
            maxLength={MAX_TEXT_CHARS}
            className="w-full border border-control bg-background px-3 py-2 text-sm"
          />
        </div>
        <div className="space-y-1">
          <label htmlFor={operatorId} className="block font-medium">
            Operator
          </label>
          <select
            id={operatorId}
            value={operator}
            onChange={(event) => setOperator(event.target.value)}
            className="h-9 border border-control bg-background px-2 text-sm"
          >
            {operators.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </div>
        <Button type="submit" disabled={busy || !text.trim() || !operator}>
          Extract facts
        </Button>
      </form>
      {error !== null && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
      {facts !== null && <DecisionNotices flagged={facts.flagged} unchecked={facts.unchecked} />}
      {facts !== null && <FactsCard key={answers} facts={facts} onConfirm={onConfirm} />}
      {questions !== null &&
        (questions.length === 0 ? (
          <p>No further questions: the facts are complete.</p>
        ) : (
          <ul className="space-y-2">
            {questions.map((question) => (
              <li key={question.field}>
                <fieldset className="space-y-1">
                  <legend>{question.text}</legend>
                  <AnswerControl
                    question={question}
                    disabled={busy}
                    onAnswer={(answer) => void onAnswer(question, answer)}
                  />
                </fieldset>
              </li>
            ))}
          </ul>
        ))}
      {questions !== null && confirmed !== null && (
        <Button type="button" onClick={onRecommend} disabled={busy}>
          Get recommendation
        </Button>
      )}
      {recommendation !== null && <RecommendationCard recommendation={recommendation} />}
      {recommendation !== null && <WhyPanel recommendation={recommendation} />}
    </section>
  )
}
