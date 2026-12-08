import { ChevronRight, X } from 'lucide-react'
import { createContext, type ReactNode, useContext, useId, useLayoutEffect, useRef, useState } from 'react'

import { DIFF_TOKEN, SECOND_VALUE } from '@/components/review/diffStyle'
import { Button } from '@/components/ui/button'
import type { Ghost, Mark } from '@/lib/compare'
import {
  COMPONENT_KINDS,
  COMPONENT_MEANINGS,
  DIRECTIONS,
  emptyMeter,
  type FieldErrors,
  FORMULA_PROVENANCES,
  KEY_PATHS,
  type KeyEntry,
  type LabelFormState,
  LBS_PROVENANCES,
  PURPOSE_MEANINGS,
  PURPOSES,
  toLabel,
  withKey,
} from '@/lib/messkonzept'
import { type SectionName, SECTIONS, sectionOf } from '@/lib/sections'
import type { DiffPart } from '@/lib/textDiff'

// MKC-30.10: a Messkonzept label as a form (Blind labelling and the Gold check; built so
// EntryCard's Edit can use it later). Controlled: the caller keeps the state, the errors (by
// field path) and the save.
// MKC-30.17 (the user's verdict on the page): collapsible sections with a one-line summary,
// one grid per repeated section with its column headings once, growing textareas for long
// text, an icon Remove, a short rule line with a "Rule" disclosure, plain second-opinion lines.

// MKC-595.6 (direction B): the controls stay native, restyled: 2 px radius, the control edge,
// the ground as fill, 32 px tall, an amber-edge focus ring.
const FIELD =
  'w-full min-w-0 rounded-[2px] border border-control bg-background px-2 py-1 text-sm text-foreground caret-signal-ink outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/40 aria-[invalid=true]:border-destructive'
const TEXTAREA = `${FIELD} field-sizing-content min-h-8 resize-none leading-snug`
const HEAD = 'gap-2 text-xs font-medium text-muted-foreground'
/** A small visible label for narrow screens, where the column headings are hidden; its text
 * comes from `data-label`, so the heading row stays the only text of each column. */
const NARROW = 'text-xs font-medium text-muted-foreground before:content-[attr(data-label)] sm:hidden'

const ROW = {
  meters:
    'grid grid-cols-[4.5rem_minmax(0,1fr)_2rem] items-start gap-2 sm:grid-cols-[5rem_minmax(9.5rem,1fr)_minmax(9.5rem,1fr)_2rem]',
  metersHead: 'hidden sm:grid sm:grid-cols-[5rem_minmax(9.5rem,1fr)_minmax(9.5rem,1fr)_2rem]',
  components:
    'grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_2rem] items-start gap-2 sm:grid-cols-[minmax(10rem,1fr)_minmax(8rem,1fr)_2rem]',
  componentsHead: 'grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_2rem] sm:grid-cols-[minmax(10rem,1fr)_minmax(8rem,1fr)_2rem]',
  formulas: 'grid grid-cols-[minmax(0,1fr)_minmax(0,8rem)_2rem] items-start gap-2',
  formulasHead: 'grid grid-cols-[minmax(0,1fr)_minmax(0,8rem)_2rem]',
  lbs: 'grid grid-cols-[minmax(0,1fr)_minmax(0,8rem)_2rem] items-start gap-2 sm:grid-cols-[minmax(11rem,1fr)_9rem_2rem]',
  lbsHead: 'hidden sm:grid sm:grid-cols-[minmax(11rem,1fr)_9rem_2rem]',
  text: 'grid grid-cols-[minmax(0,1fr)_2rem] items-start gap-2',
  types: 'grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_2rem] items-start gap-2',
} as const

/** Field paths the form shows next to a field; any other error is listed at the end. */
const SHOWN =
  /^(key\.(operator|number|document|page)|title|meters|(applications|footnotes)\.\d+|meters\.\d+\.(label|purpose|directions|upstream|types\.\d+\.(band|type))|components\.\d+\.(kind|attached_to)|formulas\.\d+\.(expression|provenance)|lbs\.\d+\.(code|condition|provenance|rationale))$/

