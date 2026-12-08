import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect } from 'vitest'

/**
 * MKC-595.13: test helpers for radio-based option groups (the advisor facts from MKC-595.5).
 * They replace `user.selectOptions(screen.getByLabelText(label), value)` and
 * `expect(screen.getByLabelText(label)).toHaveValue(value)` on those facts.
 */

/** The radio group named `label`: a `radiogroup`, or a fieldset (`group`) with that legend. */
function findGroup(label: string): HTMLElement {
  const groups = [
    ...screen.queryAllByRole('radiogroup', { name: label }),
    ...screen.queryAllByRole('group', { name: label }),
  ]
  if (groups.length === 0) throw new Error(`No option group labelled "${label}"`)
  if (groups.length > 1) throw new Error(`More than one option group labelled "${label}"`)
  return groups[0]
}

function findOption(label: string, optionLabel: string): HTMLElement {
  const option = within(findGroup(label)).queryByRole('radio', { name: optionLabel })
  if (!option) throw new Error(`No option "${optionLabel}" in the group "${label}"`)
  return option
}

/** Clicks the option `optionLabel` in the group labelled `label`. */
export async function chooseOption(label: string, optionLabel: string): Promise<void> {
  const option = findOption(label, optionLabel)
  await userEvent.setup().click(option)
}

/** Asserts that `optionLabel` is the chosen option in the group labelled `label`. */
export function expectChosen(label: string, optionLabel: string): void {
  expect(findOption(label, optionLabel)).toBeChecked()
}
