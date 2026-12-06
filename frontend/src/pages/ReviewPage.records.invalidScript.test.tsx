import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { ReviewPage } from './ReviewPage'

// MKC-393 item 5, coordinator answer 11 (development agent's test): an invalid record whose key
// fields can't be read (a string or list body, `number: ["3"]`, an object `operator`, `source: 5`:
// the PR #386 round 1 shapes) is listed as invalid and shown as "not a valid record" with its
// JSON toggle. MKC-488 item 1 (decision 207) replaced "can only be repaired by script" with
// "Revise": the form then has the key as fields, the concept number and source document filled
// from the catalogue list's entry (the stored body's readable parts first).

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

describe('an invalid record whose key fields cannot be read (MKC-393 item 5; MKC-488 item 1)', () => {
  it.each(SHAPES)('lists %s as invalid and offers "Revise", never a script', async (_name, stored) => {
    serve(stored)
    render(<ReviewPage />)
    await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
    const nav = await screen.findByRole('navigation', { name: /records/i })
    expect(nav.querySelector('[data-key="21"]')).toHaveTextContent(/invalid/i)

    const card = await screen.findByRole('article')
    await within(card).findByText(/not a valid record/i)
    expect(card).not.toHaveTextContent(/by script/i)
    expect(within(card).getByRole('button', { name: /json/i })).toBeInTheDocument()
    expect(within(card).queryByRole('textbox')).not.toBeInTheDocument()
    expect(card.querySelector('[role="alert"]')).toBeNull()

    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
    expect(within(card).getByRole('textbox', { name: /^concept number$/i })).toHaveValue('3')
    expect(within(card).getByRole('textbox', { name: /^source document$/i })).toHaveValue(DOC)
  })
})
