import enums from './messkonzept-enums.json'

// MKC-30.10: the label form's model. A label is a `MesskonzeptDraft` (backend
// `mkc/extraction/draft.py`). The enum values live in `messkonzept-enums.json`; a backend test
// keeps that file equal to the draft's schema, so the lists can't drift.

export const PURPOSES: readonly string[] = enums.purpose
export const DIRECTIONS: readonly string[] = enums.direction
export const COMPONENT_KINDS: ReadonlyArray<{ value: string; name: string }> = Object.entries(
  enums.component_kind,
).map(([value, name]) => ({ value, name }))
export const FORMULA_PROVENANCES: readonly string[] = enums.formula_provenance
export const LBS_PROVENANCES: readonly string[] = enums.lbs_provenance
/** MKC-30.18: what each purpose and kind means, as the form shows it; the vocabulary doc
 * (docs/011220261446-messkonzept-vocabulary.md) is checked against these. */
export const PURPOSE_MEANINGS: Readonly<Record<string, string>> = enums.purpose_meaning
export const COMPONENT_MEANINGS: Readonly<Record<string, string>> = enums.component_meaning

/** Starts every placeholder of a blind template (the API's `TEMPLATE_MARK`, MKC-30.9). */
export const TEMPLATE_MARK = 'TODO:'

export interface MeterType {
  band: string
  type: string
}
export interface MeterForm {
  label: string
  purpose: string
  directions: string[]
  /** null: the grid connection */
  upstream: string | null
  types: MeterType[]
}
export interface ComponentForm {
  kind: string
  attached_to: string
}
export interface FormulaForm {
  expression: string
  provenance: string
}
export interface LbsForm {
  code: string
  condition: string
  provenance: string
  rationale: string
}
export interface Source {
  document: string
  page: number
}

/** The form's state: the label's fields as the user edits them. */
export interface LabelFormState {
  operator: string
  number: string
  source: Source | null
  title: string
  applications: string[]
  meters: MeterForm[]
  components: ComponentForm[]
  formulas: FormulaForm[]
  lbs: LbsForm[]
  footnotes: string[]
  /** The template's placeholders by field path (e.g. `meters.0.label`), shown as hint text. */
  hints: Record<string, string>
}

/** Errors by field path (`title`, `meters.1.upstream`, ...); `''` is the whole form. */
export type FieldErrors = Record<string, string>

export function emptyMeter(): MeterForm {
  return { label: '', purpose: '', directions: [], upstream: null, types: [] }
}

function record(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : {}
}

function list(value: unknown): unknown[] {
  return Array.isArray(value) ? value : []
}

/** Turns a template or a saved label (any JSON) into the form's state. */
export function toForm(start: unknown, key = ''): LabelFormState {
  const hints: Record<string, string> = {}
  const text = (value: unknown, path: string): string => {
    const raw = typeof value === 'string' ? value : ''
    if (raw.trimStart().startsWith(TEMPLATE_MARK)) {
      hints[path] = raw.trimStart().slice(TEMPLATE_MARK.length).trim()
      return ''
    }
    return raw
  }
  const label = record(start)
  const [keyOperator, keyNumber] = key.includes(':') ? key.split(/:(.*)/s) : ['', '']
  const source = record(label.source)
  const meters = list(label.meters).map((raw, i): MeterForm => {
    const m = record(raw)
    return {
      label: text(m.label, `meters.${i}.label`),
      purpose: typeof m.purpose === 'string' ? m.purpose : '',
      directions: list(m.directions).filter((d): d is string => typeof d === 'string'),
      upstream: typeof m.upstream === 'string' ? m.upstream : null,
      types: list(m.types).map((t) => ({ band: text(record(t).band, ''), type: text(record(t).type, '') })),
    }
  })
  return {
    operator: typeof label.operator === 'string' ? label.operator : keyOperator,
    number: typeof label.number === 'string' ? label.number : keyNumber,
    source:
      typeof source.document === 'string' && typeof source.page === 'number'
        ? { document: source.document, page: source.page }
        : null,
    title: text(label.title, 'title'),
    applications: list(label.applications).map((a, i) => text(a, `applications.${i}`)),
    meters: meters.length > 0 || 'meters' in label ? meters : [emptyMeter()],
    components: list(label.components).map((raw) => {
      const c = record(raw)
      return { kind: text(c.kind, ''), attached_to: text(c.attached_to, '') }
    }),
    formulas: list(label.formulas).map((raw) => {
      const f = record(raw)
      return { expression: text(f.expression, ''), provenance: text(f.provenance, '') }
    }),
    lbs: list(label.lbs).map((raw) => {
      const l = record(raw)
      return {
        code: text(l.code, ''),
        condition: text(l.condition, ''),
        provenance: text(l.provenance, ''),
        rationale: text(l.rationale, ''),
      }
    }),
    footnotes: list(label.footnotes).map((f, i) => text(f, `footnotes.${i}`)),
    hints,
  }
}

