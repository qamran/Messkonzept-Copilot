import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ComponentType } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ToastProvider } from '@/components/ui/toast-provider'
import { apiFetch } from '@/lib/api'

import { ASK_WHY_EDITABLE, ASK_WHY_FIXED, EXPLAIN_HISTORY, MODELS_VIEW } from './ModelsPage.fixtures'

// MKC-595.14 red tests (test agent), issue #609 criteria 1, 2, 3 and 5. Pinned interface:
// `ModelsPage` from `@/pages/ModelsPage` (no props) reads `GET /api/admin/models` through
// `apiFetch` and shows:
// - a level-1 heading "Models and prompts";
// - a table named "Roles", one row per role, its first cell the role id; the row shows the
//   provider, the model, the price per million tokens (input and output as given), the
//   version, the prompt ids and the last change (who and why). Per row the buttons
//   "Edit <role>", "History of <role>" and "Reset <role>";
// - "Edit <role>" opens a form named "Change <role>" with "Provider" (a select), "Model" and
//   "Reason" fields and a "Save" button. For a model with a price in `prices` the form shows
//   its input and output price per million tokens and a "Cost estimate"; for one without a
//   price, the fields "Input price" and "Output price". Save sends
//   `PUT /api/admin/models/roles/<role>` with `{provider, model, reason}` (plus `price`
//   {input, output, source} when entered) and nothing without a reason. A 422 shows its
//   `detail` in an alert and keeps the form open;
// - "History of <role>" reads `GET /api/admin/models/roles/<role>/history` and lists each
//   version id with its reason and who, newest first, in a list named "History of <role>";
// - "Reset <role>" opens a form named "Reset <role>" with "Reason" and a "Reset to default"
//   button that sends `POST /api/admin/models/roles/<role>/reset` with `{reason}`;
// - a region "Prompts", in it one region per prompt named by its id: the version and every
//   part's text in order, each part marked "Fixed" or "Editable". "Edit <prompt id>" opens a
//   form "Change <prompt id>" whose only text box for the prompt is "Editable part"
//   (prefilled); Save sends `PUT /api/admin/models/prompts/<id>` with `{text, reason}`;
// - regions "Eval judges" and "E6 candidates" (read-only) and "Spend" (the total so far
//   against the budget).

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

type Call = { path: string; method: string; body: unknown }
type Route = (path: string, init?: RequestInit) => Response | undefined

const pages = import.meta.glob('./ModelsPage.tsx')

async function page(): Promise<ComponentType> {
  const loader = pages['./ModelsPage.tsx']
  expect(loader, 'src/pages/ModelsPage.tsx exists').toBeDefined()
  const Page = ((await loader()) as Record<string, unknown>).ModelsPage as ComponentType
  expect(Page, '`ModelsPage` is exported').toBeDefined()
  return Page
}

function serve(route: Route = () => undefined): Call[] {
  const calls: Call[] = []
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET'
    calls.push({ path, method, body: init?.body ? JSON.parse(String(init.body)) : undefined })
    const answer = route(path, init)
    if (answer) return answer
    if (path === '/api/admin/models' && method === 'GET') return Response.json(MODELS_VIEW)
    if (path === '/api/admin/models/roles/explain/history') return Response.json(EXPLAIN_HISTORY)
    return Response.json({ detail: 'unexpected' }, { status: 500 })
  })
  return calls
}

// MKC-612: the page reads its tab (and the selected prompt) from the URL, so it renders in a
// router; the prompt and judge tests open their tab by URL.
async function show(route?: Route, url = '/admin/models'): Promise<Call[]> {
  const calls = serve(route)
  const Page = await page()
  render(
    <MemoryRouter initialEntries={[url]}>
      <ToastProvider>
        <Page />
      </ToastProvider>
    </MemoryRouter>,
  )
  await screen.findByRole('heading', { level: 1, name: 'Models and prompts' })
  return calls
}

async function roleRow(role: string): Promise<HTMLElement> {
  const table = await screen.findByRole('table', { name: 'Roles' })
  return within(table).getByRole('row', { name: new RegExp(`^${role}\\b`) })
}

const writes = (calls: Call[]) => calls.filter((c) => c.method !== 'GET')

afterEach(() => vi.resetAllMocks())

