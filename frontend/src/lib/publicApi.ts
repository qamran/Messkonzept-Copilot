import type { Recommendation, SiteFacts } from '@/lib/advisor'
import type { Catalogue, Comparison } from '@/lib/catalogue'

// MKC-43 (feature 61, decisions 155 to 157): the public demo's reads, backend `mkc.api.public`.
// No sign-in: this module never asks Clerk for a token and sends no Authorization header, so
// it must not use `apiFetch`. It reads only paths under `/api/public/`.

const PUBLIC_PREFIX = '/api/public/'

// As in `apiFetch`: characters URL parsing rewrites or drops could move the request elsewhere.
// eslint-disable-next-line no-control-regex
const UNSAFE_PATH = /[\\\u0000-\u001f\u007f]/

/** One advisor example: a synthetic site and its deterministic recommendation (no model call). */
export interface DemoExample {
  id: string
  title: string
  facts: SiteFacts
  recommendation: Recommendation & { legal_reasons?: unknown }
}

function publicUrl(path: string): string {
  if (!path.startsWith(PUBLIC_PREFIX) || UNSAFE_PATH.test(path)) {
    throw new Error(`publicFetch reads only paths under ${PUBLIC_PREFIX}, got ${JSON.stringify(path)}`)
  }
  const raw = import.meta.env.VITE_API_URL ?? ''
  let base: URL
  try {
    base = new URL(raw)
  } catch {
    throw new Error(`VITE_API_URL must be an absolute URL, got "${raw}"`)
  }
  if (base.protocol !== 'http:' && base.protocol !== 'https:') {
    throw new Error(`VITE_API_URL must use http or https, got "${raw}"`)
  }
  const root = base.href.replace(/\/+$/, '')
  const url = new URL(root + path)
  // After parsing ("/api/public/../catalogue" is "/api/catalogue"), still public and same origin.
  if (url.origin !== base.origin || !url.href.startsWith(root + PUBLIC_PREFIX)) {
    throw new Error(`publicFetch refused a URL outside ${root}${PUBLIC_PREFIX}`)
  }
  return url.href
}

/** GET a public route. No token, no credentials, whoever is signed in. */
export async function publicFetch(path: string): Promise<Response> {
  return fetch(publicUrl(path), { credentials: 'omit' })
}

async function read<T>(path: string): Promise<T> {
  const response = await publicFetch(path)
  if (!response.ok) {
    throw new Error(
      response.status === 429
        ? 'Too many requests to the demo (status 429). Please try again in a minute.'
        : `The demo request failed with status ${response.status}`,
    )
  }
  return (await response.json()) as T
}

/** The approved records per operator. */
export function fetchPublicCatalogue(): Promise<Catalogue> {
  return read<Catalogue>('/api/public/catalogue')
}

/** The approved records side by side by LBS code. */
export function fetchPublicComparison(): Promise<Comparison> {
  return read<Comparison>('/api/public/comparison')
}

/** The advisor examples, computed by the backend from the approved catalogue. */
export async function fetchPublicExamples(): Promise<DemoExample[]> {
  return (await read<{ examples: DemoExample[] }>('/api/public/examples')).examples
}
