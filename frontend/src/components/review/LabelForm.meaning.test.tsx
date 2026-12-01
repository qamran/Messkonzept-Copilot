import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'

import enums from '@/lib/messkonzept-enums.json'
import { toForm } from '@/lib/messkonzept'

import { LabelForm } from './LabelForm'

// MKC-30.18 (the user's request, 01.12.2026): the form shows what the chosen meter purpose and
// component kind mean, from the one shared source the vocabulary doc is checked against.

const LABEL = {
  operator: 'stromnetz-berlin',
  number: '1.1',
  title: 'Speicher',
  applications: [],
  meters: [{ label: 'Z3', purpose: 'Abgrenzung', directions: ['Bezug'], upstream: null, types: [] }],
  components: [{ kind: 'WR', attached_to: 'Z3' }],
  formulas: [],
  lbs: [],
  footnotes: [],
  source: { document: 'a'.repeat(64), page: 5 },
}

function Form() {
  const [value, setValue] = useState(() => toForm(LABEL))
  return <LabelForm value={value} onChange={setValue} errors={{}} />
}

afterEach(cleanup)

describe('LabelForm meanings (MKC-30.18)', () => {
  it('shows the meaning of the chosen purpose and kind, and follows a new choice', async () => {
    render(<Form />)
    const purpose = screen.getByLabelText(/meter 1 purpose/i)
    expect(purpose).toHaveAccessibleDescription(enums.purpose_meaning.Abgrenzung)
    expect(screen.getByLabelText(/component 1 kind/i)).toHaveAccessibleDescription(enums.component_meaning.WR)
    await userEvent.selectOptions(purpose, 'Summenzähler')
    expect(screen.getByLabelText(/meter 1 purpose/i)).toHaveAccessibleDescription(enums.purpose_meaning['Summenzähler'])
  })

  it('gives every option its meaning as a title', () => {
    render(<Form />)
    const option = screen.getByRole('option', { name: 'Erzeugung' })
    expect(option).toHaveAttribute('title', enums.purpose_meaning.Erzeugung)
  })
})
