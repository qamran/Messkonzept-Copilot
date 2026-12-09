import { Panel } from '@/components/ui/panel'
import type { Flagged, Guard } from '@/lib/advisor'

// MKC-47 (decisions 96 and 97): what the decision layer could not clear is shown, never hidden.
// Flagged input is quoted as text (React escapes it); guards that could not run are named.
// MKC-595.5: each notice is a Panel (a region named by its header).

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
        <Panel label="Flagged input" className="border-destructive" bodyClassName="space-y-2 p-4 text-sm">
          <p>
            The description may contain instructions aimed at the assistant. The facts were still extracted; check
            them against the text below before you confirm.
          </p>
          {flagged.map((item, index) => (
            <blockquote
              key={index}
              className="border-l-2 border-destructive bg-read px-3 py-2 font-mono text-xs whitespace-pre-wrap text-read-foreground"
            >
              {item.text}
            </blockquote>
          ))}
        </Panel>
      )}
      {unchecked.length > 0 && (
        <Panel label="Checks not run" bodyClassName="space-y-2 p-4 text-sm">
          <p>These checks could not run, so their result is unknown. Check the facts yourself.</p>
          <ul className="list-disc pl-5">
            {unchecked.map((guard) => (
              <li key={guard}>{GUARD_LABELS[guard]}</li>
            ))}
          </ul>
        </Panel>
      )}
    </>
  )
}
