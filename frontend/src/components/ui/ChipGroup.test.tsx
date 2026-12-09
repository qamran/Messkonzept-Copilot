import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ChipGroup } from './chip-group'

const OPTIONS = [
  { value: 'all', label: 'All' },
  { value: 'stated', label: 'Stated' },
  { value: 'inferred', label: 'Inferred' },
]

afterEach(() => {
  cleanup()
})

describe('ChipGroup (MKC-595.2)', () => {
  it('is a group named by its label, with a toggle button per option', () => {
    render(<ChipGroup label="Provenance" name="prov" options={OPTIONS} value="all" onChange={() => {}} />)

    const group = screen.getByRole('group', { name: 'Provenance' })
    expect(group).toBeInTheDocument()
    expect(screen.getAllByRole('button').map((b) => b.textContent)).toEqual(['All', 'Stated', 'Inferred'])
  })

  it('sets aria-pressed true only on the chosen chip', () => {
    const { rerender } = render(
      <ChipGroup label="Provenance" name="prov" options={OPTIONS} value="stated" onChange={() => {}} />,
    )

    expect(screen.getByRole('button', { name: 'Stated' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'All' })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByRole('button', { name: 'Inferred' })).toHaveAttribute('aria-pressed', 'false')

    rerender(<ChipGroup label="Provenance" name="prov" options={OPTIONS} value="inferred" onChange={() => {}} />)
    expect(screen.getByRole('button', { name: 'Inferred' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Stated' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('passes the clicked chip value to onChange', async () => {
    const onChange = vi.fn()
    render(<ChipGroup label="Provenance" name="prov" options={OPTIONS} value="all" onChange={onChange} />)

    await userEvent.click(screen.getByRole('button', { name: 'Inferred' }))

    expect(onChange).toHaveBeenCalledTimes(1)
    expect(onChange).toHaveBeenCalledWith('inferred')
  })

  it('chips are type="button" so they never submit a form', () => {
    render(<ChipGroup label="Provenance" name="prov" options={OPTIONS} value="all" onChange={() => {}} />)

    screen.getAllByRole('button').forEach((b) => expect(b).toHaveAttribute('type', 'button'))
  })
})
