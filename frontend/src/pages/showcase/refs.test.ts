/// <reference types="node" />
import { readFileSync } from 'node:fs'

import { describe, expect, it } from 'vitest'

import { CASE5_STEPS, CRITERIA, FEATURES, STACK_SOURCE, TOPICS, WHAT_IT_IS } from './content'
import { REFS, refLink } from './refs'

// MKC-615 (the user, 09.12.2026): "what are MKC-21, MKC-28, D93, D54?". Every source code on the
// page (ticket, decision, ADR) links to what it names and shows its title on hover. `REFS` in
// `./refs.ts` holds one entry per code: `{ title, href }`. A repo doc path (`README.md`) links to
// its GitHub page with the path as its title.

const ISSUES = 'https://github.com/qamran/Messkonzept-Copilot/issues/'
const DOCS = 'https://github.com/qamran/Messkonzept-Copilot/blob/main/'
const DESIGN = 'docs/superpowers/specs/241120261330-messkonzept-copilot-design.md'

// Vitest runs from `frontend/`; the repo root is one up.
const repo = (path: string) => readFileSync(`${process.cwd()}/../${path}`, 'utf8')
const plain = (text: string) => text.replace(/`/g, '').replace(/\s+/g, ' ')

function usedCodes(): string[] {
  const lists = [
    ...FEATURES.map((f) => f.source),
    ...TOPICS.map((t) => t.source),
    ...CRITERIA.map((c) => c.source),
    ...CASE5_STEPS.map((s) => s.source),
    WHAT_IT_IS.source,
    STACK_SOURCE,
  ]
  return [...new Set(lists.flat())].filter((ref) => !ref.endsWith('.md'))
}

describe('the source codes (MKC-615)', () => {
  it('has a title and a link for every code the page uses', () => {
    for (const code of usedCodes()) {
      expect(REFS[code], `${code} is in REFS`).toBeDefined()
      expect(REFS[code].title.trim(), `${code}: title`).not.toBe('')
    }
  })

  it('links a ticket to its GitHub issue', () => {
    expect(refLink('MKC-21')).toEqual({ href: `${ISSUES}21`, title: 'MKC-21: Fetch and segment (Berlin)' })
    // A sub-issue is an issue of its own.
    expect(refLink('MKC-595.14').href).toBe(`${ISSUES}609`)
    for (const code of usedCodes().filter((c) => c.startsWith('MKC-'))) {
      expect(REFS[code].href, code).toMatch(new RegExp(`^${ISSUES}\\d+$`))
      expect(REFS[code].title, code).toMatch(new RegExp(`^${code.replace('.', '\\.')}: `))
    }
  })

  it("links a decision to the decision log, titled as its row says", () => {
    const design = repo(DESIGN)
    for (const code of usedCodes().filter((c) => /^D\d+$/.test(c))) {
      const n = code.slice(1)
      const row = design.split('\n').find((line) => line.startsWith(`| ${n} |`))
      expect(row, `decision ${n} has a row`).toBeDefined()
      const { href, title } = refLink(code)
      expect(href).toBe(`${DOCS}${DESIGN}#18-decision-log`)
      expect(title.startsWith(`Decision ${n}: `), title).toBe(true)
      expect(plain(row!), `${code}'s title comes from its row`).toContain(plain(title.slice(`Decision ${n}: `.length)))
    }
  })

  it('links an ADR to its file, titled as its heading says', () => {
    for (const code of usedCodes().filter((c) => c.startsWith('ADR '))) {
      const { title } = refLink(code)
      const href = refLink(code).href ?? ''
      expect(href.startsWith(`${DOCS}docs/adr/`), href).toBe(true)
      const heading = repo(href.slice(DOCS.length)).split('\n')[0]
      expect(heading, code).toContain(title.slice(`${code}: `.length))
    }
  })

  it('links a repo doc path to its GitHub page', () => {
    expect(refLink('README.md')).toEqual({ href: `${DOCS}README.md`, title: 'README.md' })
  })

  it('gives an unknown code no link', () => {
    expect(refLink('MKC-99999')).toEqual({ href: null, title: 'MKC-99999' })
  })
})
