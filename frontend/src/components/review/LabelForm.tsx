import { createContext, type ReactNode, useContext, useId } from 'react'

import { Button } from '@/components/ui/button'
import {
  COMPONENT_KINDS,
  DIRECTIONS,
  emptyMeter,
  type FieldErrors,
  FORMULA_PROVENANCES,
  type LabelFormState,
  LBS_PROVENANCES,
  PURPOSES,
  toLabel,
} from '@/lib/messkonzept'

// MKC-30.10: a Messkonzept label as a form (the blind card; built so EntryCard's Edit can use it
// later). Controlled: the caller keeps the state, the errors (by field path) and the save.

const INPUT = 'w-full rounded-md border bg-background px-2 py-1 text-sm aria-[invalid=true]:border-destructive'
const SECTION = 'space-y-2 rounded-lg border p-3'

/** Field paths the form shows next to a field; any other error is listed at the end. */
const SHOWN =
  /^(title|meters|(applications|footnotes)\.\d+|meters\.\d+\.(label|purpose|directions|upstream|types\.\d+\.(band|type))|components\.\d+\.(kind|attached_to)|formulas\.\d+\.(expression|provenance)|lbs\.\d+\.(code|condition|provenance|rationale))$/

interface Props {
  value: LabelFormState
  onChange: (next: LabelFormState) => void
  errors: FieldErrors
  /** MKC-30.12: hints by field path or section (`title`, `meters.0.purpose`, `components`):
   * another reading shown next to the field; a hint never changes the value. */
  notes?: Record<string, string[]>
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

function Notes({ notes }: { notes?: string[] }) {
  if (!notes || notes.length === 0) return null
  return (
    <>
      {notes.map((note) => (
        <p key={note} className="text-xs text-amber-700 dark:text-amber-400">
          {note}
        </p>
      ))}
    </>
  )
}

function ErrorText({ id, error }: { id: string; error?: string }) {
  if (!error) return null
  return (
    <p id={id} className="text-xs text-destructive">
      {error}
    </p>
  )
}

interface FormContextValue {
  value: LabelFormState
  errors: FieldErrors
  notes: Record<string, string[]>
  id: (path: string) => string
  invalid: (path: string) => { 'aria-invalid': boolean | undefined; 'aria-describedby': string | undefined }
  update: (change: Change) => void
}

const FormContext = createContext<FormContextValue>(null as unknown as FormContextValue)

function Text({
  path,
  name,
  hidden,
  text,
  onText,
  placeholder,
}: {
  path: string
  name: string
  hidden?: string
  text: string
  onText: (text: string) => void
  placeholder?: string
}) {
  const { value, errors, notes, id, invalid } = useContext(FormContext)
  return (
    <div className="min-w-0 flex-1 space-y-1">
      <label htmlFor={id(path)} className="block text-xs font-medium">
        {hidden ? <Hidden>{hidden} </Hidden> : null}
        {name}
      </label>
      <input
        id={id(path)}
        className={INPUT}
        value={text}
        placeholder={placeholder ?? value.hints[path]}
        onChange={(event) => onText(event.target.value)}
        {...invalid(path)}
      />
      <Notes notes={notes[path]} />
      <ErrorText id={`${id(path)}-error`} error={errors[path]} />
    </div>
  )
}

function Choice({
  path,
  name,
  hidden,
  choice,
  onChoice,
  options,
  empty,
}: {
  path: string
  name: string
  hidden: string
  choice: string
  onChoice: (choice: string) => void
  options: ReadonlyArray<{ value: string; name: string }>
  empty: string
}) {
  const { errors, notes, id, invalid } = useContext(FormContext)
  return (
    <div className="min-w-0 flex-1 space-y-1">
      <label htmlFor={id(path)} className="block text-xs font-medium">
        <Hidden>{hidden} </Hidden>
        {name}
      </label>
      <select
        id={id(path)}
        className={INPUT}
        value={choice}
        onChange={(event) => onChoice(event.target.value)}
        {...invalid(path)}
      >
        <option value="">{empty}</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.name}
          </option>
        ))}
      </select>
      <Notes notes={notes[path]} />
      <ErrorText id={`${id(path)}-error`} error={errors[path]} />
    </div>
  )
}

