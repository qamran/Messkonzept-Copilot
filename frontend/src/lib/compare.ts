import {
  describeValue,
  DIRECTIONS,
  type LabelFormState,
  type MeterForm,
  normaliseCode,
  toForm,
} from '@/lib/messkonzept'
import { type DiffPart, diffTokens, PAIR_SIMILARITY, sameTokens, similarity } from '@/lib/textDiff'

// MKC-30.15 (the user's request, 01.12.2026): the Gold check compares the user's current form
// with a second gold drafter's payload and marks each difference by kind:
// - "differs": both have it, with another value (a field, or a paired list item);
// - "only": this draft has it, the second does not (a meter, component, formula, LBS code,
//   application or footnote);
// - a ghost ("missing"): the second has it, this draft lacks it; `add` copies it into the
//   form, the only way a second value ever enters it, and only on the user's click.
// Meters match by label (spaces ignored), LBS entries by code, marked footnotes by marker
// (MKC-30.14). MKC-30.16: text is compared by tokens (whitespace is no difference) and a
// differing text carries a word diff; the leftover applications, footnotes and formulas pair
// by token similarity (`PAIR_SIMILARITY`), so two readings of one item show as one "differs".

export type MarkKind = 'differs' | 'only'

export interface Mark {
  kind: MarkKind
  /** The plain line under the field: "claude-haiku-5.5 read:" or "not in …'s reading". */
  lead: string
  /** The second reading's value (a "differs" mark). */
  value?: string
  /** MKC-30.16: this draft's text against the second's, token by token (text fields only). */
  diff?: DiffPart[]
}

export interface Ghost {
  lead: string
  value: string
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

const label = (value: string | null | undefined) => (value ?? '').replace(/\s/g, '')
const MARKER = /^\s*(\*\d+\))/

/** Pairs of indices (here, there): equal texts first, then the most similar at or above
 * `PAIR_SIMILARITY`; each index pairs at most once. */
function pair(here: number[], there: number[], hereText: (i: number) => string, thereText: (j: number) => string) {
  const pairs: Array<[number, number]> = []
  const freeHere = new Set(here)
  const freeThere = new Set(there)
  for (const i of here) {
    const j = [...freeThere].find((k) => sameTokens(hereText(i), thereText(k)))
    if (j !== undefined) {
      pairs.push([i, j])
      freeHere.delete(i)
      freeThere.delete(j)
    }
  }
  const candidates = [...freeHere]
    .flatMap((i) => [...freeThere].map((j) => ({ i, j, score: similarity(hereText(i), thereText(j)) })))
    .filter((c) => c.score >= PAIR_SIMILARITY)
    .sort((x, y) => y.score - x.score || x.i - y.i || x.j - y.j)
  for (const { i, j } of candidates) {
    if (freeHere.has(i) && freeThere.has(j)) {
      pairs.push([i, j])
      freeHere.delete(i)
      freeThere.delete(j)
    }
  }
  return { pairs, onlyHere: [...freeHere].sort((x, y) => x - y), onlyThere: [...freeThere].sort((x, y) => x - y) }
}

