import { useId, useState, type ReactNode } from 'react'
import { Plus, X } from 'lucide-react'

import { Button } from '@/components/ui/button'
import type { LbsOption, RuleBody, RuleWhen } from '@/lib/advisorRules'
import { COMPONENT_KINDS, PURPOSES } from '@/lib/messkonzept'

// MKC-307: the edit mode of the open rule. It appears only on "Edit". Selected LBS codes are
// chips, the full Codeliste is in a searchable picker, meters and components are compact toggles.
// The field labels are the MKC-37 ones.
// MKC-595.10 (canvas B): the same native controls, restyled: square 2 px corners, control
// borders, amber checkboxes and mono LBS codes.

type YesNo = '' | 'yes' | 'no'

function yesNo(value: boolean | null): YesNo {
  return value === null ? '' : value ? 'yes' : 'no'
}

function fromYesNo(value: string): boolean | null {
  return value === '' ? null : value === 'yes'
}

function toggle(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value]
}

function Field({ label, children }: { label: string; children: (id: string) => ReactNode }) {
  const id = useId()
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-xs font-medium text-muted-foreground">
        {label}
      </label>
      {children(id)}
    </div>
  )
}

const INPUT =
  'min-h-8 w-full rounded-[2px] border border-control bg-background px-2 py-1 text-sm text-foreground caret-signal-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring max-sm:min-h-11'

const OUTLINE = 'rounded-[2px] border-control bg-transparent font-semibold hover:bg-selected dark:border-control dark:bg-transparent'

