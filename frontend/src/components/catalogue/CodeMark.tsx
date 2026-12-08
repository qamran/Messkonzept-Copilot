import { LbsCode, LbsTag } from '@/components/ui/lbs-code'
import { marker } from '@/lib/catalogue'

// MKC-595.7: one code's mark in the Catalogue, as in Review and Advisor. A stated or inferred
// code is an `LbsCode` (or, without `code`, its tag alone), hidden from screen readers, which
// read "<code> (stated)" or "<code> (inferred)" instead. Any other provenance gets no such mark
// (it would take the stated style) and reads "(provenance missing)" (MKC-488 item 2).

export function CodeMark({ provenance, code }: { provenance: unknown; code?: string }) {
  if (provenance !== 'stated' && provenance !== 'inferred') {
    return (
      <span className="text-xs font-medium text-destructive">
        {code && <span className="mr-1 font-mono">{code}</span>}
        {marker(provenance)}
      </span>
    )
  }
  return (
    <>
      <span aria-hidden="true">
        {code ? <LbsCode code={code} provenance={provenance} /> : <LbsTag provenance={provenance} />}
      </span>
      <span className="sr-only">
        {code ? `${code} ` : ''}
        {marker(provenance)}
      </span>
    </>
  )
}
