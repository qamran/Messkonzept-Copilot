import { describe, expect, it } from 'vitest'

import { diffTokens, similarity, tokens } from './textDiff'

// MKC-30.16 (the user's request, 01.12.2026): a word-level diff inside differing text fields.
// Tokens are words (a hyphenated word is one), numbers, a footnote marker and each punctuation
// mark; whitespace is no token.

const WONDER =
  '*1) Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei: - Anlagenzusammenfassungen nach KWKG - Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen'
const HAIKU =
  'Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei Anlagenzusammenfassungen nach KWKG, Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen.'

describe('tokens', () => {
  it('splits words, markers and punctuation, never whitespace', () => {
    expect(tokens('*1) Anlagen: - PV-Anlagen,  <= 100 kW.')).toEqual([
      '*1)', 'Anlagen', ':', '-', 'PV-Anlagen', ',', '<', '=', '100', 'kW', '.',
    ])
  })
})

describe('diffTokens', () => {
  it("marks the user's example: shared words plain, Wonder's extras added, Haiku's removed", () => {
    const parts = diffTokens(WONDER, HAIKU)
    expect(parts.filter((p) => p.kind === 'only').map((p) => p.token)).toEqual(['*1)', ':', '-', '-'])
    expect(parts.filter((p) => p.kind === 'missing').map((p) => p.token)).toEqual([',', '.'])
    const same = parts.filter((p) => p.kind === 'same').map((p) => p.token)
    expect(same.slice(0, 9).join(' ')).toBe('Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei')
    expect(same).toContain('PV-Anlagen')
  })

  it('finds no difference in whitespace alone', () => {
    const parts = diffTokens('Die Beladung  erfolgt\naus der Anlage.', 'Die Beladung erfolgt aus der Anlage .')
    expect(parts.every((p) => p.kind === 'same')).toBe(true)
  })
})

describe('similarity', () => {
  it('is high for the two readings of one footnote and low for unrelated ones', () => {
    expect(similarity(WONDER, HAIKU)).toBeGreaterThanOrEqual(0.5)
    expect(similarity(WONDER, '*2) Wechselrichter mit eigenem Zähler.')).toBeLessThan(0.5)
    expect(similarity('', '')).toBe(1)
  })
})
