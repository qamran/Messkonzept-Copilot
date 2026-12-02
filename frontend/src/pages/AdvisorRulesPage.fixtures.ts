import { screen } from '@testing-library/react'
import { expect, vi } from 'vitest'

import { apiFetch } from '@/lib/api'
import type { RuleRow } from '@/lib/advisorRules'

// MKC-307 test fixtures, shared by the `AdvisorRulesPage.*.test.tsx` files of MKC-307.
// Callers mock `@/lib/api` themselves (`vi.mock` is hoisted per test file).

export const LBS = [
  { code: '9992000000026', bezeichnung: 'Verbrauch mit einer Messlokation (Standard)' },
  { code: '9992000000042', bezeichnung: 'Erzeugung ohne getrennt gemessene Erzeugung' },
  { code: '9992000000133', bezeichnung: 'Erzeugung mit getrennt gemessener Erzeugung' },
  { code: '9992000000158', bezeichnung: 'Verbrauch und Erzeugung mit Speicher' },
]

const EMPTY_WHEN: RuleRow['when'] = {
  pv: null,
  feed_in: null,
  generation_metered: null,
  battery: null,
  battery_inverter: null,
  sve: null,
  sve_modul14a: null,
  extra_households: null,
}

function pending(n: number, over: Partial<RuleRow>): RuleRow {
  return {
    id: `rule-${n}`,
    title: `Rule ${n}`,
    when: EMPTY_WHEN,
    lbs: ['9992000000042'],
    concept: { meter_purposes: [], no_meter_purposes: [], components: [], no_components: [] },
    status: 'needs_review',
    provenance: {
      sources: [`musterstadt-netz:${n}`],
      drafted_by: 'openrouter:a/cheap',
      checked_by: 'anthropic:c-haiku',
      citation: { document: 'd'.repeat(64), page: n + 5, quote: `Zitat ${n}.` },
    },
    verified_by: null,
    verified_at: null,
    edited: false,
    review_reason: `reason ${n}`,
    ...over,
  }
}

/** The first rule to review: battery on its own inverter, full feed-in. */
export const FIRST = pending(1, {
  id: 'pv-speicher-getrennt',
  title: 'PV with a battery on its own inverter',
  when: { ...EMPTY_WHEN, feed_in: 'full', battery_inverter: 'separate' },
  lbs: ['9992000000042'],
  concept: { meter_purposes: ['Zweirichtung'], no_meter_purposes: [], components: ['G'], no_components: [] },
  provenance: {
    sources: ['musterstadt-netz:4'],
    drafted_by: 'openrouter:a/cheap',
    checked_by: 'anthropic:c-haiku',
    citation: { document: 'd'.repeat(64), page: 6, quote: 'Der Speicher hat einen eigenen Wechselrichter.' },
  },
  review_reason: 'The checker found no mention of full feed-in on page 6.',
})

export const SECOND = pending(2, {
  id: 'waermepumpe-modul2',
  title: 'Heat pump on module 2',
  when: { ...EMPTY_WHEN, sve: true, sve_modul14a: 2 },
  lbs: ['9992000000026'],
  provenance: {
    sources: ['musterstadt-netz:7'],
    drafted_by: 'openrouter:a/cheap',
    checked_by: 'anthropic:c-haiku',
    citation: { document: 'd'.repeat(64), page: 11, quote: 'Die Wärmepumpe wird nach Modul 2 gesteuert.' },
  },
  review_reason: 'The two models disagree on the module.',
})

export const THIRD = pending(3, {
  id: 'zwei-haushalte',
  title: 'Two households with one PV system',
  when: { ...EMPTY_WHEN, pv: true, extra_households: true },
  lbs: ['9992000000133'],
})

export const DERIVED: RuleRow = {
  ...pending(9, {}),
  id: 'musterstadt-netz-1',
  title: 'Household without PV',
  when: { ...EMPTY_WHEN, pv: false },
  lbs: ['9992000000026'],
  status: 'derived',
  provenance: { sources: ['musterstadt-netz:1', 'LBS 9992000000026'], drafted_by: null, checked_by: null, citation: null },
  review_reason: null,
}

export const MACHINE_A: RuleRow = {
  ...pending(5, {}),
  id: 'pv-speicher-gemeinsam',
  title: 'PV with a battery on the shared inverter',
  when: { ...EMPTY_WHEN, pv: true, battery_inverter: 'shared' },
  status: 'machine_verified',
  review_reason: null,
}

export const MACHINE_B: RuleRow = {
  ...pending(6, {}),
  id: 'pv-ueberschuss',
  title: 'PV with surplus feed-in',
  when: { ...EMPTY_WHEN, pv: true, feed_in: 'surplus' },
  status: 'machine_verified',
  review_reason: null,
}

export const ROWS = [DERIVED, FIRST, SECOND, THIRD, MACHINE_A, MACHINE_B]

/** Answers like the API: list, LBS, verify (by id, echoing the body) and send to review. */
export function serve(rows: RuleRow[] = ROWS) {
  vi.mocked(apiFetch).mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === '/api/advisor/rules' && !init?.method) return Response.json(rows)
    if (path === '/api/advisor/lbs') return Response.json(LBS)
    const review = /^\/api\/advisor\/rules\/([^/]+)\/review$/.exec(path)
    if (review && init?.method === 'POST') {
      const row = rows.find((r) => r.id === decodeURIComponent(review[1]))
      return Response.json({ ...row, status: 'needs_review', review_requested_by: 'user_admin_1', review_reason: 'sent by hand' })
    }
    const verify = /^\/api\/advisor\/rules\/([^/]+)$/.exec(path)
    if (verify && init?.method === 'POST') {
      const row = rows.find((r) => r.id === decodeURIComponent(verify[1]))
      return Response.json({
        ...row,
        ...JSON.parse(String(init.body)),
        status: 'human_verified',
        verified_by: 'user_admin_1',
        verified_at: '2026-12-02T11:00:00Z',
      })
    }
    return new Response(null, { status: 404 })
  })
}

/** The POST calls to `/api/advisor/rules/<id>` (verify), in order. */
export function verifyPosts() {
  return vi
    .mocked(apiFetch)
    .mock.calls.filter(([path, init]) => /^\/api\/advisor\/rules\/[^/]+$/.test(String(path)) && init?.method === 'POST')
}

/** Hidden means not in the DOM, or not visible (`hidden`, `display: none`, a closed `<details>`). */
export function expectHidden(element: HTMLElement | null) {
  if (element !== null) expect(element).not.toBeVisible()
}

/** The open rule: the one region named by the rule's title. */
export async function openRule(row: RuleRow) {
  return screen.findByRole('region', { name: row.title })
}
