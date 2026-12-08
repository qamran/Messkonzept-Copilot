import { useUser } from '@clerk/react'
import { useEffect, useId, useMemo, useState } from 'react'
import { Link } from 'react-router'

import { CodeMark } from '@/components/catalogue/CodeMark'
import { ComparisonTable } from '@/components/catalogue/ComparisonTable'
import {
  type CatalogueFilter,
  filterCatalogue,
  filterComparison,
  isFiltered,
  NO_FILTER,
  type ProvenanceFilter,
} from '@/components/catalogue/filter'
import { OperatorConcepts } from '@/components/catalogue/OperatorConcepts'
import { SourceLink } from '@/components/catalogue/SourceLink'
import { Button } from '@/components/ui/button'
import { OptionGroup } from '@/components/ui/option-group'
import { Panel } from '@/components/ui/panel'
import { fetchCatalogue, fetchComparison, type Catalogue, type CatalogueConcept, type Comparison } from '@/lib/catalogue'
import { compareNumbers } from '@/lib/naturalSort'
import { isAdmin } from '@/lib/roles'
import { cn } from '@/lib/utils'

// MKC-41 (feature 59, decisions 118 and 119): the approved catalogue side by side by LBS code,
// then per operator. Columns, rows and operators come from the data; nothing is hard-coded.
// MKC-595.7 (direction B): a "By LBS code" / "Records" view switch, a search box and filters
// (operator, provenance) over the loaded data, and a detail panel for the chosen record with
// "Revise record" for admins (a link to the record in Review, where revising lives).
// MKC-595.12 (the user's browser check, item 9): the record detail stays in view while the list
// scrolls, from the width the two columns start at (md); a tall detail scrolls inside itself.
// MKC-595 (the user, 08.12.2026): the detail opens the source document at the record's page
// (`SourceLink`: the operator's PDF, else the stored copy) instead of showing the bare hash.
// MKC-595 (the user, 08.12.2026), the Records view: an operator rail ("Operators", each operator
// with its count of approved records, "k of n" under a search or filter) in place of the
// Operator select; the chosen operator's records in collapsible Messkonzept families, in a list
// that scrolls inside its own panel from md, each row with a "p. N ↗" page link. The first
// operator is chosen at the start; when the chosen one has no record left under the filters,
// the first operator that has one is shown, and an operator with none cannot be chosen until
// the filters change; clearing them shows the operator chosen last. The rail is on the left
// from lg; from md the list and the sticky detail sit side by side under it. "By LBS code"
// keeps every operator side by side, in a bounded box that scrolls under a sticky header, with
// the same page links.

interface Loaded {
  catalogue: Catalogue
  comparison: Comparison
}

type View = 'code' | 'records'

const VIEWS = [
  { value: 'records', label: 'Records' },
  { value: 'code', label: 'By LBS code' },
]

const FIELD =
  'h-9 w-full min-w-0 rounded-[2px] border border-control bg-background px-2 text-sm text-foreground outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/40'
const FIELD_LABEL = 'block space-y-1.5 text-sm font-medium'

/** The route's page: the admin role decides whether "Revise record" is offered. */
export function CatalogueRoute() {
  const { isSignedIn, user } = useUser()
  return <CataloguePage admin={Boolean(isSignedIn) && isAdmin(user?.publicMetadata)} />
}

/** The bounded height of the lists that scroll inside their own box, from md. */
const BOUNDED = 'md:max-h-[calc(100svh-8rem)]'

function Filters({ filter, onChange }: { filter: CatalogueFilter; onChange: (filter: CatalogueFilter) => void }) {
  return (
    <div className="grid gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <label className={FIELD_LABEL}>
        <span>Search</span>
        <input
          type="search"
          className={`${FIELD} caret-signal-ink`}
          value={filter.search}
          onChange={(event) => onChange({ ...filter, search: event.target.value })}
        />
      </label>
      <label className={FIELD_LABEL}>
        <span>Provenance</span>
        <select
          className={FIELD}
          value={filter.provenance}
          onChange={(event) => onChange({ ...filter, provenance: event.target.value as ProvenanceFilter })}
        >
          <option value="">All</option>
          <option value="stated">Stated</option>
          <option value="inferred">Inferred</option>
        </select>
      </label>
    </div>
  )
}

interface RailEntry {
  operator: string
  /** Approved records. */
  total: number
  /** Records left under the filters. */
  shown: number
}

