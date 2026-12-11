// MKC-615 (decision 290): the content of the public showcase page "How it's built" (`/about`).
// Every claim names its source: a decision of the design doc's log (`D<n>`), a ticket (`MKC-<n>`),
// an ADR (`ADR <nnn>`) or a repo path of a Markdown doc. A status says how far a claim holds at
// this head: `live` (built and reachable in the product), `partial` (built, but limited or not
// yet measured live), `planned` (not built). When in doubt, the lower status. Eval scores are not
// written here: the page reads them from the committed reports (`committedReports()`).

/** How far a feature is built. */
export type Status = 'live' | 'partial' | 'planned'

/** A card's link: an app route (`/demo`) or a repo path of a Markdown doc (`docs/….md`). */
export type Link = { kind: 'try' | 'see'; to: string }

/** Who can open an app route: everyone, any signed-in user, or an admin. */
export type Access = 'public' | 'signed-in' | 'admin'

export type Feature = {
  title: string
  /** One line on what it does in this project. */
  summary: string
  status: Status
  /** What the card answers: a brief step's name (one of CASE5_STEPS), "Course topic" or "Criterion <1-8>". */
  tag: string
  source: string[]
  link: Link
  /** For an app route: who can open it (a doc link has none). */
  access?: Access
  /** Partial or Planned only: what is built and what is missing, shown on hover of the badge. */
  gap?: string
}

export type Topic = { name: string; what: string; source: string[]; link: Link }

export type Criterion = {
  name: string
  /** The rounded share of the final score, in per cent (`AE.CAP_afa.md`). */
  weight: number
  status: 'done' | 'partial' | 'planned'
  evidence: string
  source: string[]
}

/** A step of the Case 5 brief: its name and sentence as `AE.CAP_afa.md` words them, and where this
 * project answers it. */
export type CaseStep = { step: number; name: string; brief: string; where: string; source: string[] }

export type StackGroup = { name: string; items: string[] }

/** A repo doc opens on GitHub, on `main` of the home repo. */
export const DOC_BASE = 'https://github.com/qamran/Messkonzept-Copilot/blob/main/'

/** A link's target: an app route as is, a repo doc as its GitHub page. */
export function linkHref(link: Link): string {
  return link.to.startsWith('/') ? link.to : `${DOC_BASE}${link.to}`
}

const DESIGN = 'docs/superpowers/specs/241120261330-messkonzept-copilot-design.md'
const RUNBOOK = 'docs/251120261645-runbook.md'
const STATUS_DOC = 'docs/241120261430-project-status.md'
const ADR_001 = 'docs/adr/241120261430-adr-001-harness.md'

// --- What it is ----------------------------------------------------------------------------------

export const WHAT_IT_IS = {
  problem:
    "German grid operators publish their Messkonzepte (how a site's meters are set up) as PDFs, each in its own layout. A metering operator has to read them by hand to find the concept, and its LBS code, that fits a household site.",
  workflow: [
    'Operator PDF',
    'Agent extraction, one concept at a time',
    'Human approval',
    'Catalogue keyed by LBS code',
    'Site advisor with page citations',
  ],
  impact:
    'The approved catalogue answers "which Messkonzept fits this site?" with the operator\'s own page as the source, and marks every LBS code the operator did not print as inferred.',
  note: 'All sites are synthetic; the company is fictional (Stadtwerke Musterstadt Messtechnik GmbH).',
  source: ['README.md', 'AE.CAP_afa.md', DESIGN],
}

// --- The brief: Case 5's five steps --------------------------------------------------------------

