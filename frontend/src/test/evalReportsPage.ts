import { fireEvent, screen, within } from '@testing-library/react'

/**
 * MKC-595.9: helpers for the eval report page's list and detail layout. The suites are rows
 * (buttons) in the list "Suites"; only the selected suite's report is shown, in the detail
 * region named by its heading ("E1 · Extraction accuracy"). The helpers click synchronously,
 * so the tests stay synchronous.
 */

/** The list of suites. */
export function suiteList(): HTMLElement {
  return screen.getByRole('list', { name: 'Suites' })
}

/** The row of `suite` (`e1`, `e7_embed`, `gate`), or null when the page does not list it. */
export function suiteRow(suite: string): HTMLButtonElement | null {
  return suiteList().querySelector<HTMLButtonElement>(`button[data-suite="${suite.toLowerCase()}"]`)
}

/** Clicks the row of `suite`; fails when the suite is not listed. */
export function selectSuite(suite: string): void {
  const row = suiteRow(suite)
  if (!row) throw new Error(`No row for the suite "${suite}"`)
  fireEvent.click(row)
}

/** Selects the suite `label` ("E1", "Gate") and returns its detail region. */
export function suiteRegion(label: string): HTMLElement {
  selectSuite(label)
  return screen.getByRole('region', { name: new RegExp(`^${label}\\b`, 'i') })
}

/** The listed suites in order, as the ids of their headings (`eval-e1`, ..., `eval-gate`). */
export function listedSuites(): string[] {
  return within(suiteList())
    .getAllByRole('button')
    .map((row) => `eval-${row.dataset.suite}`)
}
