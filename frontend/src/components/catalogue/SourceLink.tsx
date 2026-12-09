import { useState } from 'react'

import { fetchStoredDocument } from '@/lib/catalogue'
import { cn } from '@/lib/utils'

// MKC-595 (the user, 08.12.2026): "view the source document". With the operator's URL
// (`source_url`: the exact edition, else the allow-list URL), a link to that PDF at the cited
// page. Without it, and only where a signed-in user may read it (`stored`), a button that
// fetches the stored copy through the API with the token (a plain link would carry none) and
// opens it as a blob URL in a new tab at the page. The bare document hash is not shown as
// text (it means nothing to the user); it stays in the title.
// MKC-595 (the user, 08.12.2026): `compact`, for a row of a list or table: "p. N ↗", named
// "p. N, operator's PDF" or "p. N, stored PDF" for screen readers (the arrow is hidden).

const TONE = 'text-signal-ink hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring'

const LINK = `${TONE} text-sm underline underline-offset-2`

// The compact link: sans, small, one style in every list and table; only "p. N" is underlined
// (not the space before the arrow), so the line does not run across the gaps.
const COMPACT = `${TONE} text-xs whitespace-nowrap`

/** The compact label: "p. N" and a hidden arrow, then what opens, for screen readers only. */
function Compact({ page, kind }: { page: number; kind: string }) {
  return (
    <>
      <span className="underline underline-offset-2">p. {page}</span>
      <span aria-hidden="true" className="ml-0.5">
        ↗
      </span>
      <span className="sr-only">, {kind}</span>
    </>
  )
}

/** How long a stored copy's blob URL stays valid after it was opened. */
const BLOB_LIFETIME_MS = 5 * 60 * 1000

export function SourceLink({
  document,
  page,
  sourceUrl,
  stored = true,
  compact = false,
  fetchStored,
}: {
  document: string
  page: number
  sourceUrl?: string | null
  /** Offer the stored copy when there is no operator URL (signed-in pages only). */
  stored?: boolean
  /** The short "p. N ↗" form for list rows and table cells. */
  compact?: boolean
  /** MKC-617: how to fetch the stored copy (default: the catalogue's document route). */
  fetchStored?: () => Promise<Blob>
}) {
  const [error, setError] = useState<string | null>(null)
  const title = `document ${document}`

  if (sourceUrl) {
    return (
      <a
        href={`${sourceUrl}#page=${page}`}
        target="_blank"
        rel="noopener noreferrer"
        title={title}
        className={compact ? COMPACT : LINK}
      >
        {compact ? <Compact page={page} kind="operator's PDF" /> : `Open the operator's PDF, page ${page}`}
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
      const url = URL.createObjectURL(await (fetchStored ?? (() => fetchStoredDocument(document)))())
      window.setTimeout(() => URL.revokeObjectURL(url), BLOB_LIFETIME_MS)
      tab.location.href = `${url}#page=${page}`
    } catch {
      tab.close()
      setError('The stored PDF could not be opened.')
    }
  }

  return (
    <span className="inline-flex flex-wrap items-baseline gap-x-2">
      <button
        type="button"
        title={title}
        className={cn(compact ? COMPACT : LINK, 'cursor-pointer')}
        onClick={() => void open()}
      >
        {compact ? <Compact page={page} kind="stored PDF" /> : `Open the stored PDF, page ${page}`}
      </button>
      {error && (
        <span role="alert" className="text-sm text-destructive">
          {error}
        </span>
      )}
    </span>
  )
}
