// MKC-393 item 2: where the sign-in page returns to. `RequireAdmin` sends the page's path, query
// and hash as Clerk's `redirect_url` query parameter (it survives Clerk's own steps, which router
// state does not); the sign-in page uses it only when it is a path on this site.

export const RETURN_PARAM = 'redirect_url'

/**
 * The checked return target as a path (path, query and hash), else "/". Decided as the browser
 * reads the URL, not by its prefix: it must resolve to this site's origin ("//host", "/\host",
 * "/<tab>/host", "https:" and "javascript:" do not), and be written as a path or as an absolute
 * URL on this site (a bare "runs" is refused). The value returned is checked too (PR #480 F1):
 * parsing removes dot segments, so "/.//host" keeps this origin but its path is "//host", which
 * leaves the site as a returned value. A result starting with "//" or "/\", or one that does not
 * resolve to this origin when parsed again, gives "/".
 */
export function safeReturnTarget(target: string | null | undefined): string {
  const origin = window.location.origin
  if (!target || !(target.startsWith('/') || target.startsWith(`${origin}/`))) return '/'
  const sameSite = (value: string): URL | null => {
    try {
      const url = new URL(value, origin)
      return url.origin === origin ? url : null
    } catch {
      return null
    }
  }
  const url = sameSite(target)
  if (!url) return '/'
  const result = url.pathname + url.search + url.hash
  if (result.startsWith('//') || result.startsWith('/\\') || !sameSite(result)) return '/'
  return result
}

/** The sign-in route that returns to `target` afterwards. */
export function signInPath(target: string): string {
  return `/sign-in?${new URLSearchParams({ [RETURN_PARAM]: target })}`
}