describe('ModelsPage: what an admin sees (MKC-595.14, criterion 1)', () => {
  it('lists every role with provider, model, price, version and prompts', async () => {
    await show()

    const row = await roleRow('explain')
    expect(row).toHaveTextContent('openrouter')
    expect(row).toHaveTextContent('google/gemini-3.8-flash')
    expect(row).toHaveTextContent('1.35')
    expect(row).toHaveTextContent('6.75')
    expect(row).toHaveTextContent('explain.db4')
    expect(row).toHaveTextContent('ask_why')
    expect(row).toHaveTextContent('try the stronger model')
    expect(row).toHaveTextContent('user_admin_1')
    for (const role of ['extract_vision', 'e7_judge']) {
      expect(await roleRow(role)).toBeInTheDocument()
    }
  })

  // MKC-612 (the user, 09.12.2026): a hint says what a role is, and each role says what it does.
  it('explains what a role is and what each role does', async () => {
    await show()

    const table = await screen.findByRole('table', { name: 'Roles' })
    expect(screen.getByText(/a role is one job in the app that calls a model/i)).toBeInTheDocument()
    expect(within(await roleRow('extract_vision')).getByText(/reads the operator's PDF pages/i)).toBeInTheDocument()
    expect(within(await roleRow('explain')).getByText(/answers "why\?"/i)).toBeInTheDocument()
    expect(within(await roleRow('e7_judge')).getByText(/judges the "why\?" answers/i)).toBeInTheDocument()
    expect(table).toBeInTheDocument()
  })

  it('shows a role it has no text for by its name alone', async () => {
    await show((path, init) =>
      path === '/api/admin/models' && (init?.method ?? 'GET') === 'GET'
        ? Response.json({ ...MODELS_VIEW, roles: [{ ...MODELS_VIEW.roles[0], role: 'new_role' }] })
        : undefined,
    )

    const row = await roleRow('new_role')
    expect(row).toHaveTextContent(/^new_role/)
  })

  it('shows each prompt in full with its fixed and editable parts marked', async () => {
    await show(undefined, '/admin/models?tab=prompts')

    const prompts = screen.getByRole('tabpanel')
    const askWhy = within(prompts).getByRole('region', { name: /ask_why/ })
    expect(askWhy).toHaveTextContent('ask_why.v1')
    expect(askWhy).toHaveTextContent(ASK_WHY_FIXED)
    expect(askWhy).toHaveTextContent(ASK_WHY_EDITABLE)
    expect(within(askWhy).getAllByText('Fixed').length).toBeGreaterThan(0)
    expect(within(askWhy).getAllByText('Editable').length).toBeGreaterThan(0)
    const text = askWhy.textContent ?? ''
    expect(text.indexOf(ASK_WHY_FIXED)).toBeLessThan(text.indexOf(ASK_WHY_EDITABLE))
  })

  it('shows the eval judges and the E6 candidates', async () => {
    await show(undefined, '/admin/models?tab=judges')

    const judges = screen.getByRole('region', { name: 'Eval judges' })
    expect(judges).toHaveTextContent('e7_judge')
    expect(judges).toHaveTextContent('anthropic/claude-haiku-5.5')
    expect(judges).toHaveTextContent('explain')
    const candidates = screen.getByRole('region', { name: 'E6 candidates' })
    expect(candidates).toHaveTextContent('meta-llama/llama-4-maverick')
    expect(within(candidates).queryByRole('button')).not.toBeInTheDocument()
  })

  it('shows the spend so far against the budget (criterion 5)', async () => {
    await show()

    const spend = screen.getByRole('region', { name: 'Spend' })
    expect(spend).toHaveTextContent('2.15')
    expect(spend).toHaveTextContent(/30(\.00?)?/)
  })

  // MKC-612 (the user, 09.12.2026, spend idea 2): the bar is split into runs and evals with a
  // legend, a budget mark and the share of the budget used, said in words.
  it('splits the spend into runs and evals and says the share of the budget used', async () => {
    await show()

    const spend = screen.getByRole('region', { name: 'Spend' })
    expect(spend).toHaveTextContent(/runs\s*1\.75/)
    expect(spend).toHaveTextContent(/evals\s*0\.40/)
    expect(spend).toHaveTextContent(/budget\s*30\.00/)
    expect(spend).toHaveTextContent('7 %')
    expect(spend).not.toHaveTextContent(/over/i)
  })

  it('says how far over the budget the spend is', async () => {
    await show((path, init) =>
      path === '/api/admin/models' && (init?.method ?? 'GET') === 'GET'
        ? Response.json({
            ...MODELS_VIEW,
            spend: { runs_eur: '43.83', evals_eur: '1.19', total_eur: '45.02', budget_eur: 30.0 },
          })
        : undefined,
    )

    const spend = screen.getByRole('region', { name: 'Spend' })
    expect(spend).toHaveTextContent('150 %')
    expect(spend).toHaveTextContent(/15\.02 over/)
  })
})

// MKC-612 (the user, 09.12.2026): a form opened below the long table was easy to miss. Edit,
// History and Reset open in a row right under the role they act on, and the first field (or the
// panel) takes the focus.
describe('ModelsPage: a role form opens under its row', () => {
  it.each([
    ['Edit extract_vision', 'form', 'Change extract_vision'],
    ['History of extract_vision', 'region', 'History of extract_vision'],
    ['Reset extract_vision', 'form', 'Reset extract_vision'],
  ] as const)('%s opens right under the extract_vision row', async (button, role, name) => {
    await show()
    const user = userEvent.setup()

    const row = await roleRow('extract_vision')
    await user.click(within(row).getByRole('button', { name: button }))

    const opened = await screen.findByRole(role, { name })
    expect(row.nextElementSibling?.contains(opened), 'in the row after extract_vision').toBe(true)
    expect(opened.contains(document.activeElement), 'the focus is inside it').toBe(true)
  })

  it('marks the row being changed', async () => {
    await show()
    const user = userEvent.setup()

    const row = await roleRow('explain')
    await user.click(within(row).getByRole('button', { name: 'Edit explain' }))
    expect(row).toHaveAttribute('aria-current', 'true')
    expect(await roleRow('extract_vision')).not.toHaveAttribute('aria-current')
  })
})

describe('ModelsPage: changing a role (criterion 2)', () => {
  it('saves a new model with a reason and shows its price and a cost estimate first', async () => {
    const calls = await show((path, init) =>
      init?.method === 'PUT' && path === '/api/admin/models/roles/explain'
        ? Response.json({ ...MODELS_VIEW.roles[1], model: 'google/gemini-3.5-flash-lite', version: 'explain.db9' })
        : undefined,
    )
    const user = userEvent.setup()

    await user.click(within(await roleRow('explain')).getByRole('button', { name: 'Edit explain' }))
    const form = screen.getByRole('form', { name: 'Change explain' })
    const model = within(form).getByLabelText('Model')
    await user.clear(model)
    await user.type(model, 'google/gemini-3.5-flash-lite')
    expect(form).toHaveTextContent('0.54')
    expect(form).toHaveTextContent('4.5')
    expect(form).toHaveTextContent(/cost estimate/i)
    await user.type(within(form).getByLabelText('Reason'), 'cheaper for the evals')
    await user.click(within(form).getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    expect(writes(calls)[0]).toEqual({
      path: '/api/admin/models/roles/explain',
      method: 'PUT',
      body: { provider: 'openrouter', model: 'google/gemini-3.5-flash-lite', reason: 'cheaper for the evals' },
    })
  })

  it('asks for the price of a model without one and sends it with the change', async () => {
    const calls = await show((path, init) =>
      init?.method === 'PUT' && path === '/api/admin/models/roles/explain'
        ? Response.json({ ...MODELS_VIEW.roles[1], model: 'mistralai/mistral-small-9', version: 'explain.db9' })
        : undefined,
    )
    const user = userEvent.setup()

    await user.click(within(await roleRow('explain')).getByRole('button', { name: 'Edit explain' }))
    const form = screen.getByRole('form', { name: 'Change explain' })
    await user.clear(within(form).getByLabelText('Model'))
    await user.type(within(form).getByLabelText('Model'), 'mistralai/mistral-small-9')
    await user.type(within(form).getByLabelText('Input price'), '0.2')
    await user.type(within(form).getByLabelText('Output price'), '0.8')
    await user.type(within(form).getByLabelText('Reason'), 'try it')
    await user.click(within(form).getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    const body = writes(calls)[0].body as { model: string; price: { input: number; output: number } }
    expect(body.model).toBe('mistralai/mistral-small-9')
    expect(Number(body.price.input)).toBe(0.2)
    expect(Number(body.price.output)).toBe(0.8)
  })

  it('sends nothing without a reason', async () => {
    const calls = await show()
    const user = userEvent.setup()

    await user.click(within(await roleRow('explain')).getByRole('button', { name: 'Edit explain' }))
    const form = screen.getByRole('form', { name: 'Change explain' })
    await user.clear(within(form).getByLabelText('Model'))
    await user.type(within(form).getByLabelText('Model'), 'google/gemini-3.5-flash-lite')
    await user.click(within(form).getByRole('button', { name: 'Save' }))

    expect(writes(calls)).toEqual([])
    expect(screen.getByRole('form', { name: 'Change explain' })).toBeInTheDocument()
  })

  it('shows the reason of a refused change (422) and keeps the form (criterion 3)', async () => {
    const detail = 'e7_judge judges explain: anthropic is the same model family'
    await show((path, init) =>
      init?.method === 'PUT' && path === '/api/admin/models/roles/explain'
        ? Response.json({ detail }, { status: 422 })
        : undefined,
    )
    const user = userEvent.setup()

    await user.click(within(await roleRow('explain')).getByRole('button', { name: 'Edit explain' }))
    const form = screen.getByRole('form', { name: 'Change explain' })
    await user.clear(within(form).getByLabelText('Model'))
    await user.type(within(form).getByLabelText('Model'), 'anthropic/claude-haiku-5.5')
    await user.type(within(form).getByLabelText('Reason'), 'same family')
    await user.click(within(form).getByRole('button', { name: 'Save' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(detail)
    expect(screen.getByRole('form', { name: 'Change explain' })).toBeInTheDocument()
  })

  it('lists the history of a role, newest first, with who and why', async () => {
    await show()
    const user = userEvent.setup()

    await user.click(within(await roleRow('explain')).getByRole('button', { name: 'History of explain' }))

    const history = await screen.findByRole('list', { name: 'History of explain' })
    const items = within(history).getAllByRole('listitem')
    expect(items).toHaveLength(2)
    expect(items[0]).toHaveTextContent('explain.db4')
    expect(items[0]).toHaveTextContent('try the stronger model')
    expect(items[0]).toHaveTextContent('user_admin_1')
    expect(items[1]).toHaveTextContent('explain.db2')
    expect(items[1]).toHaveTextContent('first try')
    expect(vi.mocked(apiFetch).mock.calls.map(([p]) => p)).toContain('/api/admin/models/roles/explain/history')
  })

  it('resets a role to its file default with a reason', async () => {
    const calls = await show((path, init) =>
      init?.method === 'POST' && path === '/api/admin/models/roles/explain/reset'
        ? Response.json({ ...MODELS_VIEW.roles[1], version: 'explain.default' })
        : undefined,
    )
    const user = userEvent.setup()

    await user.click(within(await roleRow('explain')).getByRole('button', { name: 'Reset explain' }))
    const form = screen.getByRole('form', { name: 'Reset explain' })
    await user.type(within(form).getByLabelText('Reason'), 'back to the file')
    await user.click(within(form).getByRole('button', { name: 'Reset to default' }))

    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    expect(writes(calls)[0]).toEqual({
      path: '/api/admin/models/roles/explain/reset',
      method: 'POST',
      body: { reason: 'back to the file' },
    })
  })
})

describe('ModelsPage: changing a prompt (criteria 2 and 3)', () => {
  it('edits only the editable part, with a reason', async () => {
    const calls = await show((path, init) =>
      init?.method === 'PUT' && path === '/api/admin/models/prompts/ask_why'
        ? Response.json({ ...MODELS_VIEW.prompts[0], version: 'ask_why.db3' })
        : undefined,
      '/admin/models?tab=prompts',
    )
    const user = userEvent.setup()

    const askWhy = within(screen.getByRole('tabpanel')).getByRole('region', { name: /ask_why/ })
    await user.click(within(askWhy).getByRole('button', { name: 'Edit ask_why' }))
    const form = screen.getByRole('form', { name: 'Change ask_why' })
    const boxes = within(form).getAllByRole('textbox')
    expect(boxes.some((b) => (b as HTMLTextAreaElement).value.includes(ASK_WHY_FIXED))).toBe(false)
    const editable = within(form).getByLabelText('Editable part')
    expect(editable).toHaveValue(ASK_WHY_EDITABLE)
    await user.clear(editable)
    await user.type(editable, 'Answer in one sentence.')
    await user.type(within(form).getByLabelText('Reason'), 'shorter answers')
    await user.click(within(form).getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    expect(writes(calls)[0]).toEqual({
      path: '/api/admin/models/prompts/ask_why',
      method: 'PUT',
      body: { text: 'Answer in one sentence.', reason: 'shorter answers' },
    })
  })
})