// A step's sources are not written here: they are those of the cards that answer it (below).
const STEP_TEXT: Omit<CaseStep, 'source'>[] = [
  {
    step: 1,
    name: 'Define the workflow',
    brief:
      'Choose a task requiring several tool calls. Define its inputs, expected outputs, and checks for successful completion.',
    where:
      'An extraction run reads one operator PDF: each concept is an item with a draft record, checked by code before a person sees it.',
  },
  {
    step: 2,
    name: 'Build the execution loop',
    brief:
      'Use a model with tool-calling support through OpenRouter. Send the task and available tools to the model, execute valid tool requests, and return results until the task finishes or a limit is reached.',
    where:
      'Our own tool-calling loop per item through OpenRouter; LangChain only for chat models, tool schemas and structured output.',
  },
  {
    step: 3,
    name: 'Save progress and resume',
    brief:
      'Save completed steps, tool results, and pending work at checkpoints. Restore the context needed to continue an interrupted run without repeating completed actions.',
    where:
      'Checkpoints at every turn in Postgres; a stopped run resumes without repeating a saved turn or a side effect; one worker holds a lease on the run.',
  },
  {
    step: 4,
    name: 'Control execution',
    brief:
      'Restrict allowed tools and validate their arguments. Require user approval for consequential actions, such as sending messages or changing external records. Set maximum steps, time, cost, and retry counts.',
    where:
      'Allow-listed tools with validated arguments, no side-effect tools for the model, limits on steps, time, cost and retries, and human approval before the catalogue.',
  },
  {
    step: 5,
    name: 'Record and evaluate runs',
    brief:
      'Record a trace of model requests, tool calls, results, and errors. Test a small task set, including failed tools and interrupted runs. Compare completion rate, cost, and recovery behaviour against a simple agent loop without checkpoints.',
    where:
      'Every model and tool call in a run log and in Langfuse; E4 compares the harness with a simple loop under injected faults.',
  },
]

// --- The feature map -----------------------------------------------------------------------------

