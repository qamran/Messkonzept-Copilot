// MKC-30.16 (the user's request, 01.12.2026): a word-level diff for the Gold check.
// Tokens: a footnote marker (`*1)`), a word or number (a hyphenated word such as `PV-Anlagen`
// is one), or one punctuation mark; whitespace is never a token, so it is never a difference.
// The diff is a longest common subsequence over the tokens (texts here are a few dozen tokens),
// written here rather than taken from a library: no new dependency for 40 lines.

const TOKEN = /\*\d+\)|[\p{L}\p{N}]+(?:-[\p{L}\p{N}]+)*|[^\s\p{L}\p{N}]/gu

export type DiffPart = { kind: 'same' | 'only' | 'missing'; token: string }

export function tokens(text: string): string[] {
  return text.match(TOKEN) ?? []
}

/** `here`'s tokens against `there`'s: `same`, `only` (here only), `missing` (there only),
 * in reading order (a missing token before the token of `here` that follows it). */
export function diffTokens(here: string, there: string): DiffPart[] {
  const a = tokens(here)
  const b = tokens(there)
  const lcs = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0))
  for (let i = a.length - 1; i >= 0; i -= 1) {
    for (let j = b.length - 1; j >= 0; j -= 1) {
      lcs[i][j] = a[i] === b[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1])
    }
  }
  const parts: DiffPart[] = []
  let i = 0
  let j = 0
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) {
      parts.push({ kind: 'same', token: a[i] })
      i += 1
      j += 1
    } else if (lcs[i + 1][j] >= lcs[i][j + 1]) {
      parts.push({ kind: 'only', token: a[i] })
      i += 1
    } else {
      parts.push({ kind: 'missing', token: b[j] })
      j += 1
    }
  }
  for (; i < a.length; i += 1) parts.push({ kind: 'only', token: a[i] })
  for (; j < b.length; j += 1) parts.push({ kind: 'missing', token: b[j] })
  return parts
}

/** True when the two texts have the same tokens (whitespace aside). */
export function sameTokens(a: string, b: string): boolean {
  return tokens(a).join('\u0000') === tokens(b).join('\u0000')
}

/** The Dice coefficient of the two texts' tokens: 2 × shared / (|a| + |b|), 1 for two empty
 * texts. Two readings of one footnote share most words (the user's Berlin 1.1 example: 0.86);
 * two different footnotes share a few function words at most. */
export function similarity(a: string, b: string): number {
  const ta = tokens(a)
  const tb = tokens(b)
  if (ta.length + tb.length === 0) return 1
  const counts = new Map<string, number>()
  for (const t of ta) counts.set(t, (counts.get(t) ?? 0) + 1)
  let shared = 0
  for (const t of tb) {
    const n = counts.get(t) ?? 0
    if (n > 0) {
      shared += 1
      counts.set(t, n - 1)
    }
  }
  return (2 * shared) / (ta.length + tb.length)
}

/** Items pair when their similarity is at least this: half their tokens shared. */
export const PAIR_SIMILARITY = 0.5
