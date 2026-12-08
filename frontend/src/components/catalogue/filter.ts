import type { Catalogue, CatalogueConcept, Cited, Comparison } from '@/lib/catalogue'

// MKC-595.7: the Catalogue's search and filters, client side over the loaded data (no API change).
// - `search` matches the number, the title, the operator and the LBS codes, case-insensitive.
// MKC-595 (the user, 08.12.2026): the operator filter is gone; the Records view chooses the
// operator in its rail, and "By LBS code" keeps every operator side by side.
// - `provenance` keeps a record when any of its codes has it; a record without a code has no
//   provenance, so it is left out. In the comparison, only the entries with it stay.

export type ProvenanceFilter = '' | 'stated' | 'inferred'

export interface CatalogueFilter {
  search: string
  provenance: ProvenanceFilter
}

export const NO_FILTER: CatalogueFilter = { search: '', provenance: '' }

function hits(needle: string, ...values: string[]): boolean {
  return values.some((value) => value.toLowerCase().includes(needle))
}

function citedHits(needle: string, operator: string, cited: Cited): boolean {
  return hits(needle, operator, cited.number, cited.title)
}

/** The catalogue with only the matching records; an operator left without one is dropped. */
export function filterCatalogue(catalogue: Catalogue, filter: CatalogueFilter): Catalogue {
  const needle = filter.search.trim().toLowerCase()
  const keep = (operator: string, concept: CatalogueConcept) =>
    (!filter.provenance || concept.lbs.some((mark) => mark.provenance === filter.provenance)) &&
    (!needle || citedHits(needle, operator, concept) || concept.lbs.some((mark) => hits(needle, mark.code)))
  return {
    ...catalogue,
    operators: catalogue.operators
      .map((entry) => ({ ...entry, concepts: entry.concepts.filter((concept) => keep(entry.operator_id, concept)) }))
      .filter((entry) => entry.concepts.length > 0),
  }
}

/** The comparison with only the matching entries; a row left empty is dropped. */
export function filterComparison(comparison: Comparison, filter: CatalogueFilter): Comparison {
  const needle = filter.search.trim().toLowerCase()
  const operators = comparison.operators
  const rows = comparison.rows
    .map((row) => {
      const codeHit = !needle || hits(needle, row.code)
      const byOperator = Object.fromEntries(
        operators.map((operator) => [
          operator,
          (row.by_operator[operator] ?? []).filter(
            (entry) =>
              (!filter.provenance || entry.provenance === filter.provenance) &&
              (codeHit || citedHits(needle, operator, entry)),
          ),
        ]),
      )
      return { ...row, by_operator: byOperator }
    })
    .filter((row) => Object.values(row.by_operator).some((entries) => entries.length > 0))
  const noLbs = filter.provenance
    ? []
    : comparison.no_lbs.filter(
        (concept) => !needle || citedHits(needle, concept.operator_id, concept),
      )
  return { ...comparison, operators, rows, no_lbs: noLbs }
}

/** True when any filter is set. */
export function isFiltered(filter: CatalogueFilter): boolean {
  return Boolean(filter.search.trim() || filter.provenance)
}
