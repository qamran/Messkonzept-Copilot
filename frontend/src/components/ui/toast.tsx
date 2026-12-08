import { X } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

export interface ToastAction {
  label: string
  onClick: () => void
}

export interface ToastProps {
  message: ReactNode
  action?: ToastAction
  /** Shows a dismiss button when given. */
  onDismiss?: () => void
  className?: string
}

/** MKC-595.2: a short message as a polite live status, with an optional action button. */
export function Toast({ message, action, onDismiss, className }: ToastProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      data-slot="toast"
      className={cn(
        'flex max-w-md items-center gap-3 border border-inverse bg-inverse py-2 pr-2 pl-3 text-sm text-inverse-foreground shadow-lg',
        className,
      )}
    >
      <div className="min-w-0 flex-1">{message}</div>
      {action && (
        <button
          type="button"
          onClick={action.onClick}
          className="h-8 shrink-0 bg-signal px-2.5 text-sm font-medium text-on-signal outline-none hover:bg-signal-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-signal"
        >
          {action.label}
        </button>
      )}
      {onDismiss && (
        <button
          type="button"
          aria-label="Dismiss"
          onClick={onDismiss}
          className="inline-flex size-8 shrink-0 items-center justify-center opacity-80 outline-none hover:opacity-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-signal"
        >
          <X className="size-4" aria-hidden="true" />
        </button>
      )}
    </div>
  )
}
