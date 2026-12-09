import { useAuth, useUser } from '@clerk/react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router'

import { Button, KeyValueTable, LbsCode, Panel, StateBlock, StatusBadge, type StatusVariant } from '@/components/ui'
import { listRules } from '@/lib/advisorRules'
import { fetchCatalogue, type Catalogue } from '@/lib/catalogue'
import { loadQueue } from '@/lib/review'
import { isAdmin } from '@/lib/roles'
import { loadRuns } from '@/lib/runs'
import { cn } from '@/lib/utils'

const PRODUCT_LINE =
  "Reads German grid operators' Messkonzept PDFs, keeps the approved records by LBS code, and recommends the matching Messkonzept for a household site, with page citations."

/**
 * MKC-595.4: the start page. MKC-595 (landing page, the user's brief of 08.12.2026): signed out,
 * a landing page that shows one worked example, static and labelled, with the public demo and
 * Sign in as plain anchors (this view needs no router and calls no API). Signed in: the Advisor
 * and the Catalogue for everyone, with open work above them for an admin. The backend identity
 * card moved to the Admin page.
 */
export function HomePage() {
  const { isLoaded, isSignedIn } = useAuth()
  if (!isLoaded) return <section aria-busy="true" />
  return isSignedIn ? <SignedInHome /> : <Landing />
}

// --- Signed out: the landing page ---------------------------------------------------------------

/** The worked example: a real catalogue entry, a synthetic site. Static, no API call. */
const EXAMPLE = {
  operator: 'Stromnetz Berlin',
  document: 'Messkonzepte, 09-2026',
  page: 11,
  number: '2',
  title: 'Überschusseinspeisung ohne Erzeugungsmessung',
  code: '9992000000042',
} as const

function Landing() {
  return (
    <div className="space-y-12">
      <div className="grid gap-x-12 gap-y-8 lg:grid-cols-12 lg:items-start">
        <div className="space-y-6 lg:col-span-5 lg:pt-6">
          <h1 className="font-heading text-3xl leading-tight font-semibold tracking-tight text-balance sm:text-4xl">
            The matching Messkonzept, with the page it comes from.
          </h1>
          <p className="max-w-prose text-base leading-relaxed text-ink-2">{PRODUCT_LINE}</p>
          <div className="flex flex-wrap items-center gap-3">
            {/* MKC-438: the public demo, for every visitor. Plain anchors: no router needed. */}
            <Button asChild size="lg" className="px-4">
              <a href="/demo">Try the public demo</a>
            </Button>
            <Button asChild size="lg" variant="outline" className="px-4">
              <a href="/sign-in">Sign in</a>
            </Button>
          </div>
          <p className="max-w-prose text-sm text-muted-foreground">
            You are signed out. The demo needs no account: synthetic example sites, each answer with its LBS code
            and the page it cites.
          </p>
          {/* MKC-615 (decision 290): the public showcase page. A plain anchor: no router needed. */}
          <p className="text-sm">
            <a
              href="/about"
              className="text-signal-ink underline underline-offset-4 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
            >
              How it's built
            </a>
            <span className="text-muted-foreground">: the brief, the harness, the evals and their gaps.</span>
          </p>
        </div>
        <WorkedExample className="lg:col-span-7" />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <StatedOrInferred />
        <Coverage />
      </div>
    </div>
  )
}

/** The page reference down the right of every stage: the citation travels with the record. */
function PageRef() {
  return (
    <span className="font-mono text-xs whitespace-nowrap text-signal-ink tabular-nums">p. {EXAMPLE.page}</span>
  )
}

function Stage({ step, name, last = false, children }: { step: number; name: string; last?: boolean; children: ReactNode }) {
  return (
    <li className="relative grid grid-cols-[1.5rem_minmax(0,1fr)_auto] gap-x-4 pb-6 last:pb-0">
      {!last && <span aria-hidden="true" className="absolute top-7 bottom-1 left-3 w-px bg-line" />}
      <span
        aria-hidden="true"
        className={cn(
          'flex size-6 items-center justify-center border font-mono text-xs tabular-nums',
          last ? 'border-inverse bg-inverse text-inverse-foreground' : 'border-control bg-card text-ink-2',
        )}
      >
        {step}
      </span>
      <div className="min-w-0 space-y-1.5 pt-0.5">
        <p className="text-sm font-semibold text-foreground">{name}</p>
        {children}
      </div>
      <div className="pt-1">
        <PageRef />
      </div>
    </li>
  )
}