/** MKC-30.14: the user's rulings (01.12.2026) on how to enter these fields; MKC-30.17: one
 * short line, the full rule in a disclosure. */
const RULES = {
  applications: { short: 'One entry per bullet.', full: 'One entry per bullet, verbatim as printed.' },
  components: {
    short: 'Every drawn inverter is a WR.',
    full:
      'Record a WR wherever the drawing shows the inverter symbol (a square split by a diagonal, with = and ~), ' +
      'one per symbol, even when the legend has no WR label.',
  },
  footnotes: {
    short: 'Each footnote and note paragraph as printed.',
    full:
      'One entry per marked footnote: the marker and all its continuation lines (the - bullets) in one entry, ' +
      'the marker (*1), *2)) at the start exactly as printed. One entry per unmarked note paragraph under the ' +
      'drawing. Verbatim: as printed, line breaks kept as printed. Not footnotes: the title, the ' +
      'Anwendung bullets, the LBS line and labels inside the drawing.',
  },
} as const

interface Props {
  value: LabelFormState
  onChange: (next: LabelFormState) => void
  errors: FieldErrors
  /** MKC-30.15/30.16: a second opinion's differences by form path (a field or a row), shown
   * as a plain line under it, the differing words or value coloured; the Gold check only. */
  marks?: Record<string, Mark>
  /** What the second opinion has and this label lacks, by section; "Add" copies it in (the
   * only way a second value enters the form, on the user's click). */
  ghosts?: Record<string, Ghost[]>
  /** MKC-30.17: the sections open when the form is shown (the others show a summary line). */
  initiallyOpen?: SectionName[]
  /** MKC-488 item 1 (decision 207): the key as editable fields in place of the read-only
   * source list, for an invalid catalogue record (its stored key may be unreadable or wrong); errors at `key.*`.
   * Without it (the queue, gold and blind pages) the key stays read-only. */
  keyEntry?: { value: KeyEntry; onChange: (next: KeyEntry) => void }
}

const KEY_FIELDS: ReadonlyArray<{ field: keyof KeyEntry; name: string; numeric?: boolean }> = [
  { field: 'operator', name: 'Operator' },
  { field: 'number', name: 'Concept number' },
  { field: 'document', name: 'Source document' },
  { field: 'page', name: 'Source page', numeric: true },
]

/** The key as four labelled text fields (the page as typed; the caller checks it). */
function KeyFields({
  entry,
  errors,
  id,
}: {
  entry: NonNullable<Props['keyEntry']>
  errors: FieldErrors
  id: (path: string) => string
}) {
  return (
    <fieldset data-testid="label-key" className="grid gap-2 sm:grid-cols-2">
      <legend className="mb-1 text-sm text-muted-foreground">
        This record's stored body is invalid: check or enter its key (the server checks it).
      </legend>
      {KEY_FIELDS.map(({ field, name, numeric }) => {
        const path = KEY_PATHS[field]
        return (
          <div key={field} className="min-w-0 space-y-1">
            <label htmlFor={id(path)} className="text-sm font-medium">
              {name}
            </label>
            <input
              id={id(path)}
              className={FIELD}
              inputMode={numeric ? 'numeric' : undefined}
              value={entry.value[field]}
              aria-invalid={errors[path] ? true : undefined}
              aria-describedby={errors[path] ? `${id(path)}-error` : undefined}
              onChange={(event) => entry.onChange({ ...entry.value, [field]: event.target.value })}
            />
            <ErrorText id={`${id(path)}-error`} error={errors[path]} />
          </div>
        )
      })}
    </fieldset>
  )
}

type Change = (draft: LabelFormState) => void

/** Text for screen readers only (a field's full name, e.g. "Meter 1"), then a space. */
function Hidden({ children }: { children: ReactNode }) {
  return (
    <>
      <span className="sr-only">{children}</span>{' '}
    </>
  )
}

/** Punctuation set close to the word before it, as printed. */
const TIGHT_AFTER = /^[,.;:!?)\]]$/