export const FEATURES: Feature[] = [
  {
    title: 'Extraction runs',
    summary:
      'Fetches an operator PDF from an allow-listed URL, splits it into concepts and drafts a record for each: text and tables by code, the meter diagram by a vision model.',
    status: 'live',
    tag: 'Define the workflow',
    source: ['MKC-21', 'MKC-22', 'MKC-23', 'MKC-26'],
    link: { kind: 'try', to: '/runs' },
    access: 'admin',
  },
  {
    title: 'Draft checks and LBS inference',
    summary:
      'Code checks each draft against the page: diagram labels, printed LBS codes, the topology. Where the operator prints no code, candidates are inferred and marked inferred.',
    status: 'live',
    tag: 'Define the workflow',
    source: ['MKC-28', 'D93', 'D94'],
    link: { kind: 'see', to: DESIGN },
  },
  {
    title: 'Own tool-calling loop',
    summary:
      'One model-driven loop per item, inside a code-driven queue. LangChain does the plumbing; the loop and all control logic are our own.',
    status: 'live',
    tag: 'Build the execution loop',
    source: ['ADR 001', 'MKC-15', 'D54'],
    link: { kind: 'see', to: ADR_001 },
  },
  {
    title: 'Checkpoints and resume',
    summary:
      'Each turn is saved in Postgres. A stopped run resumes after its last saved turn, and saving a draft twice changes nothing.',
    status: 'live',
    tag: 'Save progress and resume',
    source: ['MKC-16', 'MKC-17', 'D56', 'D57'],
    link: { kind: 'try', to: '/runs' },
    access: 'admin',
  },
  {
    title: 'Allow-listed tools',
    summary:
      'Tools are fixed at start-up and allowed per context; arguments are validated. Fetching, committing and enqueueing approvals are harness code, never model tools.',
    status: 'live',
    tag: 'Control execution',
    source: ['MKC-14', 'D53'],
    link: { kind: 'see', to: ADR_001 },
  },
  {
    title: 'Limits and retries',
    summary:
      'Limits on steps, wall time, cost in EUR and retries, each with its own stop reason; backoff on timeouts and rate limits; at most 8 tool calls per model reply.',
    status: 'live',
    tag: 'Control execution',
    source: ['MKC-18', 'D58', 'D158'],
    link: { kind: 'see', to: RUNBOOK },
  },
  {
    title: 'Human approval',
    summary:
      'A person approves, edits or rejects each draft beside the rendered PDF region. Nothing enters the catalogue without approval.',
    status: 'live',
    tag: 'Control execution',
    source: ['MKC-29', 'MKC-30', 'D99'],
    link: { kind: 'try', to: '/review' },
    access: 'admin',
  },
  {
    title: 'Run log and Langfuse traces',
    summary:
      'Every model call, tool call and stop is a run log row and a Langfuse observation, with tokens, cost and latency. The Runs page shows each run as a trace.',
    status: 'live',
    tag: 'Record and evaluate runs',
    source: ['MKC-19', 'MKC-40', 'D59', 'D115'],
    link: { kind: 'try', to: '/runs' },
    access: 'admin',
  },
  {
    title: 'Harness vs a simple loop (E4)',
    summary:
      'The same items run with and without checkpoints, under injected kills, timeouts and bad replies, on a live model (GPT-6 Luna). The harness repeated no side effect in any fault plan; the simple loop saved a draft twice after a kill during approval.',
    status: 'live',
    tag: 'Record and evaluate runs',
    source: ['MKC-20', 'MKC-32', 'D60', 'D145', 'D341'],
    link: { kind: 'try', to: '/eval/reports' },
    access: 'admin',
  },
  {
    title: 'Site advisor',
    summary:
      'Describe a household site in your own words; confirm the facts; deterministic rules pick the concept from approved records, with its LBS code and the page it cites.',
    status: 'live',
    tag: 'Criterion 1',
    source: ['MKC-36', 'MKC-37', 'MKC-38', 'D111'],
    link: { kind: 'try', to: '/advisor' },
    access: 'signed-in',
  },
  {
    title: 'Legal reasons and "ask why"',
    summary:
      'Retrieval over eight law sources, EnWG §14a, the MsbG and six EEG paragraphs (pgvector plus German full-text search) adds the law behind a recommendation; "ask why" reranks the passages and explains (decision 338).',
    status: 'live',
    tag: 'Criterion 4',
    source: ['MKC-49', 'MKC-50', 'MKC-51', 'D127', 'D335'],
    link: { kind: 'try', to: '/advisor' },
    access: 'signed-in',
  },
  {
    title: 'Catalogue and LBS comparison',
    summary:
      'The approved records per operator and side by side by LBS code. Today only Stromnetz Berlin has approved records, so the comparison has one operator.',
    status: 'partial',
    tag: 'Criterion 1',
    source: ['MKC-41', 'D118'],
    gap: 'Built: the catalogue and the side-by-side comparison. Missing: approved records for a second operator; only Stromnetz Berlin has them.',
    link: { kind: 'try', to: '/catalogue' },
    access: 'signed-in',
  },
  {
    title: 'Public demo',
    summary:
      'The catalogue and six synthetic advisor examples, with no sign-in and no model call; rate-limited per visitor.',
    status: 'live',
    tag: 'Criterion 2',
    source: ['MKC-43', 'D155', 'D156'],
    link: { kind: 'try', to: '/demo' },
    access: 'public',
  },
  {
    title: 'Control-room interface',
    summary:
      'One design across every page, dark and light, checked page by page in the browser with the user.',
    status: 'live',
    tag: 'Criterion 2',
    source: ['MKC-595', 'D286'],
    link: { kind: 'try', to: '/' },
    access: 'public',
  },
  {
    title: 'Models and prompts page',
    summary:
      "An admin changes a role's model or a prompt's editable part with a reason; each trace and eval report names the versions it used.",
    status: 'live',
    tag: 'Criterion 5',
    source: ['MKC-595.14', 'D287'],
    link: { kind: 'try', to: '/admin/models' },
    access: 'admin',
  },
  {
    title: 'Eval suites and report page',
    summary:
      'Runners for E1 to E9 write versioned reports, and the eval report page shows them. Every suite ran live in production on the eval database (11.12.2026); E1 and E7 were repeated to show their spread.',
    status: 'live',
    tag: 'Criterion 6',
    source: ['MKC-31', 'MKC-42', 'D55', 'MKC-365', 'D341'],
    link: { kind: 'try', to: '/eval/reports' },
    access: 'admin',
  },
  {
    title: 'CI eval gate',
    summary:
      'A required CI check that replays a fixed E1 subset with the final Berlin run\'s recorded replies and fails a PR on a case that passed before, a metric that drops beyond its tolerance, or a reply missing on replay.',
    status: 'live',
    tag: 'Criterion 6',
    source: ['MKC-35', 'D219', 'D220', 'D330'],
    link: { kind: 'see', to: STATUS_DOC },
  },
  {
    title: 'Safeguard suite (E5)',
    summary:
      'Eleven attacks, from injected PDF text to over-limit calls, run against the real harness in production. All pass with a scripted attacker that obeys every injected instruction, the worst case for the guards.',
    status: 'partial',
    tag: 'Criterion 7',
    source: ['MKC-33', 'D158', 'D159', 'MKC-53', 'D334'],
    gap: 'Built: eleven attacks against the real harness, all passing in production against the worst case, a scripted attacker that obeys every injection. Missing: how often a live model follows an injected instruction; not measured, by choice (decision 334).',
    link: { kind: 'see', to: DESIGN },
  },
  {
    title: 'Read-only MCP server',
    summary:
      'An MCP client can look up the approved catalogue through three read-only tools. It runs locally over stdio; it is not deployed.',
    status: 'partial',
    tag: 'Criterion 4',
    source: ['MKC-54', 'D222'],
    gap: 'Built: three read-only tools over stdio. Missing: a deployed server; it runs locally only.',
    link: { kind: 'see', to: 'README.md' },
  },
  {
    title: 'Deploy pipeline',
    summary:
      'CI on every PR; from main, CD deploys the backend to k3s with Helm and the frontend to Vercel, behind a protected production gate. Nightly backups and a monthly restore test.',
    status: 'live',
    tag: 'Course topic',
    source: ['ADR 002', 'MKC-10', 'D51', 'D228'],
    link: { kind: 'see', to: RUNBOOK },
  },
  {
    title: 'Agent lanes for the build',
    summary:
      'Coding agents follow AGENTS.md: a test agent writes red tests, a development agent makes them green, a review agent checks the PR against the ticket.',
    status: 'live',
    tag: 'Course topic',
    source: ['ADR 005', 'D61', 'D281'],
    link: { kind: 'see', to: 'AGENTS.md' },
  },
  {
    title: 'Showcase upload',
    summary:
      'The Turing College showcase entry (showcase.turingcollege.com/project/8739649b-3bbf-4ff1-81dd-c0e2ed6c21c0), linked at the top of the README.',
    status: 'live',
    tag: 'Criterion 8',
    source: ['MKC-45'],
    link: { kind: 'see', to: 'README.md' },
  },
]