function WorkedExample({ className }: { className?: string }) {
  const code = <LbsCode code={EXAMPLE.code} provenance="stated" />
  return (
    <Panel
      label="Worked example"
      right={<span className="text-xs text-muted-foreground">Real catalogue entry, synthetic site</span>}
      className={className}
      bodyClassName="p-4 sm:p-6"
    >
      <ol aria-label="From the operator's PDF to the advisor's answer">
        <Stage step={1} name="Operator PDF">
          <p className="text-sm text-ink-2">
            {EXAMPLE.operator}, {EXAMPLE.document}. The concept and its code are printed on page {EXAMPLE.page}.
          </p>
        </Stage>
        <Stage step={2} name="Record, keyed by LBS code">
          <p className="text-sm text-foreground">
            Messkonzept {EXAMPLE.number} {EXAMPLE.title}
          </p>
          {code}
        </Stage>
        <Stage step={3} name="Human approval">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
            <StatusBadge variant="done">Approved</StatusBadge>
            <p className="text-sm text-ink-2">A person checked the draft against the page before it was approved.</p>
          </div>
        </Stage>
        <Stage step={4} name="Advisor answer" last>
          <div className="space-y-3 border border-line bg-read p-3 text-read-foreground">
            <p className="text-sm">
              <span className="text-muted-foreground">Synthetic site: </span>
              Einfamilienhaus, PV 9.5 kWp, Überschusseinspeisung, no Erzeugungszähler of its own.
            </p>
            <div className="space-y-1.5 border-t border-line pt-3">
              <p className="text-sm font-medium text-foreground">
                Messkonzept {EXAMPLE.number} {EXAMPLE.title}
              </p>
              {code}
              <p className="text-xs text-muted-foreground">
                Source: {EXAMPLE.operator}, p. {EXAMPLE.page}
              </p>
            </div>
          </div>
        </Stage>
      </ol>
    </Panel>
  )
}

function StatedOrInferred() {
  return (
    <Panel label="Stated or inferred" bodyClassName="space-y-4 p-4">
      <p className="max-w-prose text-sm text-ink-2">
        Some operators print an LBS code for each concept, others do not. Every code carries its mark, and an inferred
        code is never shown as if the operator had printed it.
      </p>
      <dl className="divide-y divide-line border-y border-line">
        <div className="grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[12rem_minmax(0,1fr)]">
          <dt>
            <LbsCode code={EXAMPLE.code} provenance="stated" />
          </dt>
          <dd className="text-sm text-ink-2">Stated: the operator printed this code in its PDF.</dd>
        </div>
        <div className="grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[12rem_minmax(0,1fr)]">
          <dt>
            <LbsCode code={EXAMPLE.code} provenance="inferred" />
          </dt>
          <dd className="text-sm text-ink-2">
            Inferred: the operator printed no code, so it was derived from the concept. Shown in brackets, with a dashed
            mark.
          </dd>
        </div>
      </dl>
    </Panel>
  )
}

function Coverage() {
  return (
    <Panel label="What it covers today" bodyClassName="p-4">
      <KeyValueTable
        rows={[
          { key: 'Operators', value: 'Stromnetz Berlin. More operators follow.' },
          {
            key: 'Sites',
            value:
              'Household sites: PV with Überschuss- or Volleinspeisung, a battery, a heat pump or wallbox under §14a EnWG (Modul 1 or 2), an Einliegerwohnung.',
          },
          { key: 'Approval', value: 'Each record is approved by a person before it enters the catalogue.' },
          {
            key: 'Not covered',
            value: 'Medium voltage, commercial sites, submitting applications to the operator, legal advice.',
          },
        ]}
      />
    </Panel>
  )
}

// --- Signed in: the start screen ----------------------------------------------------------------

/** The role is read only here, so a signed-out visit never touches `useUser`. */
function SignedInHome() {
  const { isLoaded, user } = useUser()
  if (!isLoaded) return <section aria-busy="true" />
  const admin = isAdmin(user?.publicMetadata)
  return (
    <section className="space-y-6">
      <div className="space-y-1">
        <h1 className="font-heading text-2xl font-semibold">Messkonzept-Copilot</h1>
        <p className="max-w-prose text-sm text-ink-2">
          Recommend a Messkonzept for a household site, or look one up in the approved catalogue.
        </p>
      </div>
      {admin && <AdminHome />}
      <EntryPoints />
    </section>
  )
}

// --- Signed in, everyone: entry points; a non-admin sends no admin request ----------------------

function EntryPoints() {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <EntryPoint
        label="Advisor"
        text="Describe a household site and get the matching Messkonzept, with its LBS code and citations."
        to="/advisor"
        action="Open the advisor"
      />
      <EntryPoint
        label="Catalogue"
        text="The approved Messkonzepte per operator, with their LBS codes and page citations."
        to="/catalogue"
        action="Open the catalogue"
      />
    </div>
  )
}

function EntryPoint({ label, text, to, action }: { label: string; text: string; to: string; action: string }) {
  return (
    <Panel label={label} bodyClassName="flex flex-col items-start gap-3 p-4">
      <p className="text-sm text-ink-2">{text}</p>
      <Button asChild size="sm" variant="outline">
        <Link to={to}>{action}</Link>
      </Button>
    </Panel>
  )
}

// --- Signed-in admin: open work ----------------------------------------------------------------

/** `undefined` while the request is pending, `null` when it failed, else the loaded value. */
type Slot<T> = T | null | undefined

type Work = {
  drafts: Slot<number>
  runs: Slot<{ stopped: number; failed: number }>
  rules: Slot<number>
  catalogue: Slot<{ records: number; inferred: number }>
}

