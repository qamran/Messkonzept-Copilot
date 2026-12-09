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
      // The user (09.12.2026): "Case 5" is said once on the page; a step tag is
      // "Brief step <n> · <the brief's name of that step>".
      expect(feature.tag).toMatch(/^(Brief step [1-5] · .+|Course topic|Criterion [1-8])$/)
      checkSources(owner, feature.source)
      checkLink(owner, feature.link)
    }
    expect(new Set(FEATURES.map((f) => f.title)).size, 'titles are unique').toBe(FEATURES.length)
  })

  it('covers each of the five Case 5 steps with a feature', () => {
    for (const step of [1, 2, 3, 4, 5]) {
      expect(
        FEATURES.some((f) => f.tag.startsWith(`Brief step ${step} · `)),
        `a feature answers brief step ${step}`,
      ).toBe(true)
    }
  })

  // The user (09.12.2026): "Step 1 · Workflow" did not say what it meant. A step tag uses the
  // brief's own name of the step, and each step carries the brief's sentence (AE.CAP_afa.md).
  it("names each step tag after the brief's step and carries the brief's sentence", () => {
    for (const feature of FEATURES.filter((f) => f.tag.startsWith('Brief step'))) {
      const n = Number(feature.tag.slice('Brief step '.length, 'Brief step '.length + 1))
      const step = CASE5_STEPS.find((s) => s.step === n)
      expect(feature.tag).toBe(`Brief step ${n} · ${step?.name}`)
    }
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
