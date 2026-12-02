import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from '@/lib/api'

// MKC-51 (features 72 and 73): the "ask why" client and the legal-reasons types, in lane D's
// own module `@/lib/why` (lane B owns `@/lib/advisor`).
//
// Pinned types (backend `mkc.rag.answer` and the recommendation's `legal_reasons` field):
//   Guard = 'clean' | 'flagged' | 'not_checked'
//   QuotedPassage { chunk_id: number; source_id: string; title: string; url: string;
//                   source_ref: string; quote: string; guard: Guard }
//   LegalReasons { status: 'found' | 'not_covered' | 'unavailable'; passages: QuotedPassage[] }
//   WithLegalReasons { legal_reasons?: LegalReasons }   (the recommendation, as sent)
//   GroundedAnswer { status: 'answered' | 'not_covered'; text: string;
//                    passages: QuotedPassage[]; records: RecordCitation[] }
//
// `askWhy(recordKey, question)` posts `{record_key, question}` to /api/advisor/why (a stateless
// request: recommendations have no id) and returns the `GroundedAnswer`; a failed request
// throws with its status.

vi.mock('@/lib/api', () => ({ apiFetch: vi.fn() }))

afterEach(() => vi.resetAllMocks())

const ANSWER = {
  status: 'answered',
  text: 'Die Wärmepumpe wird nach § 14a gesteuert.',
  passages: [
    {
      chunk_id: 11,
      source_id: 'enwg-14a',
      title: 'EnWG § 14a',
      url: 'https://www.gesetze-im-internet.de/enwg_2005/__14a.html',
      source_ref: '§ 14a Abs. 1',
      quote: '(1) Betreiber von Elektrizitätsverteilernetzen dürfen steuern.',
      guard: 'clean',
    },
  ],
  records: [{ record_key: 'musterstadt-netz:3', concept_id: 103, number: '3', document: 'e'.repeat(64), page: 5 }],
}

type AskWhy = (recordKey: string, question: string) => Promise<unknown>

// Loaded through `import.meta.glob`, so a missing file fails each test, not the whole file.
const modules = import.meta.glob('./why.ts')

async function askWhyFn(): Promise<AskWhy> {
  const load = modules['./why.ts']
  expect(load, 'src/lib/why.ts exists').toBeDefined()
  const module = (await load()) as Record<string, unknown>
  expect(typeof module.askWhy, '`askWhy` is exported from @/lib/why').toBe('function')
  return module.askWhy as AskWhy
}

describe('askWhy (MKC-51)', () => {
  it('posts the record key and the question to /api/advisor/why as JSON', async () => {
    vi.mocked(apiFetch).mockResolvedValue(Response.json(ANSWER))

    const result = await (await askWhyFn())('musterstadt-netz:3', 'Warum Modul 2?')

    expect(vi.mocked(apiFetch)).toHaveBeenCalledTimes(1)
    const [path, init] = vi.mocked(apiFetch).mock.calls[0]
    expect(path).toBe('/api/advisor/why')
    expect(init?.method).toBe('POST')
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json')
    expect(JSON.parse(String(init?.body))).toEqual({ record_key: 'musterstadt-netz:3', question: 'Warum Modul 2?' })
    expect(result).toEqual(ANSWER)
  })

  it('throws with the backend status', async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response('', { status: 503 }))

    await expect((await askWhyFn())('musterstadt-netz:3', 'Warum?')).rejects.toThrow(/503/)
  })
})
