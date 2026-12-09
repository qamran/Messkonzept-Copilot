import { describe, expect, it } from 'vitest'

import { E1, E8 } from '@/test/evalReportFixtures'
import { extra, showReports, variant } from '@/test/evalReportMeaning'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-616 (development agent): E8's metrics are nested per set and backend
// (`e8_report`: `metrics[<set>][<backend>]`); each group lists its metrics with their meaning
// and verdict, as E3's operators do. A count (`isCount` in `@/lib/evalTargets`) says what it
// counts but no direction.

const e8 = (accuracy: number) =>
  variant(E8, E8.file, {
    metrics: {
      triage: {
        a: { question_type: 'yes_no', count: 10, accuracy, brier: 0.12 },
        b: { question_type: 'yes_no', count: 10, accuracy: 0.5, brier: null },
      },
    },
  })

function groups(scope: HTMLElement): HTMLElement[] {
  return Array.from(scope.querySelectorAll<HTMLElement>('[data-metric-group]'))
}

describe('EvalReportsPage: E8 metrics per set and backend (MKC-616 item 3)', () => {
  it('lists each set and backend with its metrics, meaning and verdict', () => {
    showReports(extra(e8(0.9)))
    const found = groups(suiteRegion('E8'))
    expect(found.map((g) => g.dataset.metricGroup)).toEqual(['triage · a', 'triage · b'])
    const accuracy = found[0].querySelector<HTMLElement>('[data-metric="accuracy"]')!
    expect(accuracy).toHaveTextContent('0.9')
    expect(accuracy).toHaveTextContent(/\bgood\b/)
    expect(accuracy).toHaveTextContent(/higher is better/i)
    expect(found[1].querySelector('[data-metric="accuracy"]')).toHaveTextContent(/\bpoor\b/)
    expect(found[0].querySelector('[data-metric="brier"]')).toHaveTextContent(/lower is better/i)
  })

  it('shows the change since the previous E8 report per group', () => {
    const before = variant(e8(0.7), '041220261300-e8.json', {})
    showReports(extra(before), extra(e8(0.9)))
    const accuracy = groups(suiteRegion('E8'))[0].querySelector('[data-metric="accuracy"]')
    expect(accuracy).toHaveTextContent(/▲\s*\+0\.200/)
  })
})

describe('EvalReportsPage: a count has no direction (MKC-616 item 3)', () => {
  it("says what E1's count counts, not which way is better", () => {
    showReports(extra(E1))
    const count = suiteRegion('E1').querySelector('[data-metric="count"]')
    expect(count).toHaveTextContent(/gold concepts scored/i)
    expect(count).not.toHaveTextContent(/is better/i)
  })
})
