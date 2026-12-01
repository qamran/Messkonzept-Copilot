import {
  describeValue,
  DIRECTIONS,
  type LabelFormState,
  type MeterForm,
  normaliseCode,
  toForm,
} from '@/lib/messkonzept'

// MKC-30.15 (the user's request, 01.12.2026): the Gold check compares the user's current form
// with a second gold drafter's payload and marks each difference by kind:
// - "differs": both have it, with another value (a field, or a footnote of the same marker);
// - "only": this draft has it, the second does not (a meter, component, formula, LBS code,
//   application or footnote);
// - a ghost ("missing"): the second has it, this draft lacks it; `add` copies it into the
//   form, the only way a second value ever enters it, and only on the user's click.
// Meters match by label (spaces ignored); components, formulas and LBS codes as sets
// (backend `mkc.gold.second.differences`); marked footnotes by marker (MKC-30.14);
// applications and unmarked notes by text, a leftover pair by position counting as "differs".

export type MarkKind = 'differs' | 'only'

export interface Mark {
  kind: MarkKind
  note: string
}

export interface Ghost {
  text: string
  add: (form: LabelFormState) => void
}

export interface Comparison {
  /** By form path: a field (`title`, `meters.0.purpose`) or a row (`meters.1`, `lbs.0`). */
  marks: Record<string, Mark>
  /** By section (`meters`, `components`, `formulas`, `lbs`, `applications`, `footnotes`). */
  ghosts: Record<string, Ghost[]>
  counts: { differs: number; only: number; missing: number }
}

const text = (value: string) => value.split(/\s+/).filter(Boolean).join(' ')
const label = (value: string | null | undefined) => (value ?? '').replace(/\s/g, '')
const MARKER = /^\s*(\*\d+\))/

export function compareWithSecond(form: LabelFormState, secondPayload: unknown, drafter: string): Comparison {
  const second = toForm(secondPayload)
  const marks: Record<string, Mark> = {}
  const ghosts: Record<string, Ghost[]> = {}
  const differs = (path: string, value: unknown) => {
    marks[path] = { kind: 'differs', note: `${drafter} read: ${describeValue(value)}` }
  }
  const only = (path: string, what: string) => {
    marks[path] = { kind: 'only', note: `${drafter} has no ${what}` }
  }
  const ghost = (section: string, what: string, add: Ghost['add']) => {
    ghosts[section] = [...(ghosts[section] ?? []), { text: `${drafter} also read: ${what}`, add }]
  }

  if (text(form.title) !== text(second.title)) differs('title', second.title)

  // Lists of texts: equal texts match; leftovers pair by position ("differs"); the rest are
  // "only" here or ghosts.
  const texts = (section: 'applications' | 'footnotes', here: number[], there: number[]) => {
    const theirs = there.map((j) => second[section][j])
    const left = [...theirs]
    const unmatched: number[] = []
    for (const i of here) {
      const k = left.findIndex((t) => text(t) === text(form[section][i]))
      if (k >= 0) left.splice(k, 1)
      else unmatched.push(i)
    }
    unmatched.forEach((i, n) => {
      if (n < left.length) differs(`${section}.${i}`, left[n])
      else only(`${section}.${i}`, form[section][i])
    })
    for (const value of left.slice(unmatched.length)) {
      ghost(section, value, (d) => void d[section].push(value))
    }
  }
  const indices = (n: number) => Array.from({ length: n }, (_, i) => i)
  texts('applications', indices(form.applications.length), indices(second.applications.length))

  // Footnotes: marked ones by marker, unmarked notes by text.
  const marker = (value: string) => MARKER.exec(value)?.[1] ?? null
  const marked = (values: string[]) => new Map(values.flatMap((v, i) => (marker(v) ? [[marker(v)!, i]] : [])))
  const ours = marked(form.footnotes)
  const theirs = marked(second.footnotes)
  for (const [m, i] of ours) {
    const j = theirs.get(m)
    if (j === undefined) only(`footnotes.${i}`, `footnote ${m}`)
    else if (text(form.footnotes[i]) !== text(second.footnotes[j])) differs(`footnotes.${i}`, second.footnotes[j])
  }
  for (const [m, j] of theirs) {
    if (!ours.has(m)) ghost('footnotes', second.footnotes[j], (d) => void d.footnotes.push(second.footnotes[j]))
  }
  const plain = (values: string[]) => indices(values.length).filter((i) => !marker(values[i]))
  texts('footnotes', plain(form.footnotes), plain(second.footnotes))

  // Meters by label.
  const byLabel = new Map(second.meters.map((m) => [label(m.label), m]))
  const ourLabels = new Set(form.meters.map((m) => label(m.label)))
  form.meters.forEach((meter, i) => {
    const key = label(meter.label)
    if (!key) return
    const other = byLabel.get(key)
    if (!other) return only(`meters.${i}`, `meter ${meter.label.trim()}`)
    if (meter.purpose !== other.purpose) differs(`meters.${i}.purpose`, other.purpose)
    const directions = (m: MeterForm) => DIRECTIONS.filter((d) => m.directions.includes(d))
    if (directions(meter).join() !== directions(other).join()) differs(`meters.${i}.directions`, directions(other))
    if (label(meter.upstream) !== label(other.upstream)) {
      differs(`meters.${i}.upstream`, other.upstream ?? 'the grid connection')
    }
    const types = (m: MeterForm) => m.types.map((t) => `${text(t.band)}: ${text(t.type)}`).sort().join('|')
    if (types(meter) !== types(other)) differs(`meters.${i}.types`, other.types)
  })
  for (const other of second.meters) {
    if (label(other.label) && !ourLabels.has(label(other.label))) {
      ghost('meters', describeValue(other), (d) => void d.meters.push(structuredClone(other)))
    }
  }

  // Sets: components, formulas, LBS codes.
  const sets = <T,>(
    section: 'components' | 'formulas' | 'lbs',
    here: T[],
    there: T[],
    key: (item: T) => string,
    describe: (item: T) => string,
  ) => {
    const ourKeys = new Set(here.map(key))
    const theirKeys = new Set(there.map(key))
    here.forEach((item, i) => {
      if (!theirKeys.has(key(item))) only(`${section}.${i}`, describe(item))
    })
    const seen = new Set<string>()
    for (const item of there) {
      const k = key(item)
      if (ourKeys.has(k) || seen.has(k)) continue
      seen.add(k)
      ghost(section, describe(item), (d) => void (d[section] as T[]).push(structuredClone(item)))
    }
  }
  sets(
    'components',
    form.components,
    second.components,
    (c) => `${c.kind}|${label(c.attached_to)}`,
    (c) => describeValue(c),
  )
  sets(
    'formulas',
    form.formulas,
    second.formulas,
    (f) => `${text(f.expression)}|${f.provenance}`,
    (f) => describeValue(f),
  )
  sets(
    'lbs',
    form.lbs,
    second.lbs,
    (l) => normaliseCode(l.code) ?? text(l.code),
    (l) => normaliseCode(l.code) ?? text(l.code),
  )

  const values = Object.values(marks)
  return {
    marks,
    ghosts,
    counts: {
      differs: values.filter((m) => m.kind === 'differs').length,
      only: values.filter((m) => m.kind === 'only').length,
      missing: Object.values(ghosts).reduce((n, list) => n + list.length, 0),
    },
  }
}
