import { useId, useState, type ReactNode } from 'react'

import { CodeMark } from '@/components/catalogue/CodeMark'
import { SourceLink } from '@/components/catalogue/SourceLink'
import { Panel } from '@/components/ui/panel'
import { type CatalogueConcept } from '@/lib/catalogue'
import { compareNumbers } from '@/lib/naturalSort'
import { cn } from '@/lib/utils'

// MKC-595.7: direction B. One panel per operator, named by the operator; each record a row with
// its codes as `LbsCode`. With `onSelect` (the Catalogue's Records view) each row is a button
// that opens the record's detail; without it (the public demo) the rows are plain.
// MKC-595.12 (item 5): the records in concept number order, as numbers (1, 1.2, 2, ... 11, 11.1).
// MKC-595 (the user, 08.12.2026), for the Catalogue only (the demo passes none of these):
// - `grouped`: the records in Messkonzept families (the number's leading digits: 4.4 in family
//   4, 11.1 in 11; no leading digits: "Other", last). A family of two or more records sits
//   behind a disclosure button named after its base concept, the record numbered exactly as the
//   family: "Messkonzept 1 · <its title>, <k> records"; without such a record just
//   "Messkonzept <n>" (a name is never invented); "Other" stays "Other". The base record is
//   looked up in `named` (the operator's records before any filter), so a filter that hides it
//   keeps the name. A family of one record has no disclosure: its row is listed in its place.
//   A family starts closed; the chosen record's family starts open; `expanded` (a search or
//   filter is set) opens them all. A click on a family's button wins over these defaults until
//   the list is shown anew. (The user, 08.12.2026: "whats family 1, family 2 for a name".)
// - `pageLinks`: a "p. N ↗" link beside each record's button (`SourceLink`, compact), never
//   inside it; it replaces the row's plain "page N".
// - `bodyClassName`: the list's box, which the Catalogue bounds so the list scrolls inside it.

const OTHER = 'Other'

/** The record's Messkonzept family: the digits in front of the number ("4.4" gives "4"). */
function familyOf(number: string): string {
  return /^\d+/.exec(number.trim())?.[0] ?? OTHER
}

function records(count: number): string {
  return `${count} ${count === 1 ? 'record' : 'records'}`
}

function Row({ concept, pageText }: { concept: CatalogueConcept; pageText: boolean }) {
  return (
    <>
      <span className="block">
        <span className="font-medium">Messkonzept {concept.number}</span> {concept.title}
        {pageText && (
          <>
            {' '}
            <span className="font-mono text-xs whitespace-nowrap text-muted-foreground">page {concept.page}</span>
          </>
        )}
      </span>
      {concept.lbs.length > 0 ? (
        <span className="mt-1 flex flex-wrap items-baseline gap-x-4 gap-y-1 text-xs">
          {concept.lbs.map((mark, index) => (
            <span key={`${mark.code}-${index}`} className="inline-flex flex-wrap items-baseline gap-x-1.5">
              <CodeMark code={mark.code} provenance={mark.provenance} />
              {mark.condition && <span className="text-ink-2">({mark.condition})</span>}
            </span>
          ))}
        </span>
      ) : (
        <span className="mt-1 block text-xs text-muted-foreground">no LBS code</span>
      )}
    </>
  )
}

interface ItemProps {
  selected?: number | null
  onSelect?: (concept: CatalogueConcept) => void
  pageLinks: boolean
}

function Item({ concept, selected, onSelect, pageLinks }: ItemProps & { concept: CatalogueConcept }) {
  // The page link follows the record's title, as in a "By LBS code" cell; it sits beside the
  // record's button, never inside it, above the button's row-wide hit area.
  const link = pageLinks && (
    <span className="relative z-10 shrink-0 py-2.5 pr-3">
      <SourceLink document={concept.document} page={concept.page} sourceUrl={concept.source_url} compact />
    </span>
  )
  if (!onSelect) {
    return (
      <li className={cn(pageLinks && 'flex items-start')}>
        <div className={cn('min-w-0 px-3 py-2.5', !pageLinks && 'flex-1')}>
          <Row concept={concept} pageText={!pageLinks} />
        </div>
        {link}
      </li>
    )
  }
  const current = selected === concept.record_id
  // The amber left edge and the raised fill mark the chosen record, as in the operator rail and
  // the Advisor rules list.
  return (
    <li
      className={cn(
        'relative flex items-start border-l-2 transition-colors',
        current ? 'border-signal-edge bg-selected' : 'border-transparent hover:bg-raise',
      )}
    >
      <button
        type="button"
        aria-pressed={current}
        onClick={() => onSelect(concept)}
        className={cn(
          'block min-w-0 px-3 py-2.5 text-left focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring',
          // With a page link the button keeps its text's width (the link follows the title) and
          // a row-wide hit area; without one it fills the row.
          pageLinks ? 'after:absolute after:inset-0' : 'flex-1',
        )}
      >
        <Row concept={concept} pageText={!pageLinks} />
      </button>
      {link}
    </li>
  )
}

