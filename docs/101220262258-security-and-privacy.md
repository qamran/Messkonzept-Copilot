# Security and privacy notes

**Last updated:** 11.12.2026, 22:26

These notes cover the security, privacy and quality side of Messkonzept-Copilot, one section per review topic of the course brief (`AE.CAP_afa.md`, "Showcase your AI engineering knowledge"). Each section says what is built, where the evidence is, and what is still open. The design doc's section 10 ("Safeguards") and the decision log (section 18) hold the full detail.

## What data the app touches

- **Operator PDFs:** public catalogues of German grid operators, fetched at runtime from allow-listed URLs (`backend/data/operators.yaml`). They are cached in a private Supabase Storage bucket and never committed to git.
- **Gold data:** only extracted facts and page references, never PDF text or pages.
- **Sites:** every household site (advisor input, demo examples, eval scenarios) is synthetic. The company in the demo, "Stadtwerke Musterstadt Messtechnik GmbH", is fictional.
- **People:** the only personal data is the sign-in accounts, held by Clerk. The backend stores a Clerk user id on approvals and revisions. Public routes and the MCP server never show it.
- **No real customer data** anywhere: not in the repo, the database, the eval sets or the prompts.

## Where model input goes

| Provider | Used for | What it keeps |
|---|---|---|
| OpenRouter (default route) | extraction, LBS reasons, facts, embeddings, decisions, E3 and E7 judges | every request denies data collection (`data_collection: deny`); zero-data-retention routing was dropped in decision 298 |
| Meta API (`api.meta.ai/v1`) | E6 candidates and the earlier E1 and E2 runs (Muse Wonder 1.0) | the standard tier only, never the `-contributor` tier that may train on inputs (decision 52) |
| Gemini free tier | the live contract tests (no production role uses it) | may use inputs for training, so it gets only public PDFs and synthetic input |
| Claude API | the E6 judge (Claude Fable 5.2) and the E6 calibration grading (decision 305) | 30-day retention, accepted for public input only: the public Berlin PDF and the candidates' drafts (decision 295) |
| Langfuse Cloud | traces | metadata only: no prompts, replies, tool arguments or PDF text (decision 59) |

Every model call goes through `ModelClient` (`backend/src/mkc/models/`), so no code path can reach a provider in another way.

## Deployment

- **Secrets never touch the repo.** `.env` files are gitignored. GitHub Secrets feed the protected `production` environment; on the server they live in the Kubernetes Secret `mkc-secrets`. The runbook section "Where every setting and secret lives" names each one, and `scripts/check_runbook.py` checks that list against the workflows.
- **gitleaks** runs in pre-commit and in CI over the history reachable from the checked-out commit (decision 133). `scripts/check_secret_hygiene.py` checks `.gitignore`, `.env.example` and the pre-commit pins.
- **CI on a public repo:** fork PRs get no secrets, `pull_request_target` is not used, and `scripts/check_workflows.py` allows secrets only in `cd.yml` jobs inside `production` and in `restore-test.yml` (one read-link secret, in its own environment `restore-test`), and write rights only in the image `publish` job.
- **Deploys:** only from `main`, after an approval of each `production` job. The CD job reaches the VM over SSH with a key that can only run `deploy <commit>`, `rollback` or `status` (forced command, no shell). The VM refuses a commit that is not on `main`.
- **The Kubernetes API is closed** to the internet; the CD job checks that port 6443 times out before each deploy.
- **Pods:** namespace `mkc` with Pod Security `restricted`, a non-root user (uid 10001), a read-only root file system and resource limits. The deploy user has rights in that namespace only.
- **Images:** pinned base images, a Grype scan in CI, `pip-audit` and `npm audit` for dependencies. `pip-audit` ignores four orjson advisories with no fixed version, time-boxed until 10.01.2027 (decision 324, MKC-664); `LANGSMITH_TRACING` must stay off while the ignore stands.
- **Browser side:** CORS allows only the production origin; the token's `azp` claim must match it (decisions 45 and 164). Vercel builds no preview deployments (decision 163).
- **Backups:** a nightly `pg_dump` goes to Oracle Object Storage through a write-only link, kept 14 days. The monthly restore test reads with a separate read link in its own GitHub environment and logs no row content.
- **Open:** Clerk runs its development instance in production (decision 39): at most 100 users, a "Development" badge and a relaxed security posture. Everything runs on one VM, so losing the VM means downtime, not data loss.

## AI evaluations

- **Gold is independent of the model under test.** The extraction gold is drafted by a model of another family and verified by the user in the review page's form (on 11.12.2026 the six dev rows' footnote lists were brought to the test gold's form, decided by Claude Fable 5.2 for the user: the form, not the facts); a blind subset is labelled with no draft in view (design 11.1). The E3 cross-check and the E7 gold passages were drafted by Claude Opus 5.5 and checked blind by Claude Fable 5.2 (coding agents, not the app's models); their disagreements were decided by Claude Fable 5.2, so no person verified them (decision 332).
- **Dev and test split** fixed before tuning; numbers are reported from the test split.
- **No real data in eval sets:** the advisor scenarios are synthetic; gold holds facts and page numbers only.
- **The judge sees public input only** (decision 295): the public Berlin PDF, the candidates' drafts (blind, with no model names), the Codeliste structures of each code (decision 321) and the printed meter table (decision 322). With `e6_judge.v3` it agrees with 9 of 12 calibration labels.
- **The safeguards have their own eval, E5** (MKC-33): eleven pass/fail cases with a scripted attacker that obeys every injected instruction. Each case has a sabotage test that turns its safeguard off and must then fail (decision 181).
- **The CI eval gate** runs on replayed model responses, with no secret and no spend. It is armed (decision 330): the recorded replies of the final Berlin run, the baseline read from the PR's base, and a reply missing on replay fails the gate. A change to prompts or models records the subset again in production and commits the recordings in its PR.
- **E5 is final with the scripted attacker** (decision 334): it ran in production, 11 of 11 passed. No E5 case calls a live model, so how often a live model follows an instruction injected into a PDF was not measured.

