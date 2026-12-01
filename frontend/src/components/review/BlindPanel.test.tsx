import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { BlindPanel } from './BlindPanel'

// MKC-30.9: each blind card's label box opens with the API's template (facts the harness knows,
// `TODO:` placeholders for the rest); a saved label wins; a placeholder is never sent.

const loadBlind = vi.fn()
const saveBlindLabel = vi.fn()
vi.mock('@/lib/review', () => ({
  loadBlind: () => loadBlind(),
  saveBlindLabel: (key: string, label: unknown) => saveBlindLabel(key, label),
  loadImage: async () => null,
}))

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
  source: { document: 'a'.repeat(64), page: 3 },
}
const LABEL = { ...TEMPLATE, title: 'Konzept 3', meters: [{ ...TEMPLATE.meters[0], label: 'Z1' }] }

function item(key: string, extra: object) {
  return { key, split: 'dev', label: null, template: null, ...extra }
}

beforeEach(() => {
  saveBlindLabel.mockResolvedValue(undefined)
})

afterEach(() => {
  cleanup()
  loadBlind.mockReset()
  saveBlindLabel.mockReset()
})

function box(): HTMLTextAreaElement {
  return screen.getByLabelText(/label \(json\)/i) as HTMLTextAreaElement
}

describe('BlindPanel (MKC-30.9)', () => {
  it('opens an unlabelled key with its template', async () => {
    loadBlind.mockResolvedValue([item('stromnetz-berlin:3', { template: TEMPLATE })])
    render(<BlindPanel />)
    await screen.findByText('stromnetz-berlin:3')
    expect(JSON.parse(box().value)).toEqual(TEMPLATE)
  })

  it('shows a saved label, not the template', async () => {
    loadBlind.mockResolvedValue([item('stromnetz-berlin:3', { template: TEMPLATE, label: LABEL })])
    render(<BlindPanel />)
    await screen.findByText('stromnetz-berlin:3')
    expect(JSON.parse(box().value)).toEqual(LABEL)
  })

  it('keeps unsaved edits on a re-render', async () => {
    loadBlind.mockResolvedValue([item('stromnetz-berlin:3', { template: TEMPLATE })])
    const { rerender } = render(<BlindPanel />)
    await screen.findByText('stromnetz-berlin:3')
    await userEvent.type(box(), ' ')
    const edited = box().value
    rerender(<BlindPanel />)
    expect(box().value).toBe(edited)
  })

  it('refuses to send a label that still holds a placeholder', async () => {
    loadBlind.mockResolvedValue([item('stromnetz-berlin:3', { template: TEMPLATE })])
    render(<BlindPanel />)
    await screen.findByText('stromnetz-berlin:3')
    await userEvent.click(screen.getByRole('button', { name: /save label/i }))
    expect(saveBlindLabel).not.toHaveBeenCalled()
    expect(screen.getByText(/replace every TODO: placeholder/i)).toBeInTheDocument()
  })

  it('says so when the template has no source', async () => {
    const withoutSource: Partial<typeof TEMPLATE> = { ...TEMPLATE }
    delete withoutSource.source
    loadBlind.mockResolvedValue([item('sachsennetze:2-1', { template: withoutSource })])
    render(<BlindPanel />)
    await screen.findByText('sachsennetze:2-1')
    expect(JSON.parse(box().value)).toEqual(withoutSource)
    expect(screen.getByText(/no source document/i)).toBeInTheDocument()
  })
})
