import { useUser } from '@clerk/react'
import { useEffect, useId, useState } from 'react'
import { ChevronDown, ChevronLeft, ChevronRight } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { KeyValueTable } from '@/components/ui/key-value-table'
import { OptionGroup } from '@/components/ui/option-group'
import { Panel } from '@/components/ui/panel'
import { StatusBadge } from '@/components/ui/status-badge'
import {
  conditionSentence,
  listLbs,
  listRules,
  needsSentence,
  sendToReview,
  verifyRule,
  type LbsOption,
  type RuleBody,
  type RuleRow,
} from '@/lib/advisorRules'
import { formatLocalDateTime } from '@/lib/dateTime'
import { byLeadingNumber } from '@/lib/naturalSort'
import { cn } from '@/lib/utils'

import { RuleFields } from './AdvisorRulesPage.form'

// MKC-37 (new ruling 1, decisions 108 to 110): the user reviews only the rule rows the two
// models disagree on (`needs_review`), never as JSON. Derived rows follow the catalogue; a
// machine-verified row can be sent to review, and is then verified here too.
// MKC-307: one rule at a time. A short list of the rules to review beside the open rule; the
// open rule reads as the source quote, the checker's reason and the drafted condition as one
// sentence, with "Verify" and "Edit". The form appears only on "Edit". The machine-verified
// rows sit in a section that starts collapsed.

// MKC-595.10 (canvas B): filter tabs (an `OptionGroup`) over the list, a status badge per rule,
// the open rule as a panel with its source (page and quote) in a key-value table on a reading
// surface, and the edit form's native controls restyled. The behaviour is MKC-307's.
// MKC-595.12 (the user's browser check, items 15 to 20): the rules in concept number order (the
// number their title starts with, as numbers); the quote in body text; the reading side wider than
// the drafted rule; the verification time as local "dd.MM.yyyy HH:mm"; the open rule only as tall
// as its content.

/** The canvas B buttons: the amber primary action and the outlined secondary one. */
const PRIMARY_BUTTON =
  'h-8 rounded-[2px] border-signal-edge bg-signal px-3 font-semibold text-on-signal hover:bg-signal-hover max-sm:h-11'
const SECONDARY_BUTTON =
  'h-8 rounded-[2px] border-control bg-transparent px-3 font-semibold text-foreground hover:bg-selected max-sm:h-11 dark:border-control dark:bg-transparent'

// MKC-311.1 (decision 138): the open rule's id lives in the URL (`?rule=<id>`), as the review
// page keeps its item (MKC-30.17). A remount (the admin guard renders nothing while Clerk loads,
// or a reload) then stays on the verified rule instead of opening the next one with an armed
// "Verify" at the same spot. The page is rendered without a router in its tests, so this reads
// and writes `window.location` directly.
function readRuleParam(): string | null {
  return new URLSearchParams(window.location.search).get('rule')
}

function writeRuleParam(id: string): void {
  const url = new URL(window.location.href)
  url.searchParams.set('rule', id)
  window.history.replaceState(window.history.state, '', url)
}

type SignedIn = ReturnType<typeof useUser>['user']

/** MKC-311.2: who verified a rule (MKC-393: or sent it to review), never the raw Clerk id.
 * Other admins' names would need Clerk's backend API, which the frontend does not call. */
function adminName(id: string | null, me: SignedIn): string {
  if (me && id === me.id) return me.fullName || me.primaryEmailAddress?.emailAddress || 'you'
  return id ? `another admin (…${id.slice(-4)})` : 'another admin'
}

function message(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}

function bodyOf(row: RuleRow): RuleBody {
  const w = row.when
  return {
    title: row.title,
    when: {
      pv: w.pv ?? null,
      feed_in: w.feed_in ?? null,
      generation_metered: w.generation_metered ?? null,
      // MKC-317: sent only when the row has them, so an MKC-37 row's body stays as it was.
      ...(w.several_plants !== undefined && { several_plants: w.several_plants }),
      ...(w.delimitation !== undefined && { delimitation: w.delimitation }),
      battery: w.battery ?? null,
      battery_inverter: w.battery_inverter ?? null,
      sve: w.sve ?? null,
      sve_modul14a: w.sve_modul14a ?? null,
      extra_households: w.extra_households ?? null,
    },
    lbs: [...row.lbs],
    concept: {
      meter_purposes: [...(row.concept.meter_purposes ?? [])],
      no_meter_purposes: [...(row.concept.no_meter_purposes ?? [])],
      components: [...(row.concept.components ?? [])],
      no_components: [...(row.concept.no_components ?? [])],
    },
  }
}