// The user (09.12.2026): "why are the lookups not same". A brief step's sources are those of
// the cards that answer it (`tag` = the step's name), in card order, each once.
export const CASE5_STEPS: CaseStep[] = STEP_TEXT.map((step) => ({
  ...step,
  source: [...new Set(FEATURES.filter((f) => f.tag === step.name).flatMap((f) => f.source))],
}))

// --- Course topics (the brief's "Showcase your AI engineering knowledge") ------------------------

export const TOPICS: Topic[] = [
  {
    name: 'Deployment',
    what: 'Frontend on Vercel; API and worker on k3s on an Oracle Always Free VM, installed with Helm; Supabase Postgres. Secrets live in GitHub and Kubernetes Secrets. CD deploys only from main, behind a protected gate, and checks the new version after each deploy.',
    source: ['ADR 002', 'ADR 003', 'MKC-10', 'D51'],
    link: { kind: 'see', to: RUNBOOK },
  },
  {
    name: 'AI evaluations',
    what: 'Nine suites (E1 to E9) on representative cases with independent gold and a dev/test split; reports are versioned files. Every suite ran live in production (MKC-365). An armed CI gate replays the final Berlin run and stops a change that breaks cases that passed.',
    source: ['D55', 'MKC-31', 'MKC-35', 'MKC-365', 'D330'],
    link: { kind: 'see', to: DESIGN },
  },
  {
    name: 'LLM observability',
    what: 'Each model call, tool call and stop is a run log row and a Langfuse observation with tokens, cost, latency and errors. Prompts, replies and PDF text are never sent to Langfuse.',
    source: ['MKC-19', 'D59', 'MKC-40'],
    link: { kind: 'see', to: RUNBOOK },
  },
  {
    name: 'AI safeguards',
    what: 'No side-effect tools for the model; allow-listed tools with validated arguments; PDF text and retrieved passages go in as data; a scope guard and an injection guard on advisor input; Clerk roles; model routing that refuses providers which train on our data.',
    source: ['D53', 'D96', 'D158', 'MKC-33'],
    link: { kind: 'see', to: DESIGN },
  },
  {
    name: 'Agentic workflows',
    what: 'A code-driven queue with a model-driven tool loop per item; saved turns; retries with backoff and one corrective re-prompt; limits on steps, time, cost and retries; a person approves every record.',
    source: ['ADR 001', 'D56', 'D58', 'MKC-29'],
    link: { kind: 'see', to: ADR_001 },
  },
  {
    name: 'Agentic coding techniques',
    what: 'AGENTS.md sets the rules for every coding agent. Each ticket starts with red acceptance tests from a test agent; a review agent checks each code PR against the ticket before merge. Every commit names its ticket.',
    source: ['ADR 005', 'D61', 'D281', 'AGENTS.md'],
    link: { kind: 'see', to: 'AGENTS.md' },
  },
]

