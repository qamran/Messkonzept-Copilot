import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

/**
 * MKC-595 (the user, 08.12.2026): helpers for the Catalogue's Records view, where an operator
 * rail ("Operators") replaces the Operator select and each operator's records sit in
 * collapsible families ("Family 1", "Family 2", ...).
 */

/** The operator rail. */
export function operatorRail(): HTMLElement {
  return screen.getByRole('navigation', { name: 'Operators' })
}

/** Chooses `operator` in the rail (its button's name starts with the operator id). */
export async function chooseOperator(operator: string): Promise<void> {
  await userEvent.setup().click(within(operatorRail()).getByRole('button', { name: new RegExp(`^${operator}\\b`) }))
}

/** The family disclosure buttons shown, e.g. "Family 4, 2 records" or "Other, 1 record". */
export function familyButtons(): HTMLElement[] {
  return screen.queryAllByRole('button', { name: /^(Family \S+|Other), \d+ records?$/ })
}

/** Opens the family `family` ("4" for 4.x) when it is closed. */
export async function openFamily(family: string): Promise<void> {
  const button = screen.getByRole('button', { name: new RegExp(`^Family ${family},`) })
  if (button.getAttribute('aria-expanded') !== 'true') await userEvent.setup().click(button)
}

/** Opens every closed family of the operator shown. */
export async function openAllFamilies(): Promise<void> {
  for (const button of familyButtons()) {
    if (button.getAttribute('aria-expanded') !== 'true') await userEvent.setup().click(button)
  }
}

/** Shows `operator`'s records with every family open. */
export async function showOperator(operator: string): Promise<void> {
  await chooseOperator(operator)
  await openAllFamilies()
}
