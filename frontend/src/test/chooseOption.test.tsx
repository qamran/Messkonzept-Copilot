import { cleanup, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'

import { chooseOption, expectChosen } from './chooseOption'

/** A small radio group shaped like the advisor facts' option groups (MKC-595.5). */
function Fact({ label, options, role }: { label: string; options: string[]; role?: 'radiogroup' }) {
  const [value, setValue] = useState('')
  const name = label.replace(/\W+/g, '-')
  return (
    <fieldset role={role}>
      <legend>{label}</legend>
      {options.map((option) => (
        <label key={option}>
          <input
            type="radio"
            name={name}
            value={option}
            checked={value === option}
            onChange={() => setValue(option)}
          />
          {option}
        </label>
      ))}
    </fieldset>
  )
}

afterEach(cleanup)

describe('chooseOption / expectChosen (MKC-595.13)', () => {
  it('clicks the named option in the group with that label', async () => {
    render(
      <>
        <Fact label="PV system" options={['Yes', 'No']} />
        <Fact label="Heat pump" options={['Yes', 'No']} />
      </>,
    )

    await chooseOption('PV system', 'Yes')

    expectChosen('PV system', 'Yes')
    expect(() => expectChosen('Heat pump', 'Yes')).toThrow()
  })

  it('moves the choice when another option is clicked', async () => {
    render(<Fact label="Meter count" options={['One', 'Two', 'Three']} />)

    await chooseOption('Meter count', 'One')
    await chooseOption('Meter count', 'Three')

    expectChosen('Meter count', 'Three')
    expect(() => expectChosen('Meter count', 'One')).toThrow()
  })

  it('finds a group with an explicit radiogroup role', async () => {
    render(<Fact label="Battery" options={['Yes', 'No']} role="radiogroup" />)

    await chooseOption('Battery', 'No')

    expectChosen('Battery', 'No')
  })

  it('fails clearly when the group or the option does not exist', async () => {
    render(<Fact label="PV system" options={['Yes', 'No']} />)

    await expect(chooseOption('Wallbox', 'Yes')).rejects.toThrow(/Wallbox/)
    await expect(chooseOption('PV system', 'Maybe')).rejects.toThrow(/Maybe/)
  })
})