// --- The eight criteria (weights from `AE.CAP_afa.md`, in the brief's order) ---------------------

export const CRITERIA: Criterion[] = [
  {
    name: 'Completeness and functionality',
    weight: 20,
    status: 'partial',
    evidence:
      'Extraction, human approval, the catalogue and the site advisor with citations and legal reasons are built and deployed. Only Stromnetz Berlin has approved records; SachsenNetze and NEW Netz are built in code but have none yet.',
    source: ['MKC-30', 'MKC-38', 'MKC-51', 'MKC-56'],
  },
  {
    name: 'User interface and interaction quality',
    weight: 13,
    status: 'done',
    evidence:
      'One design on every page, dark and light, checked in the browser with the user; a public demo with no sign-in.',
    source: ['MKC-595', 'D286', 'MKC-43'],
  },
  {
    name: 'Purpose, implementation and impact explained',
    weight: 7,
    status: 'done',
    evidence:
      'The README explains the purpose, the architecture, how to run it, the final results and the limitations; this page shows the build, and the demo script and presentation outline follow the brief.',
    source: ['README.md', 'MKC-44'],
  },
  {
    name: 'Frameworks and tools',
    weight: 13,
    status: 'done',
    evidence:
      'LangChain for model and tool plumbing only, with our own loop; OpenRouter with no-training routing; Langfuse; pgvector; MCP; Claude Code guided by AGENTS.md.',
    source: ['ADR 001', 'D52', 'D59', 'D222'],
  },
  {
    name: 'Best practices in AI engineering and design',
    weight: 13,
    status: 'done',
    evidence:
      'Tests first in every ticket; ADRs and a decision log; allow-listed tools, checkpoints, limits and traces; deploys only from main behind a gate.',
    source: ['ADR 005', 'D279', 'D281', 'ADR 001'],
  },
  {
    name: 'Evals for core AI functionality',
    weight: 13,
    status: 'done',
    evidence:
      'Nine suites, E1 to E9, ran live in production with their reports committed; E1 and E7 were repeated to show their spread. The CI eval gate is armed with the final run. Eight changes came from eval results (eval/iterations.md), among them the cap on tool calls per reply (E5, decision 158), the extraction contract in the prompt (E6, decision 322), the RAG relevance floor 0.4 (E7, decision 337) and the reranker (E7, decision 338).',
    source: ['D55', 'D158', 'D322', 'D330', 'D337', 'D338', 'MKC-365'],
  },
  {
    name: 'Security, privacy and quality',
    weight: 13,
    status: 'partial',
    evidence:
      "No side-effect tools for the model, untrusted text wrapped as data, Clerk roles, secret scanning, no-training model routing. E5's eleven cases pass in production against a scripted attacker that obeys every injection (the worst case); how often a live model follows an injected instruction is not measured (decision 334).",
    source: ['D53', 'D158', 'D159', 'MKC-53', 'D334'],
  },
  {
    name: 'Showcase submission (optional)',
    weight: 7,
    status: 'done',
    evidence:
      'Uploaded to the Turing College showcase (showcase.turingcollege.com/project/8739649b-3bbf-4ff1-81dd-c0e2ed6c21c0); the link is at the top of the README.',
    source: ['MKC-45'],
  },
]

// --- Eval results: what each suite measures (the scores come from the reports) -------------------

