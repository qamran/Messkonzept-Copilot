import { useId, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import type { Battery, FactKey, FeedIn, Inverter, Modul14a, Pv, SiteFacts, Sve, SveType } from '@/lib/advisor'

// MKC-36: the extracted facts, to confirm as they are or after an edit (feature 52).
// MKC-315: the edit form covers every fact the matcher uses.
// MKC-317: the plant count and the delimitation measurement (nested, as the battery inverter).

const SVE_LABELS: Record<SveType, string> = {
  heat_pump: 'Heat pump',
  wallbox: 'Wallbox',
  other: 'Other consumer',
}

const NOT_STATED = 'not stated'

function pvLine(pv: Pv | null): string {
  if (pv === null) return 'PV: none'
  const size = pv.kwp === null ? `size ${NOT_STATED}` : `${pv.kwp} kWp`
  const feedIn = pv.feed_in === null ? `feed-in ${NOT_STATED}` : `${pv.feed_in} feed-in`
  const meter =
    pv.generation_metered === null
      ? `generation meter ${NOT_STATED}`
      : pv.generation_metered
        ? 'own generation meter'
        : 'no own generation meter'
  const parts = [size, feedIn, meter]
  if (pv.several_plants === true) parts.push('several generation plants')
  if (pv.several_plants === false) parts.push('one generation plant')
  if (pv.delimitation === true) parts.push('delimitation measurement')
  if (pv.delimitation === false) parts.push('no delimitation measurement')
  return `PV: ${parts.join(', ')}`
}

function batteryLine(battery: Battery | null): string {
  if (battery === null || !battery.present) return 'Battery: none'
  return battery.inverter === null ? `Battery: inverter ${NOT_STATED}` : `Battery: ${battery.inverter} inverter`
}

function sveLine(sve: Sve): string {
  const module = sve.modul14a === null ? `§14a module ${NOT_STATED}` : `§14a Modul ${sve.modul14a}`
  return `${SVE_LABELS[sve.type]}: ${module}`
}

function FactsView({ facts }: { facts: SiteFacts }) {
  return (
    <ul className="space-y-1">
      <li>{pvLine(facts.pv)}</li>
      <li>{batteryLine(facts.battery)}</li>
      {facts.sve.length === 0 ? (
        <li>Controllable consumers (§14a): none</li>
      ) : (
        facts.sve.map((sve, index) => <li key={index}>{sveLine(sve)}</li>)
      )}
      <li>Further households: {facts.extra_households ?? NOT_STATED}</li>
    </ul>
  )
}

interface ChoiceProps {
  label: string
  value: string
  options: string[]
  onChange: (value: string) => void
  /** Offer "not stated" (an empty value); the PV system and the device type do not. */
  notStated?: boolean
  labels?: Record<string, string>
}

/** A native select: an empty value means "not stated". */
function Choice({ label, value, options, onChange, notStated = true, labels }: ChoiceProps) {
  const id = useId()
  return (
    <div className="flex items-center gap-2">
      <label htmlFor={id} className="w-48">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="rounded-md border bg-background px-2 py-1"
      >
        {notStated && <option value="">{NOT_STATED}</option>}
        {options.map((option) => (
          <option key={option} value={option}>
            {labels?.[option] ?? option}
          </option>
        ))}
      </select>
    </div>
  )
}

const NO_PV: Pv = { kwp: null, feed_in: null, generation_metered: null }

/** `unknown` with `add` listed (once) and `remove` taken out; other keys stay in order. */
function listed(unknown: FactKey[], add: FactKey[], remove: FactKey[]): FactKey[] {
  const kept = unknown.filter((key) => !remove.includes(key))
  return [...kept, ...add.filter((key) => !kept.includes(key))]
}

function yesNo(value: boolean | null): string {
  return value === null ? '' : value ? 'yes' : 'no'
}

/** MKC-315: every fact the matcher uses. A value takes its fact out of `unknown`; "not
 * stated" puts it in, so the follow-up questions still ask it. */
function FactsEdit({ facts, onChange }: { facts: SiteFacts; onChange: (facts: SiteFacts) => void }) {
  const householdsId = useId()
  const { pv, battery } = facts
  const set = (changes: Partial<SiteFacts>, add: FactKey[], remove: FactKey[]) =>
    onChange({ ...facts, ...changes, unknown: listed(facts.unknown, add, remove) })
  const batteryValue =
    battery !== null ? yesNo(battery.present) : facts.unknown.includes('battery.present') ? '' : 'no'

  return (
    <div className="space-y-2">
      <Choice
        label="PV system"
        value={pv === null ? 'no' : 'yes'}
        options={['yes', 'no']}
        notStated={false}
        onChange={(value) =>
          value === 'yes'
            ? set({ pv: pv ?? NO_PV }, pv === null ? ['pv.generation_metered'] : [], [])
            : set({ pv: null }, [], ['pv.kwp', 'pv.feed_in', 'pv.generation_metered'])
        }
      />
      {pv !== null && (
        <>
          <Choice
            label="PV feed-in"
            value={pv.feed_in ?? ''}
            options={['surplus', 'full']}
            onChange={(value) =>
              set(
                { pv: { ...pv, feed_in: (value || null) as FeedIn | null } },
                value ? [] : ['pv.feed_in'],
                value ? ['pv.feed_in'] : [],
              )
            }
          />
          <Choice
            label="Own generation meter"
            value={yesNo(pv.generation_metered)}
            options={['yes', 'no']}
            onChange={(value) =>
              set(
                { pv: { ...pv, generation_metered: value ? value === 'yes' : null } },
                value ? [] : ['pv.generation_metered'],
                value ? ['pv.generation_metered'] : [],
              )
            }
          />
          {pv.generation_metered === true && (
            <Choice
              label="Several generation plants"
              value={yesNo(pv.several_plants ?? null)}
              options={['yes', 'no']}
              onChange={(value) =>
                set(
                  { pv: { ...pv, several_plants: value ? value === 'yes' : null } },
                  value ? [] : ['pv.several_plants'],
                  value ? ['pv.several_plants'] : [],
                )
              }
            />
          )}
          {pv.generation_metered === true && pv.several_plants === true && (
            <Choice
              label="Delimitation measurement"
              value={yesNo(pv.delimitation ?? null)}
              options={['yes', 'no']}
              onChange={(value) =>
                set(
                  { pv: { ...pv, delimitation: value ? value === 'yes' : null } },
                  value ? [] : ['pv.delimitation'],
                  value ? ['pv.delimitation'] : [],
                )
              }
            />
          )}
        </>
      )}
      <Choice
        label="Battery"
        value={batteryValue}
        options={['yes', 'no']}
        onChange={(value) => {
          if (value === 'yes') {
            set({ battery: { present: true, inverter: battery?.inverter ?? null } }, [], ['battery.present'])
          } else if (value === 'no') {
            set({ battery: { present: false, inverter: null } }, [], ['battery.present', 'battery.inverter'])
          } else {
            set({ battery: null }, ['battery.present'], ['battery.inverter'])
          }
        }}
      />
      {battery !== null && battery.present && (
        <Choice
          label="Battery inverter"
          value={battery.inverter ?? ''}
          options={['shared', 'separate']}
          onChange={(value) =>
            set(
              { battery: { ...battery, inverter: (value || null) as Inverter | null } },
              value ? [] : ['battery.inverter'],
              value ? ['battery.inverter'] : [],
            )
          }
        />
      )}
      {facts.sve.map((sve, index) => {
        const change = (item: Sve) => set({ sve: facts.sve.map((old, i) => (i === index ? item : old)) }, [], [])
        return (
          <div key={index} className="space-y-2 rounded-md border p-2">
            <Choice
              label="§14a device type"
              value={sve.type}
              options={['heat_pump', 'wallbox', 'other']}
              labels={SVE_LABELS}
              notStated={false}
              onChange={(value) => change({ ...sve, type: value as SveType })}
            />
            <Choice
              label={`§14a module (${SVE_LABELS[sve.type]})`}
              value={sve.modul14a === null ? '' : String(sve.modul14a)}
              options={['1', '2']}
              onChange={(value) => change({ ...sve, modul14a: value ? (Number(value) as Modul14a) : null })}
            />
            <Button
              type="button"
              variant="outline"
              onClick={() => set({ sve: facts.sve.filter((_, i) => i !== index) }, [], [])}
            >
              Remove §14a device
            </Button>
          </div>
        )
      })}
      <Button
        type="button"
        variant="outline"
        onClick={() => set({ sve: [...facts.sve, { type: 'heat_pump', modul14a: null }] }, [], [])}
      >
        Add §14a device
      </Button>
      <div className="flex items-center gap-2">
        <label htmlFor={householdsId} className="w-48">
          Further households
        </label>
        <input
          id={householdsId}
          type="number"
          min={0}
          step={1}
          value={facts.extra_households ?? ''}
          onChange={(event) => {
            const text = event.target.value
            const count = Number(text)
            if (text === '') set({ extra_households: null }, ['extra_households'], [])
            else if (Number.isInteger(count) && count >= 0) set({ extra_households: count }, [], ['extra_households'])
          }}
          className="w-24 rounded-md border bg-background px-2 py-1"
        />
      </div>
    </div>
  )
}

interface FactsCardProps {
  facts: SiteFacts
  onConfirm: (facts: SiteFacts) => void
}

/** The facts as extracted; an out-of-scope site shows its notes and nothing to confirm. */
export function FactsCard({ facts, onConfirm }: FactsCardProps) {
  const [draft, setDraft] = useState(facts)
  const [editing, setEditing] = useState(false)

  if (facts.out_of_scope.length > 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Not covered</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-1">
            {facts.out_of_scope.map((note) => (
              <li key={note.reason}>{note.message}</li>
            ))}
          </ul>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Site facts</CardTitle>
      </CardHeader>
      <CardContent>{editing ? <FactsEdit facts={draft} onChange={setDraft} /> : <FactsView facts={draft} />}</CardContent>
      <CardFooter className="gap-2">
        {!editing && (
          <Button variant="outline" onClick={() => setEditing(true)}>
            Edit
          </Button>
        )}
        <Button onClick={() => onConfirm(draft)}>Confirm</Button>
      </CardFooter>
    </Card>
  )
}
