// MKC-393 item 2: where the sign-in page returns to. `RequireAdmin` sends the page's path, query
// and hash as Clerk's `redirect_url` query parameter (it survives Clerk's own steps, which router
// state does not); the sign-in page uses it only when it is a path on this site.

export const RETURN_PARAM = 'redirect_url'

/**
 * The checked return target as a path (path, query and hash), else "/". Decided as the browser
 * reads the URL, not by its prefix: it must resolve to this site's origin ("//host", "/\host",
 * "/<tab>/host", "https:" and "javascript:" do not), and be written as a path or as an absolute
 * URL on this site (a bare "runs" is refused).
 */
export function safeReturnTarget(target: string | null | undefined): string {
  const origin = window.location.origin
  if (!target || !(target.startsWith('/') || target.startsWith(`${origin}/`))) return '/'
  let url: URL
  try {
    url = new URL(target, origin)
  } catch {
    return '/'
  }
  return url.origin === origin ? url.pathname + url.search + url.hash : '/'
}

/** The sign-in route that returns to `target` afterwards. */
export function signInPath(target: string): string {
  return `/sign-in?${new URLSearchParams({ [RETURN_PARAM]: target })}`
}
