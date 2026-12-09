import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

/**
 * MKC-595 (the user, 08.12.2026): helpers for the Catalogue's Records view, where an operator
 * rail ("Operators") replaces the Operator select and each operator's records sit in
 * collapsible groups. A group of two or more records is named after its base concept
 * ("Messkonzept 1 · Volleinspeisung, 2 records"; "Messkonzept 6, 2 records" when no record has
 * the bare number; "Other, 2 records" for numbers without leading digits). A group of one record
 * has no disclosure: its record row is listed directly.
 */

/** The operator rail. */
export function operatorRail(): HTMLElement {
  return screen.getByRole('navigation', { name: 'Operators' })
}

/** Chooses `operator` in the rail (its button's name starts with the operator id). */
export async function chooseOperator(operator: string): Promise<void> {
  await userEvent.setup().click(within(operatorRail()).getByRole('button', { name: new RegExp(`^${operator}\\b`) }))
}

const GROUP_NAME = /^(Messkonzept \S+( · .+)?|Other), \d+ records$/

/** The group disclosure buttons shown, e.g. "Messkonzept 4 · Title, 2 records" or "Other, 2 records". */
export function familyButtons(): HTMLElement[] {
  return screen
    .queryAllByRole('button', { name: GROUP_NAME })
    .filter((button) => button.hasAttribute('aria-expanded'))
}

/** The group button of `family` ("4" for 4.x), or null when the family has one record (no group). */
export function familyButton(family: string): HTMLElement | null {
  const escaped = family.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const name = family === 'Other' ? /^Other, / : new RegExp(`^Messkonzept ${escaped}( · .+)?, \\d+ records$`)
  return familyButtons().find((button) => name.test(button.getAttribute('aria-label') ?? '')) ?? null
}

/** Opens the group of `family` when it is closed; a family of one record is listed directly. */
export async function openFamily(family: string): Promise<void> {
  const button = familyButton(family)
  if (button && button.getAttribute('aria-expanded') !== 'true') await userEvent.setup().click(button)
}

/** Opens every closed group of the operator shown. */
export async function openAllFamilies(): Promise<void> {
  for (const button of familyButtons()) {
    if (button.getAttribute('aria-expanded') !== 'true') await userEvent.setup().click(button)
  }
}

/** Shows `operator`'s records with every group open. */
export async function showOperator(operator: string): Promise<void> {
  await chooseOperator(operator)
  await openAllFamilies()
}

/** The record buttons shown (each has aria-pressed; group buttons have aria-expanded). */
export function recordButtons(): HTMLElement[] {
  return screen.queryAllByRole('button', { name: /messkonzept/i }).filter((button) => button.hasAttribute('aria-pressed'))
}

/** The one record button whose name matches `name`. */
export function recordButton(name: RegExp): HTMLElement {
  const found = recordButtons().filter((button) => name.test(button.textContent ?? ''))
  if (found.length !== 1) throw new Error(`expected one record button matching ${name}, found ${found.length}`)
  return found[0]
}
