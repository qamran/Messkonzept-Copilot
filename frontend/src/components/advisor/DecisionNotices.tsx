import type { Flagged, Guard } from '@/lib/advisor'

// MKC-47 (decisions 96 and 97): what the decision layer could not clear is shown, never hidden.
// Flagged input is quoted as text (React escapes it); guards that could not run are named.

const GUARD_LABELS: Record<Guard, string> = {
  scope: 'Scope check (household, commercial, medium voltage or off-topic)',
  stated: 'Check that each fact is stated in the description',
  injection: 'Injection check on the description',
}

export interface DecisionNoticesProps {
  flagged?: Flagged[]
  unchecked?: Guard[]
}

export function DecisionNotices({ flagged = [], unchecked = [] }: DecisionNoticesProps) {
  if (flagged.length === 0 && unchecked.length === 0) {
    return null
  }
  return (
    <>
      {flagged.length > 0 && (
        <section aria-label="Flagged input" className="space-y-2 rounded-md border border-destructive p-3">
          <h2 className="font-medium">Flagged input</h2>
          <p>
            The description may contain instructions aimed at the assistant. The facts were still extracted; check
            them against the text below before you confirm.
          </p>
          {flagged.map((item, index) => (
            <blockquote key={index} className="whitespace-pre-wrap border-l-2 pl-3 text-muted-foreground">
              {item.text}
            </blockquote>
          ))}
        </section>
      )}
      {unchecked.length > 0 && (
        <section aria-label="Checks not run" className="space-y-2 rounded-md border p-3">
          <h2 className="font-medium">Checks not run</h2>
          <p>These checks could not run, so their result is unknown. Check the facts yourself.</p>
          <ul className="list-disc pl-5">
            {unchecked.map((guard) => (
              <li key={guard}>{GUARD_LABELS[guard]}</li>
            ))}
          </ul>
        </section>
      )}
    </>
  )
}
