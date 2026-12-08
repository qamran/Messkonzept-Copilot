import { useContext } from 'react'

import { ToastContext, type ToastApi } from './toast-context'

/** MKC-595.2: shows toasts from inside a `ToastProvider`. */
export function useToast(): ToastApi {
  const api = useContext(ToastContext)
  if (!api) throw new Error('useToast must be used inside a ToastProvider')
  return api
}
