import { useAuth } from '@clerk/react'
import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import { signInPath } from '@/lib/returnTarget'

/**
 * MKC-595: route guard for pages any signed-in user may open (catalogue, advisor).
 * A signed-out visitor goes to sign-in and comes back to the same page, instead of
 * seeing the API's raw 401. It only shapes the UI: the backend checks the token.
 */
export function RequireSignIn({ children }: { children: ReactNode }) {
  const { isLoaded, isSignedIn } = useAuth()
  const location = useLocation()

  if (!isLoaded) {
    return null
  }
  if (!isSignedIn) {
    return <Navigate to={signInPath(location.pathname + location.search + location.hash)} replace />
  }
  return <>{children}</>
}
