import { useAuth, useUser } from '@clerk/react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router'

import { Button, Panel, StateBlock, StatusBadge, type StatusVariant } from '@/components/ui'
import { listRules } from '@/lib/advisorRules'
import { fetchCatalogue, type Catalogue } from '@/lib/catalogue'
import { loadQueue } from '@/lib/review'
import { isAdmin } from '@/lib/roles'
import { loadRuns } from '@/lib/runs'

const PRODUCT_LINE =
  "Reads German grid operators' Messkonzept PDFs, keeps the approved records by LBS code, and recommends the matching Messkonzept for a household site, with page citations."

/**
 * MKC-595.4: the start page. Signed out: the product line, the public demo and Sign in (plain
 * anchors, so this view needs no router). Signed in: open work for an admin, entry points to
 * Catalogue and Advisor for everyone else. The backend identity card moved to the Admin page.
 */
export function HomePage() {
  const { isLoaded, isSignedIn } = useAuth()

  return (
    <section className="space-y-6">
      <div className="space-y-2">
        <h1 className="font-heading text-2xl font-semibold">Messkonzept-Copilot</h1>
        <p className="max-w-prose text-sm text-ink-2">{PRODUCT_LINE}</p>
      </div>
      {/* MKC-438: the public demo, for every visitor. A plain anchor, so the page needs no router. */}
      <p className="text-sm">
        <a href="/demo" className="font-medium underline underline-offset-4">
          Try the public demo
        </a>{' '}
        <span className="text-muted-foreground">without signing in.</span>
      </p>
      {!isLoaded ? null : isSignedIn ? (
        <SignedInHome />
      ) : (
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-muted-foreground">You are signed out. Sign in to continue.</p>
          <Button asChild size="sm">
            <a href="/sign-in">Sign in</a>
          </Button>
        </div>
      )}
    </section>
  )
}

/** The role is read only here, so a signed-out visit never touches `useUser`. */
function SignedInHome() {
  const { isLoaded, user } = useUser()
  if (!isLoaded) return null
  return isAdmin(user?.publicMetadata) ? <AdminHome /> : <MemberHome />
}

// --- Signed-in non-admin: entry points, no admin request ---------------------------------------

function MemberHome() {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <EntryPoint
        label="Catalogue"
        text="The approved Messkonzepte per operator, with their LBS codes and page citations."
        to="/catalogue"
        action="Open the catalogue"
      />
      <EntryPoint
        label="Advisor"
        text="Describe a household site and get the matching Messkonzept, with its LBS code and citations."
        to="/advisor"
        action="Open the advisor"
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
