import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { Toast } from './toast'
import { ToastProvider } from './toast-provider'
import { useToast } from './use-toast'

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('Toast (MKC-595.2)', () => {
  it('is a polite live status with its message', () => {
    render(<Toast message="Record approved." />)

    const status = screen.getByRole('status')
    expect(status).toHaveTextContent('Record approved.')
    expect(status).toHaveAttribute('aria-live', 'polite')
    expect(screen.queryByRole('button', { name: 'Undo' })).not.toBeInTheDocument()
  })

  it('shows the action button and calls it back', async () => {
    const onUndo = vi.fn()
    render(<Toast message="Record approved." action={{ label: 'Undo', onClick: onUndo }} />)

    await userEvent.click(screen.getByRole('button', { name: 'Undo' }))

    expect(onUndo).toHaveBeenCalledTimes(1)
  })

  it('closes from its dismiss button', async () => {
    const onDismiss = vi.fn()
    render(<Toast message="Saved." onDismiss={onDismiss} />)

    await userEvent.click(screen.getByRole('button', { name: 'Dismiss' }))

    expect(onDismiss).toHaveBeenCalledTimes(1)
  })
})

function Trigger({ withAction }: { withAction?: () => void }) {
  const { show } = useToast()
  return (
    <button
      type="button"
      onClick={() =>
        show({ message: 'Run started.', action: withAction ? { label: 'Open run', onClick: withAction } : undefined })
      }
    >
      Start
    </button>
  )
}

describe('useToast (MKC-595.2)', () => {
  it('shows a toast with its action, and the action closes it', async () => {
    const onOpen = vi.fn()
    render(
      <ToastProvider>
        <Trigger withAction={onOpen} />
      </ToastProvider>,
    )
    expect(screen.queryByText('Run started.')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Start' }))
    expect(screen.getByText('Run started.')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Open run' }))
    expect(onOpen).toHaveBeenCalledTimes(1)
    expect(screen.queryByText('Run started.')).not.toBeInTheDocument()
  })

  it('hides the toast after its timeout', () => {
    vi.useFakeTimers()
    render(
      <ToastProvider duration={3000}>
        <Trigger />
      </ToastProvider>,
    )

    act(() => {
      screen.getByRole('button', { name: 'Start' }).click()
    })
    expect(screen.getByText('Run started.')).toBeInTheDocument()

    act(() => {
      vi.advanceTimersByTime(3000)
    })
    expect(screen.queryByText('Run started.')).not.toBeInTheDocument()
  })

  it('throws a clear error outside a ToastProvider', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    expect(() => render(<Trigger />)).toThrow('useToast must be used inside a ToastProvider')
    vi.restoreAllMocks()
  })
})
