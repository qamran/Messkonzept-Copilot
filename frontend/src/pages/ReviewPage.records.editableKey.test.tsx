import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LabelForm } from '@/components/review/LabelForm'
import { apiFetch } from '@/lib/api'
import { toForm } from '@/lib/messkonzept'

import { ReviewPage } from './ReviewPage'

// MKC-488 item 1 (lane brief ruling B1; PR #480 review comments 7426434797 and 7427020886),
// red tests (test agent): no invalid record needs a script to be revised. A record whose key
// fields can't be read (a string or list body, `number: ["3"]`, an object `operator`,
// `source: 5`) offers "Revise", and its form lets the reviewer enter the key.
//
// Pinned:
// - The card of such a record no longer says "repaired by script"; it offers "Revise".
// - The revise form then has four editable key fields, with these accessible names (exact,
//   case-insensitive): "Operator", "Concept number", "Source document" (text boxes) and
//   "Source page" (any input). Whether they start empty or filled (from the readable parts,
//   the record's concept key or document) is free: the tests clear and type each.
// - "Save revision" posts the entered key: `number`, `operator` and `source: {document, page}`
//   (page as a number), with `If-Match: "<the 409's body_hash>"`. The server checks it
//   (decision 140 (2)); a 422 `record_key_mismatch` shows its code and message on the card and
//   the form stays open.
// - Before sending, an empty operator, concept number or source document, or a page that is
//   not a whole number of at least 1, sends nothing and marks the field (`aria-invalid`).
// - Guards (green before MKC-488): the key stays read-only (the `label-source` list, no key
//   field) in a valid record's revise form and in `LabelForm` as the other pages use it (queue
//   edit, gold check, blind). Changed by the development agent after PR #509 review round 1 F1
//   (ruling B11): an invalid record whose key is readable gets the key fields too, filled from
//   its stored key (a readable key can hold a wrong page that only the page field can fix).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const DOC = 'a'.repeat(64)
const HASH = 'e'.repeat(64)
const KEY_FIELDS = [/^operator$/i, /^concept number$/i, /^source document$/i, /^source page$/i]

const SHAPES: [string, unknown][] = [
  ['a string body', 'a string'],
  ['a list body', ['a', 'list']],
  ['a list in number', { operator: 'stromnetz-berlin', number: ['3'], title: 'x', source: { document: DOC, page: 1 } }],
  ['an object operator', { operator: { id: 'x' }, number: '3', title: 'x', source: { document: DOC, page: 1 } }],
  ['a number for source', { operator: 'stromnetz-berlin', number: '3', title: 'x', source: 5 }],
]

function complete(title: string, number = '3') {
  return {
    operator: 'stromnetz-berlin',
    number,
    title,
    applications: ['PV-Anlagen'],
    meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
    components: [{ kind: 'G', attached_to: 'Z1' }],
    formulas: [],
    lbs: [{ code: '9992000000133', condition: null, provenance: 'stated', rationale: 'printed' }],
    footnotes: [],
    source: { document: DOC, page: 7 },
  }
}

const VALID = {
  record_id: 11,
  document_hash: DOC,
  concept_key: '3',
  body: complete('Valid record'),
  body_hash: 'c'.repeat(64),
  approved_by: 'user_admin_1',
  approved_at: '2026-12-02T10:00:00Z',
  history: [],
}
const LISTED_VALID = { record_id: 11, concept_key: '3', number: '3', title: 'Valid record', document: DOC, page: 3, lbs: [] }

const MISMATCH = {
  detail: {
    message: "the revision does not match the record's key",
    errors: [{ code: 'record_key_mismatch', message: "number '4' is not this record's (3); a revision never moves a record to another key or document" }],
  },
}

