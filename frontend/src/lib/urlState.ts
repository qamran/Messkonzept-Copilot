// MKC-30.17: the review page keeps its mode and selected item in the URL
// (`?mode=gold&key=stromnetz-berlin:1.1`), so a reload returns to the same item. The page is
// rendered without a router in its tests, so this reads and writes `window.location` directly.

export type ReviewMode = 'queue' | 'blind' | 'gold' | 'records'

const MODES: ReviewMode[] = ['queue', 'blind', 'gold', 'records']

export function readParam(name: 'mode' | 'key'): string | null {
  return new URLSearchParams(window.location.search).get(name)
}

export function readMode(): ReviewMode {
  const mode = readParam('mode')
  return MODES.includes(mode as ReviewMode) ? (mode as ReviewMode) : 'queue'
}

/** Set (or, with null, drop) URL parameters without a new history entry. */
export function writeParams(params: Partial<Record<'mode' | 'key', string | null>>): void {
  const url = new URL(window.location.href)
  for (const [name, value] of Object.entries(params)) {
    if (value === null || value === undefined) url.searchParams.delete(name)
    else url.searchParams.set(name, value)
  }
  window.history.replaceState(window.history.state, '', url)
}