/** The operator rail: one button per operator, the chosen one marked as in the Advisor rules list. */
function OperatorRail({ entries, current, filtered, onChoose }: {
  entries: RailEntry[]
  current: string | null
  filtered: boolean
  onChoose: (operator: string) => void
}) {
  const headingId = useId()
  return (
    <nav aria-label="Operators" className="border border-line bg-card md:col-span-2 lg:sticky lg:top-4 lg:col-span-1">
      <div className="panel-header">
        <h3 id={headingId} className="font-mono text-xs font-medium tracking-wider text-ink-2 uppercase">
          Operators
        </h3>
      </div>
      <ul aria-labelledby={headingId}>
        {entries.map((entry) => {
          const chosen = entry.operator === current
          return (
            <li key={entry.operator} className="border-b border-line last:border-b-0">
              <button
                type="button"
                aria-current={chosen ? 'true' : undefined}
                // Nothing of it is left under the filters: there is nothing to show.
                disabled={filtered && entry.shown === 0}
                // The name says what the count means; it starts with the visible operator name.
                aria-label={`${entry.operator}, ${filtered ? `${entry.shown} of ` : ''}${entry.total} ${entry.total === 1 ? 'record' : 'records'}`}
                onClick={() => onChoose(entry.operator)}
                className={cn(
                  'flex w-full items-baseline gap-2 border-l-2 px-3 py-2.5 text-left text-sm focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring disabled:cursor-not-allowed disabled:text-muted-foreground disabled:hover:bg-transparent',
                  chosen ? 'border-signal-edge bg-selected font-medium' : 'border-transparent hover:bg-raise',
                )}
              >
                <span className="min-w-0 flex-1 break-words">{entry.operator}</span>
                <span className="shrink-0 font-mono text-xs text-ink-2 tabular-nums">
                  {filtered ? `${entry.shown} of ${entry.total}` : entry.total}
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}

function RecordDetail({ operator, concept, admin }: { operator: string; concept: CatalogueConcept; admin: boolean }) {
  return (
    <Panel label="Record" bodyClassName="space-y-3 p-4">
      <div className="space-y-1">
        <p className="font-heading text-lg font-semibold">
          Messkonzept {concept.number} {concept.title}
        </p>
        <p className="text-sm text-muted-foreground">
          {operator},{' '}
          <span className="border border-control bg-raise px-1.5 font-mono text-xs font-medium whitespace-nowrap text-foreground">
            page {concept.page}
          </span>
        </p>
        <p>
          <SourceLink document={concept.document} page={concept.page} sourceUrl={concept.source_url} />
        </p>
      </div>
      {concept.lbs.length > 0 ? (
        <ul className="space-y-1.5 text-sm">
          {concept.lbs.map((mark, index) => (
            <li key={`${mark.code}-${index}`} className="flex flex-wrap items-baseline gap-x-2">
              <CodeMark code={mark.code} provenance={mark.provenance} />
              {mark.condition && <span className="text-ink-2">({mark.condition})</span>}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">no LBS code</p>
      )}
      {admin && (
        <Button asChild size="sm" variant="outline">
          <Link to={`/review?mode=records&key=${concept.record_id}`}>Revise record</Link>
        </Button>
      )}
    </Panel>
  )
}

export function CataloguePage({ admin = false }: { admin?: boolean }) {
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [view, setView] = useState<View>('code')
  const [filter, setFilter] = useState<CatalogueFilter>(NO_FILTER)
  const [chosen, setChosen] = useState<number | null>(null)
  const [railChoice, setRailChoice] = useState<string | null>(null)
  const perOperator = useId()

  useEffect(() => {
    let live = true
    Promise.all([fetchCatalogue(), fetchComparison()])
      .then(([catalogue, comparison]) => {
        if (live) setLoaded({ catalogue, comparison })
      })
      .catch((caught: unknown) => {
        if (live) setError(caught instanceof Error ? caught.message : String(caught))
      })
    return () => {
      live = false
    }
  }, [])

  const shown = useMemo(
    () =>
      loaded && {
        catalogue: filterCatalogue(loaded.catalogue, filter),
        comparison: filterComparison(loaded.comparison, filter),
      },
    [loaded, filter],
  )
  const filtered = isFiltered(filter)
  // The rail lists every operator of the loaded catalogue, also one left without a match.
  const rail: RailEntry[] = useMemo(() => {
    if (!loaded || !shown) return []
    return loaded.catalogue.operators.map((entry) => ({
      operator: entry.operator_id,
      total: entry.concepts.length,
      shown: shown.catalogue.operators.find((match) => match.operator_id === entry.operator_id)?.concepts.length ?? 0,
    }))
  }, [loaded, shown])
  const operator =
    rail.find((entry) => entry.operator === railChoice && (entry.shown > 0 || !filtered))?.operator ??
    rail.find((entry) => entry.shown > 0)?.operator ??
    railChoice ??
    rail[0]?.operator ??
    null
  const listed = shown?.catalogue.operators.find((entry) => entry.operator_id === operator)
  const detail = listed?.concepts.find((concept) => concept.record_id === chosen)

  return (
    <section className="space-y-6">
      <div className="space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Catalogue</h1>
        <p className="text-sm text-muted-foreground">
          The approved Messkonzepte, side by side by LBS code. &ldquo;(stated)&rdquo;: the operator prints the code;
          &ldquo;(inferred)&rdquo;: the code is inferred from the concept, the operator does not print it.
        </p>
        {/* MKC-595.15 (decision 288): where each operator's Messkonzepte come from. */}
        <p className="text-sm">
          <Link
            to="/operators"
            className="text-signal-ink underline underline-offset-2 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
          >
            Operators and sources
          </Link>
        </p>
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {!loaded && !error && <p className="text-sm text-muted-foreground">Loading the catalogue…</p>}
      {loaded && shown && (
        <>
          <div className="space-y-4 border border-line bg-card p-3">
            <OptionGroup
              label="View"
              name="catalogue-view"
              options={VIEWS}
              value={view}
              onChange={(next) => setView(next as View)}
            />
            <Filters filter={filter} onChange={setFilter} />
          </div>
          {view === 'code' ? (
            <>
              {shown.comparison.rows.length > 0 ? (
                <Panel label="By LBS code" bodyClassName="p-0">
                  <ComparisonTable comparison={shown.comparison} pageLinks className={`overflow-auto ${BOUNDED}`} />
                </Panel>
              ) : filtered ? (
                shown.comparison.no_lbs.length === 0 && <p className="text-sm">Nothing matches the filters.</p>
              ) : (
                <Panel label="By LBS code">
                  <p className="text-sm">No approved concept carries an LBS code yet.</p>
                </Panel>
              )}
              {shown.comparison.no_lbs.length > 0 && (
                <Panel label="No LBS code" bodyClassName="p-0">
                  <ul className={`divide-y divide-line text-sm md:overflow-y-auto ${BOUNDED}`}>
                    {[...shown.comparison.no_lbs]
                      .sort((a, b) => compareNumbers(a.number, b.number))
                      .map((concept) => (
                      <li key={concept.record_id} className="px-3 py-2.5">
                        <span className="font-medium">Messkonzept {concept.number}</span> {concept.title}{' '}
                        <span className="text-muted-foreground">{concept.operator_id},</span>{' '}
                        <SourceLink
                          document={concept.document}
                          page={concept.page}
                          sourceUrl={concept.source_url}
                          compact
                        />
                      </li>
                    ))}
                  </ul>
                </Panel>
              )}
            </>
          ) : (
            <section aria-labelledby={perOperator}>
              {/* Panel headers are the only visible titles, in both views; the name stays for screen readers. */}
              <h2 id={perOperator} className="sr-only">
                Concepts per operator
              </h2>
              {rail.length > 0 ? (
                // From md the list and the detail side by side; from lg the rail on their left.
                <div className="grid items-start gap-4 md:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:grid-cols-[minmax(10rem,14rem)_minmax(0,3fr)_minmax(0,2fr)]">
                  <OperatorRail entries={rail} current={operator} filtered={filtered} onChoose={setRailChoice} />
                  {listed && operator ? (
                    <OperatorConcepts
                      // Shown anew (families back to their defaults) for another operator, and
                      // when a search or filter is set or cleared.
                      key={`${operator}-${filtered}`}
                      operator={operator}
                      concepts={listed.concepts}
                      selected={chosen}
                      onSelect={(concept) => setChosen(concept.record_id)}
                      grouped
                      named={loaded.catalogue.operators.find((entry) => entry.operator_id === operator)?.concepts}
                      expanded={filtered}
                      pageLinks
                      bodyClassName={`md:overflow-y-auto ${BOUNDED}`}
                    />
                  ) : (
                    <p className="text-sm">{filtered ? 'Nothing matches the filters.' : 'No approved records yet.'}</p>
                  )}
                  {detail && operator ? (
                    <div className="self-start md:sticky md:top-4 md:max-h-[calc(100svh-2rem)] md:overflow-y-auto">
                      <RecordDetail operator={operator} concept={detail} admin={admin} />
                    </div>
                  ) : (
                    listed && (
                      <p className="border border-line bg-card p-4 text-sm text-muted-foreground">
                        Choose a record to see its details.
                      </p>
                    )
                  )}
                </div>
              ) : (
                <p className="text-sm">No approved records yet.</p>
              )}
            </section>
          )}
        </>
      )}
    </section>
  )
}
