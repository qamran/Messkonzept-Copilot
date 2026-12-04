import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-393 item 5, coordinator answer 11 (development agent's red test): an invalid record whose
// key fields can't be read (a string or list body, `number: ["3"]`, an object `operator`,
// `source: 5`: the PR #386 round 1 shapes) is still listed as invalid and shown as "not a valid
// record" with its JSON toggle, but says it "can only be repaired by script" (naming the
// runbook section) and offers no "Revise" and no form: the revision's key check needs the
// concept number, operator and source the form can't edit.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const HASH = 'e'.repeat(64)

const SHAPES: [string, unknown][] = [
  ['a string body', 'a string'],
  ['a list body', ['a', 'list']],
  ['a list in number', { operator: 'stromnetz-berlin', number: ['3'], title: 'x', source: { document: DOC, page: 1 } }],
  ['an object operator', { operator: { id: 'x' }, number: '3', title: 'x', source: { document: DOC, page: 1 } }],
  ['a number for source', { operator: 'stromnetz-berlin', number: '3', title: 'x', source: 5 }],
]

function serve(stored: unknown) {
  vi.mocked(apiFetch).mockImplementation(async (path: string) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') return Response.json({ operators: [], invalid: [{ record_id: 21, concept_key: '3', document: DOC }] })
    if (path === '/api/catalogue/21') {
      return Response.json({ detail: { message: 'invalid stored body', record_id: 21, body_hash: HASH, body: stored } }, { status: 409 })
    }
    return new Response(null, { status: 404 })
  })
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('an invalid record whose key fields cannot be read (MKC-393 item 5, answer 11)', () => {
  it.each(SHAPES)('lists %s as invalid and says it can only be repaired by script, without a form', async (_name, stored) => {
    serve(stored)
    render(<ReviewPage />)
    await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
    const nav = await screen.findByRole('navigation', { name: /records/i })
    expect(nav.querySelector('[data-key="21"]')).toHaveTextContent(/invalid/i)

    const card = await screen.findByRole('article')
    await within(card).findByText(/not a valid record/i)
    expect(card).toHaveTextContent(/can only be repaired by script/i)
    expect(card).toHaveTextContent(/Revise a catalogue record/)
    expect(within(card).getByRole('button', { name: /json/i })).toBeInTheDocument()
    expect(within(card).queryByRole('button', { name: /revise/i })).not.toBeInTheDocument()
    expect(within(card).queryByRole('textbox')).not.toBeInTheDocument()
    expect(card.querySelector('[role="alert"]')).toBeNull()
  })
})
