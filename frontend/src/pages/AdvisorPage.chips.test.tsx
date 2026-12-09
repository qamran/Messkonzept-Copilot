import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { SiteFacts } from '@/lib/advisor'

import { AdvisorPage } from './AdvisorPage'

// MKC-595.5: the Advisor starts from an example site. A `ChipGroup` "Start from an example
// site" holds four chips (toggle buttons with `aria-pressed`). A chip fills the site
// description and the facts card with a synthetic site, for the chosen operator, with no
// request (no model call); the site's full title shows under the chips. Confirming then asks
// the follow-up questions for those facts, as after an extraction.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const OPERATORS = [
  { id: 'stromnetz-berlin', label: 'Stromnetz Berlin' },
  { id: 'sachsennetze', label: 'SachsenNetze' },
]

const CHIPS = ['PV + generation meter', 'PV, meter not known', 'PV + battery', 'Wallbox, no PV']
const GROUP = 'Start from an example site'

function chipGroup() {
  return screen.getByRole('group', { name: GROUP })
}

function chip(name: string) {
  return within(chipGroup()).getByRole('button', { name })
}

describe('AdvisorPage example chips (MKC-595.5)', () => {
  it('offers the four example sites, none chosen yet', () => {
    render(<AdvisorPage operators={OPERATORS} />)

    const buttons = within(chipGroup()).getAllByRole('button')
    expect(buttons.map((button) => button.textContent)).toEqual(CHIPS)
    for (const button of buttons) expect(button).toHaveAttribute('aria-pressed', 'false')
    expect(screen.queryByRole('button', { name: /confirm/i })).not.toBeInTheDocument()
  })

  it('pre-fills the facts from a chip and marks the chip pressed, with no request', async () => {
    render(<AdvisorPage operators={OPERATORS} />)

    await userEvent.click(chip('PV + battery'))

    expect(chip('PV + battery')).toHaveAttribute('aria-pressed', 'true')
    for (const name of CHIPS.filter((label) => label !== 'PV + battery')) {
      expect(chip(name)).toHaveAttribute('aria-pressed', 'false')
    }
    expect(screen.getByText('PV: 9.5 kWp, surplus feed-in, no own generation meter')).toBeInTheDocument()
    expect(screen.getByText('Battery: shared inverter')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /confirm/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/site description/i)).not.toHaveValue('')
    expect(apiFetch).not.toHaveBeenCalled()
  })

  it('shows the full site title under the chips', async () => {
    render(<AdvisorPage operators={OPERATORS} />)

    await userEvent.click(chip('PV, meter not known'))

    expect(
      screen.getByText('Synthetic house: 9.5 kWp PV with surplus feed-in, generation meter not yet known'),
    ).toBeInTheDocument()
    expect(screen.getByText('PV: 9.5 kWp, surplus feed-in, generation meter not stated')).toBeInTheDocument()
  })

  it('replaces the facts when another chip is chosen', async () => {
    render(<AdvisorPage operators={OPERATORS} />)

    await userEvent.click(chip('PV + generation meter'))
    expect(screen.getByText('PV: 9.5 kWp, surplus feed-in, own generation meter')).toBeInTheDocument()

    await userEvent.click(chip('Wallbox, no PV'))

    expect(chip('Wallbox, no PV')).toHaveAttribute('aria-pressed', 'true')
    expect(chip('PV + generation meter')).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByText('PV: none')).toBeInTheDocument()
    expect(screen.getByText('Wallbox: §14a Modul 2')).toBeInTheDocument()
    expect(screen.queryByText('PV: 9.5 kWp, surplus feed-in, own generation meter')).not.toBeInTheDocument()
  })

  it('asks the questions for the example facts of the chosen operator', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json([]))
    render(<AdvisorPage operators={OPERATORS} />)

    await userEvent.selectOptions(screen.getByLabelText(/operator/i), 'sachsennetze')
    await userEvent.click(chip('PV, meter not known'))
    await userEvent.click(screen.getByRole('button', { name: /confirm/i }))

    await vi.waitFor(() => expect(apiFetch).toHaveBeenCalledTimes(1))
    const [path, init] = vi.mocked(apiFetch).mock.calls[0]
    expect(path).toBe('/api/advisor/questions')
    const facts = JSON.parse(String(init?.body)) as SiteFacts
    expect(facts.operator_id).toBe('sachsennetze')
    expect(facts.pv).toEqual({ kwp: 9.5, feed_in: 'surplus', generation_metered: null })
    expect(facts.unknown).toEqual(['pv.generation_metered'])
  })
})
