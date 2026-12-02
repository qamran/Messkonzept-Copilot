import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import * as advisor from './advisor'
import type { SiteFacts } from './advisor'

// MKC-38: `recommend(facts)` posts the confirmed facts (a bare SiteFacts, as for the
// questions) to /api/advisor/recommend and returns the backend's `Recommendation`.
//
// Pinned types in `@/lib/advisor` (backend `mkc.advisor.explain`):
//   LbsMark { code: string; provenance: 'stated' | 'inferred' }
//   RecommendedConcept { concept_id: number; record_key: string; number: string; title: string; lbs: LbsMark[] }
//   RecordCitation { record_key: string; concept_id: number; number: string; document: string; page: number }
//   OpenQuestion { kind: 'ambiguous' | 'pending_review' | 'unknown_fact' | 'no_match' | 'out_of_scope';
//                  text: string; record_keys: string[]; field: FactKey | null }
//   Recommendation { operator_id: string; status: 'match' | 'ambiguous' | 'none';
//                    concepts: RecommendedConcept[]; explanation: string;
//                    citations: RecordCitation[]; questions: OpenQuestion[] }
//
// The function is read through the module namespace, so a missing export fails each test
// with an assertion, not the whole file.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const FACTS: SiteFacts = {
  operator_id: 'musterstadt-netz',
  pv: { kwp: 9.5, feed_in: 'surplus', generation_metered: true },
  battery: null,
  sve: [],
  extra_households: 0,
  unknown: [],
  out_of_scope: [],
}

const RECOMMENDATION = {
  operator_id: 'musterstadt-netz',
  status: 'match',
  concepts: [
    {
      concept_id: 103,
      record_key: 'musterstadt-netz:3',
      number: '3',
      title: 'PV Überschuss mit Erzeugungszähler',
      lbs: [{ code: '9992000000133', provenance: 'inferred' }],
    },
  ],
  explanation: 'Concept 3 fits; its LBS code 9992000000133 is inferred.',
  citations: [
    { record_key: 'musterstadt-netz:3', concept_id: 103, number: '3', document: 'e'.repeat(64), page: 5 },
  ],
  questions: [],
}

type Recommend = (facts: SiteFacts) => Promise<unknown>

function recommendFn(): Recommend {
  const fn = (advisor as Record<string, unknown>).recommend
  expect(typeof fn, '`recommend` is exported from @/lib/advisor').toBe('function')
  return fn as Recommend
}

describe('recommend (MKC-38)', () => {
  it('posts the confirmed facts to /api/advisor/recommend as JSON', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json(RECOMMENDATION))

    const result = await recommendFn()(FACTS)

    const [path, init] = vi.mocked(apiFetch).mock.calls[0]
    expect(path).toBe('/api/advisor/recommend')
    expect(init?.method).toBe('POST')
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json')
    expect(JSON.parse(String(init?.body))).toEqual(FACTS)
    expect(result).toEqual(RECOMMENDATION)
  })

  it('throws with the backend status', async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response('', { status: 503 }))

    await expect(recommendFn()(FACTS)).rejects.toThrow(/503/)
  })
})
