import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, expectHidden, openRule, serve, verifyPosts } from './AdvisorRulesPage.fixtures'

// MKC-307 (test agent): the open rule is read first; the form appears only on "Edit".
//
// Pinned for the development agent:
// - The open rule (a `region` named by its title) has two buttons, "Verify" and "Edit", and
//   no form field until "Edit" is clicked. "Verify" posts the rule as drafted (`RuleBody`).
// - In edit mode: the MKC-37 labels stay ("Title", "PV", "Feed-in", "Generation metered",
//   "Battery", "Battery inverter", "Controllable consumer", "§14a module", "Extra
//   households"); exactly one button whose name holds "verify" sends the edited `RuleBody`.
// - LBS codes: each selected code is a chip with a button "Remove <code>"; codes that are not
//   selected are not shown (not in the DOM or not visible) until a button "Add LBS code" opens
//   the picker. The picker has a search field labelled "Search …" that filters its options;
//   each option is a checkbox or option named "<code> <Bezeichnung>".
// - Meters and components: groups "Required meters", "Excluded meters", "Required
//   components", "Excluded components"; each toggle (checkbox, switch or pressed button) is
//   named starting with the purpose, or with the component kind's code.
// - The API calls are the MKC-37 ones: POST `/api/advisor/rules/<id>` with `RuleBody`.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

// The picker may render in a portal, outside the rule's region: options are found page-wide.
function lbsOption(code: string) {
  const scope = screen
  const name = new RegExp(`^${code}`)
  return (
    scope.queryByRole('checkbox', { name, hidden: true }) ??
    scope.queryByRole('option', { name, hidden: true }) ??
    null
  )
}

function toggleIn(group: HTMLElement, name: RegExp) {
  const scope = within(group)
  return scope.queryByRole('checkbox', { name }) ?? scope.queryByRole('switch', { name }) ?? scope.getByRole('button', { name })
}

async function editFirst() {
  const region = await openRule(FIRST)
  const rule = within(region)
  await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
  return { region, rule }
}

describe('AdvisorRulesPage, read view and edit mode (MKC-307)', () => {
  it('hides the form fields until "Edit"', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const region = await openRule(FIRST)
    const rule = within(region)
    expect(rule.getByRole('button', { name: 'Verify' })).toBeInTheDocument()
    expect(rule.getByRole('button', { name: 'Edit' })).toBeInTheDocument()
    expect(rule.queryByLabelText('Title')).toBeNull()
    expect(rule.queryByLabelText('Battery inverter')).toBeNull()
    expect(rule.queryAllByRole('checkbox')).toHaveLength(0)
    expect(rule.queryAllByRole('combobox')).toHaveLength(0)

    await userEvent.click(rule.getByRole('button', { name: 'Edit' }))
    expect(rule.getByLabelText('Title')).toHaveValue(FIRST.title)
    expect(rule.getByLabelText('Feed-in')).toHaveValue('full')
    expect(rule.getByLabelText('Battery inverter')).toHaveValue('separate')
  })

  it('"Verify" accepts the rule as drafted, without opening the form', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const rule = within(await openRule(FIRST))
    expect(rule.queryByLabelText('Title')).toBeNull()
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))

    await waitFor(() => expect(verifyPosts()).toHaveLength(1))
    const [path, init] = verifyPosts()[0]
    expect(path).toBe('/api/advisor/rules/pv-speicher-getrennt')
    expect(JSON.parse(String(init?.body))).toEqual({
      title: FIRST.title,
      when: FIRST.when,
      lbs: FIRST.lbs,
      concept: FIRST.concept,
    })
  })

  it('shows only the selected LBS codes until the picker opens', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const { region, rule } = await editFirst()
    expect(rule.getByRole('button', { name: /remove 9992000000042/i })).toBeInTheDocument()
    for (const code of ['9992000000026', '9992000000133', '9992000000158']) {
      expectHidden(lbsOption(code))
      expect(region.textContent).not.toContain(code)
    }
    expect(region.textContent).not.toContain('Erzeugung mit getrennt gemessener Erzeugung')

    await userEvent.click(rule.getByRole('button', { name: /add lbs code/i }))
    expect(lbsOption('9992000000133')).toBeVisible()
    expect(lbsOption('9992000000158')).toBeVisible()
  })

  it('filters the LBS picker by its search field', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const { rule } = await editFirst()
    await userEvent.click(rule.getByRole('button', { name: /add lbs code/i }))
    await userEvent.type(screen.getByLabelText(/^search/i), '0133')

    expect(lbsOption('9992000000133')).toBeVisible()
    expectHidden(lbsOption('9992000000158'))
    expectHidden(lbsOption('9992000000026'))
  })

  it('sends the corrections made in edit mode, with the same API call', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const { rule } = await editFirst()
    const title = rule.getByLabelText('Title')
    await userEvent.clear(title)
    await userEvent.type(title, 'PV with a battery, corrected')
    await userEvent.selectOptions(rule.getByLabelText('Battery inverter'), 'shared')

    await userEvent.click(rule.getByRole('button', { name: /add lbs code/i }))
    await userEvent.click(lbsOption('9992000000133')!)
    await userEvent.click(rule.getByRole('button', { name: /remove 9992000000042/i }))

    await userEvent.click(toggleIn(rule.getByRole('group', { name: 'Required meters' }), /^Erzeugung/))
    await userEvent.click(toggleIn(rule.getByRole('group', { name: 'Excluded components' }), /^B\b/))
    await userEvent.click(rule.getByRole('button', { name: /verify/i }))

    await waitFor(() => expect(verifyPosts()).toHaveLength(1))
    const [path, init] = verifyPosts()[0]
    expect(path).toBe('/api/advisor/rules/pv-speicher-getrennt')
    expect(init?.method).toBe('POST')
    const sent = JSON.parse(String(init?.body))
    expect(Object.keys(sent).sort()).toEqual(['concept', 'lbs', 'title', 'when'])
    expect(sent.title).toBe('PV with a battery, corrected')
    expect(sent.when).toEqual({ ...FIRST.when, battery_inverter: 'shared' })
    expect(sent.lbs).toEqual(['9992000000133'])
    expect(sent.concept.meter_purposes).toEqual(expect.arrayContaining(['Zweirichtung', 'Erzeugung']))
    expect(sent.concept.meter_purposes).toHaveLength(2)
    expect(sent.concept.no_components).toEqual(['B'])
    expect(sent.concept.components).toEqual(['G'])
    expect(await screen.findByText(/verified by Ada Admin/i)).toBeInTheDocument()
  })
})