function serve(stored: unknown, revision: 'ok' | 'mismatch' = 'ok') {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/review/queue') return Response.json([])
    if (path === '/api/catalogue') {
      return Response.json({
        operators: [{ operator_id: 'stromnetz-berlin', concepts: [LISTED_VALID] }],
        invalid: [{ record_id: 21, concept_key: '3', document: DOC }],
      })
    }
    if (path === '/api/catalogue/11') return Response.json(VALID)
    if (path === '/api/catalogue/21') {
      return Response.json({ detail: { message: 'invalid stored body', record_id: 21, body_hash: HASH, body: stored } }, { status: 409 })
    }
    if (path === '/api/catalogue/21/revision') {
      if (revision === 'mismatch') return Response.json(MISMATCH, { status: 422 })
      const sent = JSON.parse(String(init?.body)) as { body: Record<string, unknown> }
      return Response.json({ ...VALID, record_id: 21, body: sent.body, body_hash: 'f'.repeat(64) })
    }
    return new Response(null, { status: 404 })
  })
}

const revisions = () => vi.mocked(apiFetch).mock.calls.filter(([path]) => path === '/api/catalogue/21/revision')

async function openCard(key: '11' | '21' = '21') {
  render(<ReviewPage />)
  await userEvent.click(await screen.findByRole('button', { name: /catalogue records/i }))
  const nav = await screen.findByRole('navigation', { name: /records/i })
  await userEvent.click(nav.querySelector(`[data-key="${key}"]`) as HTMLElement)
  const card = await screen.findByRole('article')
  if (key === '21') await within(card).findByText(/not a valid record/i)
  return { nav, card }
}

/** Clear the field and paste `text` (pasted, not typed key by key: a 64-character hash typed into
 * a form that re-renders on every key would run into vitest's 5 s test timeout). */
async function retype(field: HTMLElement, text: string) {
  await userEvent.clear(field)
  if (!text) return
  await userEvent.click(field)
  await userEvent.paste(text)
}

/** Enter the key and the smallest label `checkForm` accepts (a title and one meter). */
async function fillIn(card: HTMLElement, key: { operator: string; number: string; document: string; page: string }) {
  await retype(within(card).getByRole('textbox', { name: /^operator$/i }), key.operator)
  await retype(within(card).getByRole('textbox', { name: /^concept number$/i }), key.number)
  await retype(within(card).getByRole('textbox', { name: /^source document$/i }), key.document)
  await retype(within(card).getByLabelText(/^source page$/i), key.page)
  await retype(within(card).getByLabelText(/^title$/i), 'Repaired record')
  if (!within(card).queryByLabelText(/meter 1 label/i)) {
    await userEvent.click(within(card).getByRole('button', { name: /add meter/i }))
  }
  await retype(within(card).getByLabelText(/meter 1 label/i), 'Z1')
  await userEvent.selectOptions(within(card).getByLabelText(/meter 1 purpose/i), 'Zweirichtung')
  const bezug = within(card).getByRole('checkbox', { name: /meter 1 bezug/i }) as HTMLInputElement
  if (!bezug.checked) await userEvent.click(bezug)
}

const RIGHT = { operator: 'stromnetz-berlin', number: '3', document: DOC, page: '3' }

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