function Remove({ what, onRemove }: { what: string; onRemove: () => void }) {
  return (
    <Button type="button" variant="ghost" size="sm" onClick={onRemove}>
      Remove<Hidden> {what}</Hidden>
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

/** MKC-30.14: the user's rulings (01.12.2026) on how to enter these fields, for every label. */
const HELP = {
  applications: 'One entry per bullet, verbatim as printed.',
  components:
    'Record a WR wherever the drawing shows the inverter symbol (a square split by a diagonal, with = and ~), ' +
    'one per symbol, even when the legend has no WR label.',
  footnotes:
    'One entry per marked footnote: the marker and all its continuation lines (the - bullets) in one entry, ' +
    'the marker (*1), *2)) at the start exactly as printed. One entry per unmarked note paragraph under the ' +
    'drawing. Verbatim: as printed, line breaks become single spaces. Not footnotes: the title, the ' +
    'Anwendung bullets, the LBS line and labels inside the drawing.',
} as const

function Help({ children }: { children: ReactNode }) {
  return <p className="text-xs text-muted-foreground">{children}</p>
}

function TextList({ field, noun }: { field: 'applications' | 'footnotes'; noun: string }) {
  const { value, notes, update } = useContext(FormContext)
  const items = value[field]
  const Noun = noun[0].toUpperCase() + noun.slice(1)
  return (
    <section className={SECTION}>
      <h3 className="text-sm font-semibold">{Noun}s</h3>
      <Help>{HELP[field]}</Help>
      <Notes notes={notes[field]} />
      {items.length === 0 ? <p className="text-xs text-muted-foreground">None yet.</p> : null}
      {items.map((item, i) => (
        <div key={i} className="flex items-end gap-2">
          <Text
            path={`${field}.${i}`}
            name={`${Noun} ${i + 1}`}
            text={item}
            onText={(text) => update((d) => void (d[field][i] = text))}
          />
          <Remove what={`${noun} ${i + 1}`} onRemove={() => update((d) => void d[field].splice(i, 1))} />
        </div>
      ))}
      <Add what={noun} onAdd={() => update((d) => void d[field].push(''))} />
    </section>
  )
}

export function LabelForm({ value, onChange, errors, notes = {} }: Props) {
  const base = useId()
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

  const meterLabels = value.meters.map((m) => m.label.trim()).filter(Boolean)
  const meterOptions = (except?: string) =>
    meterLabels.filter((label) => label !== except).map((label) => ({ value: label, name: label }))
  const others = Object.entries(errors).filter(([path]) => !SHOWN.test(path))
  const shortHash = value.source ? value.source.document.slice(0, 12) : null

  return (
    <FormContext.Provider value={{ value, errors, notes, id, invalid, update }}>
    <div className="space-y-3">
      <dl data-testid="label-source" className="grid grid-cols-[auto_1fr] gap-x-3 text-xs text-muted-foreground">
        <dt>Operator</dt>
        <dd className="font-mono">{value.operator}</dd>
        <dt>Number</dt>
        <dd className="font-mono">{value.number}</dd>
        <dt>Source</dt>
        <dd className="font-mono" title={value.source?.document}>
          {value.source ? `${shortHash}…, page ${value.source.page}` : 'none'}
        </dd>
      </dl>

      <Text path="title" name="Title" text={value.title} onText={(text) => update((d) => void (d.title = text))} />

      <TextList field="applications" noun="application" />

      <section className={SECTION}>
        <h3 className="text-sm font-semibold">Meters</h3>
        <Notes notes={notes.meters} />
        <ErrorText id={`${id('meters')}-error`} error={errors.meters} />
        {value.meters.map((meter, i) => {
          const at = `meters.${i}`
          const name = `Meter ${i + 1}`
          return (
            <fieldset key={i} className="space-y-2 rounded-md border p-2">
              <legend className="px-1 text-xs font-semibold">{name}</legend>
              <div className="flex flex-col gap-2 sm:flex-row">
                <Text
                  path={`${at}.label`}
                  name="label"
                  hidden={name}
                  text={meter.label}
                  onText={(text) => update((d) => void (d.meters[i].label = text))}
                />
                <Choice
                  path={`${at}.purpose`}
                  name="purpose"
                  hidden={name}
                  choice={meter.purpose}
                  onChoice={(choice) => update((d) => void (d.meters[i].purpose = choice))}
                  options={PURPOSES.map((p) => ({ value: p, name: p }))}
                  empty="choose…"
                />
                <Choice
                  path={`${at}.upstream`}
                  name="upstream"
                  hidden={name}
                  choice={meter.upstream ?? ''}
                  onChoice={(choice) => update((d) => void (d.meters[i].upstream = choice || null))}
                  options={meterOptions(meter.label.trim())}
                  empty="grid connection"
                />
              </div>
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <span className="text-xs font-medium">Directions</span>
                {DIRECTIONS.map((direction) => (
                  <label key={direction} className="flex items-center gap-1">
                    <input
                      type="checkbox"
                      checked={meter.directions.includes(direction)}
                      onChange={(event) =>
                        update((d) => {
                          const kept = d.meters[i].directions.filter((x) => x !== direction)
                          d.meters[i].directions = event.target.checked ? [...kept, direction] : kept
                        })
                      }
                      {...invalid(`${at}.directions`)}
                    />
                    <Hidden>{name} </Hidden>
                    {direction}
                  </label>
                ))}
              </div>
              <Notes notes={notes[`${at}.directions`]} />
              <ErrorText id={`${id(`${at}.directions`)}-error`} error={errors[`${at}.directions`]} />
              <Notes notes={notes[`${at}.types`]} />
              {meter.types.map((type, j) => (
                <div key={j} className="flex flex-col gap-2 sm:flex-row sm:items-end">
                  <Text
                    path={`${at}.types.${j}.band`}
                    name={`type ${j + 1} band`}
                    hidden={name}
                    text={type.band}
                    placeholder="<= 100 kW"
                    onText={(text) => update((d) => void (d.meters[i].types[j].band = text))}
                  />
                  <Text
                    path={`${at}.types.${j}.type`}
                    name={`type ${j + 1} type`}
                    hidden={name}
                    text={type.type}
                    onText={(text) => update((d) => void (d.meters[i].types[j].type = text))}
                  />
                  <Remove
                    what={`type ${j + 1} of meter ${i + 1}`}
                    onRemove={() => update((d) => void d.meters[i].types.splice(j, 1))}
                  />
                </div>
              ))}
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => update((d) => void d.meters[i].types.push({ band: '', type: '' }))}
                >
                  Add type<Hidden> to meter {i + 1}</Hidden>
                </Button>
                <Remove what={`meter ${i + 1}`} onRemove={() => update((d) => void d.meters.splice(i, 1))} />
              </div>
            </fieldset>
          )
        })}
        <Add what="meter" onAdd={() => update((d) => void d.meters.push(emptyMeter()))} />
      </section>

      <section className={SECTION}>
        <h3 className="text-sm font-semibold">Components</h3>
        <Help>{HELP.components}</Help>
        <Notes notes={notes.components} />
        {value.components.map((component, i) => {
          const name = `Component ${i + 1}`
          return (
            <div key={i} className="flex flex-col gap-2 sm:flex-row sm:items-end">
              <Choice
                path={`components.${i}.kind`}
                name="kind"
                hidden={name}
                choice={component.kind}
                onChoice={(choice) => update((d) => void (d.components[i].kind = choice))}
                options={COMPONENT_KINDS.map((k) => ({
                  value: k.value,
                  name: k.name === k.value ? k.value : `${k.value} – ${k.name}`,
                }))}
                empty="choose…"
              />
              <Choice
                path={`components.${i}.attached_to`}
                name="attached to"
                hidden={name}
                choice={component.attached_to}
                onChoice={(choice) => update((d) => void (d.components[i].attached_to = choice))}
                options={meterOptions()}
                empty="choose a meter…"
              />
              <Remove what={`component ${i + 1}`} onRemove={() => update((d) => void d.components.splice(i, 1))} />
            </div>
          )
        })}
        <Add what="component" onAdd={() => update((d) => void d.components.push({ kind: '', attached_to: '' }))} />
      </section>

      <section className={SECTION}>
        <h3 className="text-sm font-semibold">Formulas</h3>
        <Notes notes={notes.formulas} />
        {value.formulas.map((formula, i) => {
          const name = `Formula ${i + 1}`
          return (
            <div key={i} className="flex flex-col gap-2 sm:flex-row sm:items-end">
              <Text
                path={`formulas.${i}.expression`}
                name="expression"
                hidden={name}
                text={formula.expression}
                onText={(text) => update((d) => void (d.formulas[i].expression = text))}
              />
              <Choice
                path={`formulas.${i}.provenance`}
                name="provenance"
                hidden={name}
                choice={formula.provenance}
                onChoice={(choice) => update((d) => void (d.formulas[i].provenance = choice))}
                options={FORMULA_PROVENANCES.map((p) => ({ value: p, name: p }))}
                empty="choose…"
              />
              <Remove what={`formula ${i + 1}`} onRemove={() => update((d) => void d.formulas.splice(i, 1))} />
            </div>
          )
        })}
        <Add what="formula" onAdd={() => update((d) => void d.formulas.push({ expression: '', provenance: '' }))} />
      </section>

      <section className={SECTION}>
        <h3 className="text-sm font-semibold">LBS codes</h3>
        <Notes notes={notes.lbs} />
        {value.lbs.map((lbs, i) => {
          const name = `LBS ${i + 1}`
          return (
            <fieldset key={i} className="space-y-2 rounded-md border p-2">
              <legend className="px-1 text-xs font-semibold">{name}</legend>
              <div className="flex flex-col gap-2 sm:flex-row">
                <Text
                  path={`lbs.${i}.code`}
                  name="code"
                  hidden={name}
                  text={lbs.code}
                  placeholder="as printed, e.g. 9992 00000 003 4"
                  onText={(text) => update((d) => void (d.lbs[i].code = text))}
                />
                <Choice
                  path={`lbs.${i}.provenance`}
                  name="provenance"
                  hidden={name}
                  choice={lbs.provenance}
                  onChoice={(choice) => update((d) => void (d.lbs[i].provenance = choice))}
                  options={LBS_PROVENANCES.map((p) => ({ value: p, name: p }))}
                  empty="choose…"
                />
              </div>
              <Text
                path={`lbs.${i}.condition`}
                name="condition (optional)"
                hidden={name}
                text={lbs.condition}
                placeholder="e.g. mit gemessener Erzeugung"
                onText={(text) => update((d) => void (d.lbs[i].condition = text))}
              />
              <Text
                path={`lbs.${i}.rationale`}
                name="rationale"
                hidden={name}
                text={lbs.rationale}
                onText={(text) => update((d) => void (d.lbs[i].rationale = text))}
              />
              <Remove what={`LBS ${i + 1}`} onRemove={() => update((d) => void d.lbs.splice(i, 1))} />
            </fieldset>
          )
        })}
        <Add
          what="LBS code"
          onAdd={() => update((d) => void d.lbs.push({ code: '', condition: '', provenance: '', rationale: '' }))}
        />
      </section>

      <TextList field="footnotes" noun="footnote" />

      {others.length > 0 ? (
        <ul role="alert" className="list-disc space-y-1 pl-5 text-sm text-destructive">
          {others.map(([path, message]) => (
            <li key={path}>{path ? `${path}: ${message}` : message}</li>
          ))}
        </ul>
      ) : null}

      <details className="text-xs">
        <summary className="cursor-pointer text-muted-foreground">Show JSON</summary>
        <pre data-testid="label-json" className="mt-2 overflow-x-auto rounded-md bg-muted p-2">
          {JSON.stringify(toLabel(value), null, 2)}
        </pre>
      </details>
    </div>
    </FormContext.Provider>
  )
}
