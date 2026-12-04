import { useUser } from '@clerk/react'
import { useEffect, useId, useState } from 'react'
import { ChevronDown, ChevronLeft, ChevronRight } from 'lucide-react'

import { Button } from '@/components/ui/button'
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
import { cn } from '@/lib/utils'

import { RuleFields } from './AdvisorRulesPage.form'

// MKC-37 (new ruling 1, decisions 108 to 110): the user reviews only the rule rows the two
// models disagree on (`needs_review`), never as JSON. Derived rows follow the catalogue; a
// machine-verified row can be sent to review, and is then verified here too.
// MKC-307: one rule at a time. A short list of the rules to review beside the open rule; the
// open rule reads as the source quote, the checker's reason and the drafted condition as one
// sentence, with "Verify" and "Edit". The form appears only on "Edit". The machine-verified
// rows sit in a section that starts collapsed.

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
    <div className="flex flex-wrap gap-x-4 gap-y-0.5 border-t pt-3 text-xs text-muted-foreground">
      <span>Sources: {p.sources.join(', ')}</span>
      {p.drafted_by && <span>Drafted by {p.drafted_by}</span>}
      {p.checked_by && <span>Checked by {p.checked_by}</span>}
      {row.review_requested_by && <span>Sent to review by {adminName(row.review_requested_by, me)}</span>}
    </div>
  )
}

interface Position {
  index: number
  count: number
  onMove: (step: -1 | 1) => void
}

function Progress({ position }: { position: Position }) {
  return (
    <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
      <p>
        Rule {position.index + 1} of {position.count}
      </p>
      <div className="flex gap-1">
        <Button type="button" variant="ghost" size="icon-sm" aria-label="Previous rule" disabled={position.index === 0} onClick={() => position.onMove(-1)}>
          <ChevronLeft />
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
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
  const headingId = useId()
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
      <p className="text-sm">
        Verified by {adminName(row.verified_by, user)} at <time dateTime={row.verified_at}>{row.verified_at}</time>
      </p>
    )
  } else if (editing) {
    actions = (
      <div className="flex flex-wrap gap-2">
        <Button type="button" onClick={() => verify(body)} disabled={busy}>
          Verify
        </Button>
        <Button
          type="button"
          variant="ghost"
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
        <Button type="button" onClick={() => verify(bodyOf(row))} disabled={busy}>
          Verify
        </Button>
        <Button type="button" variant="outline" onClick={() => setEditing(true)} disabled={busy}>
          Edit
        </Button>
      </div>
    )
  }

  return (
    <section aria-labelledby={headingId} className="space-y-5 rounded-xl p-4 ring-1 ring-foreground/10 sm:p-6">
      <header className="space-y-1">
        <Progress position={position} />
        <h2 id={headingId} className="font-heading text-lg font-semibold">
          {row.title}
        </h2>
      </header>

      {citation && (
        <figure className="space-y-1.5 border-l-4 border-primary pl-4">
          <blockquote lang="de" className="font-heading text-lg leading-snug sm:text-xl">
            {citation.quote}
          </blockquote>
          <figcaption className="text-xs text-muted-foreground">Operator document, page {citation.page}</figcaption>
        </figure>
      )}

      {row.review_reason && <p className="rounded-md bg-muted px-3 py-2 text-sm">Why it needs review: {row.review_reason}</p>}

      {editing ? (
        <RuleFields body={body} lbs={lbs} onChange={setBody} />
      ) : (
        <div className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground">Drafted rule</p>
          <p className="text-sm font-medium">{conditionSentence(row)}</p>
          {needs && <p className="text-sm text-muted-foreground">{needs}</p>}
        </div>
      )}

      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {actions}
      <Provenance row={row} me={user} />
    </section>
  )
}

function RuleList({ rows, openId, onOpen }: { rows: RuleRow[]; openId: string | undefined; onOpen: (id: string) => void }) {
  const headingId = useId()
  return (
    <div className="space-y-2">
      <h2 id={headingId} className="text-sm font-medium">
        Rules to review
      </h2>
      <ul aria-labelledby={headingId} className="space-y-1">
        {rows.map((row) => {
          const verified = row.status === 'human_verified'
          const current = row.id === openId
          return (
            <li key={row.id}>
              <button
                type="button"
                aria-current={current ? 'true' : undefined}
                onClick={() => onOpen(row.id)}
                className={cn(
                  'flex w-full flex-col items-start gap-0.5 rounded-md px-2 py-1.5 text-left text-sm hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none',
                  current && 'bg-muted',
                )}
              >
                <span className="font-medium">{row.title}</span>
                <span className={cn('text-xs', verified ? 'text-foreground' : 'text-muted-foreground')}>
                  {verified ? 'verified' : 'needs review'}
                </span>
              </button>
            </li>
          )
        })}
      </ul>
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
    <div className="space-y-2 border-t pt-3">
      <button
        type="button"
        aria-expanded={props.open}
        aria-controls={props.open ? listId : undefined}
        onClick={props.onToggle}
        className="flex w-full items-center justify-between gap-2 rounded-md text-left text-sm font-medium focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
      >
        Checked by two models ({props.rows.length})
        <ChevronDown className={cn('size-4 transition-transform motion-reduce:transition-none', props.open && 'rotate-180')} />
      </button>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {props.open && (
        <div id={listId} className="space-y-2">
          <p className="text-xs text-muted-foreground">Both models agreed and the quote is on the cited page. Send a row to review to check it yourself.</p>
          <ul className="space-y-1.5">
            {props.rows.map((row) => (
              <li key={row.id} className="space-y-1 rounded-md border p-2 text-sm">
                <p>{row.title}</p>
                <Button type="button" variant="outline" size="sm" onClick={() => onSend(row.id)} aria-label={`Send to review: ${row.title}`}>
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

  const shown = (rows ?? []).filter(
    (row) => row.status === 'needs_review' || reviewed.includes(row.id) || (row.status === 'human_verified' && row.id === pinned),
  )
  const machine = (rows ?? []).filter((row) => row.status === 'machine_verified')
  const index = Math.max(
    0,
    shown.findIndex((row) => row.id === openId),
  )
  const open = shown[index]

  return (
    <section className="space-y-6">
      <div className="space-y-1">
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
      {rows !== null && (
        <div className="grid gap-6 md:grid-cols-[13rem_minmax(0,1fr)]">
          <aside className="space-y-4">
            {shown.length > 0 ? <RuleList rows={shown} openId={open?.id} onOpen={setOpenId} /> : <p className="text-sm">No rows need review.</p>}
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