function Choice(props: { label: string; value: string; options: Array<[string, string]>; onChange: (value: string) => void }) {
  return (
    <Field label={props.label}>
      {(id) => (
        <select id={id} value={props.value} onChange={(event) => props.onChange(event.target.value)} className={INPUT}>
          <option value="">Any</option>
          {props.options.map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </select>
      )}
    </Field>
  )
}

const YES_NO: Array<[string, string]> = [
  ['yes', 'Yes'],
  ['no', 'No'],
]

/** A group of compact toggles: each a checkbox inside a pill. */
function Toggles(props: { legend: string; options: Array<[string, string]>; checked: string[]; onToggle: (value: string) => void }) {
  return (
    <fieldset className="space-y-1.5">
      <legend className="text-xs font-medium text-muted-foreground">{props.legend}</legend>
      <div className="flex flex-wrap gap-1.5">
        {props.options.map(([value, text]) => (
          <label
            key={value}
            className="flex min-h-8 cursor-pointer items-center gap-2 rounded-[2px] border border-control px-2.5 text-xs hover:bg-selected has-checked:border-foreground has-checked:font-semibold has-focus-visible:outline-2 has-focus-visible:outline-offset-1 has-focus-visible:outline-ring max-sm:min-h-11"
          >
            <input type="checkbox" className="size-3.5 accent-signal" checked={props.checked.includes(value)} onChange={() => props.onToggle(value)} />
            {text}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

const PURPOSE_OPTIONS: Array<[string, string]> = PURPOSES.map((p) => [p, p])
const KIND_OPTIONS: Array<[string, string]> = COMPONENT_KINDS.map((k) => [k.value, `${k.value} ${k.name}`])

/** The selected codes as chips; "Add LBS code" opens a searchable list of the whole Codeliste. */
function LbsCodes({ lbs, selected, onToggle }: { lbs: LbsOption[]; selected: string[]; onToggle: (code: string) => void }) {
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const pickerId = useId()
  const name = (code: string) => lbs.find((o) => o.code === code)?.bezeichnung ?? ''
  const term = search.trim().toLowerCase()
  const shown = lbs.filter((o) => !term || o.code.includes(term) || o.bezeichnung.toLowerCase().includes(term))
  return (
    <div className="space-y-1.5">
      <p className="text-xs font-medium text-muted-foreground">LBS codes</p>
      <ul className="flex flex-wrap gap-1.5">
        {selected.map((code) => (
          <li key={code} className="flex min-h-7 items-center gap-2 rounded-[2px] border border-control bg-background pl-2 text-xs">
            <span className="font-mono font-semibold tabular-nums">{code}</span>
            <span lang="de" className="text-muted-foreground">
              {name(code)}
            </span>
            <button
              type="button"
              aria-label={`Remove ${code}`}
              onClick={() => onToggle(code)}
              className="inline-flex min-h-7 min-w-7 items-center justify-center border-l border-control hover:bg-selected focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring max-sm:min-h-11 max-sm:min-w-11"
            >
              <X className="size-3" />
            </button>
          </li>
        ))}
      </ul>
      <Button type="button" variant="outline" size="sm" className={OUTLINE} aria-expanded={open} aria-controls={open ? pickerId : undefined} onClick={() => setOpen(!open)}>
        <Plus /> Add LBS code
      </Button>
      {open && (
        <div id={pickerId} className="max-w-xl space-y-2 rounded-[2px] border border-control p-2">
          <label className="block text-xs font-medium text-muted-foreground">
            Search LBS codes
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Code or name"
              className={`${INPUT} mt-1 font-normal text-foreground`}
            />
          </label>
          <div className="max-h-48 space-y-0.5 overflow-y-auto">
            {shown.map((o) => (
              <label key={o.code} className="flex items-start gap-2 px-1 py-1 text-xs hover:bg-selected">
                <input type="checkbox" className="mt-0.5 accent-signal" checked={selected.includes(o.code)} onChange={() => onToggle(o.code)} />
                <span>
                  <span className="font-mono font-semibold tabular-nums">{o.code}</span> {o.bezeichnung}
                </span>
              </label>
            ))}
            {shown.length === 0 && <p className="px-1 text-xs text-muted-foreground">No code matches the search.</p>}
          </div>
        </div>
      )}
    </div>
  )
}

/** The edit form of the open rule. */
export function RuleFields({ body, lbs, onChange }: { body: RuleBody; lbs: LbsOption[]; onChange: (body: RuleBody) => void }) {
  const w = body.when
  function setWhen<K extends keyof RuleWhen>(key: K, value: RuleWhen[K]) {
    onChange({ ...body, when: { ...body.when, [key]: value } })
  }
  function toggleNeed(key: keyof RuleBody['concept'], value: string) {
    onChange({ ...body, concept: { ...body.concept, [key]: toggle(body.concept[key], value) } })
  }
  return (
    <div className="space-y-4">
      <Field label="Title">
        {(id) => <input id={id} value={body.title} onChange={(event) => onChange({ ...body, title: event.target.value })} className={INPUT} />}
      </Field>
      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(150px,100%),1fr))] gap-3">
        <Choice label="PV" value={yesNo(w.pv)} options={YES_NO} onChange={(v) => setWhen('pv', fromYesNo(v))} />
        <Choice
          label="Feed-in"
          value={w.feed_in ?? ''}
          options={[
            ['surplus', 'Surplus'],
            ['full', 'Full'],
          ]}
          onChange={(v) => setWhen('feed_in', v === '' ? null : (v as 'surplus' | 'full'))}
        />
        <Choice label="Generation metered" value={yesNo(w.generation_metered)} options={YES_NO} onChange={(v) => setWhen('generation_metered', fromYesNo(v))} />
        <Choice
          label="Several generation plants"
          value={yesNo(w.several_plants ?? null)}
          options={YES_NO}
          onChange={(v) => setWhen('several_plants', fromYesNo(v))}
        />
        <Choice
          label="Delimitation measurement"
          value={yesNo(w.delimitation ?? null)}
          options={YES_NO}
          onChange={(v) => setWhen('delimitation', fromYesNo(v))}
        />
        <Choice label="Battery" value={yesNo(w.battery)} options={YES_NO} onChange={(v) => setWhen('battery', fromYesNo(v))} />
        <Choice
          label="Battery inverter"
          value={w.battery_inverter ?? ''}
          options={[
            ['shared', 'Shared with the PV'],
            ['separate', 'Its own'],
          ]}
          onChange={(v) => setWhen('battery_inverter', v === '' ? null : (v as 'shared' | 'separate'))}
        />
        <Choice label="Controllable consumer" value={yesNo(w.sve)} options={YES_NO} onChange={(v) => setWhen('sve', fromYesNo(v))} />
        <Choice
          label="§14a module"
          value={w.sve_modul14a === null ? '' : String(w.sve_modul14a)}
          options={[
            ['1', 'Modul 1'],
            ['2', 'Modul 2'],
          ]}
          onChange={(v) => setWhen('sve_modul14a', v === '' ? null : (Number(v) as 1 | 2))}
        />
        <Choice label="Extra households" value={yesNo(w.extra_households)} options={YES_NO} onChange={(v) => setWhen('extra_households', fromYesNo(v))} />
      </div>
      <LbsCodes lbs={lbs} selected={body.lbs} onToggle={(code) => onChange({ ...body, lbs: toggle(body.lbs, code) })} />
      <div className="grid gap-3 sm:grid-cols-2">
        <Toggles legend="Required meters" options={PURPOSE_OPTIONS} checked={body.concept.meter_purposes} onToggle={(v) => toggleNeed('meter_purposes', v)} />
        <Toggles legend="Excluded meters" options={PURPOSE_OPTIONS} checked={body.concept.no_meter_purposes} onToggle={(v) => toggleNeed('no_meter_purposes', v)} />
        <Toggles legend="Required components" options={KIND_OPTIONS} checked={body.concept.components} onToggle={(v) => toggleNeed('components', v)} />
        <Toggles legend="Excluded components" options={KIND_OPTIONS} checked={body.concept.no_components} onToggle={(v) => toggleNeed('no_components', v)} />
      </div>
    </div>
  )
}
