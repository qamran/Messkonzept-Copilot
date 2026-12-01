import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { LabelRefused } from '@/lib/messkonzept'

import { BlindPanel } from './BlindPanel'

// MKC-30.9: each blind card opens with the API's template (facts the harness knows, `TODO:`
// placeholders for the rest); a saved label wins; a placeholder is never sent.
// MKC-30.10: the label is a form (fields, dropdowns, checkboxes), not a JSON box.

const loadBlind = vi.fn()
const saveBlindLabel = vi.fn()
vi.mock('@/lib/review', () => ({
  loadBlind: () => loadBlind(),
  saveBlindLabel: (key: string, label: unknown) => saveBlindLabel(key, label),
  loadImage: async () => null,
}))

const DOC = 'ab12cd34ef56'.padEnd(64, '0')
const KEY = 'stromnetz-berlin:3'

const TEMPLATE = {
  operator: 'stromnetz-berlin',
  number: '3',
  title: 'TODO: the title as printed',
  applications: [],
  meters: [{ label: 'TODO: Z1', purpose: 'Bezug', directions: ['Bezug'], upstream: null, types: [] }],
  components: [],
  formulas: [],
  lbs: [],
  footnotes: [],
  source: { document: DOC, page: 3 },
}

const LABEL = {
  ...TEMPLATE,
  title: 'Überschusseinspeisung',
  meters: [{ label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] }],
}

function item(key: string, extra: object) {
  return { key, split: 'dev', label: null, template: null, ...extra }
}

async function open(extra: object, key = KEY) {
  loadBlind.mockResolvedValue([item(key, extra)])
  const view = render(<BlindPanel />)
  await screen.findByText(key)
  return view
}

const field = (name: string | RegExp) => screen.getByLabelText(name) as HTMLInputElement
const save = () => userEvent.click(screen.getByRole('button', { name: /save label/i }))

beforeEach(() => {
  saveBlindLabel.mockResolvedValue(undefined)
})

afterEach(() => {
  cleanup()
  loadBlind.mockReset()
  saveBlindLabel.mockReset()
})

