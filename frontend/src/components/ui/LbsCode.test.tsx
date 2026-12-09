import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import { LbsCode } from './lbs-code'

const CODE = '9991000000044'

afterEach(() => {
  cleanup()
})

describe('LbsCode (MKC-595.2)', () => {
  it('shows a stated code as plain digits with a solid "stated" tag', () => {
    const { container } = render(<LbsCode code={CODE} provenance="stated" />)

    const code = screen.getByText(CODE)
    expect(code.textContent).toBe(CODE)
    expect(screen.getByText('stated')).toBeInTheDocument()
    expect(screen.queryByText('inferred')).not.toBeInTheDocument()
    expect(container.textContent).not.toContain('[')
    const root = container.firstElementChild as HTMLElement
    expect(root).toHaveAttribute('data-provenance', 'stated')
    // Dashed marks belong to "inferred" only.
    expect(container.innerHTML).not.toContain('dashed')
  })

  it('shows an inferred code in brackets with a dashed underline and a dashed "inferred" tag', () => {
    const { container } = render(<LbsCode code={CODE} provenance="inferred" />)

    expect(container.textContent).toContain(`[${CODE}]`)
    expect(screen.getByText('inferred')).toBeInTheDocument()
    expect(screen.queryByText('stated')).not.toBeInTheDocument()
    const root = container.firstElementChild as HTMLElement
    expect(root).toHaveAttribute('data-provenance', 'inferred')
    expect(screen.getByText(CODE).className).toContain('decoration-dashed')
    expect(screen.getByText('inferred').className).toContain('border-dashed')
  })

  it('never uses the amber signal colour for an inferred code', () => {
    const { container } = render(<LbsCode code={CODE} provenance="inferred" />)

    expect(container.innerHTML).not.toMatch(/signal|wash|primary/)
  })

  it('hides the brackets from screen readers, which read the code and its tag', () => {
    const { container } = render(<LbsCode code={CODE} provenance="inferred" />)

    const brackets = [...container.querySelectorAll('span')].filter((s) => s.textContent === '[' || s.textContent === ']')
    expect(brackets).toHaveLength(2)
    brackets.forEach((b) => expect(b).toHaveAttribute('aria-hidden', 'true'))
  })
})
