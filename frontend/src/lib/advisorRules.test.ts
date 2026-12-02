import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

import { listLbs, listRules, verifyRule, type RuleBody, type RuleRow } from './advisorRules'

// MKC-37 (new ruling 1, 01.12.2026): the user reviews only `needs_review` rows, in the product. These helpers
// talk to `GET /api/advisor/rules`, `POST /api/advisor/rules/{id}` and `GET /api/advisor/lbs`.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const BODY: RuleBody = {
  title: 'PV surplus without battery',
  when: {
    pv: true,
    feed_in: 'surplus',
    generation_metered: false,
    battery: false,
    battery_inverter: null,
    sve: false,
    sve_modul14a: null,
    extra_households: null,
  },
  lbs: ['9992000000042'],
  concept: { meter_purposes: ['Zweirichtung'], no_meter_purposes: [], components: ['G'], no_components: ['B'] },
}

const ROW: RuleRow = {
  id: 'pv-ueberschuss',
  ...BODY,
  status: 'needs_review',
  provenance: {
    sources: ['musterstadt-netz:2'],
    drafted_by: 'openrouter:a/cheap',
    checked_by: 'anthropic:c-haiku',
    citation: { document: 'd'.repeat(64), page: 4, quote: 'Speicher mit eigenem Wechselrichter' },
  },
  verified_by: null,
  verified_at: null,
  edited: false,
}

function sent(): { path: string; init: RequestInit } {
  const [path, init] = vi.mocked(apiFetch).mock.calls[0]
  return { path, init: init ?? {} }
}

describe('listRules (MKC-37)', () => {
  it('reads the rule rows', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json([ROW]))

    const rows = await listRules()

    const { path, init } = sent()
    expect(path).toBe('/api/advisor/rules')
    expect(init.method ?? 'GET').toBe('GET')
    expect(rows).toEqual([ROW])
  })

  it('throws with the backend status when the call fails', async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response('', { status: 403 }))
    await expect(listRules()).rejects.toThrow(/403/)
  })
})

describe('listLbs (MKC-37)', () => {
  it('reads the Codeliste options', async () => {
    const options = [{ code: '9992000000042', bezeichnung: 'Erzeugung ohne getrennt gemessene Erzeugung' }]
    vi.mocked(apiFetch).mockResolvedValue(Response.json(options))

    expect(await listLbs()).toEqual(options)
    expect(sent().path).toBe('/api/advisor/lbs')
  })

  it('throws with the backend status when the call fails', async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response('', { status: 500 }))
    await expect(listLbs()).rejects.toThrow(/500/)
  })
})

describe('verifyRule (MKC-37)', () => {
  it('posts the corrected body as JSON and returns the verified row', async () => {
    const verified: RuleRow = {
      ...ROW,
      status: 'human_verified',
      verified_by: 'user_admin_1',
      verified_at: '2026-12-01T10:00:00Z',
    }
    vi.mocked(apiFetch).mockResolvedValue(Response.json(verified))

    const row = await verifyRule('pv-ueberschuss', BODY)

    const { path, init } = sent()
    expect(path).toBe('/api/advisor/rules/pv-ueberschuss')
    expect(init.method).toBe('POST')
    expect(new Headers(init.headers).get('Content-Type')).toBe('application/json')
    expect(JSON.parse(String(init.body))).toEqual(BODY)
    expect(row).toEqual(verified)
  })

  it('encodes the rule id in the path', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json(ROW))

    await verifyRule('a/b', BODY)

    expect(sent().path).toBe('/api/advisor/rules/a%2Fb')
  })

  it('throws with the backend status when the call fails', async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response('', { status: 422 }))
    await expect(verifyRule('pv-ueberschuss', BODY)).rejects.toThrow(/422/)
  })
})