describe('an invalid record whose key cannot be read is revised in the page (MKC-488 item 1)', () => {
  it.each(SHAPES)('offers "Revise" for %s, not a script', async (_name, stored) => {
    serve(stored)
    const { card } = await openCard()
    expect(card).not.toHaveTextContent(/repaired by script/i)
    expect(within(card).getByRole('button', { name: /^revise$/i })).toBeInTheDocument()
  })

  it.each(SHAPES)('the form of %s has the four key fields, editable', async (_name, stored) => {
    serve(stored)
    const { card } = await openCard()
    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
    for (const name of KEY_FIELDS) {
      const field = within(card).getByLabelText(name) as HTMLInputElement
      expect(field).not.toBeDisabled()
      expect(field.readOnly).toBe(false)
    }
  })

  it.each(SHAPES)('saves %s with the entered key and the 409\'s hash in If-Match', async (_name, stored) => {
    serve(stored)
    const { nav, card } = await openCard()
    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
    await fillIn(card, RIGHT)
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))

    await vi.waitFor(() => expect(revisions()).toHaveLength(1))
    const [, init] = revisions()[0]
    expect(new Headers(init?.headers).get('If-Match')).toBe(`"${HASH}"`)
    const sent = (JSON.parse(String(init?.body)) as { body: Record<string, unknown> }).body
    expect(sent).toMatchObject({ operator: 'stromnetz-berlin', number: '3', title: 'Repaired record', source: { document: DOC, page: 3 } })

    await vi.waitFor(() => expect(screen.getByRole('article')).not.toHaveTextContent(/not a valid record/i))
    expect(nav.querySelector('[data-key="21"]')).not.toHaveTextContent(/invalid/i)
  })

  it('shows the server\'s key mismatch on the card and keeps the form open', async () => {
    serve(SHAPES[0][1], 'mismatch')
    const { card } = await openCard()
    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
    await fillIn(card, { ...RIGHT, number: '4' })
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))

    await vi.waitFor(() => expect(revisions()).toHaveLength(1))
    expect((JSON.parse(String(revisions()[0][1]?.body)) as { body: { number: string } }).body.number).toBe('4')
    expect(await within(card).findByText(/record_key_mismatch/)).toBeInTheDocument()
    expect(card).toHaveTextContent(/is not this record's/)
    expect(within(card).getByRole('button', { name: /save revision/i })).toBeInTheDocument()
    expect(within(card).getByRole('textbox', { name: /^concept number$/i })).toHaveValue('4')
  })

  it.each([
    ['an empty operator', { ...RIGHT, operator: '' }, /^operator$/i],
    ['an empty concept number', { ...RIGHT, number: '' }, /^concept number$/i],
    ['an empty source document', { ...RIGHT, document: '' }, /^source document$/i],
    ['an empty page', { ...RIGHT, page: '' }, /^source page$/i],
    ['page 0', { ...RIGHT, page: '0' }, /^source page$/i],
  ])('sends nothing with %s and marks the field', async (_name, key, field) => {
    serve(SHAPES[0][1])
    const { card } = await openCard()
    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
    await fillIn(card, key)
    await userEvent.click(within(card).getByRole('button', { name: /save revision/i }))

    await vi.waitFor(() => expect(within(card).getByLabelText(field)).toHaveAttribute('aria-invalid', 'true'))
    expect(revisions()).toHaveLength(0)
  })
})

describe('the key stays read-only elsewhere (guards, MKC-488 item 1)', () => {
  const noKeyFields = (scope: HTMLElement) => {
    for (const name of KEY_FIELDS) expect(within(scope).queryByLabelText(name)).not.toBeInTheDocument()
    expect(within(scope).getByTestId('label-source')).toBeInTheDocument()
  }

  it('a valid record\'s revise form', async () => {
    serve(SHAPES[0][1])
    const { card } = await openCard('11')
    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
    noKeyFields(card)
  })

  it('an invalid record whose key is readable gets the key fields, filled (ruling B11)', async () => {
    serve({ ...complete('Readable key'), legacy_note: 'imported before MKC-30' })
    const { card } = await openCard()
    await userEvent.click(within(card).getByRole('button', { name: /^revise$/i }))
    expect(within(card).queryByTestId('label-source')).not.toBeInTheDocument()
    expect(within(card).getByRole('textbox', { name: /^operator$/i })).toHaveValue('stromnetz-berlin')
    expect(within(card).getByRole('textbox', { name: /^concept number$/i })).toHaveValue('3')
    expect(within(card).getByRole('textbox', { name: /^source document$/i })).toHaveValue(DOC)
    expect(within(card).getByLabelText(/^source page$/i)).toHaveValue('7')
  })

  it('LabelForm as the queue, gold and blind pages use it', () => {
    const { container } = render(<LabelForm value={toForm(complete('Draft'))} onChange={() => {}} errors={{}} />)
    noKeyFields(container)
  })
})