describe('BlindPanel label form (MKC-30.9, MKC-30.10)', () => {
  it('opens an unlabelled key as a form from its template', async () => {
    await open({ template: TEMPLATE })
    expect(screen.queryByLabelText(/label \(json\)/i)).not.toBeInTheDocument()
    const header = screen.getByTestId('label-source')
    expect(header).toHaveTextContent('stromnetz-berlin')
    expect(header).toHaveTextContent('3')
    expect(header).toHaveTextContent('ab12cd34ef56')
    expect(header).toHaveTextContent(/page 3/i)
    expect(field(/^title$/i).value).toBe('')
    expect(field(/^title$/i)).toHaveAttribute('placeholder', 'the title as printed')
    expect(field(/meter 1 label/i).value).toBe('')
    expect(field(/meter 1 label/i)).toHaveAttribute('placeholder', 'Z1')
    expect((screen.getByLabelText(/meter 1 purpose/i) as HTMLSelectElement).value).toBe('Bezug')
  })

  it('sends the label entered with clicks and picks, codes as 13 digits', async () => {
    const user = userEvent.setup()
    await open({ template: TEMPLATE })
    await user.type(field(/^title$/i), 'Überschusseinspeisung')
    await user.click(screen.getByRole('button', { name: /add application/i }))
    await user.type(field(/application 1/i), 'PV-Anlagen')
    await user.click(screen.getByRole('button', { name: /add application/i }))
    await user.type(field(/application 2/i), 'KWK-Anlagen')
    await user.type(field(/meter 1 label/i), 'Z1')
    await user.selectOptions(screen.getByLabelText(/meter 1 purpose/i), 'Zweirichtung')
    await user.click(screen.getByRole('checkbox', { name: /meter 1 einspeisung/i }))
    await user.click(screen.getByRole('button', { name: /add meter/i }))
    await user.type(field(/meter 2 label/i), 'Z2')
    await user.selectOptions(screen.getByLabelText(/meter 2 purpose/i), 'Erzeugung')
    await user.click(screen.getByRole('checkbox', { name: /meter 2 einspeisung/i }))
    await user.selectOptions(screen.getByLabelText(/meter 2 upstream/i), 'Z1')
    await user.click(screen.getByRole('button', { name: /add component/i }))
    const kind = screen.getByLabelText(/component 1 kind/i)
    expect(within(kind).getByRole('option', { name: /generator/i })).toBeInTheDocument()
    await user.selectOptions(kind, 'G')
    await user.selectOptions(screen.getByLabelText(/component 1 attached to/i), 'Z2')
    await user.click(screen.getByRole('button', { name: /add lbs code/i }))
    await user.type(field(/lbs 1 code/i), '9992 00000 003 4')
    await user.selectOptions(screen.getByLabelText(/lbs 1 provenance/i), 'stated')
    await user.type(field(/lbs 1 rationale/i), 'printed in the bullet')
    await save()

    expect(saveBlindLabel).toHaveBeenCalledTimes(1)
    expect(saveBlindLabel).toHaveBeenCalledWith(KEY, {
      operator: 'stromnetz-berlin',
      number: '3',
      title: 'Überschusseinspeisung',
      applications: ['PV-Anlagen', 'KWK-Anlagen'],
      meters: [
        { label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] },
        { label: 'Z2', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
      ],
      components: [{ kind: 'G', attached_to: 'Z2' }],
      formulas: [],
      lbs: [{ code: '9992000000034', condition: null, provenance: 'stated', rationale: 'printed in the bullet' }],
      footnotes: [],
      source: { document: DOC, page: 3 },
    })
    expect(await screen.findByText(/saved as gold/i)).toBeInTheDocument()
  })

  it('shows a problem next to its field and sends nothing', async () => {
    const user = userEvent.setup()
    await open({ label: LABEL })
    await user.click(screen.getByRole('button', { name: /add lbs code/i }))
    await user.type(field(/lbs 1 code/i), '9992 00000 003')
    await save()
    expect(saveBlindLabel).not.toHaveBeenCalled()
    expect(field(/lbs 1 code/i)).toHaveAccessibleDescription(/13 digits/)
    expect(field(/lbs 1 code/i)).toHaveAttribute('aria-invalid', 'true')
  })

  it('refuses to send an untouched template', async () => {
    await open({ template: TEMPLATE })
    await save()
    expect(saveBlindLabel).not.toHaveBeenCalled()
    expect(field(/^title$/i)).toHaveAccessibleDescription(/required|fill/i)
  })

  it('loads a saved label into the form, not the template', async () => {
    await open({ template: TEMPLATE, label: LABEL })
    expect(field(/^title$/i).value).toBe('Überschusseinspeisung')
    expect(field(/meter 1 label/i).value).toBe('Z1')
    expect((screen.getByRole('checkbox', { name: /meter 1 einspeisung/i }) as HTMLInputElement).checked).toBe(true)
  })

  it('keeps unsaved edits on a re-render', async () => {
    const { rerender } = await open({ template: TEMPLATE })
    await userEvent.type(field(/^title$/i), 'Konzept 3')
    rerender(<BlindPanel />)
    expect(field(/^title$/i).value).toBe('Konzept 3')
  })

  it("shows the server's 422 at its field", async () => {
    saveBlindLabel.mockRejectedValue(
      new LabelRefused(422, [{ loc: ['body', 'label', 'title'], msg: 'refused by the server' }]),
    )
    await open({ label: LABEL })
    await save()
    expect(saveBlindLabel).toHaveBeenCalledTimes(1)
    expect(await screen.findByText('refused by the server')).toBeInTheDocument()
    expect(field(/^title$/i)).toHaveAccessibleDescription('refused by the server')
  })

  it('shows what will be saved as JSON, read only', async () => {
    await open({ label: LABEL })
    await userEvent.click(screen.getByText(/show json/i))
    expect(screen.getByTestId('label-json')).toHaveTextContent('"title": "Überschusseinspeisung"')
  })

  it('says so when the template has no source', async () => {
    const withoutSource: Partial<typeof TEMPLATE> = { ...TEMPLATE }
    delete withoutSource.source
    await open({ template: withoutSource }, 'sachsennetze:2-1')
    expect(screen.getByText(/no source document/i)).toBeInTheDocument()
  })
})
