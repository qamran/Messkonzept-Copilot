import { Fragment, useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router'

import { Panel } from '@/components/ui'
import { cn } from '@/lib/utils'
import { EvalResults } from '@/pages/showcase/EvalResults'
import { refLink } from '@/pages/showcase/refs'
import {
  CASE5_STEPS,
  CRITERIA,
  FEATURES,
  STACK,
  STACK_SOURCE,
  TOPICS,
  WHAT_IT_IS,
  linkHref,
  type Access,
  type Criterion,
  type Feature,
  type Link as ContentLink,
  type Status,
} from '@/pages/showcase/content'

/**
 * MKC-615 (decision 290): the public showcase page "How it's built" at `/about`, no sign-in and
 * no API call. "What it is" on top, then each section in a tab (the user, 09.12.2026); the core is the feature map: one card per
 * feature with its status, what it answers, its sources and a link. The other tabs: the brief, the
 * course topics, the criteria, the eval results (read from the committed reports) and the stack.
 * All text comes from `showcase/content.ts`, where each claim names its source.
 */
export function ShowcasePage() {
  return (
    <div className="space-y-4">
      <div className="max-w-prose">
        {/* The user (09.12.2026): no case line here; the brief tab names Case 5. */}
        <p className="inline-flex flex-wrap items-center gap-x-2 border border-line border-l-2 border-l-signal bg-card px-3 py-1.5 font-mono text-xs tracking-wide text-ink-2">
          <span className="text-signal-ink">TURING COLLEGE · AI ENGINEERING CAPSTONE</span>
        </p>
        {/* The user (09.12.2026): no visible title; the first tab says it. Kept for screen readers. */}
        <h1 className="sr-only">How it's built</h1>
      </div>
      {/* The user (09.12.2026): "What it is" sits at the top, above the tabs, not in a tab. */}
      <WhatItIs />
      <SectionTabs />
    </div>
  )
}

/** The first tab: what the page holds, the feature counts, the codes legend and a link per tab. */
function Overview() {
  const count = (status: Status) => FEATURES.filter((f) => f.status === status).length
  return (
    <Panel label="Overview" bodyClassName="space-y-4 p-4">
      <p className="max-w-prose text-base leading-relaxed text-ink-2">
        What this capstone built, what it answers in the Turing College brief, and how far each part is: the real eval
        numbers and the gaps included.
      </p>
      <p className="font-mono text-sm text-foreground">
        {FEATURES.length} features: {count('live')} Live · {count('partial')} Partial · {count('planned')} Planned
      </p>
      <ul aria-label="The tabs" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {TABS.filter((t) => t.key !== 'overview').map((t) => (
          <li key={t.key} className="border border-line bg-card p-3">
            <Link
              to={`/about?tab=${t.key}`}
              className="text-sm font-medium text-signal-ink hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
            >
              {t.label}
            </Link>
            <p className="mt-1 text-sm text-muted-foreground">{t.hint}</p>
          </li>
        ))}
      </ul>
      {/* The user (09.12.2026): say once what the source codes are. */}
      <p className="max-w-prose text-sm text-muted-foreground">
        Every claim names its evidence: <span className="font-mono text-xs">MKC-&lt;n&gt;</span> is a ticket,{' '}
        <span className="font-mono text-xs">D&lt;n&gt;</span> a decision in the design log and{' '}
        <span className="font-mono text-xs">ADR</span> an architecture decision record. Each opens on GitHub; hover for
        its title.
      </p>
    </Panel>
  )
}

// --- Shared bits -----------------------------------------------------------------------------

type Level = Status | Criterion['status']

const LEVELS: Record<Level, { label: string; className: string; mark: 'filled' | 'half' | 'hollow' }> = {
  live: { label: 'Live', className: 'border-success text-success', mark: 'filled' },
  done: { label: 'Done', className: 'border-success text-success', mark: 'filled' },
  partial: { label: 'Partial', className: 'border-signal-edge text-signal-ink', mark: 'half' },
  planned: { label: 'Planned', className: 'border-control text-muted-foreground', mark: 'hollow' },
}

/** A status in the shape of the app's status badges: Live/Done green, Partial amber, Planned muted. */
// The user (09.12.2026): a Partial or Planned card's badge says on hover what is missing.
function LevelBadge({ level, hint }: { level: Level; hint?: string }) {
  const { label, className, mark } = LEVELS[level]
  return (
    <span
      title={hint}
      className={cn(
        hint != null && 'cursor-help',
        'inline-flex h-6 items-center gap-1.5 border bg-transparent px-2 font-mono text-[11px] font-medium tracking-wider whitespace-nowrap uppercase',
        className,
      )}
    >
      <svg viewBox="0 0 8 8" width="8" height="8" aria-hidden="true" className="shrink-0">
        {mark === 'filled' ? (
          <rect x="0" y="0" width="8" height="8" fill="currentColor" />
        ) : (
          <rect x="0.5" y="0.5" width="7" height="7" fill="none" stroke="currentColor" strokeWidth="1" />
        )}
        {mark === 'half' && <rect x="0" y="0" width="4" height="8" fill="currentColor" />}
      </svg>
      {label}
    </span>
  )
}

// The user (09.12.2026): each source code links to its ticket, decision or ADR on GitHub (a new
// tab) and shows its title on hover.
function Sources({ source, className }: { source: string[]; className?: string }) {
  return (
    <p className={cn('font-mono text-xs text-muted-foreground', className)}>
      {source.map((code, i) => {
        const { href, title } = refLink(code)
        return (
          <Fragment key={code}>
            {i > 0 && <span aria-hidden="true"> · </span>}
            {href == null ? (
              <span title={title}>{code}</span>
            ) : (
              <a
                href={href}
                title={title}
                target="_blank"
                rel="noreferrer"
                className="underline decoration-dotted underline-offset-2 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
              >
                {code}
              </a>
            )}
          </Fragment>
        )
      })}
    </p>
  )
}

const ACCESS: Record<Access, string> = { public: 'public', 'signed-in': 'sign-in', admin: 'admin' }

/** "Try it" opens an app route; "See it" a route or a repo doc on GitHub (in a new tab). */
function CardLink({ link, access }: { link: ContentLink; access?: Access }) {
  const label = link.kind === 'try' ? 'Try it' : 'See it'
  const className =
    'inline-flex items-center gap-1 text-sm font-medium text-signal-ink hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring'
  const arrow = <span aria-hidden="true">→</span>
  return (
    <span className="inline-flex items-center gap-2">
      {access && access !== 'public' && (
        <span className="font-mono text-[11px] text-muted-foreground uppercase">{ACCESS[access]}</span>
      )}
      {link.to.startsWith('/') ? (
        <Link to={link.to} className={className}>
          {label} {arrow}
        </Link>
      ) : (
        <a href={linkHref(link)} target="_blank" rel="noreferrer" className={className}>
          {label} {arrow}
        </a>
      )}
    </span>
  )
}

// --- Sections --------------------------------------------------------------------------------

function WhatItIs() {
  // The user (09.12.2026): the panel collapses from a button in its header; open by default.
  const [open, setOpen] = useState(true)
  const bodyId = useId()
  const toggle = (
    <button
      type="button"
      aria-expanded={open}
      aria-controls={open ? bodyId : undefined}
      onClick={() => setOpen((o) => !o)}
      className="font-mono text-xs text-muted-foreground hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
    >
      {open ? 'Hide ▴' : 'Show ▾'}
    </button>
  )
  return (
    // The user (09.12.2026): the text gets 70 % of the width, the workflow 30 %.
    <Panel
      label="What it is"
      right={toggle}
      bodyClassName={open ? 'grid gap-4 p-4 lg:grid-cols-[7fr_3fr]' : 'hidden'}
    >
      {open && <WhatItIsBody id={bodyId} />}
    </Panel>
  )
}

function WhatItIsBody({ id }: { id: string }) {
  return (
    <>
      <div id={id} className="space-y-3 text-sm leading-relaxed">
        <p className="text-foreground">{WHAT_IT_IS.problem}</p>
        <p className="text-ink-2">{WHAT_IT_IS.impact}</p>
        <p className="text-muted-foreground">{WHAT_IT_IS.note}</p>
        <Sources source={WHAT_IT_IS.source} />
      </div>
      <ol aria-label="The workflow" className="space-y-2">
        {WHAT_IT_IS.workflow.map((step, i) => (
          <li key={step} className="flex items-center gap-3 text-sm">
            <span
              aria-hidden="true"
              className="flex size-6 shrink-0 items-center justify-center border border-control font-mono text-xs text-ink-2 tabular-nums"
            >
              {i + 1}
            </span>
            {step}
          </li>
        ))}
      </ol>
    </>
  )
}

function FeatureCard({ feature }: { feature: Feature }) {
  return (
    <li className="flex flex-col gap-3 border border-line bg-card p-4">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <LevelBadge level={feature.status} hint={feature.gap} />
        <FeatureTag tag={feature.tag} />
      </div>
      <h3 className="text-base font-semibold text-foreground">{feature.title}</h3>
      <p className="flex-1 text-sm leading-relaxed text-ink-2">{feature.summary}</p>
      <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-2 border-t border-line pt-3">
        <Sources source={feature.source} />
        <CardLink link={feature.link} access={feature.access} />
      </div>
    </li>
  )
}

function FeatureMap() {
  const count = (status: Status) => FEATURES.filter((f) => f.status === status).length
  const counters = (
    <div role="group" aria-label="Feature counts" className="flex flex-wrap gap-x-3 font-mono text-xs text-ink-2">
      <span>{count('live')} Live</span>
      <span aria-hidden="true">·</span>
      <span>{count('partial')} Partial</span>
      <span aria-hidden="true">·</span>
      <span>{count('planned')} Planned</span>
    </div>
  )
  return (
    <Panel label="Feature map" right={counters} bodyClassName="space-y-4 p-4 sm:p-6">
      <ul aria-label="Features" className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {FEATURES.map((feature) => (
          <FeatureCard key={feature.title} feature={feature} />
        ))}
      </ul>
    </Panel>
  )
}

// The user (09.12.2026): a step card's tag is the brief's name of the step alone; it opens the brief
// tab at that step and shows the brief's sentence as a hint. Other tags stay plain text.
function FeatureTag({ tag }: { tag: string }) {
  const step = CASE5_STEPS.find((s) => s.name === tag)
  // The user (09.12.2026): "what are the criterion?". A criterion tag shows the criterion's name,
  // its number, weight and status on hover, and opens its row in the criteria tab.
  const n = /^Criterion ([1-8])$/.exec(tag)?.[1]
  if (step == null && n != null) {
    const criterion = CRITERIA[Number(n) - 1]
    return (
      <Link
        to={`/about?tab=criteria#criterion-${n}`}
        title={`Criterion ${n} · ${criterion.weight} % · ${LEVELS[criterion.status].label}`}
        className="font-mono text-xs text-muted-foreground underline decoration-dotted underline-offset-2 hover:text-foreground"
      >
        {criterion.name}
      </Link>
    )
  }
  if (step == null) return <span className="font-mono text-xs text-muted-foreground">{tag}</span>
  return (
    <Link
      to={`/about?tab=brief#brief-step-${step.step}`}
      title={`The brief, step ${step.step}: ${step.brief}`}
      className="font-mono text-xs text-muted-foreground underline decoration-dotted underline-offset-2 hover:text-foreground"
    >
      {tag}
    </Link>
  )
}

// --- The sections, as seven tabs (the user, 09.12.2026: "all panels should be one tab") -----------

const TABS = [
  { key: 'overview', label: "How it's built", hint: '' },
  { key: 'brief', label: 'The brief', hint: "Case 5's five steps, each quoting the brief, with its evidence." },
  { key: 'map', label: 'Feature map', hint: 'One card per feature: its status, its sources and a link.' },
  { key: 'topics', label: 'Course topics', hint: 'The six course topics and where each is used.' },
  { key: 'criteria', label: 'Evaluation criteria', hint: 'The eight criteria, their weights and an honest status.' },
  { key: 'results', label: 'Eval results', hint: 'The scores read from the committed eval reports.' },
  { key: 'stack', label: 'Tech stack', hint: 'The tools, grouped, with their ADRs.' },
] as const
type TabKey = (typeof TABS)[number]['key']

const PANELS: Record<TabKey, () => React.JSX.Element> = {
  overview: Overview,
  brief: Brief,
  map: FeatureMap,
  topics: CourseTopics,
  criteria: Criteria,
  results: EvalResults,
  stack: TechStack,
}

function SectionTabs() {
  const [params, setParams] = useSearchParams()
  const { hash } = useLocation()
  const asked = params.get('tab')
  const tab: TabKey = TABS.find((t) => t.key === asked)?.key ?? 'overview'
  const base = useId()
  const refs = useRef<Partial<Record<TabKey, HTMLButtonElement | null>>>({})

  function select(next: TabKey) {
    setParams(
      (current) => {
        const copy = new URLSearchParams(current)
        if (next === 'overview') copy.delete('tab')
        else copy.set('tab', next)
        return copy
      },
      { replace: true },
    )
  }

  // A tag's link lands here with `#brief-step-<n>` or `#criterion-<n>`: scroll it into view.
  useEffect(() => {
    if (hash === '') return
    document.getElementById(hash.slice(1))?.scrollIntoView?.({ block: 'start' })
  }, [tab, hash])

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const at = TABS.findIndex((t) => t.key === tab)
    const moves: Record<string, number> = {
      ArrowRight: (at + 1) % TABS.length,
      ArrowLeft: (at - 1 + TABS.length) % TABS.length,
      Home: 0,
      End: TABS.length - 1,
    }
    const to = moves[event.key]
    if (to === undefined) return
    event.preventDefault()
    const next = TABS[to].key
    select(next)
    refs.current[next]?.focus()
  }

  const Section = PANELS[tab]
  return (
    <div>
      <div
        role="tablist"
        aria-label="Sections"
        onKeyDown={onKeyDown}
        className="flex gap-x-5 overflow-x-auto border-b border-line"
      >
        {TABS.map((t) => {
          const selected = t.key === tab
          return (
            <button
              key={t.key}
              ref={(el) => {
                refs.current[t.key] = el
              }}
              type="button"
              role="tab"
              id={`${base}-tab-${t.key}`}
              aria-selected={selected}
              aria-controls={selected ? `${base}-panel-${t.key}` : undefined}
              tabIndex={selected ? 0 : -1}
              onClick={() => select(t.key)}
              className={cn(
                '-mb-px shrink-0 border-b-2 py-2 text-sm whitespace-nowrap focus-visible:outline-2 focus-visible:outline-ring max-sm:min-h-11',
                selected
                  ? 'border-signal-edge font-medium text-foreground'
                  : 'border-transparent text-muted-foreground hover:text-foreground',
              )}
            >
              {t.label}
            </button>
          )
        })}
      </div>
      <div
        role="tabpanel"
        id={`${base}-panel-${tab}`}
        aria-labelledby={`${base}-tab-${tab}`}
        tabIndex={0}
        className="pt-3 focus-visible:outline-2 focus-visible:outline-ring"
      >
        <Section />
      </div>
    </div>
  )
}

