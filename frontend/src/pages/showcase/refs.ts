// MKC-615 (the user, 09.12.2026): "what are MKC-21, MKC-28, D93, D54?". Every source code on the
// showcase page links to what it names and shows its title on hover:
// - `MKC-<n>`: a ticket, the GitHub issue (a sub-issue such as MKC-595.14 is an issue of its own);
// - `D<n>`: a decision of the design doc's log (section 18), titled as its row begins;
// - `ADR <nnn>`: an architecture decision record in docs/adr/, titled as its heading says.
// `refs.test.ts` checks each title against its source (issue titles are copied from GitHub on
// 09.12.2026; decision and ADR titles are checked against the docs).

import { DOC_BASE } from './content'

export type Ref = { title: string; href: string }

const ISSUES = 'https://github.com/qamran/Messkonzept-Copilot/issues/'
const DECISIONS = `${DOC_BASE}docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log`

const ticket = (code: string, issue: number, title: string): [string, Ref] => [
  code,
  { title: `${code}: ${title}`, href: `${ISSUES}${issue}` },
]
const decision = (n: number, title: string): [string, Ref] => [
  `D${n}`,
  { title: `Decision ${n}: ${title}`, href: DECISIONS },
]
const adr = (n: string, file: string, title: string): [string, Ref] => [
  `ADR ${n}`,
  { title: `ADR ${n}: ${title}`, href: `${DOC_BASE}docs/adr/${file}` },
]

export const REFS: Record<string, Ref> = Object.fromEntries([
  ticket('MKC-10', 10, 'Continuous deployment (k3s + Vercel)'),
  ticket('MKC-14', 14, 'Tool registry and per-context allow-lists'),
  ticket('MKC-15', 15, 'Item loop, work queue and states'),
  ticket('MKC-16', 16, 'Turn checkpoints, resume, tool cache, idempotency'),
  ticket('MKC-17', 17, 'Run executor (worker with lease)'),
  ticket('MKC-18', 18, 'Limits and retries'),
  ticket('MKC-19', 19, 'Tracing (Langfuse + run log)'),
  ticket('MKC-20', 20, 'Baseline mode, failure injection and CLI'),
  ticket('MKC-21', 21, 'Fetch and segment (Berlin)'),
  ticket('MKC-22', 22, 'Text and table extraction'),
  ticket('MKC-23', 23, 'Render, draft assembly, save_draft'),
  ticket('MKC-26', 26, 'Diagram reading with agentic re-render'),
  ticket('MKC-28', 28, 'Validation and LBS inference'),
  ticket('MKC-29', 29, 'Review queue (API + UI)'),
  ticket('MKC-30', 30, 'Commit on approval, run report, export/import'),
  ticket('MKC-31', 31, 'Eval runner, E1 and E2'),
  ticket('MKC-32', 32, 'E4, harness vs baseline'),
  ticket('MKC-33', 33, 'E5, safeguard suite'),
  ticket('MKC-35', 35, 'CI eval gate'),
  ticket('MKC-36', 36, 'Site facts and follow-up questions'),
  ticket('MKC-37', 37, 'Rule table and deterministic matching'),
  ticket('MKC-38', 38, 'Explainer with checked citations'),
  ticket('MKC-40', 40, 'Runs page and trace view'),
  ticket('MKC-41', 41, 'Catalogue and comparison view'),
  ticket('MKC-42', 42, 'Eval report page'),
  ticket('MKC-43', 43, 'Public read-only demo'),
  ticket('MKC-44', 44, 'README, security notes, runbook, demo script, presentation'),
  ticket('MKC-45', 45, 'Showcase upload (user task)'),
  ticket('MKC-49', 49, 'Corpus loader, chunking and embeddings'),
  ticket('MKC-50', 50, 'Hybrid retriever'),
  ticket('MKC-51', 51, 'Legal reasons and "ask why"'),
  ticket('MKC-53', 53, 'Re-run E3/E5 and update the release'),
  ticket('MKC-54', 54, 'Read-only MCP server for the catalogue'),
  ticket('MKC-56', 56, 'Third operator'),
  ticket('MKC-365', 365, 'final live evaluation run'),
  ticket('MKC-595', 595, 'User feedback + UI enhancement'),
  ticket('MKC-595.14', 609, 'Models and prompts admin page'),
  decision(51, 'Deploy approvals'),
  decision(52, 'Provider layer'),
  decision(53, 'Tool registry'),
  decision(54, 'Item loop'),
  decision(55, 'Evals criterion'),
  decision(56, 'Checkpoints and resume'),
  decision(57, 'Run executor'),
  decision(58, 'Limits and retries'),
  decision(59, 'Tracing'),
  decision(60, 'Baseline, faults and the CLI'),
  decision(61, 'Parallel lanes'),
  decision(93, "validate_draft's rules"),
  decision(94, 'LBS inference'),
  decision(96, 'DecisionClient and the LLM fallback'),
  decision(99, 'Decisions on queued drafts'),
  decision(111, 'The explainer'),
  decision(115, 'The runs page and trace view'),
  decision(118, 'The catalogue routes'),
  decision(127, '"Ask why"'),
  decision(145, 'E4 and the open points of MKC-20'),
  decision(155, "The public demo's advisor examples are computed, not stored"),
  decision(156, "The public routes' rate limit and the client address"),
  decision(158, "One reply's tool calls are capped"),
  decision(159, 'The E5 safeguard suite'),
  decision(219, 'The CI eval gate'),
  decision(220, "The gate's outcomes until MKC-365 arms it"),
  decision(222, 'The read-only MCP server'),
  decision(228, 'The monthly restore test'),
  decision(279, 'Selected tests while building'),
  decision(281, 'No mutation pass and no separate docs-drift pass in the build flow'),
  decision(286, 'The frontend follows UI direction B, "Control room"'),
  decision(287, 'The "Models and prompts" admin page'),
  decision(299, 'The item loop tells the model when its steps run out'),
  decision(302, 'The production roles take the E6 choice'),
  decision(322, 'The extraction contract is stated in the prompts'),
  decision(330, 'The CI eval gate is armed'),
  decision(334, 'E5 runs with the scripted attacker only'),
  decision(335, 'The final corpus is the eight law sources'),
  decision(337, 'The RAG relevance floor is 0.4'),
  decision(338, 'The reranker is on by default'),
  decision(339, 'The production roles after the E6 bake-off'),
  decision(341, "The live E4 result is J5c's run"),
  adr('001', '241120261430-adr-001-harness.md', 'Custom agent harness on LangChain model and tool plumbing'),
  adr('002', '241120261430-adr-002-hosting.md', 'Frontend on Vercel, backend on k3s (Oracle Cloud Always Free)'),
  adr('003', '241120261430-adr-003-database.md', 'Supabase Postgres and Storage instead of SQLite'),
  adr('005', '241120261456-adr-005-ticket-workflow.md', 'Ticket workflow on GitHub Issues and a public Projects board'),
])

/** A source's link: a known code, a repo doc path (`*.md`) on GitHub, or no link. */
export function refLink(code: string): { href: string | null; title: string } {
  const ref = REFS[code]
  if (ref != null) return ref
  if (code.endsWith('.md')) return { href: `${DOC_BASE}${code}`, title: code }
  return { href: null, title: code }
}