function Provenance({ row, me }: { row: RuleRow; me: SignedIn }) {
  const p = row.provenance
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-0.5 font-mono text-xs break-all text-muted-foreground">
      <span>Sources: {p.sources.join(', ')}</span>
      {p.drafted_by && <span>Drafted by {p.drafted_by}</span>}
      {p.checked_by && <span>Checked by {p.checked_by}</span>}
      {row.review_requested_by && <span>Sent to review by {adminName(row.review_requested_by, me)}</span>}
    </div>
  )
}

const ICON_BUTTON = 'rounded-[2px] border-control bg-transparent hover:bg-selected max-sm:size-11 dark:border-control dark:bg-transparent'

interface Position {
  index: number
  count: number
  onMove: (step: -1 | 1) => void
}

function Progress({ position }: { position: Position }) {
  return (
    <div className="ml-auto flex items-center gap-2 text-xs text-muted-foreground">
      <p>
        Rule {position.index + 1} of {position.count}
      </p>
      <div className="flex gap-1">
        <Button
          type="button"
          variant="outline"
          size="icon-sm"
          className={ICON_BUTTON}
          aria-label="Previous rule"
          disabled={position.index === 0}
          onClick={() => position.onMove(-1)}
        >
          <ChevronLeft />
        </Button>
        <Button
          type="button"
          variant="outline"
          size="icon-sm"
          className={ICON_BUTTON}
          aria-label="Next rule"
          disabled={position.index === position.count - 1}
          onClick={() => position.onMove(1)}
        >
          <ChevronRight />
        </Button>
      </div>
    </div>
  )
}

function OpenRule({ row, lbs, position, onVerified }: { row: RuleRow; lbs: LbsOption[]; position: Position; onVerified: (row: RuleRow) => void }) {
  const [editing, setEditing] = useState(false)
  const [body, setBody] = useState<RuleBody>(() => bodyOf(row))
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const { user } = useUser()
  const citation = row.provenance.citation
  const needs = needsSentence(row.concept)

  async function verify(sent: RuleBody) {
    setBusy(true)
    setError(null)
    try {
      onVerified(await verifyRule(row.id, sent))
      setEditing(false)
    } catch (caught) {
      setError(message(caught))
    } finally {
      setBusy(false)
    }
  }

  let actions
  if (row.status === 'human_verified' && row.verified_at) {
    actions = (
      <p className="text-sm font-medium">
        Verified by {adminName(row.verified_by, user)} at <time dateTime={row.verified_at}>{formatLocalDateTime(row.verified_at)}</time>
      </p>
    )
  } else if (editing) {
    actions = (
      <div className="flex flex-wrap gap-2">
        <Button type="button" className={PRIMARY_BUTTON} onClick={() => verify(body)} disabled={busy}>
          Verify
        </Button>
        <Button
          type="button"
          variant="outline"
          className={SECONDARY_BUTTON}
          disabled={busy}
          onClick={() => {
            setBody(bodyOf(row))
            setEditing(false)
          }}
        >
          Cancel
        </Button>
      </div>
    )
  } else {
    actions = (
      <div className="flex flex-wrap gap-2">
        <Button type="button" className={PRIMARY_BUTTON} onClick={() => verify(bodyOf(row))} disabled={busy}>
          Verify
        </Button>
        <Button type="button" variant="outline" className={SECONDARY_BUTTON} onClick={() => setEditing(true)} disabled={busy}>
          Edit
        </Button>
      </div>
    )
  }

  return (
    <Panel label={row.title} right={<StatusBadge {...statusBadge(row)} />} bodyClassName="flex flex-wrap p-0">
      <div className="flex min-w-0 flex-[3_1_360px] flex-col gap-3 bg-read p-4 text-read-foreground">
        {citation && (
          <KeyValueTable
            rows={[
              { key: 'Source', value: `Operator document, page ${citation.page}` },
              {
                key: 'Quote',
                value: (
                  <blockquote lang="de" className="m-0 max-w-[65ch] leading-relaxed">
                    {citation.quote}
                  </blockquote>
                ),
              },
            ]}
          />
        )}
        {row.review_reason && (
          <p className="border border-dashed border-control bg-raise px-3 py-2 text-sm text-ink-2">Why it needs review: {row.review_reason}</p>
        )}
        <Provenance row={row} me={user} />
      </div>

      <div className="flex min-w-0 flex-[2_1_300px] flex-col gap-4 border-t border-line p-4 min-[860px]:border-t-0 min-[860px]:border-l">
        {editing ? (
          <RuleFields body={body} lbs={lbs} onChange={setBody} />
        ) : (
          <div className="space-y-1">
            <h3 className="text-xs font-medium text-muted-foreground">Drafted rule</h3>
            <p className="max-w-[60ch] text-base font-medium">{conditionSentence(row)}</p>
            {needs && <p className="text-sm text-muted-foreground">{needs}</p>}
          </div>
        )}

        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
          {actions}
          <Progress position={position} />
        </div>
      </div>
    </Panel>
  )
}

