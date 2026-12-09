import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import { EvalSetsPage } from '@/pages/EvalSetsPage'

// MKC-355 red tests (test agent), decisions 149-151. Until `@/pages/EvalSetsPage` exists,
// Vite fails this whole file on the import. Pinned (handoff/lane-c.md, "Pinned interfaces"):
// `EvalSetsPage` (no props) reads `GET /api/eval/disagreements` through `apiFetch`. Each item
// is a group (a fieldset) whose name holds its id, with its text, the question, "Label: <x>"
// and "Cross-check: <y>" (a yes/no label reads "yes" or "no"), one radio per choice (named
// "yes"/"no" or the scope label) and a "Save answer" button. Saving posts
// `{verified, opened_at}` to `/api/eval/disagreements/<set>/<id>` with
// `If-Match: "<version>"`; the answered item leaves the list, and the next answer in the same
// set sends the version the answer returned. A 412 shows an alert asking to reload; the
// backend's "not available here" detail is shown as it is.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

const TRIAGE_Q = 'Does this page of a grid operator’s Messkonzept document describe at least one metering concept?'
const SCOPE_Q = 'Which kind of site does this description describe?'

function item(overrides: Record<string, unknown>) {
  return {
    suite: 'e8',
    set: 'triage',
    id: 'tr-dev-05',
    text: 'Allgemeine Hinweise zu Messkonzepten mit einer Skizze der Zählerplätze.',
    label: true,
    check: false,
    question: TRIAGE_Q,
    choices: [true, false],
    version: 'v-triage-1',
    ...overrides,
  }
}

const ITEMS = [
  item({
    set: 'scope',
    id: 'sc-dev-05',
    text: 'Hofladen im Wohnhaus eines Landwirts, Bezug 9000 kWh im Jahr.',
    label: 'household',
    check: 'commercial',
    question: SCOPE_Q,
    choices: ['household', 'commercial', 'medium_voltage', 'off_topic'],
    version: 'v-scope-1',
  }),
  item({}),
  item({ id: 'tr-test-02', text: 'Leere Seite.', label: false, check: true }),
]

type Route = (path: string, init?: RequestInit) => Response | undefined

// The list leaves out the items answered with a 200, so a page that reloads the list after
// an answer and one that drops the item locally both pass.
function serve(route: Route = () => undefined, list: typeof ITEMS = ITEMS) {
  const answered = new Set<string>()
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    const answer = route(path, init)
    if (answer) {
      if (init?.method === 'POST' && answer.ok) answered.add(path.split('/').slice(-2).join('/'))
      return answer
    }
    if (path === '/api/eval/disagreements' && (init?.method ?? 'GET') === 'GET') {
      return Response.json(list.filter((i) => !answered.has(`${i.set}/${i.id}`)))
    }
    return Response.json({ detail: 'unexpected' }, { status: 500 })
  })
}

function posts() {
  return vi
    .mocked(apiFetch)
    .mock.calls.filter(([, init]) => init?.method === 'POST')
    .map(([path, init]) => ({
      path,
      ifMatch: new Headers(init?.headers).get('If-Match'),
      body: JSON.parse(String(init?.body)) as { verified: unknown; opened_at?: unknown },
    }))
}

async function group(id: RegExp) {
  return within(await screen.findByRole('group', { name: id }))
}

async function answer(id: RegExp, choice: string) {
  const user = userEvent.setup()
  const g = await group(id)
  await user.click(g.getByRole('radio', { name: choice }))
  await user.click(g.getByRole('button', { name: /save answer/i }))
}

afterEach(() => vi.resetAllMocks())

