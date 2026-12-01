import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import { hintsFor, toForm } from '@/lib/messkonzept'

import { LabelForm } from './LabelForm'

// MKC-30.14 (the user's rulings, 01.12.2026): the form says how to enter applications,
// components and footnotes, in Gold check and Blind labelling alike (both use LabelForm).

const LABEL = {
  operator: 'stromnetz-berlin',
  number: '1.1',
  title: 'Speicher',
  applications: [],
  meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
  components: [],
  formulas: [],
  lbs: [],
  footnotes: [],
  source: { document: 'a'.repeat(64), page: 5 },
}

afterEach(cleanup)

describe('LabelForm help (MKC-30.14)', () => {
  it('shows the rules under applications, components and footnotes', () => {
    render(<LabelForm value={toForm(LABEL)} onChange={() => {}} errors={{}} />)
    const applications = screen.getByText(/one entry per bullet, verbatim/i)
    expect(applications).toBeInTheDocument()
    const components = screen.getByText(/inverter symbol/i)
    expect(components).toHaveTextContent(/WR/)
    expect(components).toHaveTextContent(/even when the legend has no WR label/i)
    const footnotes = screen.getByText(/one entry per marked footnote/i)
    expect(footnotes).toHaveTextContent(/\*1\)/)
    expect(footnotes).toHaveTextContent(/continuation lines/i)
    expect(footnotes).toHaveTextContent(/one entry per unmarked note/i)
    expect(footnotes).toHaveTextContent(/verbatim/i)
    expect(footnotes).toHaveTextContent(/not footnotes/i)
  })
})

describe('hintsFor footnotes by marker (MKC-30.14)', () => {
  it('puts a marked footnote difference under Footnotes', () => {
    const notes = hintsFor(
      [
        { path: 'footnotes[*1)]', value: '*1) Erzeugung' },
        { path: 'footnotes[*2)]', value: null },
      ],
      toForm(LABEL),
      'claude-haiku-5.5',
    )
    expect(notes.footnotes).toEqual(['claude-haiku-5.5 read: *1) Erzeugung', 'claude-haiku-5.5 read: no footnote *2)'])
  })
})
