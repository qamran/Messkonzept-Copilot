import { describe, expect, it } from 'vitest'

import { caseRows, modelMode, operatorMetrics, parseReport, previousReport, regressions } from '@/lib/evalReports'

// MKC-536 mutation pass (test agent, decision 162, F-16-3): gap tests for the mutants of the
// new `evalReports.ts` logic that the red tests let survive. Each test fails on its mutant.

function report(file: string, fields: Record<string, unknown>) {
  return parseReport(file, { split: 'dev', ...fields })
}

describe('previousReport: same suite (F-16-6)', () => {
  it('skips a newer report of another suite with the same split', () => {
    const older = report('011220261000-e1.json', { suite: 'e1' })
    const otherSuite = report('021220261000-e2.json', { suite: 'e2' })
    const latest = report('031220261000-e1.json', { suite: 'e1' })
    expect(previousReport([older, otherSuite, latest], latest)?.file).toBe('011220261000-e1.json')
  })
})

describe('regressions and caseRows: a case needs a text key', () => {
  it('ignores cases without a string key', () => {
    const previous = { cases: [{ passed: true }, { key: 7, passed: true }, { key: 'a', passed: true }] }
    const current = { cases: [{ passed: false }, { key: 7, passed: false }, { key: 'a', passed: false }] }
    expect(regressions(previous, current)).toEqual(['a'])
  })

  it('makes no row for a case without a string key', () => {
    expect(caseRows({ cases: [{ status: 'ran' }, { key: 'k', status: 'ran', accuracy: 1 }] })).toEqual([
      { key: 'k', status: 'ran', accuracy: '1' },
    ])
  })

  it('shows a missing or non-text status as n/a', () => {
    expect(caseRows({ cases: [{ key: 'k' }, { key: 'j', status: 3 }] }).map((r) => r.status)).toEqual(['n/a', 'n/a'])
  })
})

describe('modelMode (F-16-4, F-16-8)', () => {
  it('prefers model_mode over mode when both are text', () => {
    expect(modelMode({ model_mode: 'record', mode: 'live' })).toBe('record')
  })

  it('treats an empty model_mode as missing and falls back to mode', () => {
    expect(modelMode({ model_mode: '', mode: 'replay' })).toBe('replay')
  })

  it('gives null when both fields are empty strings', () => {
    expect(modelMode({ model_mode: '', mode: '' })).toBeNull()
  })
})

describe('operatorMetrics: E3 per operator (decision 266)', () => {
  it('names a judge score as <name>.<score>', () => {
    expect(operatorMetrics({ op: { lbs: 0.5, judge: { faithfulness: 4, honesty: 5 } } })).toEqual([
      ['op', [['lbs', '0.5'], ['judge.faithfulness', '4'], ['judge.honesty', '5']]],
    ])
  })

  it('leaves out a list, as metrics or as an operator', () => {
    expect(operatorMetrics([{ lbs: 1 }])).toEqual([])
    expect(operatorMetrics({ op: [1, 2], ok: { lbs: 1 } })).toEqual([['ok', [['lbs', '1']]]])
  })
})