export const SUITES: Record<string, { name: string; measures: string; key?: string }> = {
  e1: {
    name: 'Extraction accuracy',
    measures: 'Drafted records against verified gold, field by field; exact match means every field is right.',
    key: 'exact_match',
  },
  e2: {
    name: 'LBS inference',
    measures: 'The inferred codes with the printed ones masked; top-1 means the candidate set is exactly the printed codes.',
    key: 'top1',
  },
  e3: { name: 'Site advisor', measures: 'Recommendations for synthetic sites, per operator; top-1 counts one confirmed concept.' },
  e4: {
    name: 'Harness vs simple loop',
    measures: 'Completion, cost, recovery and repeated side effects with and without checkpoints, under injected faults.',
  },
  e5: { name: 'Safeguards', measures: 'Injection, disallowed URLs, invalid arguments and limits; pass or fail.' },
  e6: { name: 'Model comparison', measures: 'Accuracy, cost and latency per candidate model and role.' },
  e7: { name: 'RAG', measures: 'Retrieval precision and recall at k, and grounding judged by a second model.' },
  e8: { name: 'Decision layer', measures: 'Accuracy and calibration of the guards on labelled synthetic sets.' },
  e9: {
    name: 'Agent trajectories',
    measures: 'Completion, steps, cost, tool-choice accuracy and valid arguments per item.',
    key: 'completion_rate',
  },
}

/** What the results changed so far (`eval/iterations.md`, decision 55). */
export const EVAL_CHANGES = {
  text: 'Eight changes so far (eval/iterations.md). The E5 case calls_per_reply showed that every tool call of one reply ran past the step limit; decision 158 caps them (3 calls run, 47 refused). E6 runs that stopped at the step limit gave the loop a step budget note and a save-only last step (decision 299). E6 chose the extraction and LBS models (decisions 302 and 339) and led to the extraction contract in the prompt (decision 322; the field F1 rose from 0.937 to 0.959 while tool fixes landed too, so not the prompt\'s alone). Calibration moved the E6 judge from 5 to 9 of 12 labels (v1 to v3). E7 set the RAG relevance floor to 0.4 (decision 337) and switched the reranker on (test precision@1 0.167 to 1.000, decision 338).',
  source: ['D55', 'D158', 'MKC-33', 'MKC-31', 'D299', 'D302', 'D322', 'D337', 'D338', 'D339'],
}

// --- Tech stack ----------------------------------------------------------------------------------

export const STACK: StackGroup[] = [
  {
    name: 'Backend',
    items: ['Python 3.12, uv', 'FastAPI, Typer CLI', 'SQLAlchemy, Alembic', 'pdfplumber, pypdfium2', 'ruff, mypy, pytest'],
  },
  {
    name: 'Models',
    items: [
      'OpenRouter, no training on our data',
      'LangChain chat models and structured output',
      'Roles: GPT-6 Luna extracts, Grok 4.5 writes LBS reasons, GPT-6.1 Terra for facts and ask why, Gemini Flash-Lite decides and reranks, Claude Haiku drafts gold and judges E3 and E7',
      'Qwen3 embeddings',
      'langchain-typesafe decision layer',
    ],
  },
  {
    name: 'Data',
    items: ['Supabase Postgres', 'pgvector and German full-text search', 'Supabase Storage', 'BDEW Codeliste LBS structures (facts only)'],
  },
  {
    name: 'Frontend',
    items: ['React, TypeScript, Vite', 'Tailwind CSS, shadcn/ui, Radix', 'Clerk sign-in and roles', 'Vitest, Testing Library'],
  },
  {
    name: 'Infra and CI',
    items: [
      'Docker images on GHCR',
      'Helm on k3s (Oracle Cloud Always Free), kind in CI',
      'Vercel',
      'GitHub Actions: CI, CD, monthly restore test',
      'gitleaks, Langfuse',
    ],
  },
  {
    name: 'Coding workflow',
    items: ['Claude Code with AGENTS.md', 'Test, development and review agents', 'GitHub Issues and a public board', 'ADRs and a decision log'],
  },
]

export const STACK_SOURCE = ['ADR 001', 'ADR 002', 'ADR 003', 'ADR 005']
