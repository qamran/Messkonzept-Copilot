// MKC-30.16 (the user's amendment of 01.12.2026): the only colouring in the Gold check is on
// the differing words or values: this draft's own green, the second reading's red and struck
// through, each with dark-mode variants and visually hidden "added"/"removed" text. MKC-30.15's
// field tints, borders, badges and legend were taken out at the user's request.
// MKC-30.17: AA contrast in both themes; a second reading's value (a ghost line, a differing
// choice) is red text only: strike-through marks removed words inside a word diff, nothing else.

// MKC-595.6 (direction B): the same meaning in the theme tokens, so both themes follow: this
// draft's own words on the amber wash, the second reading's removed words struck through in the
// destructive red, a second reading's value in that red. No side stripes.
export const DIFF_TOKEN = {
  only: 'rounded-[2px] bg-wash px-0.5 text-foreground no-underline',
  missing: 'rounded-[2px] px-0.5 text-destructive line-through decoration-destructive decoration-1',
} as const

/** The second reading's value on a plain line: red text, no tint, no strike. */
export const SECOND_VALUE = 'font-medium text-destructive'