describe('EvalSetsPage (MKC-355)', () => {
  it('shows every disagreement with its text, the question and both labels', async () => {
    serve()
    render(<EvalSetsPage />)
    expect(await screen.findByRole('heading', { level: 1, name: /eval sets/i })).toBeInTheDocument()
    const scope = await group(/sc-dev-05/)
    expect(scope.getByText(/Hofladen im Wohnhaus/)).toBeInTheDocument()
    expect(scope.getByText(SCOPE_Q)).toBeInTheDocument()
    const scopeBox = (await screen.findByRole('group', { name: /sc-dev-05/ })).textContent ?? ''
    expect(scopeBox).toMatch(/label:\s*household/i)
    expect(scopeBox).toMatch(/cross-check:\s*commercial/i)
    for (const label of ['household', 'commercial', 'medium_voltage', 'off_topic']) {
      expect(scope.getByRole('radio', { name: label })).toBeInTheDocument()
    }
    const triageBox = (await screen.findByRole('group', { name: /tr-dev-05/ })).textContent ?? ''
    expect(triageBox).toMatch(/label:\s*yes/i)
    expect(triageBox).toMatch(/cross-check:\s*no/i)
    const triage = await group(/tr-dev-05/)
    expect(triage.getByText(TRIAGE_Q)).toBeInTheDocument()
    expect(triage.getByRole('radio', { name: 'yes' })).toBeInTheDocument()
    expect(triage.getByRole('radio', { name: 'no' })).toBeInTheDocument()
    expect(screen.getAllByRole('group', { name: /(sc|tr)-(dev|test)-\d\d/ })).toHaveLength(3)
  })

  it('saves "no" as false with the version and the time the page opened, then drops the item', async () => {
    const before = Date.now()
    serve((_path, init) =>
      init?.method === 'POST'
        ? Response.json({
            set: 'triage',
            id: 'tr-dev-05',
            verified: false,
            version: 'v-triage-2',
            answered_at: '2026-12-03T09:30:00+00:00',
          })
        : undefined,
    )
    render(<EvalSetsPage />)
    await answer(/tr-dev-05/, 'no')

    await waitFor(() => expect(posts()).toHaveLength(1))
    const [sent] = posts()
    expect(sent.path).toBe('/api/eval/disagreements/triage/tr-dev-05')
    expect(sent.ifMatch).toBe('"v-triage-1"')
    expect(sent.body.verified).toBe(false)
    const opened = Date.parse(String(sent.body.opened_at))
    expect(opened).toBeGreaterThanOrEqual(before - 1000)
    expect(opened).toBeLessThanOrEqual(Date.now())
    await waitFor(() => expect(screen.queryByRole('group', { name: /tr-dev-05/ })).not.toBeInTheDocument())
    expect(screen.getByRole('group', { name: /tr-test-02/ })).toBeInTheDocument()
  })

  it('saves a scope label as its string', async () => {
    serve((_path, init) =>
      init?.method === 'POST'
        ? Response.json({ set: 'scope', id: 'sc-dev-05', verified: 'medium_voltage', version: 'v-scope-2', answered_at: '2026-12-03T09:30:00+00:00' })
        : undefined,
    )
    render(<EvalSetsPage />)
    await answer(/sc-dev-05/, 'medium_voltage')
    await waitFor(() => expect(posts()).toHaveLength(1))
    expect(posts()[0].path).toBe('/api/eval/disagreements/scope/sc-dev-05')
    expect(posts()[0].body.verified).toBe('medium_voltage')
    expect(posts()[0].ifMatch).toBe('"v-scope-1"')
  })

  it('sends the version the last answer returned for the next item of the same set', async () => {
    let n = 1
    serve((path, init) => {
      if (init?.method !== 'POST') return undefined
      n += 1
      const id = path.split('/').pop()
      return Response.json({ set: 'triage', id, verified: true, version: `v-triage-${n}`, answered_at: '2026-12-03T09:30:00+00:00' })
    })
    render(<EvalSetsPage />)
    await answer(/tr-dev-05/, 'yes')
    await waitFor(() => expect(screen.queryByRole('group', { name: /tr-dev-05/ })).not.toBeInTheDocument())
    await answer(/tr-test-02/, 'yes')
    await waitFor(() => expect(posts()).toHaveLength(2))
    expect(posts()[1].ifMatch).toBe('"v-triage-2"')
    expect(posts()[1].body.verified).toBe(true)
  })

  it('asks to reload when the set file changed (412) and keeps the item', async () => {
    serve((_path, init) =>
      init?.method === 'POST'
        ? Response.json({ detail: 'precondition failed' }, { status: 412 })
        : undefined,
    )
    render(<EvalSetsPage />)
    await answer(/tr-dev-05/, 'no')
    expect(await screen.findByRole('alert')).toHaveTextContent(/reload/i)
    expect(screen.getByRole('group', { name: /tr-dev-05/ })).toBeInTheDocument()
  })

  it('shows the backend detail when the sets are not available here', async () => {
    serve((path) =>
      path === '/api/eval/disagreements'
        ? Response.json({ detail: 'The eval sets are not available here.' }, { status: 503 })
        : undefined,
    )
    render(<EvalSetsPage />)
    expect(await screen.findByText(/not available here/i)).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: /dev-\d\d/ })).not.toBeInTheDocument()
  })

  // MKC-595.9: canvas B's two-column item. Save answer stays disabled until a label is picked,
  // the cross-check carries a "differs" tag, and the passage sits in a reading box.
  it('keeps Save answer disabled until a label is picked', async () => {
    serve()
    render(<EvalSetsPage />)
    const triage = await group(/tr-dev-05/)
    const save = triage.getByRole('button', { name: /save answer/i })
    expect(save).toBeDisabled()
    expect(triage.getByText('Pick a label first.')).toBeInTheDocument()
    await userEvent.setup().click(triage.getByRole('radio', { name: 'no' }))
    expect(triage.getByRole('radio', { name: 'no' })).toBeChecked()
    expect(save).toBeEnabled()
    expect(triage.queryByText('Pick a label first.')).not.toBeInTheDocument()
    expect(posts()).toHaveLength(0)
  })

  it('tags the cross-check as differing and shows the passage as data', async () => {
    serve()
    render(<EvalSetsPage />)
    const scope = await group(/sc-dev-05/)
    expect(scope.getByText('differs')).toBeInTheDocument()
    expect(scope.getByText(/Hofladen im Wohnhaus/)).toHaveClass('bg-read')
    expect(scope.getByText(/shown as data/i)).toBeInTheDocument()
    expect(scope.getByRole('radiogroup', { name: /verified label/i })).toBeInTheDocument()
  })

  it('says so when there is nothing to answer', async () => {
    serve(undefined, [])
    render(<EvalSetsPage />)
    expect(await screen.findByText(/no disagreements/i)).toBeInTheDocument()
  })
})
