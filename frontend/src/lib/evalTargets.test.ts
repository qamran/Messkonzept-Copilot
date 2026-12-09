import { describe, expect, it } from 'vitest'

// MKC-616 red tests (test agent), issue #616 item 3: the targets in one file. Pinned in
// `frontend/src/lib/evalTargets.ts`:
// - `type MetricTarget = { measures: string; higherIsBetter: boolean; good?: number; ok?: number }`
// - `EVAL_TARGETS: Record<string, Record<string, MetricTarget>>`, keyed by suite (`e1`) and
//   metric (`exact_match`): the coordinator's proposal, the user's choice (a decision row). The
//   thresholds themselves are not pinned here.
// - `verdict(value: number, target?: MetricTarget): 'good' | 'needs work' | 'poor' | null`:
//   higher is better: `value >= good` good, `value >= ok` needs work, else poor; lower is better:
//   `value <= good` good, `value <= ok` needs work, else poor; null without both thresholds.

type MetricTarget = { measures: string; higherIsBetter: boolean; good?: number; ok?: number }
type Targets = {
  EVAL_TARGETS: Record<string, Record<string, MetricTarget>>
  verdict: (value: number, target?: MetricTarget) => 'good' | 'needs work' | 'poor' | null
}

// Loaded through `import.meta.glob`, so a missing file fails each test, not the whole file.
const modules = import.meta.glob('./evalTargets.ts')

async function targets(): Promise<Targets> {
  const load = modules['./evalTargets.ts']
  expect(load, 'src/lib/evalTargets.ts exists').toBeDefined()
  const mod = (await load()) as Partial<Targets>
  expect(mod.EVAL_TARGETS, '`EVAL_TARGETS` is exported').toBeDefined()
  expect(typeof mod.verdict, '`verdict` is exported').toBe('function')
  return mod as Targets
}

const HIGHER: MetricTarget = { measures: 'x', higherIsBetter: true, good: 0.8, ok: 0.5 }
const LOWER: MetricTarget = { measures: 'y', higherIsBetter: false, good: 0.5, ok: 1.0 }

describe('verdict (MKC-616 item 3)', () => {
  it('judges a higher-is-better metric, the thresholds included', async () => {
    const { verdict } = await targets()
    expect([0.9, 0.8, 0.6, 0.5, 0.49].map((v) => verdict(v, HIGHER))).toEqual([
      'good', 'good', 'needs work', 'needs work', 'poor',
    ])
  })

  it('judges a lower-is-better metric the other way round', async () => {
    const { verdict } = await targets()
    expect([0.2, 0.5, 0.7, 1.0, 1.1].map((v) => verdict(v, LOWER))).toEqual([
      'good', 'good', 'needs work', 'needs work', 'poor',
    ])
  })

  it('gives no verdict without a target or without both thresholds', async () => {
    const { verdict } = await targets()
    expect(verdict(0.9)).toBeNull()
    expect(verdict(0.9, { measures: 'z', higherIsBetter: true })).toBeNull()
    expect(verdict(0.9, { measures: 'z', higherIsBetter: true, good: 0.8 })).toBeNull()
  })
})

describe('EVAL_TARGETS (MKC-616 item 3)', () => {
  it("covers E1's exact_match, higher is better, with a measures line", async () => {
    const { EVAL_TARGETS } = await targets()
    const exact = EVAL_TARGETS.e1?.exact_match
    expect(exact, 'e1.exact_match').toBeDefined()
    expect(exact.higherIsBetter).toBe(true)
    expect(exact.measures.trim().length).toBeGreaterThan(0)
  })

  it('has a measures line for every entry and thresholds in the right order', async () => {
    const { EVAL_TARGETS } = await targets()
    for (const [suite, metrics] of Object.entries(EVAL_TARGETS)) {
      expect(suite, 'a suite key').toMatch(/^(e\d+|e7_embed|gate)$/)
      for (const [name, t] of Object.entries(metrics)) {
        const label = `${suite}.${name}`
        expect(t.measures.trim().length, label).toBeGreaterThan(0)
        expect((t.good === undefined) === (t.ok === undefined), `${label}: both thresholds or none`).toBe(true)
        if (t.good !== undefined && t.ok !== undefined) {
          expect(t.higherIsBetter ? t.good >= t.ok : t.good <= t.ok, label).toBe(true)
        }
      }
    }
  })
})