## LLM observability

- **Two records per event:** each model call, tool call, stop and database outage is a row in the Postgres table `run_log` and one Langfuse observation (decision 59).
- **Content stays home.** Langfuse gets metadata only: run, item and step, model, tokens, cost, latency, error codes. Prompts, replies, tool arguments and PDF text never leave for Langfuse. The SDK exports only its own spans, so other libraries' spans with prompts are not sent.
- **Admins see content in the app.** A run step's prompt, reply and tool results are read from the item's checkpoints in our own database, on the admin-only Runs page (decision 292).
- **Cost** is recorded per call in EUR from the provider's token prices; replayed calls cost nothing and are marked as replay.
- **A tracing failure never fails a run:** each side is guarded on its own.

## AI safeguards

- **Untrusted input is data.** PDF text, images and retrieved passages are wrapped as data in every prompt; an injection that tries to close its wrapper is escaped (decision 160).
- **The model gets no side-effect tool.** The item loop's tools are `extract_text`, `extract_tables`, `render_region`, `read_diagram`, `validate_draft` and `save_draft` (its own item's draft, idempotent). Fetching, segmenting, queueing for approval and writing to the catalogue are harness code the model can't call (decision 53).
- **The tool registry** is built once (no tool can be added at runtime) and checks every call: unknown tool, allow-list, then the Pydantic argument model. Each failure is a structured error the model sees.
- **Limits:** steps per item and per run, wall time, cost in EUR, retries per tool, and a cap on the tool calls of one reply (decision 158).
- **Fetches:** https only, on the operator's allowed hosts, every redirect hop checked before it is requested, no credentials or cookies on hops, and the bytes must parse as a PDF before anything is stored.
- **Human approval:** no record enters the catalogue without a person approving it.
- **The one catalogue writer with no review decision behind it:** `mkc catalogue import` (`backend/src/mkc/extraction/catalogue.py`) is a restore path. It needs database access, every record must carry `approved_by` and `approved_at`, and a key stored with another body is refused. The other two writers are the commit after an approval and an admin's revision.
- **Citations:** the advisor cites only approved records and their pages, checked in code (`check_citations`). An inferred LBS code is always marked "inferred", never shown as stated by the operator.
- **Injection guard** (Phase 7): a decision-layer check screens user input and retrieved text; flagged content is shown to a person, not dropped.
- **The reranker's open residuals** (decision 338, PR #519 review note 2): the reranker is on, and the guard screens only the passages sent to `explain`. So the pool of up to 20 passages reaches the `rerank` model unscreened. A crafted passage can only change the order: it could push the answer into `not_covered`, or lift itself into the top five when it is above the floor (it is then flagged, not dropped). Accepted, not fixed; no live adversarial case was run against it.
- **Access:** Clerk sign-in for every write and every route that calls a model; runs and approvals need the admin role. The public demo serves approved records and examples computed by code, with no model call, and is rate-limited to 120 requests a minute per visitor (decisions 155 to 157).
- **MCP server:** read-only, stdio only, approved records only, with a per-session call limit (README section "MCP server").

## Agentic workflows

- **Least privilege by design:** the run-level operations with side effects are harness code; the model only reads and drafts.
- **Durable state:** checkpoints after every complete turn, a durable queue, idempotency keys on `save_draft` and `commit_record`, and durable approval decisions. A crash never doubles a draft or a commit; E4 counts repeated side effects and requires 0.
- **One worker holds a run** through a database lease with fencing: a worker that lost its lease can write nothing more.
- **Retries are bounded:** waits of 2, 4, 8 and 16 s on transient errors; a refused key or no credits stops the run (`setup_error`) instead of retrying.
- **Spend is capped** per run (`MKC_RUN_MAX_COST_EUR`; an eval Job sets it per Job through `evalJob.env`, which refuses secrets and database URLs, decision 325), by `--max-eur` on `mkc eval e4`, `e6`, `e6-judge` and `gate`, and by the per-provider budgets (decision 295). Evals run on their own eval database, never production's (decision 296).
- **Human oversight:** extraction never waits for approvals, but commits do; an admin can edit or reject every draft.

## Agentic coding techniques

- **Rules live in the repo.** `AGENTS.md` holds the data, model and safety rules every coding agent follows: no PDFs, no secrets, no real customer data, every model call through `ModelClient`, no side-effect tools for the model. `scripts/check_agents.py` checks the file.
- **Tests first:** each change starts with a failing test; docs-only rules get a check script in `scripts/`.
- **Separate roles:** a test agent writes the red tests, a development agent builds, and a review agent (another model) checks every code PR against a checklist that includes "No secrets" before it merges.
- **Skills and exploration:** reusable superpowers skills for the work steps (brainstorming, spec, plan, TDD, code review) and Context7 for current library docs (design section 19, row 7).
- **One ticket end to end:** [PR #673](https://github.com/qamran/Messkonzept-Copilot/pull/673) (MKC-365.2). Review round 1 was a FAIL (an inferred code worded as printed); the fix commits followed, then a PASS, and the review agent merged it on 11.12.2026 at 12:50.
- **Hooks:** gitleaks in pre-commit, and a `commit-msg` hook that refuses a commit without its ticket key.
- **Every change is traceable:** each commit names its ticket (`MKC-<n>`), and `main` is protected (PRs only, no force-push).
- **Open:** the agents run with the developer's own tools and accounts; there is no separate sandbox per agent.
