import { describe, expect, it } from 'vitest'

import { byLeadingNumber, compareNumbers, leadingNumber } from './naturalSort'

// MKC-595.12 (the user's browser check, items 5 and 17): concept numbers sort as numbers, not
// as text: 1, 1.2, 2, 2.1, ... 8, 11, 11.1 (as text 11 came before 2).

describe('compareNumbers', () => {
  it('sorts concept numbers part by part, as numbers', () => {
    const numbers = ['11.1', '2', '11', '1.2', '8', '1', '2.1', '10']
    expect([...numbers].sort(compareNumbers)).toEqual(['1', '1.2', '2', '2.1', '8', '10', '11', '11.1'])
  })

  it('puts a number before the same number with a suffix, and compares letters as text', () => {
    expect(['2b', '2', '2a'].sort(compareNumbers)).toEqual(['2', '2a', '2b'])
  })

  it('returns 0 for equal numbers', () => {
    expect(compareNumbers('3.3', '3.3')).toBe(0)
  })
})

describe('leadingNumber', () => {
  it('reads the concept number at the start of a rule title', () => {
    expect(leadingNumber('11.1 Überschusseinspeisung: prose condition')).toBe('11.1')
    expect(leadingNumber('2 PV')).toBe('2')
  })

  it('is null when the title does not start with a number', () => {
    expect(leadingNumber('Rule 3')).toBeNull()
    expect(leadingNumber('PV with surplus feed-in')).toBeNull()
  })
})

describe('byLeadingNumber', () => {
  it('sorts numbered titles by number and keeps the others after them, in their order', () => {
    const titles = ['11.1 A', 'Zeta', '11 B', '1.2 C', 'Alpha', '1 D', '2.2 E']
    expect([...titles].sort(byLeadingNumber((t) => t))).toEqual(['1 D', '1.2 C', '2.2 E', '11 B', '11.1 A', 'Zeta', 'Alpha'])
  })
})
