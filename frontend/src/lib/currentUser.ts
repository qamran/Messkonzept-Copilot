import { createContext } from 'react'

// MKC-30.17: the signed-in user, so the review page says "verified by you" instead of a Clerk
// id. `RequireAdmin` provides it; without a provider (tests, other pages) it is null. Other
// people's names would need Clerk's backend API, which the frontend does not call.

export interface SignedInUser {
  id: string
  name: string | null
}

export const CurrentUser = createContext<SignedInUser | null>(null)

/** How the review page names a verifier: "you", else "another reviewer" (never the raw id). */
export function verifierName(id: string, me: SignedInUser | null): string {
  return me && me.id === id ? 'you' : 'another reviewer'
}