/** MKC-30.16: this draft's text against the second reading, word by word: its own tokens
 * `ins` (green, "added"), the second's missing ones `del` (red, struck through, "removed"),
 * shared ones plain; visually hidden markers, so colour is never the only sign. */
function InlineDiff({ parts }: { parts: DiffPart[] }) {
  return (
    <span data-testid="inline-diff" className="leading-relaxed text-foreground">
      {parts.map((part, n) => {
        const gap = n > 0 && !TIGHT_AFTER.test(part.token) && parts[n - 1].token !== '(' ? ' ' : ''
        if (part.kind === 'same') return <span key={n}>{gap}{part.token}</span>
        if (part.kind === 'only') {
          return (
            <span key={n}>
              {gap}
              <ins data-token={part.token} className={DIFF_TOKEN.only}>
                <span className="sr-only">added: </span>
                {part.token}
              </ins>
            </span>
          )
        }
        return (
          <span key={n}>
            {gap}
            <del data-token={part.token} className={DIFF_TOKEN.missing}>
              <span className="sr-only">removed: </span>
              {part.token}
            </del>
          </span>
        )
      })}
    </span>
  )
}

/** The plain line under a marked field or row: the second reading's words or value, coloured
 * where they differ; never a colour on the field itself. */
function MarkLine({ mark }: { mark?: Mark }) {
  if (!mark) return null
  return (
    <p className="text-sm text-muted-foreground">
      <span>{mark.lead}</span>
      {mark.diff ? (
        <>
          {' '}
          <InlineDiff parts={mark.diff} />
        </>
      ) : mark.value !== undefined ? (
        <>
          {' '}
          <span data-second-value className={SECOND_VALUE}>
            {mark.value}
          </span>
        </>
      ) : null}
    </p>
  )
}

const diffProps = (mark: Mark | undefined) => (mark ? { 'data-diff': mark.kind } : {})

interface FormContextValue {
  value: LabelFormState
  errors: FieldErrors
  marks: Record<string, Mark>
  ghosts: Record<string, Ghost[]>
  id: (path: string) => string
  invalid: (path: string) => { 'aria-invalid': boolean | undefined; 'aria-describedby': string | undefined }
  update: (change: Change) => void
  isOpen: (section: SectionName) => boolean
  toggle: (section: SectionName) => void
}

const FormContext = createContext<FormContextValue>(null as unknown as FormContextValue)

function ErrorText({ id, error }: { id: string; error?: string }) {
  if (!error) return null
  return (
    <p id={id} className="text-sm text-destructive">
      {error}
    </p>
  )
}

/** A growing textarea: `field-sizing: content` where the browser has it, else its height
 * follows its content, so a long footnote is never cut off. */
function GrowingTextarea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const ref = useRef<HTMLTextAreaElement>(null)
  useLayoutEffect(() => {
    const node = ref.current
    const supported =
      typeof CSS !== 'undefined' && typeof CSS.supports === 'function' && CSS.supports('field-sizing', 'content')
    if (!node || supported) return
    node.style.height = 'auto'
    node.style.height = `${node.scrollHeight}px`
  }, [props.value])
  return <textarea ref={ref} rows={1} {...props} />
}

function Text({
  path,
  name,
  narrow,
  text,
  onText,
  placeholder,
  multiline = false,
}: {
  path: string
  /** The accessible name ("Meter 1 label"). */
  name: string
  /** The visible label on narrow screens, where the column headings are hidden. */
  narrow?: string
  text: string
  onText: (text: string) => void
  placeholder?: string
  multiline?: boolean
}) {
  const { value, errors, marks, id, invalid } = useContext(FormContext)
  const mark = marks[path]
  const common = {
    id: id(path),
    value: text,
    placeholder: placeholder ?? value.hints[path],
    ...invalid(path),
  }
  return (
    <div className="min-w-0 space-y-1" {...diffProps(mark)}>
      <label htmlFor={id(path)} className="sr-only">
        {name}
      </label>
      {narrow ? <span aria-hidden="true" data-label={narrow} className={NARROW} /> : null}
      {multiline ? (
        <GrowingTextarea className={TEXTAREA} onChange={(event) => onText(event.target.value)} {...common} />
      ) : (
        <input className={FIELD} onChange={(event) => onText(event.target.value)} {...common} />
      )}
      <MarkLine mark={mark} />
      <ErrorText id={`${id(path)}-error`} error={errors[path]} />
    </div>
  )
}

