import { useEffect, useState } from 'react'

import { loadKeptResult, loadStepImage, type StepContent as Step } from '@/lib/runs'

// MKC-618, decision 292: a step's content from its checkpoint: the model's reply, its tool calls
// with arguments, and their results. A kept large result and a rendered image load on demand.
// Everything is plain text in <pre> (React escapes it): tool results hold PDF text, untrusted data.

const pretty = (value: unknown) => JSON.stringify(value, null, 2)

const PRE = 'max-h-72 overflow-auto whitespace-pre-wrap break-words border border-line bg-raise p-2 font-mono text-xs text-ink-2'

/** Every `image_ref` value inside a result. */
function imageRefs(value: unknown): string[] {
  if (Array.isArray(value)) return value.flatMap(imageRefs)
  if (value && typeof value === 'object') {
    return Object.entries(value).flatMap(([key, inner]) =>
      key === 'image_ref' && typeof inner === 'string' ? [inner] : imageRefs(inner),
    )
  }
  return []
}

function Image({ runId, itemId, refId }: { runId: number; itemId: number; refId: string }) {
  const [url, setUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => () => {
    if (url) URL.revokeObjectURL(url)
  }, [url])
  if (url) return <img src={url} alt="Rendered region" className="max-h-96 max-w-full border border-line" />
  return (
    <div className="flex items-center gap-2">
      <button
        type="button"
        className="text-xs underline underline-offset-2"
        onClick={() => loadStepImage(runId, itemId, refId).then(setUrl, (e: Error) => setError(e.message))}
      >
        Show the image
      </button>
      {error && <span className="text-xs text-destructive">The image could not load: {error}</span>}
    </div>
  )
}

function KeptResult({ runId, itemId, refId, bytes }: { runId: number; itemId: number; refId: string; bytes: number | null }) {
  const [body, setBody] = useState<unknown>(undefined)
  const [error, setError] = useState<string | null>(null)
  if (body !== undefined) return <pre className={PRE}>{pretty(body)}</pre>
  return (
    <div className="flex items-center gap-2">
      <button
        type="button"
        className="text-xs underline underline-offset-2"
        onClick={() => loadKeptResult(runId, itemId, refId).then(setBody, (e: Error) => setError(e.message))}
      >
        Load the result{bytes !== null ? ` (${bytes.toLocaleString('en-GB')} bytes)` : ''}
      </button>
      {error && <span className="text-xs text-destructive">The result could not load: {error}</span>}
    </div>
  )
}

export function StepBody({ step, runId, itemId }: { step: Step; runId: number; itemId: number }) {
  return (
    <div className="space-y-2 px-3 py-2 text-sm">
      {step.text && (
        <div>
          <p className="font-mono text-[11px] tracking-wider text-muted-foreground uppercase">Model reply</p>
          <pre className={PRE}>{step.text}</pre>
        </div>
      )}
      {step.calls.map((call, index) => {
        const result = step.results.find((r) => r.tool_call_id === call.id) ?? step.results[index]
        return (
          <div key={call.id ?? index} className="space-y-1">
            <p className="font-mono text-[11px] tracking-wider text-muted-foreground uppercase">
              Tool call · <span className="text-foreground normal-case">{call.name}</span>
              {result && result.ok === false && <span className="ml-2 text-destructive normal-case">failed</span>}
            </p>
            <pre className={PRE}>{pretty(call.args)}</pre>
            {result?.result_ref ? (
              <KeptResult runId={runId} itemId={itemId} refId={result.result_ref.ref} bytes={result.result_ref.bytes} />
            ) : result ? (
              <>
                <pre className={PRE}>{pretty(result.result)}</pre>
                {imageRefs(result.result).map((ref) => (
                  <Image key={ref} runId={runId} itemId={itemId} refId={ref} />
                ))}
              </>
            ) : null}
          </div>
        )
      })}
    </div>
  )
}
