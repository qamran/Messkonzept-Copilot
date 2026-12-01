// MKC-30.15: the three kinds of second-opinion difference in the Gold check. Each is a tinted
// background and a coloured left border (with a dark-mode variant), always paired with a text
// badge, so colour is never the only sign.

export type DiffKind = 'differs' | 'only' | 'missing'

export const DIFF_STYLE: Record<DiffKind, { box: string; badge: string; chip: string; label: string }> = {
  differs: {
    box: 'rounded-md border-l-4 border-amber-500 bg-amber-50 pl-2 dark:border-amber-400 dark:bg-amber-950/40',
    badge: 'bg-amber-200 text-amber-900 dark:bg-amber-800 dark:text-amber-50',
    chip: 'bg-amber-400 dark:bg-amber-500',
    label: 'differs',
  },
  only: {
    box: 'rounded-md border-l-4 border-emerald-500 bg-emerald-50 pl-2 dark:border-emerald-400 dark:bg-emerald-950/40',
    badge: 'bg-emerald-200 text-emerald-900 dark:bg-emerald-800 dark:text-emerald-50',
    chip: 'bg-emerald-400 dark:bg-emerald-500',
    label: 'only here',
  },
  missing: {
    box: 'rounded-md border-l-4 border-red-500 bg-red-50 pl-2 dark:border-red-400 dark:bg-red-950/40',
    badge: 'bg-red-200 text-red-900 dark:bg-red-800 dark:text-red-50',
    chip: 'bg-red-400 dark:bg-red-500',
    label: 'missing',
  },
}

/** MKC-30.16: the word diff's tokens: this draft's own (green) and the second's missing ones
 * (red, struck through), with dark-mode variants. */
export const DIFF_TOKEN = {
  only: 'rounded bg-emerald-200 px-0.5 text-emerald-950 no-underline dark:bg-emerald-800 dark:text-emerald-50',
  missing: 'rounded bg-red-200 px-0.5 text-red-950 line-through dark:bg-red-800 dark:text-red-50',
} as const
