import type { ReactNode } from 'react'

import { signInPath } from '@/lib/returnTarget'

import { Button } from './button'

export interface StateBlockAction {
  label: string
  onClick: () => void
}

export interface StateBlockProps {
  state: 'loading' | 'empty' | 'error'
  /** What is loading or failed to load, as in "Loading the {what}…". */
  what?: string
  /** Empty: the message. Error: the detail of what went wrong. */
  message?: ReactNode
  /** Empty only: an optional action. */
  action?: StateBlockAction
  /** Error only: Retry calls this. */
  onRetry?: () => void
  /** Error only: the HTTP status; 401 adds "Sign in again". */
  status?: number
  /**
   * Error only: "Sign in again" calls this; without it, it links to the sign-in page with the
   * current page as the return target (as `RequireSignIn` does).
   */
  onSignIn?: () => void
  /** Loading only: how many skeleton rows to show. */
  rows?: number
}

/** MKC-595.2: the loading, empty and error states a page shows in place of its content. */
export function StateBlock({ state, what, message, action, onRetry, status, onSignIn, rows = 3 }: StateBlockProps) {
  if (state === 'loading') {
    return (
      <div role="status" data-slot="state-block" data-state="loading" className="space-y-3 py-4">
        <div aria-hidden="true" className="space-y-2">
          {Array.from({ length: rows }, (_, i) => (
            <div
              key={i}
              data-skeleton-row=""
              className="h-4 animate-pulse bg-selected motion-reduce:animate-none"
              style={{ width: `${92 - i * 14}%` }}
            />
          ))}
        </div>
        <p className="text-sm text-muted-foreground">{what ? `Loading the ${what}…` : 'Loading…'}</p>
      </div>
    )
  }

  if (state === 'empty') {
    return (
      <div data-slot="state-block" data-state="empty" className="flex flex-col items-start gap-3 py-6">
        <p className="text-sm text-ink-2">{message}</p>
        {action && (
          <Button type="button" variant="outline" size="sm" onClick={action.onClick}>
            {action.label}
          </Button>
        )}
      </div>
    )
  }

  return (
    <div
      role="alert"
      data-slot="state-block"
      data-state="error"
      className="flex flex-col items-start gap-3 border-l-2 border-destructive py-3 pl-3"
    >
      <div className="space-y-1">
        <p className="text-sm font-medium text-foreground">
          {what ? `Could not load the ${what}.` : 'Something went wrong.'}
        </p>
        {message && <p className="font-mono text-xs text-muted-foreground">{message}</p>}
      </div>
      <div className="flex flex-wrap gap-2">
        {onRetry && (
          <Button type="button" variant="outline" size="sm" onClick={onRetry}>
            Retry
          </Button>
        )}
        {status === 401 &&
          (onSignIn ? (
            <Button type="button" size="sm" onClick={onSignIn}>
              Sign in again
            </Button>
          ) : (
            <Button asChild size="sm">
              <a href={signInPath(window.location.pathname + window.location.search + window.location.hash)}>
                Sign in again
              </a>
            </Button>
          ))}
      </div>
    </div>
  )
}