function catalogueCounts(catalogue: Catalogue) {
  const concepts = catalogue.operators.flatMap((operator) => operator.concepts)
  return {
    records: concepts.length,
    // A record counts once, however many of its codes are inferred.
    inferred: concepts.filter((c) => c.lbs.some((mark) => mark.provenance === 'inferred')).length,
  }
}

/** The four counts from the existing admin APIs; each settles on its own. */
function useOpenWork(): Work {
  const [work, setWork] = useState<Work>({
    drafts: undefined,
    runs: undefined,
    rules: undefined,
    catalogue: undefined,
  })

  useEffect(() => {
    let active = true
    function settle<K extends keyof Work>(key: K, promise: Promise<Work[K]>) {
      promise.then(
        (value) => active && setWork((w) => ({ ...w, [key]: value })),
        () => active && setWork((w) => ({ ...w, [key]: null })),
      )
    }
    settle('drafts', loadQueue().then((queue) => queue.length))
    settle(
      'runs',
      loadRuns().then((runs) => ({
        stopped: runs.filter((r) => r.state === 'stopped').length,
        failed: runs.filter((r) => r.state === 'failed').length,
      })),
    )
    settle('rules', listRules().then((rules) => rules.filter((r) => r.status === 'needs_review').length))
    settle('catalogue', fetchCatalogue().then(catalogueCounts))
    return () => {
      active = false
    }
  }, [])

  return work
}

type Row = { key: string; badge: ReactNode; title: string; context: string; to: string; action: string }

function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`
}

function badge(variant: StatusVariant, text?: string) {
  return <StatusBadge variant={variant}>{text}</StatusBadge>
}

/** The rows of open work; a failed request (`null`) or a count of 0 gives no row. */
function rowsOf(work: Work): Row[] {
  const rows: Row[] = []
  if (work.drafts) {
    rows.push({
      key: 'drafts',
      badge: badge('awaiting'),
      title: `${plural(work.drafts, 'draft', 'drafts')} awaiting approval`,
      context: 'No record enters the catalogue until you approve it.',
      to: '/review',
      action: 'Review next',
    })
  }
  if (work.runs && work.runs.stopped + work.runs.failed > 0) {
    const { stopped, failed } = work.runs
    rows.push({
      key: 'runs',
      badge: badge(stopped > 0 ? 'stopped' : 'failed'),
      title: `${plural(stopped + failed, 'run', 'runs')} stopped or failed`,
      context: `${stopped} stopped, ${failed} failed. A stopped run can be resumed on the Runs page.`,
      to: '/runs',
      action: 'Open runs',
    })
  }
  if (work.rules) {
    rows.push({
      key: 'rules',
      badge: badge('needsReview'),
      title: `${plural(work.rules, 'advisor rule needs', 'advisor rules need')} review`,
      context: 'Each one waits for you to verify or correct it.',
      to: '/advisor/rules',
      action: 'Open rules',
    })
  }
  if (work.catalogue?.inferred) {
    rows.push({
      key: 'inferred',
      // An approved record: an outline badge. Amber is not used for inferred (design tokens).
      badge: badge('done', 'Approved'),
      title: `${plural(work.catalogue.inferred, 'approved record', 'approved records')} with an inferred LBS code`,
      context: 'The operator did not print these codes; check that each inference holds.',
      to: '/catalogue',
      action: 'Open catalogue',
    })
  }
  return rows
}

function AdminHome() {
  const work = useOpenWork()
  const settled = Object.values(work).every((slot) => slot !== undefined)
  // Only a catalogue that loaded and is empty is a first run; a failed request is not.
  const firstRun = work.catalogue?.records === 0
  const rows = rowsOf(work)

  return (
    <div className="space-y-6">
      {settled && firstRun && <FirstRun />}
      <Panel label="Open work" bodyClassName="p-0">
        {!settled ? (
          <div className="px-3">
            <StateBlock state="loading" what="open work" rows={4} />
          </div>
        ) : rows.length === 0 ? (
          <p className="px-3 py-6 text-sm text-ink-2">Nothing needs you right now</p>
        ) : (
          <ul className="divide-y divide-line">
            {rows.map((row) => (
              <li key={row.key} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-3 py-3">
                <div className="w-32 shrink-0">{row.badge}</div>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-foreground">{row.title}</p>
                  <p className="text-xs text-muted-foreground">{row.context}</p>
                </div>
                <Button asChild size="sm" variant="outline">
                  <Link to={row.to}>{row.action}</Link>
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  )
}

function FirstRun() {
  return (
    <Panel label="First run" bodyClassName="space-y-4 p-4">
      <p className="text-sm text-ink-2">The catalogue is empty. Start with a run.</p>
      <ol className="list-decimal space-y-1 pl-5 text-sm text-ink-2">
        <li>Start a run for an operator: the harness fetches its Messkonzept PDF and drafts the records.</li>
        <li>Each draft waits in Review until you approve, correct or reject it.</li>
        <li>Approved records enter the catalogue, and the advisor can recommend them.</li>
      </ol>
      <Button asChild size="sm">
        <Link to="/runs">Start a run</Link>
      </Button>
    </Panel>
  )
}