function Choice({
  path,
  name,
  narrow,
  choice,
  onChoice,
  options,
  empty,
  meanings,
}: {
  path: string
  name: string
  narrow?: string
  choice: string
  onChoice: (choice: string) => void
  options: ReadonlyArray<{ value: string; name: string }>
  empty: string
  /** MKC-30.18: what each value means (the shared source the vocabulary doc is checked against). */
  meanings?: Readonly<Record<string, string>>
}) {
  const { errors, marks, id, invalid } = useContext(FormContext)
  const mark = marks[path]
  const meaning = meanings?.[choice]
  const described = [invalid(path)['aria-describedby'], meaning ? `${id(path)}-meaning` : undefined]
    .filter(Boolean)
    .join(' ')
  return (
    <div className="min-w-0 space-y-1" {...diffProps(mark)}>
      <label htmlFor={id(path)} className="sr-only">
        {name}
      </label>
      {narrow ? <span aria-hidden="true" data-label={narrow} className={NARROW} /> : null}
      <select
        id={id(path)}
        className={FIELD}
        value={choice}
        onChange={(event) => onChoice(event.target.value)}
        {...invalid(path)}
        aria-describedby={described || undefined}
      >
        <option value="">{empty}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value} title={meanings?.[option.value]}>
            {option.name}
          </option>
        ))}
      </select>
      {meaning ? (
        <p id={`${id(path)}-meaning`} className="text-xs text-muted-foreground">
          {meaning}
        </p>
      ) : null}
      <MarkLine mark={mark} />
      <ErrorText id={`${id(path)}-error`} error={errors[path]} />
    </div>
  )
}

function Remove({ what, onRemove, className = '' }: { what: string; onRemove: () => void; className?: string }) {
  return (
    <Button
      type="button"
      variant="ghost"
      size="icon-sm"
      title={`Remove ${what}`}
      className={`mt-0.5 text-muted-foreground hover:text-foreground ${className}`}
      onClick={onRemove}
    >
      <X aria-hidden="true" />
      <span className="sr-only">Remove {what}</span>
    </Button>
  )
}

function Add({ what, onAdd }: { what: string; onAdd: () => void }) {
  return (
    <Button type="button" variant="outline" size="sm" onClick={onAdd}>
      Add {what}
    </Button>
  )
}

function Rule({ rule }: { rule: { short: string; full: string } }) {
  return (
    <div className="text-sm text-muted-foreground">
      <p>{rule.short}</p>
      <details className="mt-0.5">
        <summary className="w-fit cursor-pointer font-medium text-foreground underline-offset-4 hover:underline">
          Rule
        </summary>
        <p className="mt-1 max-w-prose">{rule.full}</p>
      </details>
    </div>
  )
}

/** The second reading's items this label lacks: one plain line each, the value in red, with
 * "Add" (the only way a second value enters the form, on the user's click). */
function Ghosts({ section }: { section: string }) {
  const { ghosts, update } = useContext(FormContext)
  return (
    <>
      {(ghosts[section] ?? []).map((ghost) => (
        <div key={ghost.text} data-diff="missing" className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
          <span className="text-muted-foreground">{ghost.lead}</span>
          <span data-second-value className={SECOND_VALUE}>
            {ghost.value}
          </span>
          <Button type="button" variant="outline" size="xs" aria-label={`Add ${ghost.text}`} onClick={() => update(ghost.add)}>
            Add
          </Button>
        </div>
      ))}
    </>
  )
}