export function compareWithSecond(form: LabelFormState, secondPayload: unknown, drafter: string): Comparison {
  const second = toForm(secondPayload)
  const marks: Record<string, Mark> = {}
  const ghosts: Record<string, Ghost[]> = {}
  const read = `${drafter} read:`
  const differs = (path: string, value: unknown) => {
    marks[path] = { kind: 'differs', lead: read, value: describeValue(value) }
  }
  const differsText = (path: string, here: string, there: string) => {
    if (sameTokens(here, there)) return
    marks[path] = { kind: 'differs', lead: read, value: describeValue(there), diff: diffTokens(here, there) }
  }
  // MKC-30.16 (the user's amendment): what only this draft has gets a plain note, nothing more
  const only = (path: string, _what: string) => {
    void _what
    marks[path] = { kind: 'only', lead: `not in ${drafter}'s reading` }
  }
  const ghost = (section: string, what: string, add: Ghost['add']) => {
    const lead = `${drafter} also read:`
    ghosts[section] = [...(ghosts[section] ?? []), { lead, value: what, text: `${lead} ${what}`, add }]
  }
  const indices = (n: number) => Array.from({ length: n }, (_, i) => i)

  differsText('title', form.title, second.title)

  // Lists of texts: pairs are compared word by word; the rest are "only" here or ghosts.
  const texts = (section: 'applications' | 'footnotes', here: number[], there: number[]) => {
    const found = pair(here, there, (i) => form[section][i], (j) => second[section][j])
    for (const [i, j] of found.pairs) differsText(`${section}.${i}`, form[section][i], second[section][j])
    for (const i of found.onlyHere) only(`${section}.${i}`, form[section][i])
    for (const j of found.onlyThere) {
      const value = second[section][j]
      ghost(section, value, (d) => void d[section].push(value))
    }
  }
  texts('applications', indices(form.applications.length), indices(second.applications.length))

  // Footnotes: marked ones by marker first; the rest pair by text.
  const marker = (value: string) => MARKER.exec(value)?.[1] ?? null
  const theirMarkers = new Map(second.footnotes.flatMap((v, j) => (marker(v) ? [[marker(v)!, j]] : [])))
  const pairedThere = new Set<number>()
  const restHere: number[] = []
  form.footnotes.forEach((value, i) => {
    const j = marker(value) ? theirMarkers.get(marker(value)!) : undefined
    if (j === undefined) return void restHere.push(i)
    pairedThere.add(j)
    differsText(`footnotes.${i}`, value, second.footnotes[j])
  })
  texts('footnotes', restHere, indices(second.footnotes.length).filter((j) => !pairedThere.has(j)))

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
    const types = (m: MeterForm) => m.types.map((t) => `${t.band}: ${t.type}`).join('; ')
    differsText(`meters.${i}.types`, types(meter), types(other))
  })
  for (const other of second.meters) {
    if (label(other.label) && !ourLabels.has(label(other.label))) {
      ghost('meters', describeValue(other), (d) => void d.meters.push(structuredClone(other)))
    }
  }

  // Components as a set.
  const componentKey = (c: { kind: string; attached_to: string }) => `${c.kind}|${label(c.attached_to)}`
  const theirComponents = new Set(second.components.map(componentKey))
  const ourComponents = new Set(form.components.map(componentKey))
  form.components.forEach((c, i) => {
    if (!theirComponents.has(componentKey(c))) only(`components.${i}`, describeValue(c))
  })
  const seen = new Set<string>()
  for (const c of second.components) {
    const k = componentKey(c)
    if (ourComponents.has(k) || seen.has(k)) continue
    seen.add(k)
    ghost('components', describeValue(c), (d) => void d.components.push(structuredClone(c)))
  }

  // Formulas: pair by expression; a pair compares expression and provenance.
  const formulas = pair(
    indices(form.formulas.length),
    indices(second.formulas.length),
    (i) => form.formulas[i].expression,
    (j) => second.formulas[j].expression,
  )
  for (const [i, j] of formulas.pairs) {
    differsText(`formulas.${i}.expression`, form.formulas[i].expression, second.formulas[j].expression)
    if (form.formulas[i].provenance !== second.formulas[j].provenance) {
      differs(`formulas.${i}.provenance`, second.formulas[j].provenance)
    }
  }
  for (const i of formulas.onlyHere) only(`formulas.${i}`, describeValue(form.formulas[i]))
  for (const j of formulas.onlyThere) {
    const f = second.formulas[j]
    ghost('formulas', describeValue(f), (d) => void d.formulas.push(structuredClone(f)))
  }

  // LBS entries by code; a code both have compares its condition. The rationale is the drafter's
  // own explanation, not a printed fact, so it is never compared (MKC-30.17, the user's amendment).
  const code = (value: string) => normaliseCode(value) ?? value.trim()
  const theirLbs = new Map(second.lbs.map((l) => [code(l.code), l]))
  const ourCodes = new Set(form.lbs.map((l) => code(l.code)))
  form.lbs.forEach((l, i) => {
    const other = theirLbs.get(code(l.code))
    if (!other) return only(`lbs.${i}`, code(l.code))
    differsText(`lbs.${i}.condition`, l.condition, other.condition)
  })
  for (const [k, l] of theirLbs) {
    if (!ourCodes.has(k)) ghost('lbs', k, (d) => void d.lbs.push(structuredClone(l)))
  }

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
