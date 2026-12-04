// MKC-393 item 2: where the sign-in page returns to. `RequireAdmin` sends the page's path, query
// and hash as Clerk's `redirect_url` query parameter (it survives Clerk's own steps, which router
// state does not); the sign-in page uses it only when it is a path on this site.

export const RETURN_PARAM = 'redirect_url'

/** The checked return target: a path starting with exactly one "/", else "/". */
export function safeReturnTarget(target: string | null | undefined): string {
  if (!target || !target.startsWith('/') || target.startsWith('//') || target.startsWith('/\\')) return '/'
  return target
}

/** The sign-in route that returns to `target` afterwards. */
export function signInPath(target: string): string {
  return `/sign-in?${new URLSearchParams({ [RETURN_PARAM]: target })}`
}