/** A marked row: the row's grid, then its plain line underneath. */
function Row({ path, grid, kind, children }: { path: string; grid: string; kind: string; children: ReactNode }) {
  const { marks } = useContext(FormContext)
  return (
    <div className="space-y-1" {...diffProps(marks[path])}>
      <div data-row={kind} className={grid}>
        {children}
      </div>
      <MarkLine mark={marks[path]} />
    </div>
  )
}

/** A group with its own mark (`meters.0.directions`, `meters.0.types`). */
function Marked({ path, className = '', children }: { path: string; className?: string; children: ReactNode }) {
  const { marks } = useContext(FormContext)
  return (
    <div className="space-y-1" {...diffProps(marks[path])}>
      <div className={className}>{children}</div>
      <MarkLine mark={marks[path]} />
    </div>
  )
}

function Section({
  name,
  title,
  summary,
  children,
}: {
  name: SectionName
  title: string
  summary: string
  children: ReactNode
}) {
  const { isOpen, toggle, id } = useContext(FormContext)
  const open = isOpen(name)
  return (
    <section className="space-y-3 border-t border-line pt-4 first:border-t-0 first:pt-0" data-section={name}>
      <div className="flex min-w-0 items-baseline gap-3">
        <h3 className="shrink-0 text-base font-semibold">
          <button
            type="button"
            aria-expanded={open}
            aria-controls={id(`section-${name}`)}
            className="-ml-1 flex items-center gap-1 rounded-[2px] px-1 outline-none hover:bg-raise focus-visible:ring-2 focus-visible:ring-ring/40"
            onClick={() => toggle(name)}
          >
            <ChevronRight
              aria-hidden="true"
              className={`size-4 transition-transform motion-reduce:transition-none ${open ? 'rotate-90' : ''}`}
            />
            {title}
          </button>
        </h3>
        {open ? null : <p className="min-w-0 truncate text-sm text-muted-foreground">{summary}</p>}
      </div>
      <div id={id(`section-${name}`)} hidden={!open} className="space-y-3">
        {children}
      </div>
    </section>
  )
}

function TextList({ field, noun }: { field: 'applications' | 'footnotes'; noun: string }) {
  const { value, update } = useContext(FormContext)
  const items = value[field]
  const Noun = noun[0].toUpperCase() + noun.slice(1)
  return (
    <>
      <Rule rule={RULES[field]} />
      {items.map((item, i) => (
        <Row key={i} path={`${field}.${i}.row`} grid={ROW.text} kind={field}>
          <Text
            path={`${field}.${i}`}
            name={`${Noun} ${i + 1}`}
            text={item}
            multiline
            onText={(text) => update((d) => void (d[field][i] = text))}
          />
          <Remove what={`${noun} ${i + 1}`} onRemove={() => update((d) => void d[field].splice(i, 1))} />
        </Row>
      ))}
      <Ghosts section={field} />
      <Add what={noun} onAdd={() => update((d) => void d[field].push(''))} />
    </>
  )
}