/** An LBS code as printed ("LBS 9992 00000 003 4") as its 13 digits; null unless 13 remain. */
export function normaliseCode(typed: string): string | null {
  const digits = typed.replace(/\D/g, '')
  return digits.length === 13 ? digits : null
}

/** A text typed into a growing textarea, as typed: only the whole value is trimmed, so the
 * user's line breaks stay (MKC-30.19, the user's ruling of 01.12.2026). */
const asTyped = (text: string) => text.trim()

/** The label to send: trimmed texts, codes as 13 digits, an empty condition as null. */
export function toLabel(form: LabelFormState): Record<string, unknown> {
  const label: Record<string, unknown> = {
    operator: form.operator,
    number: form.number,
    title: asTyped(form.title),
    applications: form.applications.map(asTyped),
    meters: form.meters.map((m) => ({
      label: m.label.trim(),
      purpose: m.purpose,
      directions: DIRECTIONS.filter((d) => m.directions.includes(d)),
      upstream: m.upstream,
      types: m.types.map((t) => ({ band: t.band.trim(), type: t.type.trim() })),
    })),
    components: form.components.map((c) => ({ kind: c.kind, attached_to: c.attached_to })),
    formulas: form.formulas.map((f) => ({ expression: f.expression.trim(), provenance: f.provenance })),
    lbs: form.lbs.map((l) => ({
      code: normaliseCode(l.code) ?? l.code.trim(),
      condition: asTyped(l.condition) || null,
      provenance: l.provenance,
      rationale: l.rationale.trim(),
    })),
    footnotes: form.footnotes.map(asTyped),
  }
  if (form.source) label.source = { ...form.source }
  return label
}

const REQUIRED = 'Required: fill this in.'

/** The problems the form can see before sending, each at its field (the server decides). */
export function checkForm(form: LabelFormState): FieldErrors {
  const errors: FieldErrors = {}
  const need = (path: string, value: string, message = REQUIRED) => {
    if (!value.trim()) errors[path] = message
    else if (value.includes(TEMPLATE_MARK)) errors[path] = `Replace the ${TEMPLATE_MARK} placeholder.`
  }
  need('title', form.title)
  form.applications.forEach((a, i) => need(`applications.${i}`, a, 'Fill in or remove this application.'))
  form.footnotes.forEach((f, i) => need(`footnotes.${i}`, f, 'Fill in or remove this footnote.'))
  if (form.meters.length === 0) errors.meters = 'A label needs at least one meter.'
  const labels = form.meters.map((m) => m.label.trim())
  form.meters.forEach((m, i) => {
    const at = `meters.${i}`
    need(`${at}.label`, m.label)
    if (!errors[`${at}.label`] && labels.indexOf(labels[i]) !== i) {
      errors[`${at}.label`] = `The label ${labels[i]} is already used by another meter.`
    }
    if (!PURPOSES.includes(m.purpose)) errors[`${at}.purpose`] = 'Choose a purpose.'
    if (!m.directions.some((d) => DIRECTIONS.includes(d))) errors[`${at}.directions`] = 'Tick at least one direction.'
    if (m.upstream !== null && (!labels.includes(m.upstream) || m.upstream === labels[i])) {
      errors[`${at}.upstream`] = 'Choose the grid connection or another meter of this label.'
    }
    m.types.forEach((t, j) => {
      need(`${at}.types.${j}.band`, t.band)
      need(`${at}.types.${j}.type`, t.type)
    })
  })
  form.components.forEach((c, i) => {
    if (!COMPONENT_KINDS.some((k) => k.value === c.kind)) errors[`components.${i}.kind`] = 'Choose a kind.'
    if (!labels.includes(c.attached_to.trim()) || !c.attached_to.trim()) {
      errors[`components.${i}.attached_to`] = 'Choose a meter of this label.'
    }
  })
  form.formulas.forEach((f, i) => {
    need(`formulas.${i}.expression`, f.expression)
    if (!FORMULA_PROVENANCES.includes(f.provenance)) errors[`formulas.${i}.provenance`] = 'Choose printed or derived.'
  })
  form.lbs.forEach((l, i) => {
    if (normaliseCode(l.code) === null) {
      errors[`lbs.${i}.code`] = 'An LBS code has exactly 13 digits (spaces are fine).'
    }
    if (l.condition.includes(TEMPLATE_MARK)) errors[`lbs.${i}.condition`] = `Replace the ${TEMPLATE_MARK} placeholder.`
    if (!LBS_PROVENANCES.includes(l.provenance)) errors[`lbs.${i}.provenance`] = 'Choose stated or inferred.'
    need(`lbs.${i}.rationale`, l.rationale)
  })
  return errors
}

// --- MKC-488 item 1 (decision 207): a key entered in the revise form ------------------------

/** The record key as the reviewer types it, for an invalid stored body (its key unreadable or wrong): texts,
 * so an empty or half-typed page can be held and marked before anything is sent. */
