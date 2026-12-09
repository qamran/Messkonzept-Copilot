import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { signInPath } from '@/lib/returnTarget'

import { StateBlock } from './state-block'

afterEach(() => {
  cleanup()
})

describe('StateBlock (MKC-595.2)', () => {
  it('loading: shows skeleton rows and names what is loading', () => {
    const { container } = render(<StateBlock state="loading" what="catalogue" />)

    expect(screen.getByRole('status')).toHaveTextContent('Loading the catalogue…')
    expect(container.querySelectorAll('[data-skeleton-row]').length).toBeGreaterThanOrEqual(2)
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('empty: shows the message and an optional action', async () => {
    const onAction = vi.fn()
    const { rerender } = render(<StateBlock state="empty" message="No records yet." />)

    expect(screen.getByText('No records yet.')).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()

    rerender(
      <StateBlock state="empty" message="No records yet." action={{ label: 'Start a run', onClick: onAction }} />,
    )
    await userEvent.click(screen.getByRole('button', { name: 'Start a run' }))
    expect(onAction).toHaveBeenCalledTimes(1)
  })

  it('error: says what failed and Retry calls back', async () => {
    const onRetry = vi.fn()
    render(<StateBlock state="error" what="catalogue" message="Server error 500" onRetry={onRetry} />)

    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('Could not load the catalogue.')
    expect(alert).toHaveTextContent('Server error 500')
    expect(screen.queryByRole('button', { name: 'Sign in again' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(onRetry).toHaveBeenCalledTimes(1)
  })

  it('error with status 401: offers Sign in again next to Retry', async () => {
    const onRetry = vi.fn()
    const onSignIn = vi.fn()
    render(<StateBlock state="error" what="runs" status={401} onRetry={onRetry} onSignIn={onSignIn} />)

    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Sign in again' }))
    expect(onSignIn).toHaveBeenCalledTimes(1)
    expect(onRetry).not.toHaveBeenCalled()
  })

  it('error with status 401 and no onSignIn: links to sign-in with this page as the return target', () => {
    window.history.pushState({}, '', '/runs?operator=x')
    render(<StateBlock state="error" what="runs" status={401} onRetry={() => {}} />)

    const link = screen.getByRole('link', { name: 'Sign in again' })
    expect(link).toHaveAttribute('href', signInPath('/runs?operator=x'))
    expect(link.getAttribute('href')).toContain('redirect_url=')
    window.history.pushState({}, '', '/')
  })

  it('error with another status: no Sign in again', () => {
    render(<StateBlock state="error" what="runs" status={403} onRetry={() => {}} onSignIn={() => {}} />)

    expect(screen.queryByRole('button', { name: 'Sign in again' })).not.toBeInTheDocument()
  })
})