function Family({
  family,
  base,
  concepts,
  open,
  onToggle,
  itemProps,
}: {
  family: string
  /** The family's base concept (numbered exactly as the family), which names it. */
  base: CatalogueConcept | undefined
  concepts: CatalogueConcept[]
  open: boolean
  onToggle: () => void
  itemProps: ItemProps
}) {
  const listId = useId()
  const number = family === OTHER ? OTHER : `Messkonzept ${family}`
  const title = family === OTHER ? '' : (base?.title.trim() ?? '')
  const label = title ? `${number} · ${title}` : number
  return (
    <div className="border-b border-line last:border-b-0">
      <h4>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={listId}
          aria-label={`${label}, ${records(concepts.length)}`}
          onClick={onToggle}
          // Sans and sentence case, as the rows: monospace capitals are for panel and column headers.
          className="flex w-full items-baseline gap-2 bg-raise/50 px-3 py-2 text-left hover:bg-raise focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
        >
          <span
            aria-hidden="true"
            className={cn('inline-block w-3 text-center text-ink-2 transition-transform', open && 'rotate-90')}
          >
            ›
          </span>
          {/* The number in medium weight and the title plain, as in a record's row. */}
          <span className="min-w-0">
            <span className="font-medium">{number}</span>
            {title && ` · ${title}`}
          </span>
          <span className="ml-auto shrink-0 text-xs font-normal text-muted-foreground tabular-nums">{records(concepts.length)}</span>
        </button>
      </h4>
      <ul id={listId} hidden={!open} className="divide-y divide-line border-t border-line">
        {open && concepts.map((concept) => <Item key={concept.record_id} concept={concept} {...itemProps} />)}
      </ul>
    </div>
  )
}

/** One operator's approved concepts, each code with its own stated or inferred marker. */
export function OperatorConcepts({
  operator,
  concepts,
  selected,
  onSelect,
  right,
  grouped = false,
  named,
  expanded = false,
  pageLinks = false,
  bodyClassName,
}: {
  operator: string
  concepts: CatalogueConcept[]
  /** The chosen record's id, shown pressed. */
  selected?: number | null
  /** Makes each row a button that chooses its record. */
  onSelect?: (concept: CatalogueConcept) => void
  right?: ReactNode
  /** Groups the records in collapsible Messkonzept families. */
  grouped?: boolean
  /** The operator's records before any filter, which name the families (default: `concepts`). */
  named?: CatalogueConcept[]
  /** Opens every family (a search or filter is set). */
  expanded?: boolean
  /** A "p. N ↗" link to the source document beside each record. */
  pageLinks?: boolean
  /** The class of the list's box (the Catalogue bounds it). */
  bodyClassName?: string
}) {
  const [toggled, setToggled] = useState<Record<string, boolean>>({})
  const sorted = [...concepts].sort((a, b) => compareNumbers(a.number, b.number))
  const itemProps: ItemProps = { selected, onSelect, pageLinks }

  let body: ReactNode
  if (grouped) {
    const families = new Map<string, CatalogueConcept[]>()
    for (const concept of sorted) {
      const family = familyOf(concept.number)
      families.set(family, [...(families.get(family) ?? []), concept])
    }
    const order = [...families.keys()].sort((a, b) =>
      a === OTHER || b === OTHER ? Number(a === OTHER) - Number(b === OTHER) : compareNumbers(a, b),
    )
    body = order.map((family) => {
      const members = families.get(family) ?? []
      if (members.length === 1) {
        // A family of one record: its row in its place, no disclosure.
        return (
          <ul key={family} className="border-b border-line last:border-b-0">
            <Item concept={members[0]} {...itemProps} />
          </ul>
        )
      }
      const base =
        family === OTHER ? undefined : (named ?? concepts).find((concept) => concept.number.trim() === family)
      const open = toggled[family] ?? (expanded || members.some((concept) => concept.record_id === selected))
      return (
        <Family
          key={family}
          family={family}
          base={base}
          concepts={members}
          open={open}
          onToggle={() => setToggled((now) => ({ ...now, [family]: !open }))}
          itemProps={itemProps}
        />
      )
    })
  } else {
    body = (
      <ul className="divide-y divide-line">
        {sorted.map((concept) => (
          <Item key={concept.record_id} concept={concept} {...itemProps} />
        ))}
      </ul>
    )
  }

  return (
    <Panel label={operator} headingLevel={3} right={right} bodyClassName="p-0">
      <div data-scroll="records" className={cn('text-sm', bodyClassName)}>
        {body}
      </div>
    </Panel>
  )
}