const plural = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`

export function LabelForm({ value, onChange, errors, marks = {}, ghosts = {}, initiallyOpen = SECTIONS, keyEntry }: Props) {
  const base = useId()
  const [open, setOpen] = useState(() => new Set<SectionName>(initiallyOpen))
  const id = (path: string) => `${base}-${path.replace(/\./g, '-')}`
  const update = (change: Change) => {
    const next = structuredClone(value)
    change(next)
    onChange(next)
  }
  const invalid = (path: string) => ({
    'aria-invalid': errors[path] ? true : undefined,
    'aria-describedby': errors[path] ? `${id(path)}-error` : undefined,
  })
  const withErrors = new Set(Object.keys(errors).map(sectionOf))
  const isOpen = (section: SectionName) => open.has(section) || withErrors.has(section)
  const toggle = (section: SectionName) =>
    setOpen((current) => {
      const next = new Set(current)
      if (isOpen(section)) next.delete(section)
      else next.add(section)
      return next
    })

  const meterLabels = value.meters.map((m) => m.label.trim()).filter(Boolean)
  const meterOptions = (except?: string) =>
    meterLabels.filter((label) => label !== except).map((label) => ({ value: label, name: label }))
  const others = Object.entries(errors).filter(([path]) => !SHOWN.test(path))
  const shortHash = value.source ? value.source.document.slice(0, 12) : null
  const none = (list: string[]) => (list.length ? list.join(', ') : 'none')

  return (
    <FormContext.Provider value={{ value, errors, marks, ghosts, id, invalid, update, isOpen, toggle }}>
      <div className="space-y-4">
        {keyEntry ? (
          <KeyFields entry={keyEntry} errors={errors} id={id} />
        ) : (
          <dl data-testid="label-source" className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-0.5 text-sm">
            <dt className="text-muted-foreground">Operator</dt>
            <dd className="min-w-0 break-words">{value.operator}</dd>
            <dt className="text-muted-foreground">Concept</dt>
            <dd>{value.number}</dd>
            <dt className="text-muted-foreground">Source</dt>
            <dd className="min-w-0" title={value.source?.document}>
              {value.source ? `${shortHash}…, page ${value.source.page}` : 'none'}
            </dd>
          </dl>
        )}

        <Section name="title" title="Title" summary={value.title || 'none'}>
          <Text path="title" name="Title" text={value.title} multiline onText={(text) => update((d) => void (d.title = text))} />
        </Section>

        <Section name="applications" title="Applications" summary={none(value.applications)}>
          <TextList field="applications" noun="application" />
        </Section>

        <Section
          name="meters"
          title="Meters"
          summary={none(value.meters.map((m) => `${m.label || '?'} ${m.purpose || '?'}`))}
        >
          <ErrorText id={`${id('meters')}-error`} error={errors.meters} />
          {value.meters.length ? (
            <div aria-hidden="true" className={`${ROW.metersHead} ${HEAD} px-2`}>
              <span>Label</span>
              <span>Purpose</span>
              <span>Upstream</span>
              <span />
            </div>
          ) : null}
          {value.meters.map((meter, i) => {
            const at = `meters.${i}`
            const name = `Meter ${i + 1}`
            return (
              <div key={i} className="space-y-2 rounded-[2px] border border-line bg-raise/60 p-2">
                <Row path={at} grid={ROW.meters} kind="meters">
                  <Text
                    path={`${at}.label`}
                    name={`${name} label`}
                    narrow="Label"
                    text={meter.label}
                    onText={(text) => update((d) => void (d.meters[i].label = text))}
                  />
                  <Choice
                    path={`${at}.purpose`}
                    name={`${name} purpose`}
                    narrow="Purpose"
                    choice={meter.purpose}
                    onChoice={(choice) => update((d) => void (d.meters[i].purpose = choice))}
                    options={PURPOSES.map((p) => ({ value: p, name: p }))}
                    empty="Choose…"
                    meanings={PURPOSE_MEANINGS}
                  />
                  <Remove
                    what={`meter ${i + 1}`}
                    className="col-start-3 row-start-1 sm:col-start-4"
                    onRemove={() => update((d) => void d.meters.splice(i, 1))}
                  />
                  <div className="col-span-2 min-w-0 sm:col-span-1 sm:col-start-3 sm:row-start-1">
                    <Choice
                      path={`${at}.upstream`}
                      name={`${name} upstream`}
                      narrow="Upstream"
                      choice={meter.upstream ?? ''}
                      onChoice={(choice) => update((d) => void (d.meters[i].upstream = choice || null))}
                      options={meterOptions(meter.label.trim())}
                      empty="Grid connection"
                    />
                  </div>
                </Row>
                <Marked path={`${at}.directions`} className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
                  <span className="text-muted-foreground">Directions</span>
                  {DIRECTIONS.map((direction) => (
                    <label key={direction} className="flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        className="size-4 accent-primary"
                        checked={meter.directions.includes(direction)}
                        onChange={(event) =>
                          update((d) => {
                            const kept = d.meters[i].directions.filter((x) => x !== direction)
                            d.meters[i].directions = event.target.checked ? [...kept, direction] : kept
                          })
                        }
                        {...invalid(`${at}.directions`)}
                      />
                      <Hidden>{name}</Hidden>
                      {direction}
                    </label>
                  ))}
                </Marked>
                <ErrorText id={`${id(`${at}.directions`)}-error`} error={errors[`${at}.directions`]} />
                <Marked path={`${at}.types`} className="space-y-2">
                  {meter.types.map((type, j) => (
                    <div key={j} className={ROW.types}>
                      <Text
                        path={`${at}.types.${j}.band`}
                        name={`${name} type ${j + 1} band`}
                        narrow="Band"
                        text={type.band}
                        placeholder="Band, e.g. <= 100 kW"
                        onText={(text) => update((d) => void (d.meters[i].types[j].band = text))}
                      />
                      <Text
                        path={`${at}.types.${j}.type`}
                        name={`${name} type ${j + 1} type`}
                        narrow="Meter type"
                        text={type.type}
                        placeholder="Meter type"
                        onText={(text) => update((d) => void (d.meters[i].types[j].type = text))}
                      />
                      <Remove
                        what={`type ${j + 1} of meter ${i + 1}`}
                        onRemove={() => update((d) => void d.meters[i].types.splice(j, 1))}
                      />
                    </div>
                  ))}
                  <Button
                    type="button"
                    variant="ghost"
                    size="xs"
                    onClick={() => update((d) => void d.meters[i].types.push({ band: '', type: '' }))}
                  >
                    Add type<Hidden> to meter {i + 1}</Hidden>
                  </Button>
                </Marked>
              </div>
            )
          })}
          <Ghosts section="meters" />
          <Add what="meter" onAdd={() => update((d) => void d.meters.push(emptyMeter()))} />
        </Section>

        <Section
          name="components"
          title="Components"
          summary={none(value.components.map((c) => `${c.kind || '?'} on ${c.attached_to || '?'}`))}
        >
          <Rule rule={RULES.components} />
          {value.components.length ? (
            <div aria-hidden="true" className={`${ROW.componentsHead} ${HEAD}`}>
              <span>Kind</span>
              <span>Attached to</span>
              <span />
            </div>
          ) : null}
          {value.components.map((component, i) => {
            const name = `Component ${i + 1}`
            return (
              <Row key={i} path={`components.${i}`} grid={ROW.components} kind="components">
                <Choice
                  path={`components.${i}.kind`}
                  name={`${name} kind`}
                  choice={component.kind}
                  onChoice={(choice) => update((d) => void (d.components[i].kind = choice))}
                  options={COMPONENT_KINDS.map((k) => ({
                    value: k.value,
                    name: k.name === k.value ? k.value : `${k.value} – ${k.name}`,
                  }))}
                  empty="Choose…"
                  meanings={COMPONENT_MEANINGS}
                />
                <Choice
                  path={`components.${i}.attached_to`}
                  name={`${name} attached to`}
                  choice={component.attached_to}
                  onChoice={(choice) => update((d) => void (d.components[i].attached_to = choice))}
                  options={meterOptions()}
                  empty="Choose a meter…"
                />
                <Remove what={`component ${i + 1}`} onRemove={() => update((d) => void d.components.splice(i, 1))} />
              </Row>
            )
          })}
          <Ghosts section="components" />
          <Add what="component" onAdd={() => update((d) => void d.components.push({ kind: '', attached_to: '' }))} />
        </Section>

        <Section name="formulas" title="Formulas" summary={none(value.formulas.map((f) => f.expression || '?'))}>
          {value.formulas.length ? (
            <div aria-hidden="true" className={`${ROW.formulasHead} ${HEAD}`}>
              <span>Expression</span>
              <span>Provenance</span>
              <span />
            </div>
          ) : null}
          {value.formulas.map((formula, i) => {
            const name = `Formula ${i + 1}`
            return (
              <Row key={i} path={`formulas.${i}`} grid={ROW.formulas} kind="formulas">
                <Text
                  path={`formulas.${i}.expression`}
                  name={`${name} expression`}
                  text={formula.expression}
                  multiline
                  onText={(text) => update((d) => void (d.formulas[i].expression = text))}
                />
                <Choice
                  path={`formulas.${i}.provenance`}
                  name={`${name} provenance`}
                  choice={formula.provenance}
                  onChoice={(choice) => update((d) => void (d.formulas[i].provenance = choice))}
                  options={FORMULA_PROVENANCES.map((p) => ({ value: p, name: p }))}
                  empty="Choose…"
                />
                <Remove what={`formula ${i + 1}`} onRemove={() => update((d) => void d.formulas.splice(i, 1))} />
              </Row>
            )
          })}
          <Ghosts section="formulas" />
          <Add what="formula" onAdd={() => update((d) => void d.formulas.push({ expression: '', provenance: '' }))} />
        </Section>

        <Section name="lbs" title="LBS codes" summary={none(value.lbs.map((l) => l.code || '?'))}>
          {value.lbs.length ? (
            <div aria-hidden="true" className={`${ROW.lbsHead} ${HEAD} px-2`}>
              <span>Code, as printed</span>
              <span>Provenance</span>
              <span />
            </div>
          ) : null}
          {value.lbs.map((lbs, i) => {
            const name = `LBS ${i + 1}`
            return (
              <div key={i} className="space-y-2 rounded-[2px] border border-line bg-raise/60 p-2">
                <Row path={`lbs.${i}`} grid={ROW.lbs} kind="lbs">
                  <Text
                    path={`lbs.${i}.code`}
                    name={`${name} code`}
                    narrow="Code, as printed"
                    text={lbs.code}
                    placeholder="e.g. 9992 00000 003 4"
                    onText={(text) => update((d) => void (d.lbs[i].code = text))}
                  />
                  <Choice
                    path={`lbs.${i}.provenance`}
                    name={`${name} provenance`}
                    narrow="Provenance"
                    choice={lbs.provenance}
                    onChoice={(choice) => update((d) => void (d.lbs[i].provenance = choice))}
                    options={LBS_PROVENANCES.map((p) => ({ value: p, name: p }))}
                    empty="Choose…"
                  />
                  <Remove what={`LBS ${i + 1}`} onRemove={() => update((d) => void d.lbs.splice(i, 1))} />
                </Row>
                <div className="grid gap-2 sm:grid-cols-2">
                  <Text
                    path={`lbs.${i}.condition`}
                    name={`${name} condition (optional)`}
                    text={lbs.condition}
                    multiline
                    placeholder="Condition (optional)"
                    onText={(text) => update((d) => void (d.lbs[i].condition = text))}
                  />
                  <Text
                    path={`lbs.${i}.rationale`}
                    name={`${name} rationale`}
                    text={lbs.rationale}
                    multiline
                    placeholder="Rationale"
                    onText={(text) => update((d) => void (d.lbs[i].rationale = text))}
                  />
                </div>
              </div>
            )
          })}
          <Ghosts section="lbs" />
          <Add
            what="LBS code"
            onAdd={() => update((d) => void d.lbs.push({ code: '', condition: '', provenance: '', rationale: '' }))}
          />
        </Section>

        <Section name="footnotes" title="Footnotes" summary={plural(value.footnotes.length, 'footnote')}>
          <TextList field="footnotes" noun="footnote" />
        </Section>

        {others.length > 0 ? (
          <ul role="alert" className="list-disc space-y-1 pl-5 text-sm text-destructive">
            {others.map(([path, message]) => (
              <li key={path}>{path ? `${path}: ${message}` : message}</li>
            ))}
          </ul>
        ) : null}

        <details className="text-sm">
          <summary className="w-fit cursor-pointer text-muted-foreground">Show JSON</summary>
          <pre data-testid="label-json" className="mt-2 overflow-x-auto rounded-[2px] border border-line bg-raise p-2 font-mono text-xs">
            {JSON.stringify(keyEntry ? withKey(toLabel(value), keyEntry.value) : toLabel(value), null, 2)}
          </pre>
        </details>
      </div>
    </FormContext.Provider>
  )
}