function Brief() {
  return (
    <Panel label="The brief: Case 5, agent harness" bodyClassName="p-4 sm:p-6">
      <ol className="divide-y divide-line border-y border-line">
        {CASE5_STEPS.map((step) => (
          <li
            key={step.step}
            id={`brief-step-${step.step}`}
            className="grid scroll-mt-24 gap-x-6 gap-y-1 py-3 target:bg-selected sm:grid-cols-[16rem_minmax(0,1fr)]"
          >
            <p className="text-sm font-semibold text-foreground">
              <span className="mr-2 font-mono text-xs text-muted-foreground">Step {step.step}</span>
              {step.name}
            </p>
            <div className="space-y-1">
              <blockquote className="border-l-2 border-line pl-3 text-sm text-muted-foreground italic">
                {step.brief}
              </blockquote>
              <p className="text-sm text-ink-2">{step.where}</p>
              <Sources source={step.source} />
            </div>
          </li>
        ))}
      </ol>
    </Panel>
  )
}

function CourseTopics() {
  return (
    <Panel label="Course topics" bodyClassName="grid gap-4 p-4 sm:p-6 md:grid-cols-2 xl:grid-cols-3">
      {TOPICS.map((topic) => (
        <div key={topic.name} className="flex flex-col gap-2 border border-line p-4">
          <h3 className="text-base font-semibold text-foreground">{topic.name}</h3>
          <p className="flex-1 text-sm leading-relaxed text-ink-2">{topic.what}</p>
          <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-2 border-t border-line pt-3">
            <Sources source={topic.source} />
            <CardLink link={topic.link} />
          </div>
        </div>
      ))}
    </Panel>
  )
}

