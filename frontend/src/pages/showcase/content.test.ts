/// <reference types="node" />
import { readFileSync } from 'node:fs'

import { describe, expect, it } from 'vitest'

import { CASE5_STEPS, CRITERIA, FEATURES, TOPICS } from './content'

// MKC-615 red tests (test agent): the showcase page's content is a typed data file,
// `src/pages/showcase/content.ts`, so every claim names its source and can be checked.
// Pinned exports and shapes:
//   type Status = 'live' | 'partial' | 'planned'
//   type Link = { kind: 'try' | 'see'; to: string }   // an app route ("/demo") or a repo path ("docs/….md")
//   FEATURES: { title; summary; status: Status; tag; source: string[]; link: Link }[]
//     `tag` is what the card answers: "Case 5 step <1-5>", "Course topic" or "Criterion <1-8>".
//     `source` is where the claim comes from: "D<n>" (decision), "MKC-<n>" (ticket),
//     "ADR <nnn>", or a repo path of a Markdown doc that exists.
//   TOPICS: { name; what; source: string[]; link: Link }[]   // the six course topics, in the brief's order
//   CRITERIA: { name; weight: number; status: 'done' | 'partial' | 'planned'; evidence; source: string[] }[]

// The app's routes (App.tsx at MKC-615): a link to anything else is a dead link.
const ROUTES = new Set([
  '/',
  '/about',
  '/demo',
  '/catalogue',
  '/advisor',
  '/operators',
  '/admin',
  '/admin/models',
  '/advisor/rules',
  '/review',
  '/eval/sets',
  '/eval/reports',
  '/runs',
])

// The repo's Markdown docs, by repo path (the glob is lazy: nothing is loaded).
const ROOT = '../../../../'
const DOCS = new Set(
  Object.keys(import.meta.glob(['../../../../*.md', '../../../../docs/**/*.md'])).map((path) => path.slice(ROOT.length)),
)

const REF = /^(D\d+|MKC-\d+(\.\d+)*|ADR \d{3})$/

function checkSources(owner: string, source: string[]) {
  expect(source.length, `${owner} names a source`).toBeGreaterThan(0)
  for (const ref of source) {
    expect(REF.test(ref) || DOCS.has(ref), `${owner}: "${ref}" is a decision, ticket, ADR or existing doc`).toBe(true)
  }
}

function checkLink(owner: string, link: { kind: string; to: string }) {
  expect(['try', 'see'], `${owner}: link kind`).toContain(link.kind)
  expect(ROUTES.has(link.to) || DOCS.has(link.to), `${owner}: "${link.to}" is an app route or an existing doc`).toBe(
    true,
  )
}