/** The badge of a rule's status in words: "Needs review" before, "Verified" after. */
function statusBadge(row: RuleRow) {
  if (row.status === 'human_verified') return { variant: 'done' as const, children: 'Verified' }
  if (row.status === 'machine_verified') return { variant: 'running' as const, children: 'Checked by two models' }
  return { variant: 'needsReview' as const, children: 'Needs review' }
}

type Filter = 'all' | 'review' | 'verified'

const FILTERS: Array<{ value: Filter; label: string; match: (row: RuleRow) => boolean }> = [
  { value: 'all', label: 'All', match: () => true },
  { value: 'review', label: 'Needs review', match: (row) => row.status !== 'human_verified' },
  { value: 'verified', label: 'Verified', match: (row) => row.status === 'human_verified' },
]

/** MKC-595.10: the tabs over the list; each names how many rules of the list it shows. */
function FilterTabs({ rows, value, onChange }: { rows: RuleRow[]; value: Filter; onChange: (value: Filter) => void }) {
  return (
    <OptionGroup
      label="Filter rules"
      name="advisor-rules-filter"
      value={value}
      onChange={(next) => onChange(next as Filter)}
      options={FILTERS.map((f) => ({ value: f.value, label: `${f.label} (${rows.filter(f.match).length})` }))}
    />
  )
}

function RuleList({ rows, filter, openId, onOpen }: { rows: RuleRow[]; filter: Filter; openId: string | undefined; onOpen: (id: string) => void }) {
  const headingId = useId()
  const match = FILTERS.find((f) => f.value === filter)?.match ?? (() => true)
  const listed = rows.filter(match)
  return (
    <div className="border border-line bg-card">
      <div className="panel-header">
        <h2 id={headingId} className="font-mono text-xs font-medium tracking-wider text-ink-2 uppercase">
          Rules to review
        </h2>
      </div>
      <ul aria-labelledby={headingId}>
        {listed.map((row) => {
          const current = row.id === openId
          return (
            <li key={row.id} className="border-b border-line last:border-b-0">
              <button
                type="button"
                aria-current={current ? 'true' : undefined}
                onClick={() => onOpen(row.id)}
                className={cn(
                  'flex w-full flex-col items-start gap-1 border-l-2 px-3 py-2 text-left text-sm hover:bg-selected focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring',
                  current ? 'border-signal-edge bg-selected' : 'border-transparent',
                )}
              >
                <span className="font-medium">{row.title}</span>
                <StatusBadge {...statusBadge(row)} />
              </button>
            </li>
          )
        })}
      </ul>
      {listed.length === 0 && <p className="px-3 py-2 text-sm text-muted-foreground">No rule is in this state.</p>}
    </div>
  )
}

