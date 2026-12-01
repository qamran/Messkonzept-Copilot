// MKC-30.17: the label form's collapsible sections, in their order on the page.

export type SectionName = 'title' | 'applications' | 'meters' | 'components' | 'formulas' | 'lbs' | 'footnotes'

export const SECTIONS: SectionName[] = ['title', 'applications', 'meters', 'components', 'formulas', 'lbs', 'footnotes']

/** The section a field path belongs to (`meters.0.purpose` → `meters`). */
export function sectionOf(path: string): SectionName | null {
  const head = path.split('.')[0]
  return (SECTIONS as string[]).includes(head) ? (head as SectionName) : null
}
