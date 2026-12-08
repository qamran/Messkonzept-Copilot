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

// MKC-41 (feature 59, decisions 118 and 119): the approved catalogue side by side by LBS code,
// then per operator. Columns, rows and operators come from the data; nothing is hard-coded.
// MKC-595.7 (direction B): a "By LBS code" / "Records" view switch, a search box and filters
// (operator, provenance) over the loaded data, and a detail panel for the chosen record with
// "Revise record" for admins (a link to the record in Review, where revising lives).
// MKC-595.12 (the user's browser check, item 9): the record detail stays in view while the list
// scrolls, from the width the two columns start at (md); a tall detail scrolls inside itself.
// MKC-595 (the user, 08.12.2026): the detail opens the source document at the record's page
// (`SourceLink`: the operator's PDF, else the stored copy) instead of showing the bare hash.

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

function Filters({ operators, filter, onChange }: {
  operators: string[]
  filter: CatalogueFilter
  onChange: (filter: CatalogueFilter) => void
}) {
  return (
    <div className="grid gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)]">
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
        <span>Operator</span>
        <select
          className={FIELD}
          value={filter.operator}
          onChange={(event) => onChange({ ...filter, operator: event.target.value })}
        >
          <option value="">All operators</option>
          {operators.map((operator) => (
            <option key={operator} value={operator}>
              {operator}
            </option>
          ))}
        </select>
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
  const operators = useMemo(() => {
    if (!loaded) return []
    const all = [...loaded.comparison.operators, ...loaded.catalogue.operators.map((entry) => entry.operator_id)]
    return [...new Set(all)]
  }, [loaded])
  const filtered = isFiltered(filter)
  const detail = shown?.catalogue.operators
    .flatMap((entry) => entry.concepts.map((concept) => ({ operator: entry.operator_id, concept })))
    .find(({ concept }) => concept.record_id === chosen)

  return (
    <section className="space-y-6">
      <div className="space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Catalogue</h1>
        <p className="text-sm text-muted-foreground">
          The approved Messkonzepte, side by side by LBS code. &ldquo;(stated)&rdquo;: the operator prints the code;
          &ldquo;(inferred)&rdquo;: the code is inferred from the concept, the operator does not print it.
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
            <Filters operators={operators} filter={filter} onChange={setFilter} />
          </div>
          {view === 'code' ? (
            <>
              {shown.comparison.rows.length > 0 ? (
                <Panel label="By LBS code" bodyClassName="p-0">
                  <ComparisonTable comparison={shown.comparison} />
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
                  <ul className="divide-y divide-line text-sm">
                    {[...shown.comparison.no_lbs]
                      .sort((a, b) => compareNumbers(a.number, b.number))
                      .map((concept) => (
                      <li key={concept.record_id} className="px-3 py-2.5">
                        <span className="font-medium">Messkonzept {concept.number}</span> {concept.title}{' '}
                        <span className="text-muted-foreground">
                          {concept.operator_id},{' '}
                          <span className="font-mono text-xs whitespace-nowrap">page {concept.page}</span>
                        </span>
                      </li>
                    ))}
                  </ul>
                </Panel>
              )}
            </>
          ) : (
            <section aria-labelledby={perOperator} className="space-y-3">
              <h2 id={perOperator} className="font-heading text-lg font-semibold">
                Concepts per operator
              </h2>
              {shown.catalogue.operators.length > 0 ? (
                <div className="grid items-start gap-4 md:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
                  <div className="space-y-4">
                    {shown.catalogue.operators.map((entry) => (
                      <OperatorConcepts
                        key={entry.operator_id}
                        operator={entry.operator_id}
                        concepts={entry.concepts}
                        selected={chosen}
                        onSelect={(concept) => setChosen(concept.record_id)}
                      />
                    ))}
                  </div>
                  {detail ? (
                    <div className="self-start md:sticky md:top-4 md:max-h-[calc(100svh-2rem)] md:overflow-y-auto">
                      <RecordDetail operator={detail.operator} concept={detail.concept} admin={admin} />
                    </div>
                  ) : (
                    <p className="border border-line bg-card p-4 text-sm text-muted-foreground">
                      Choose a record to see its details.
                    </p>
                  )}
                </div>
              ) : filtered ? (
                <p className="text-sm">Nothing matches the filters.</p>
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
