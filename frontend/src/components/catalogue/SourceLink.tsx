import { useState } from 'react'

import { fetchStoredDocument } from '@/lib/catalogue'

// MKC-595 (the user, 08.12.2026): "view the source document". With the operator's URL
// (`source_url`: the exact edition, else the allow-list URL), a link to that PDF at the cited
// page. Without it, and only where a signed-in user may read it (`stored`), a button that
// fetches the stored copy through the API with the token (a plain link would carry none) and
// opens it as a blob URL in a new tab at the page. The bare document hash is not shown as
// text (it means nothing to the user); it stays in the title.

const LINK =
  'text-sm text-signal-ink underline underline-offset-2 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring'

/** How long a stored copy's blob URL stays valid after it was opened. */
const BLOB_LIFETIME_MS = 5 * 60 * 1000

export function SourceLink({
  document,
  page,
  sourceUrl,
  stored = true,
}: {
  document: string
  page: number
  sourceUrl?: string | null
  /** Offer the stored copy when there is no operator URL (signed-in pages only). */
  stored?: boolean
}) {
  const [error, setError] = useState<string | null>(null)
  const title = `document ${document}`

  if (sourceUrl) {
    return (
      <a href={`${sourceUrl}#page=${page}`} target="_blank" rel="noopener noreferrer" title={title} className={LINK}>
        {`Open the operator's PDF, page ${page}`}
      </a>
    )
  }
  if (!stored) return null

  async function open() {
    setError(null)
    // Opened now, while the click still counts as the user's: a tab opened after the fetch
    // would be blocked as a pop-up.
    const tab = window.open('', '_blank')
    if (!tab) {
      setError('The stored PDF could not be opened: allow pop-ups for this site.')
      return
    }
    tab.opener = null
    try {
      const url = URL.createObjectURL(await fetchStoredDocument(document))
      window.setTimeout(() => URL.revokeObjectURL(url), BLOB_LIFETIME_MS)
      tab.location.href = `${url}#page=${page}`
    } catch {
      tab.close()
      setError('The stored PDF could not be opened.')
    }
  }

  return (
    <span className="inline-flex flex-wrap items-baseline gap-x-2">
      <button type="button" title={title} className={`${LINK} cursor-pointer`} onClick={() => void open()}>
        Open the stored PDF, page {page}
      </button>
      {error && (
        <span role="alert" className="text-sm text-destructive">
          {error}
        </span>
      )}
    </span>
  )
}
