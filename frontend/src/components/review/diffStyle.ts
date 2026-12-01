// MKC-30.16 (the user's amendment of 01.12.2026): the only colouring in the Gold check is on
// the differing words or values: this draft's own green, the second reading's red and struck
// through, each with dark-mode variants and visually hidden "added"/"removed" text. MKC-30.15's
// field tints, borders, badges and legend were taken out at the user's request.
// MKC-30.17: AA contrast in both themes; a second reading's value (a ghost line, a differing
// choice) is red text only: strike-through marks removed words inside a word diff, nothing else.

export const DIFF_TOKEN = {
  only: 'rounded-sm bg-emerald-100 px-0.5 text-emerald-900 no-underline dark:bg-emerald-950 dark:text-emerald-200',
  missing:
    'rounded-sm bg-red-100 px-0.5 text-red-900 line-through decoration-red-700 dark:bg-red-950 dark:text-red-200 dark:decoration-red-300',
} as const

/** The second reading's value on a plain line: red text, no tint, no strike. */
export const SECOND_VALUE = 'font-medium text-red-700 dark:text-red-300'