describe('showcase content (MKC-615)', () => {
  it('finds the repo docs it checks against', () => {
    expect(DOCS.has('README.md')).toBe(true)
    expect(DOCS.has('AGENTS.md')).toBe(true)
  })

  it('gives every feature a title, a summary, a status, a tag, a source and a link', () => {
    expect(FEATURES.length).toBeGreaterThan(0)
    for (const feature of FEATURES) {
      const owner = `feature "${feature.title}"`
      expect(feature.title.trim(), 'title').not.toBe('')
      expect(feature.summary.trim(), `${owner}: summary`).not.toBe('')
      expect(['live', 'partial', 'planned']).toContain(feature.status)
      // The user (09.12.2026): a step tag is the brief's name of that step and nothing else.
      const steps = CASE5_STEPS.map((s) => s.name)
      expect(steps.includes(feature.tag) || /^(Course topic|Criterion [1-8])$/.test(feature.tag), feature.tag).toBe(true)
      checkSources(owner, feature.source)
      checkLink(owner, feature.link)
    }
    expect(new Set(FEATURES.map((f) => f.title)).size, 'titles are unique').toBe(FEATURES.length)
  })

  it('covers each of the five Case 5 steps with a feature', () => {
    for (const step of CASE5_STEPS) {
      expect(
        FEATURES.some((f) => f.tag === step.name),
        `a feature answers brief step ${step.step} (${step.name})`,
      ).toBe(true)
    }
  })

  // The user (09.12.2026): "why are the lookups not same". A brief step's sources are those of the
  // cards that answer it, in card order, each once; never a separate hand-written list.
  it("gives each brief step exactly the sources of the cards that answer it", () => {
    for (const step of CASE5_STEPS) {
      const fromCards = [...new Set(FEATURES.filter((f) => f.tag === step.name).flatMap((f) => f.source))]
      expect(step.source, `brief step ${step.step}`).toEqual(fromCards)
    }
  })

  // The user (09.12.2026): "Step 1 · Workflow" did not say what it meant. A step uses the brief's
  // own name, and each step carries the brief's sentence (AE.CAP_afa.md).
  it("names each step as the brief does and carries the brief's sentence", () => {
    expect(CASE5_STEPS.map((s) => s.name)).toEqual([
      'Define the workflow',
      'Build the execution loop',
      'Save progress and resume',
      'Control execution',
      'Record and evaluate runs',
    ])
    // Read with Node: Vite's dev server may not serve files outside `frontend/`.
    // Vitest runs from `frontend/`; the brief is at the repo root.
    const brief = readFileSync(`${process.cwd()}/../AE.CAP_afa.md`, 'utf8')
      .replace(/\*\*/g, '')
      .replace(/\s+/g, ' ')
    for (const step of CASE5_STEPS) {
      expect(step.brief.trim(), `step ${step.step}: brief`).not.toBe('')
      expect(brief, `step ${step.step}'s sentence is the brief's own`).toContain(step.brief)
    }
  })

  it('names the six course topics in order, each with what it does, a source and a link', () => {
    expect(TOPICS.map((t) => t.name)).toEqual([
      'Deployment',
      'AI evaluations',
      'LLM observability',
      'AI safeguards',
      'Agentic workflows',
      'Agentic coding techniques',
    ])
    for (const topic of TOPICS) {
      expect(topic.what.trim(), `${topic.name}: what`).not.toBe('')
      checkSources(topic.name, topic.source)
      checkLink(topic.name, topic.link)
    }
  })

  it('has the eight criteria with their weights, each with evidence, a source and a status', () => {
    expect(CRITERIA.map((c) => c.weight)).toEqual([20, 13, 7, 13, 13, 13, 13, 7])
    for (const criterion of CRITERIA) {
      expect(criterion.name.trim()).not.toBe('')
      expect(criterion.evidence.trim(), `${criterion.name}: evidence`).not.toBe('')
      expect(['done', 'partial', 'planned']).toContain(criterion.status)
      checkSources(criterion.name, criterion.source)
    }
  })
})

// The user (09.12.2026): a Partial or Planned card says what is missing (shown on hover).
describe('feature gaps', () => {
  it('gives every Partial and Planned feature a gap, and no Live one', () => {
    for (const f of FEATURES) {
      if (f.status === 'live') expect(f.gap, f.title).toBeUndefined()
      else expect(f.gap?.trim(), f.title).toMatch(/missing|not started/i)
    }
  })
})

// The user (09.12.2026): count decision 158 as a change made because of an eval result. The E5
// case `calls_per_reply` found that one reply's tool calls all ran past the step limit; the cap
// of decision 158 fixed it. The page and the iteration log say so, with the case and the decision.
describe('the change an eval result made (decision 158)', () => {
  it('names decision 158 and the E5 case, and no longer says nothing changed', async () => {
    const { EVAL_CHANGES, CRITERIA } = await import('./content')
    expect(EVAL_CHANGES.text).toMatch(/calls_per_reply/)
    expect(EVAL_CHANGES.source).toContain('D158')
    expect(EVAL_CHANGES.text).not.toMatch(/no change has been made/i)
    const evals = CRITERIA.find((c) => c.name === 'Evals for core AI functionality')
    expect(evals?.evidence).not.toMatch(/no change has been made/i)
    expect(evals?.source).toContain('D158')
  })
})

// MKC-675 (criteria review, 11.12.2026): eval/iterations.md logs eight changes, and the public
// demo serves six advisor examples (`DEFAULT_SITES` in backend/src/mkc/api/public.py).
describe('the eval changes and the demo examples (MKC-675)', () => {
  it('counts eight changes and names the main ones by decision', async () => {
    const { EVAL_CHANGES, CRITERIA } = await import('./content')
    expect(EVAL_CHANGES.text).toMatch(/^Eight changes/)
    const evals = CRITERIA.find((c) => c.name === 'Evals for core AI functionality')
    expect(evals?.evidence).toMatch(/eight changes/i)
    for (const code of ['D299', 'D302', 'D322', 'D338', 'D339']) {
      expect(EVAL_CHANGES.source, code).toContain(code)
    }
  })

  it('says the public demo has six advisor examples', () => {
    const demo = FEATURES.find((f) => f.title === 'Public demo')
    expect(demo?.summary).toMatch(/six synthetic advisor examples/)
  })
})
