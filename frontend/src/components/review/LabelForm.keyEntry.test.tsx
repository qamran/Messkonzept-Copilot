import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import { LabelForm } from '@/components/review/LabelForm'
import { toForm } from '@/lib/messkonzept'

// MKC-488 item 1 (decision 207, development agent): with `keyEntry`, the form's "Show JSON"
// shows the label as it will be sent, with the entered key, not the form's empty key.

afterEach(cleanup)

const DOC = 'a'.repeat(64)

describe('LabelForm with an entered key', () => {
  it('shows the entered key in its JSON and no read-only source list', () => {
    const key = { operator: 'stromnetz-berlin', number: '3', document: DOC, page: '7' }
    render(<LabelForm value={toForm('a string')} onChange={() => {}} errors={{}} keyEntry={{ value: key, onChange: () => {} }} />)

    const json = JSON.parse(screen.getByTestId('label-json').textContent ?? '{}') as Record<string, unknown>
    expect(json).toMatchObject({ operator: 'stromnetz-berlin', number: '3', source: { document: DOC, page: 7 } })
    expect(screen.queryByTestId('label-source')).not.toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: /^source page$/i })).toHaveValue('7')
  })
})
