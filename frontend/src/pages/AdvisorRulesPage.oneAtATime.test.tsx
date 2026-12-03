import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { RuleRow } from '@/lib/advisorRules'

import { AdvisorRulesPage } from './AdvisorRulesPage'
import { FIRST, MACHINE_A, SECOND, THIRD, openRule, serve } from './AdvisorRulesPage.fixtures'

// MKC-307 (test agent): the rule review page shows one rule at a time.
//
// Pinned for the development agent:
// - A list named "Rules to review" (`aria-label` or `aria-labelledby`) with one item per
//   `needs_review` row, in load order. Each item holds a button whose name starts with the
//   rule's title, and the rule's status in words ("needs review" before, "verified" after).
// - Progress text "<i> of <n>" in one element for the open rule (n = rules in the list).
// - Only the open rule is a `region`, named by its title (the MKC-37 tests count regions).
//   The first rule opens on load; clicking a list button opens that rule instead.
// - In the open rule, in this order: the quote with "page <n>", the checker's reason
//   (`review_reason`), and the condition as one sentence: one element whose text holds the
//   label and value of each set condition and the LBS codes, and nothing for unset ones.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))
// MKC-311.2: the page names the verifier from Clerk's signed-in user (a plain function, so a
// `resetAllMocks` cannot blank it).
vi.mock('@clerk/react', () => ({
  useUser: () => ({ isLoaded: true, isSignedIn: true, user: { id: 'user_admin_1', fullName: 'Ada Admin', primaryEmailAddress: null } }),
}))

afterEach(() => vi.resetAllMocks())

function escape(text: string) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

async function ruleList() {
  return within(await screen.findByRole('list', { name: /rules to review/i }))
}

function itemOf(list: ReturnType<typeof within>, row: RuleRow) {
  const button = list.getByRole('button', { name: new RegExp(`^${escape(row.title)}`) })
  return button.closest('li') ?? button
}

/** The smallest elements in `root` whose text matches every pattern. */
function smallestWith(root: HTMLElement, patterns: RegExp[]) {
  const all = (el: Element) => patterns.every((p) => p.test(el.textContent ?? ''))
  return Array.from(root.querySelectorAll('*')).filter((el) => all(el) && !Array.from(el.children).some(all))
}

describe('AdvisorRulesPage, one rule at a time (MKC-307)', () => {
  it('lists the rules to review with their status', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const list = await ruleList()
    expect(list.getAllByRole('listitem')).toHaveLength(3)
    for (const row of [FIRST, SECOND, THIRD]) {
      expect(itemOf(list, row)).toHaveTextContent(/needs review/i)
    }
    expect(list.queryByRole('button', { name: new RegExp(`^${escape(MACHINE_A.title)}`) })).toBeNull()
  })

  it('opens the first rule only and shows "1 of 3"', async () => {
    serve()
    render(<AdvisorRulesPage />)

    await openRule(FIRST)
    expect(screen.getByText(/\b1 of 3\b/)).toBeInTheDocument()
    expect(screen.getAllByRole('region')).toHaveLength(1)
    expect(screen.queryByRole('region', { name: SECOND.title })).toBeNull()
    expect(screen.queryByRole('region', { name: THIRD.title })).toBeNull()
  })

  it('opens another rule from the list and moves the progress', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const list = await ruleList()
    await userEvent.click(list.getByRole('button', { name: new RegExp(`^${escape(SECOND.title)}`) }))

    await openRule(SECOND)
    expect(screen.queryByRole('region', { name: FIRST.title })).toBeNull()
    expect(screen.getByText(/\b2 of 3\b/)).toBeInTheDocument()
    expect(screen.queryByText(FIRST.provenance.citation!.quote)).toBeNull()
  })

  it('marks a verified rule as verified in the list', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const list = await ruleList()
    const rule = within(await openRule(FIRST))
    await userEvent.click(rule.getByRole('button', { name: 'Verify' }))

    await waitFor(() => expect(itemOf(list, FIRST)).toHaveTextContent(/verified/i))
    expect(itemOf(list, FIRST)).not.toHaveTextContent(/needs review/i)
  })

  it('shows the quote with its page, the reason and the condition sentence, in that order', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const region = await openRule(FIRST)
    const rule = within(region)
    expect(region.querySelector('input, select, textarea')).toBeNull()

    const quote = rule.getByText(FIRST.provenance.citation!.quote)
    const reason = rule.getByText(new RegExp(escape(FIRST.review_reason!)))
    // FIRST's reason itself says "on page 6": the quote's page is the one other element with it.
    expect(rule.getAllByText(/page 6\b/i).filter((el) => el !== reason)).toHaveLength(1)

    const sentences = smallestWith(region, [/feed-in/i, /full/i, /battery inverter/i, /separate|its own/i, /9992000000042/])
    expect(sentences).toHaveLength(1)
    const sentence = sentences[0]
    expect(sentence).not.toHaveTextContent(/§14a|module|extra household|generation metered|controllable/i)
    expect(sentence.textContent).not.toMatch(/\bPV\b/)
    expect(sentence.textContent).not.toMatch(/\{|\}|":/)

    expect(quote.compareDocumentPosition(reason) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(reason.compareDocumentPosition(sentence) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('writes the condition sentence for the rule that is open', async () => {
    serve()
    render(<AdvisorRulesPage />)

    const list = await ruleList()
    await userEvent.click(list.getByRole('button', { name: new RegExp(`^${escape(SECOND.title)}`) }))
    const region = await openRule(SECOND)

    expect(within(region).getByText(/page 11\b/i)).toBeInTheDocument()
    expect(within(region).getByText(/The two models disagree on the module\./)).toBeInTheDocument()
    const sentences = smallestWith(region, [/controllable consumer/i, /yes/i, /§14a|module/i, /\b2\b/,/9992000000026/])
    expect(sentences).toHaveLength(1)
    expect(sentences[0]).not.toHaveTextContent(/feed-in|battery/i)
  })
})
