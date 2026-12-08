import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import { Toast } from './toast'
import { ToastContext, type ToastApi, type ToastOptions } from './toast-context'

interface ToastProviderProps {
  children: ReactNode
  /** How long a toast stays, in milliseconds. */
  duration?: number
}

/** MKC-595.2: holds the one toast on screen and gives `useToast` its `show` and `dismiss`. */
export function ToastProvider({ children, duration = 6000 }: ToastProviderProps) {
  const [current, setCurrent] = useState<(ToastOptions & { id: number }) | null>(null)

  const dismiss = useCallback(() => setCurrent(null), [])
  const show = useCallback((toast: ToastOptions) => setCurrent({ ...toast, id: Date.now() + Math.random() }), [])

  useEffect(() => {
    if (!current) return
    const timer = setTimeout(() => setCurrent(null), duration)
    return () => clearTimeout(timer)
  }, [current, duration])

  const api = useMemo<ToastApi>(() => ({ show, dismiss }), [show, dismiss])
  const action = current?.action

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="pointer-events-none fixed inset-x-4 bottom-4 z-50 flex justify-center sm:inset-x-auto sm:right-6 sm:bottom-6">
        {current && (
          <Toast
            key={current.id}
            className="pointer-events-auto"
            message={current.message}
            onDismiss={dismiss}
            action={
              action && {
                label: action.label,
                onClick: () => {
                  action.onClick()
                  dismiss()
                },
              }
            }
          />
        )}
      </div>
    </ToastContext.Provider>
  )
}
