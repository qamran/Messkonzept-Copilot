import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { chooseOption, expectChosen } from '@/test/chooseOption'

import { OptionGroup } from './option-group'

const OPTIONS = [
  { value: 'pv', label: 'PV' },
  { value: 'storage', label: 'Storage' },
  { value: 'none', label: 'None' },
]

/** A controlled wrapper, as a page would use it. */
function Harness({ onChange, hint }: { onChange?: (value: string) => void; hint?: string }) {
  const [value, setValue] = useState('pv')
  return (
    <OptionGroup
      label="Generation"
      name="generation"
      options={OPTIONS}
      value={value}
      hint={hint}
      onChange={(next) => {
        setValue(next)
        onChange?.(next)
      }}
    />
  )
}

afterEach(() => {
  cleanup()
})

describe('OptionGroup (MKC-595.2)', () => {
  it('is a fieldset group named by its legend, with one native radio per option', () => {
    render(<Harness />)

    const group = screen.getByRole('group', { name: 'Generation' })
    expect(group.tagName).toBe('FIELDSET')
    const radios = screen.getAllByRole('radio')
    expect(radios.map((r) => (r as HTMLInputElement).value)).toEqual(['pv', 'storage', 'none'])
    radios.forEach((r) => expect(r).toHaveAttribute('name', 'generation'))
    expectChosen('Generation', 'PV')
  })

  it('chooses an option by its label and passes its value to onChange', async () => {
    const onChange = vi.fn()
    render(<Harness onChange={onChange} />)

    await chooseOption('Generation', 'Storage')

    expect(onChange).toHaveBeenCalledWith('storage')
    expectChosen('Generation', 'Storage')
    expect(screen.getByRole('radio', { name: 'PV' })).not.toBeChecked()
  })

  it('moves the choice with the arrow keys', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<Harness onChange={onChange} />)

    await user.click(screen.getByRole('radio', { name: 'PV' }))
    onChange.mockClear()
    await user.keyboard('{ArrowRight}')
    expect(onChange).toHaveBeenLastCalledWith('storage')
    expectChosen('Generation', 'Storage')

    await user.keyboard('{ArrowRight}')
    expectChosen('Generation', 'None')

    await user.keyboard('{ArrowLeft}')
    expect(onChange).toHaveBeenLastCalledWith('storage')
    expectChosen('Generation', 'Storage')
  })

  it('follows the value prop: a controlled group shows what the parent chose', () => {
    const { rerender } = render(
      <OptionGroup label="Generation" name="g" options={OPTIONS} value="none" onChange={() => {}} />,
    )
    expectChosen('Generation', 'None')

    rerender(<OptionGroup label="Generation" name="g" options={OPTIONS} value="pv" onChange={() => {}} />)
    expectChosen('Generation', 'PV')
  })

  it('links the hint to the group with aria-describedby', () => {
    render(<Harness hint="What the site produces." />)

    expect(screen.getByRole('group', { name: 'Generation' })).toHaveAccessibleDescription(
      'What the site produces.',
    )
  })

  it('has no description when there is no hint', () => {
    render(<Harness />)

    expect(screen.getByRole('group', { name: 'Generation' })).not.toHaveAttribute('aria-describedby')
  })
})