function MachineRows(props: { rows: RuleRow[]; open: boolean; onToggle: () => void; onSent: (row: RuleRow) => void }) {
  const [error, setError] = useState<string | null>(null)
  const listId = useId()

  async function onSend(id: string) {
    setError(null)
    try {
      props.onSent(await sendToReview(id))
    } catch (caught) {
      setError(message(caught))
    }
  }

  if (props.rows.length === 0) return null
  return (
    <div className="border border-line bg-card">
      <button
        type="button"
        aria-expanded={props.open}
        aria-controls={props.open ? listId : undefined}
        onClick={props.onToggle}
        className="flex min-h-9 w-full items-center justify-between gap-2 bg-raise px-3 py-1.5 text-left text-sm font-medium text-ink-2 hover:text-foreground focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring max-sm:min-h-11"
      >
        Checked by two models ({props.rows.length})
        <ChevronDown className={cn('size-4 transition-transform motion-reduce:transition-none', props.open && 'rotate-180')} />
      </button>
      {error && (
        <p role="alert" className="border-t border-line px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      )}
      {props.open && (
        <div id={listId} className="border-t border-line">
          <p className="px-3 py-2 text-xs text-muted-foreground">Both models agreed and the quote is on the cited page. Send a row to review to check it yourself.</p>
          <ul>
            {props.rows.map((row) => (
              <li key={row.id} className="space-y-1.5 border-t border-line px-3 py-2 text-sm">
                <p>{row.title}</p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className={SECONDARY_BUTTON}
                  onClick={() => onSend(row.id)}
                  aria-label={`Send to review: ${row.title}`}
                >
                  Send to review
                </Button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

export function AdvisorRulesPage() {
  const [rows, setRows] = useState<RuleRow[] | null>(null)
  const [lbs, setLbs] = useState<LbsOption[]>([])
  const [reviewed, setReviewed] = useState<string[]>([])
  const [openId, setOpenIdState] = useState<string | null>(readRuleParam)
  // A verified rule named in the URL at mount stays in the list, so a remount shows it again.
  const [pinned] = useState<string | null>(readRuleParam)
  const [machineOpen, setMachineOpen] = useState(false)
  const [filter, setFilter] = useState<Filter>('all')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let live = true
    Promise.all([listRules(), listLbs()])
      .then(([loadedRows, options]) => {
        if (!live) return
        setRows(loadedRows)
        setLbs(options)
      })
      .catch((caught: unknown) => {
        if (live) setError(message(caught))
      })
    return () => {
      live = false
    }
  }, [])

  function setOpenId(id: string) {
    setOpenIdState(id)
    writeRuleParam(id)
  }

  function replace(updated: RuleRow) {
    setRows((current) => (current ?? []).map((row) => (row.id === updated.id ? updated : row)))
  }

  // Sorted once, so the list, the "Checked by two models" rows and Previous/Next agree.
  const sorted = [...(rows ?? [])].sort(byLeadingNumber((row: RuleRow) => row.title))
  const shown = sorted.filter(
    (row) => row.status === 'needs_review' || reviewed.includes(row.id) || (row.status === 'human_verified' && row.id === pinned),
  )
  const machine = sorted.filter((row) => row.status === 'machine_verified')
  const index = Math.max(
    0,
    shown.findIndex((row) => row.id === openId),
  )
  const open = shown[index]

  return (
    <section className="space-y-4">
      <div className="max-w-[78ch] space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Rule table</h1>
        <p className="text-sm text-muted-foreground">
          Only the rules the two models disagree on, or whose quote is not on the cited page, need your check. Rules derived
          from the approved catalogue need none.
        </p>
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {rows !== null && shown.length > 0 && <FilterTabs rows={shown} value={filter} onChange={setFilter} />}
      {rows !== null && (
        <div className="grid items-start gap-4 md:grid-cols-[16rem_minmax(0,1fr)]">
          <aside className="space-y-4">
            {shown.length > 0 ? (
              <RuleList rows={shown} filter={filter} openId={open?.id} onOpen={setOpenId} />
            ) : (
              <p className="border border-line bg-card px-3 py-2 text-sm">No rows need review.</p>
            )}
            <MachineRows
              rows={machine}
              open={machineOpen}
              onToggle={() => setMachineOpen(!machineOpen)}
              onSent={(sent) => {
                replace(sent)
                setOpenId(sent.id)
              }}
            />
          </aside>
          {open && (
            <OpenRule
              key={open.id}
              row={open}
              lbs={lbs}
              position={{ index, count: shown.length, onMove: (step) => setOpenId(shown[index + step].id) }}
              onVerified={(verified) => {
                setReviewed((ids) => [...ids, verified.id])
                replace(verified)
                setOpenId(verified.id)
              }}
            />
          )}
        </div>
      )}
    </section>
  )
}