export interface KeyEntry {
  operator: string
  number: string
  document: string
  page: string
}

/** The key entry's error paths, by field. */
export const KEY_PATHS = { operator: 'key.operator', number: 'key.number', document: 'key.document', page: 'key.page' } as const

const textOf = (value: unknown): string => (typeof value === 'string' ? value : '')

/** The key entry to start from: the stored body's readable parts, else the record's own concept
 * key and document hash (from the catalogue list); the operator and page start empty when the
 * body has none. */
export function keyEntryOf(body: unknown, conceptKey: string, document: string): KeyEntry {
  const label = record(body)
  const source = record(label.source)
  const page = source.page
  return {
    operator: textOf(label.operator),
    number: textOf(label.number) || conceptKey,
    document: textOf(source.document) || document,
    page: typeof page === 'number' && Number.isInteger(page) && page >= 1 ? String(page) : '',
  }
}

/** The key entry's problems before sending (the server checks the key itself). */
export function checkKey(entry: KeyEntry): FieldErrors {
  const errors: FieldErrors = {}
  if (!entry.operator.trim()) errors[KEY_PATHS.operator] = REQUIRED
  if (!entry.number.trim()) errors[KEY_PATHS.number] = REQUIRED
  if (!entry.document.trim()) errors[KEY_PATHS.document] = REQUIRED
  if (!/^\d+$/.test(entry.page.trim()) || Number(entry.page) < 1) {
    errors[KEY_PATHS.page] = 'A page is a whole number of at least 1.'
  }
  return errors
}

/** The label with the entered key in place of the form's own (empty) key. */
export function withKey(label: Record<string, unknown>, entry: KeyEntry): Record<string, unknown> {
  return {
    ...label,
    operator: entry.operator.trim(),
    number: entry.number.trim(),
    source: { document: entry.document.trim(), page: Number(entry.page.trim()) },
  }
}

/** The API refused a label: its status and its `detail`. */
export class LabelRefused extends Error {
  readonly status: number
  readonly detail: unknown

  constructor(status: number, detail: unknown) {
    super(`The label was not saved (status ${status})`)
    this.status = status
    this.detail = detail
  }
}

/** A refusal as errors by field: a pydantic `loc` under `body.label` names its field. */
export function serverErrors(error: unknown): FieldErrors {
  if (!(error instanceof LabelRefused)) return { '': error instanceof Error ? error.message : String(error) }
  const { detail } = error
  if (typeof detail === 'string') return { '': detail }
  if (!Array.isArray(detail)) return { '': error.message }
  const errors: FieldErrors = {}
  for (const entry of detail) {
    if (typeof entry === 'string') {
      errors[''] = errors[''] ? `${errors['']} ${entry}` : entry
      continue
    }
    const { loc, msg } = record(entry)
    // `body.label` (a blind label), `body.payload` (a gold check, MKC-30.11), `body.edited` (a
    // queue edit, MKC-30.20) or `body.body` (a record's revision, MKC-288)
    const path =
      Array.isArray(loc) && loc[0] === 'body' && ['label', 'payload', 'edited', 'body'].includes(String(loc[1]))
        ? loc.slice(2).join('.')
        : ''
    const message = typeof msg === 'string' ? msg : JSON.stringify(entry)
    errors[path] = errors[path] ? `${errors[path]} ${message}` : message
  }
  return errors
}

// --- MKC-30.12: a second drafter's reading as hints -----------------------------------------

/** One field where a second gold drafter read the label differently (the API's `differences`). */
export interface Difference {
  path: string
  value: unknown
}

/** A drafter's short name: `openrouter:anthropic/claude-haiku-5.5` → `claude-haiku-5.5`. */
export function shortDrafter(name: string | null | undefined): string {
  const parts = (name ?? 'another drafter').split(/[/:]/)
  return parts[parts.length - 1] || 'another drafter'
}

/** A value of the second reading in a few words. */
export function describeValue(value: unknown): string {
  if (value === null || value === undefined) return 'none'
  if (typeof value === 'string') return value || '(empty)'
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (Array.isArray(value)) return value.length === 0 ? 'none' : value.map(describeValue).join(', ')
  const v = record(value)
  if ('kind' in v && 'attached_to' in v) return `${describeValue(v.kind)} on ${describeValue(v.attached_to)}`
  if ('label' in v && 'purpose' in v) {
    const directions = Array.isArray(v.directions) ? ` (${v.directions.join(', ')})` : ''
    const upstream = v.upstream ? `, upstream ${describeValue(v.upstream)}` : ', at the grid connection'
    return `meter ${describeValue(v.label)} ${describeValue(v.purpose)}${directions}${upstream}`
  }
  if ('band' in v && 'type' in v) return `${describeValue(v.band)}: ${describeValue(v.type)}`
  if ('expression' in v) return `${describeValue(v.expression)} (${describeValue(v.provenance)})`
  return JSON.stringify(value)
}
