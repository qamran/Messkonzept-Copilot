import { createContext, type ReactNode } from 'react'

import type { ToastAction } from './toast'

export interface ToastOptions {
  message: ReactNode
  action?: ToastAction
}

export interface ToastApi {
  /** Shows a toast; a newer one replaces the one on screen. */
  show: (toast: ToastOptions) => void
  dismiss: () => void
}

export const ToastContext = createContext<ToastApi | null>(null)
