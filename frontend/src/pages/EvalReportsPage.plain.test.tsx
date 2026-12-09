import { describe, expect, it } from 'vitest'

import { E1, E3, E4, E5 } from '@/test/evalReportFixtures'
import { E1_BEFORE, E1_NOW, extra, rowText, showReports, variant } from '@/test/evalReportMeaning'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-616 red tests (test agent), issue #616 item 4: plain words.
// Pinned:
// - Regressions: "<n> cases that passed before fail now: <keys>" ("1 case that passed before
//   fails now: <key>"), with the previous report's file named in the same row. With none, the
//   row keeps "none" and the file (the older tests).
// - E1's set sizes keep the pairs ("gold 13", "drafted 10") and add "<gold - drafted> of <gold>
//   gold concepts got no draft" when some got none.
// - Spend: "EUR <value rounded to cents>" ("EUR 9.81", "EUR 0.00"), the value as written in the
//   `title` of the element showing it (or of an ancestor inside the region); null stays "EUR n/a".
// - The "Model mode" row is left out when no mode is recorded; a recorded mode is shown as before.

const pass = (key: string) => ({ key, passed: true })
const fail = (key: string) => ({ key, passed: false })

describe('EvalReportsPage: regressions in plain words (MKC-616 item 4)', () => {
  it('says how many cases that passed before fail now, names them and the previous report', () => {
    showReports(extra(E1_BEFORE), extra(E1_NOW))
    const text = rowText(suiteRegion('E1'), 'Regressions')
    expect(text).toMatch(/2 cases that passed before fail now/)
    expect(text).toContain('stromnetz-berlin:1')
    expect(text).toContain('stromnetz-berlin:2')
    expect(text).toContain('011220262233-e1.json')
    expect(text).not.toContain('stromnetz-berlin:3')
  })

  it('uses the singular for one case', () => {
    const before = variant(E1, '011220262233-e1.json', { cases: [pass('stromnetz-berlin:1')] })
    const now = variant(E1, '041220261000-e1.json', { cases: [fail('stromnetz-berlin:1')] })
    showReports(extra(before), extra(now))
    expect(rowText(suiteRegion('E1'), 'Regressions')).toMatch(/1 case that passed before fails now:?\s*stromnetz-berlin:1/)
  })
})

describe('EvalReportsPage: set sizes in plain words (MKC-616 item 4)', () => {
  it('says how many E1 gold concepts got no draft, keeping the numbers', () => {
    showReports(extra(E1_NOW))
    const e1 = suiteRegion('E1')
    expect(e1).toHaveTextContent('3 of 13 gold concepts got no draft')
    expect(e1).toHaveTextContent(/gold\s*13/)
    expect(e1).toHaveTextContent(/drafted\s*10/)
  })

  it('counts from the report (E1 fixture: 4 of 13)', () => {
    showReports(extra(E1))
    expect(suiteRegion('E1')).toHaveTextContent('4 of 13 gold concepts got no draft')
  })
})

describe('EvalReportsPage: spend rounded to cents (MKC-616 item 4)', () => {
  function spend(scope: HTMLElement, shown: RegExp): HTMLElement {
    const match = Array.from(scope.querySelectorAll<HTMLElement>('*')).find(
      (el) => shown.test(el.textContent ?? '') && Array.from(el.children).every((c) => !shown.test(c.textContent ?? '')),
    )
    expect(match, `an element showing ${shown}`).toBeDefined()
    return match!
  }

  it('shows EUR 9.81 with the exact value in a title', () => {
    showReports(extra(E1_NOW))
    const e1 = suiteRegion('E1')
    expect(e1).not.toHaveTextContent('9.805938')
    const shown = spend(e1, /EUR\s*9\.81(?!\d)/)
    expect(shown.closest('[title]')?.getAttribute('title') ?? '').toContain('9.805938')
  })

  it('shows a zero spend as EUR 0.00, written as a string or a number', () => {
    showReports(extra(E5), extra(E4))
    expect(suiteRegion('E5')).toHaveTextContent(/EUR\s*0\.00(?!\d)/)
    expect(suiteRegion('E4')).toHaveTextContent(/EUR\s*0\.00(?!\d)/)
  })

  it('keeps EUR n/a for a null spend', () => {
    showReports(extra(E3))
    expect(suiteRegion('E3')).toHaveTextContent(/EUR\s*n\/a/)
  })
})

describe('EvalReportsPage: a model mode that is not recorded (MKC-616 item 4)', () => {
  it('leaves the Model mode row out when the report has no mode', () => {
    showReports(extra(E1_NOW))
    const e1 = suiteRegion('E1')
    expect(e1).not.toHaveTextContent(/model mode/i)
    expect(e1).not.toHaveTextContent(/not recorded/i)
  })

  it('still shows a recorded mode', () => {
    showReports(extra(E4))
    expect(rowText(suiteRegion('E4'), 'Model mode')).toMatch(/Model mode\s*scripted/)
  })
})