function Criteria() {
  return (
    <Panel label="Evaluation criteria" bodyClassName="overflow-x-auto p-0">
      <table aria-label="Evaluation criteria" className="w-full border-collapse text-sm">
        <thead>
          <tr className="border-b border-line text-left font-mono text-xs text-muted-foreground">
            <th className="px-4 py-2 text-right font-medium">Weight</th>
            <th className="px-4 py-2 font-medium">Criterion</th>
            <th className="px-4 py-2 font-medium">Status</th>
            <th className="px-4 py-2 font-medium">Evidence</th>
          </tr>
        </thead>
        <tbody>
          {CRITERIA.map((criterion, i) => (
            <tr
              key={criterion.name}
              id={`criterion-${i + 1}`}
              className="scroll-mt-4 border-b border-line align-top last:border-b-0 target:bg-selected"
            >
              <td className="px-4 py-3 text-right font-mono tabular-nums">{criterion.weight}%</td>
              <td className="px-4 py-3 font-medium text-foreground">{criterion.name}</td>
              <td className="px-4 py-3">
                <LevelBadge level={criterion.status} />
              </td>
              <td className="space-y-1 px-4 py-3">
                <p className="text-ink-2">{criterion.evidence}</p>
                <Sources source={criterion.source} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  )
}

function TechStack() {
  return (
    <Panel
      label="Tech stack"
      right={<Sources source={STACK_SOURCE} />}
      bodyClassName="grid gap-6 p-4 sm:grid-cols-2 sm:p-6 xl:grid-cols-3"
    >
      {STACK.map((group) => (
        <div key={group.name} className="space-y-2">
          <h3 className="font-mono text-xs font-medium tracking-wider text-ink-2 uppercase">{group.name}</h3>
          <ul className="space-y-1 text-sm text-foreground">
            {group.items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      ))}
    </Panel>
  )
}
