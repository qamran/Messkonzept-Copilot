// MKC-30.16 (the user's amendment of 01.12.2026): the only colouring in the Gold check is on
// the differing words or values: this draft's own green, the second reading's red and struck
// through, each with dark-mode variants and visually hidden "added"/"removed" text. MKC-30.15's
// field tints, borders, badges and legend were taken out at the user's request.

export const DIFF_TOKEN = {
  only: 'rounded bg-emerald-200 px-0.5 text-emerald-950 no-underline dark:bg-emerald-800 dark:text-emerald-50',
  missing: 'rounded bg-red-200 px-0.5 text-red-950 line-through dark:bg-red-800 dark:text-red-50',
} as const
