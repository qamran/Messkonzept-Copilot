import { Button } from '@/components/ui/button'

// MKC-40 (the user's decision, 02.12.2026): a start is confirmed first. The dialog names the
// operator, says the run makes live model calls and names the configured cost limit
// ("unknown" when it can't be read, never a made-up number).

type Props = {
  operator: string
  // MKC-333: the same dialog confirms a resume (decision 116); the default is a start.
  action?: 'start' | 'resume'
  costLimit: string | null | undefined
  onCancel: () => void
  onConfirm: () => void
}

function limitText(costLimit: string | null | undefined): string {
  if (costLimit === undefined) return 'loading'
  if (costLimit === null || Number.isNaN(Number(costLimit))) return 'unknown'
  return `${Number(costLimit).toFixed(2)} EUR`
}

export function StartDialog({ operator, action = 'start', costLimit, onCancel, onConfirm }: Props) {
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="start-run-title"
      className="space-y-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm"
    >
      <h2 id="start-run-title" className="font-heading text-base font-semibold">
        {action === 'resume' ? 'Resume the run' : 'Start a run'} for {operator}?
      </h2>
      <p>The run makes live model calls, which cost money.</p>
      <p>Cost limit of the run: {limitText(costLimit)}</p>
      <div className="flex gap-2">
        <Button size="sm" onClick={onConfirm}>
          Confirm {action}
        </Button>
        <Button size="sm" variant="outline" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  )
}
