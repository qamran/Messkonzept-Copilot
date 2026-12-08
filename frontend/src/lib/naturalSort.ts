// MKC-595.12 (the user's browser check, items 5 and 17): concept numbers sort as numbers, part
// by part (1, 1.2, 2, 2.1, ... 8, 11, 11.1), never as text (where 11 comes before 2).

const PARTS = /(\d+)/

/** Compares two concept numbers (or any strings) with each run of digits read as a number. */
export function compareNumbers(a: string, b: string): number {
  const left = a.split(PARTS)
  const right = b.split(PARTS)
  for (let i = 0; i < Math.min(left.length, right.length); i++) {
    if (left[i] === right[i]) continue
    // `split` with a capture group puts the digit runs at the odd indexes.
    if (i % 2 === 1) return Number(left[i]) - Number(right[i]) || left[i].length - right[i].length
    // A shorter text part (often the end of the string) sorts first: "2" before "2.1" and "2a".
    if (left[i] === '' || right[i] === '') return left[i] === '' ? -1 : 1
    return left[i] < right[i] ? -1 : 1
  }
  return left.length - right.length
}

/** The concept number a title starts with ("11.1 Title" gives "11.1"), or null. */
export function leadingNumber(title: string): string | null {
  return /^\d+(?:\.\d+)*/.exec(title)?.[0] ?? null
}

/**
 * A comparator for items whose text starts with a concept number (the advisor rules' titles):
 * numbered items by number; items without a number after them, in their order (`sort` is stable).
 */
export function byLeadingNumber<T>(text: (item: T) => string): (a: T, b: T) => number {
  return (a, b) => {
    const left = leadingNumber(text(a))
    const right = leadingNumber(text(b))
    if (left === null || right === null) return left === right ? 0 : left === null ? 1 : -1
    return compareNumbers(left, right)
  }
}
