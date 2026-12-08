import { describe, expect, it } from 'vitest'

import { formatLocalDateTime } from './dateTime'

// MKC-595.12 (the user's browser check, item 19): a timestamp reads as local "dd.MM.yyyy HH:mm".

describe('formatLocalDateTime', () => {
  it('writes the local day, month, year, hour and minute with leading zeros', () => {
    // Built from local parts, so the test holds in every time zone.
    expect(formatLocalDateTime(new Date(2026, 11, 8, 17, 49, 31).toISOString())).toBe('08.12.2026 17:49')
    expect(formatLocalDateTime(new Date(2026, 0, 3, 4, 5).toISOString())).toBe('03.01.2026 04:05')
  })

  it('keeps a value it cannot read as it is', () => {
    expect(formatLocalDateTime('not a date')).toBe('not a date')
  })
})
