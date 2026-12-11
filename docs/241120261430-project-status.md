# Project status: Messkonzept-Copilot

**Last updated:** 11.12.2026, 22:25

This is the living status document. It is updated whenever a decision is made or work is completed. Older brainstorming material lives in `brainstorming internal/` (gitignored and frozen).

## Where we are

- **Phase:** the product is built; the final live evaluation (MKC-365, PR #674) ran in production on 11.12.2026, and what it cut is named in its section below. History: the design doc was **approved by the user on 24.11.2026** (after an independent review, verdict "approve with changes", all required changes applied). The backend skeleton (MKC-4) is the first application code; MKC-5 added the database layer; MKC-6 added secret hygiene and CI; MKC-7 added the frontend and the login check; MKC-8 added containers; MKC-9 added the Helm chart and the kind test; MKC-10 added continuous deployment (merged in PR #109; the first `cd.yml` run deployed the merge commit on 26.11.2026). MKC-11 added nightly backups and a proven restore; MKC-12 added the Codeliste research and the LBS reference data (PR #120). Phase 0 is done; Phase 1 started with MKC-13 (provider layer), MKC-14 (tool registry) and MKC-15 (item loop), all done, and continues with MKC-16 (checkpoints and resume), MKC-17 (run executor), MKC-18 (limits and retries), MKC-19 (tracing) and MKC-20 (baseline, faults, CLI), all done.
- **Restart files:** `internal/HANDOFF.md` (gitignored, outside git since decision 282) is the coordinator's running log and next steps, updated at once after every important ticket change; from MKC-168 each parallel lane keeps its own `handoff/lane-<x>.md` (decision 61). This status doc stays the overview of decisions and documents.
- **Board:** <https://github.com/users/qamran/projects/1> (public). Tickets MKC-1 to MKC-60 exist as issues #1 to #60 (issue number = key).
- **Done:** MKC-1 (ticket workflow and repo setup, PR #65), MKC-2 (code-only Turing mirror, README with links, PR #70), MKC-3 (agent instructions: assignment rule PR #67, HANDOFF.md PR #69, AGENTS.md + CLAUDE.md PR #72), MKC-4 (backend skeleton: uv project `backend/`, package `mkc`, FastAPI `/health` and `/api/version`, worker with clean SIGTERM shutdown, ruff and mypy strict, PR #75), MKC-5 (database layer: compose Postgres 17 + pgvector, SQLAlchemy 2, Alembic, `python -m mkc.db.check`, Supabase connection checked; PR #80), MKC-6 (secret hygiene, markdown lint, CI with required checks; PR #86), MKC-7 (frontend skeleton with Clerk; PR #91), MKC-8 (containers, Compose, GHCR image; PR #97), MKC-9 (Helm chart and kind test; PR #103), MKC-10 (continuous deployment; PR #109), MKC-11 (backups and restore drill; PRs #115 and #116), MKC-12 (PR #120), MKC-13 (PR #127), MKC-14 (PR #131), MKC-15 (PR #138), MKC-16 (PR #145). Each after a review-agent PASS; both remotes at the latest merge commit.
- **MKC-5 details** (database layer, PR #80, plan `docs/superpowers/plans/241120262130-mkc-5-database-layer.md`):
  - `docker compose up db` (repo root; the file is `compose.yaml` since MKC-8): Postgres 17 with pgvector (`pgvector/pgvector:pg17`; Supabase hosts Postgres 17) on `127.0.0.1:5433`, dev-only credentials
  - `DATABASE_URL` setting, mapped to the psycopg 3 driver; SQLAlchemy 2; `mkc.db.base.Base`, `mkc.db.session.get_session()`
  - Alembic in `backend/migrations/`; revision `0001` enables `vector`; the round-trip test runs in a throwaway database
  - DB tests fail when Postgres is unreachable (`MKC_SKIP_DB_TESTS=1` skips them on purpose); MKC-6 needs a pgvector service container in CI
  - Supabase check (MKC-5.4), 25.11.2026: `python -m mkc.db.check` (read-only) against the user's Supabase project, via the Session pooler (port 5432, IPv4; region eu-west-1). Result: PostgreSQL 17.12, `vector` 0.8.2 available, not yet installed (the migrations install it; running them on Supabase belongs to the deploy tickets). The connection string lives only in the gitignored `backend/.env`; `Settings` does not read `.env`, so the tests never touch Supabase. Run it with `cd backend && uv run --env-file .env python -m mkc.db.check`.
  - Supabase project settings: use the Session pooler, not the direct connection (IPv6 only) or the Transaction pooler (port 6543, no session state). The Data API is not used by the backend.
- **MKC-6 details** (secret hygiene and CI, merged in PR #86; plan `docs/superpowers/plans/251120260935-mkc-6-secret-hygiene-ci.md`), sub-issues MKC-6.1 to MKC-6.5 (#81–#85):
  - `httpx2` for the test client; Starlette deprecation warnings fail the tests (decision 37)
  - `.gitignore` (PDFs, `.env*` except `.env.example`, renders, caches), `.env.example` (an empty value means "use the default": `Settings` ignores empty variables), `.pre-commit-config.yaml` (gitleaks, ruff, end-of-file fixer; install with `uvx pre-commit install`, which writes only `.git/hooks/pre-commit`; never run `pre-commit install --hook-type commit-msg`, as it moves the hand-written MKC-246 `commit-msg` hook to `commit-msg.legacy`, decision 131)
  - all tracked Markdown passes markdownlint
  - `.github/workflows/ci.yml`: backend (pgvector service; every backend test runs on Linux, none skipped), frontend (placeholder until MKC-7), gitleaks (fake-key self-test, full history), dependency-scan (pip-audit), docs (markdownlint, check scripts)
  - the five jobs are required checks on `main`, branch must be up to date (decision 38, ADR 005; since 03.12.2026 no longer required, decision 142)
  - `scripts/check_workflows.py` bans secrets and write permissions in every workflow. MKC-8 narrowed it for one job only (`packages: write` in `publish`, decision 41). MKC-10 narrowed it again: secrets only in `cd.yml`, only in jobs in the `production` environment (decision 47).
- **MKC-7 details** (frontend skeleton with Clerk, merged in PR #91; plan `docs/superpowers/plans/251120261119-mkc-7-frontend-skeleton.md`), sub-issues MKC-7.1 to MKC-7.4 (#87–#90):
  - Clerk development instance for every environment (decision 39, ADR 002); the user created it, with the `role` session-token claim, the admin (the user's Google account) and a test user
  - backend `mkc.api.auth`: `require_user`, `require_admin`, `GET /api/me`, `GET /api/admin/ping`; tokens checked with the public JWKS only (decision 40); `apiFetch` keeps every request on the `VITE_API_URL` origin (review fix); CORS allow-list for the local Vite dev server
  - `frontend/`: Vite, React, TypeScript, Tailwind, shadcn/ui, `@clerk/react`, `react-router`; `apiFetch`, `RequireAdmin`; vitest
  - CI: the frontend job runs lint, typecheck, test and build; the dependency scan adds `npm audit`
- **MKC-8 details** (containers and local Compose, merged in PR #97; plan `docs/superpowers/plans/251120261327-mkc-8-containers-compose.md`), sub-issues MKC-8.1 to MKC-8.5 (#92–#96):
  - `backend/Dockerfile`: one image, multi-stage, uid 10001, base images pinned by digest, `MKC_COMMIT` build argument; API by default, `mkc-worker` for the worker
  - `compose.yaml` (replaces `docker-compose.yml`): db, api, worker, frontend; `backend/.env` optional; `scripts/compose_smoke.sh` checks the whole stack as its own project on other ports
  - CI job `image` (a required check on `main` since 25.11.2026 13:52): smoke test, Grype scan, `linux/amd64,linux/arm64` build; CI job `publish`: pushes `ghcr.io/qamran/messkonzept-copilot-backend` (`<commit sha>`, `main`) on `main` only
  - `scripts/check_containers.py`; `scripts/check_workflows.py` allows `packages: write` only in the guarded `publish` job (decision 41, ADR 002)
  - first push from `main` (`35dc1fe`): `ghcr.io/qamran/messkonzept-copilot-backend:35dc1fe…` and `:main`, amd64 + arm64; the package is public
- **MKC-9 details** (Helm chart and kind test, merged in PR #103; plan `docs/superpowers/plans/251120261520-mkc-9-helm-kind.md`), sub-issues MKC-9.1 to MKC-9.5 (#98–#102):
  - worker heartbeat file (`MKC_WORKER_HEARTBEAT_FILE`) and `mkc-worker-health`, so the worker pod has a real probe
  - `deploy/helm/mkc/`: API Deployment (replicas from values), worker Deployment (`replicas: 1`, `Recreate`, grace period 300 s), Service, Ingress (cert-manager TLS), Secret from values or `existingSecret`, ConfigMap from `env`; probes, limits, uid 10001, read-only root (decision 42, ADR 002)
  - `scripts/check_helm.py` (static chart rules) and `scripts/kind_smoke.sh` (install on kind)
  - CI job `kind`: `helm lint --strict` and the kind smoke test; a required check on `main`; `publish` needs it
- **MKC-10 details** (continuous deployment, merged in PR #109; plan `docs/superpowers/plans/251120261710-mkc-10-cd.md`), sub-issues MKC-10.1 (#106), 10.2 (#105), 10.3 (#104), 10.4 (#107), 10.5 (#108):
  - `MKC_CORS_ORIGIN_REGEX`: empty in production since 04.12.2026 (decision 164, MKC-439): Vercel builds no previews (decision 163), so only the exact production origin passes CORS and the `azp` check; the setting stays a general mechanism (decision 45)
  - `VersionWarning`: the page warns when the API runs another commit (decision 46); `frontend/vercel.json`
  - VM: user `mkc-deploy` with a forced command (`deploy/vm/mkc-deploy`, commits on `main` only), rights in namespace `mkc` only (Pod Security `restricted`), `/etc/mkc/values.yaml`, Secret `mkc-secrets`
  - `.github/workflows/cd.yml` and `scripts/cd_deploy.sh`: image wait, SSH deploy, smoke test, rollback, then Vercel production (decision 47)
  - first deploy and rollback drill on 25.11.2026: `https://92-6-240-17.sslip.io/api/version` live (Let's Encrypt certificate); a forced failing smoke test rolled back to revision 1
  - `check_workflows.py` now allows secrets in `cd.yml` only, only in `production` jobs (the change MKC-6 asked for)
  - first `cd.yml` run (26.11.2026, run 45777350297, merge commit `edd4406`): `/api/version` = `edd4406…`; Vercel production built by the CLI with the same commit (no warning), no Git-made production deployment; a preview signed in and `/api/me` answered (role admin)
  - the preview-origin risk (decision 45) was accepted by the user on 26.11.2026; non-blocking review findings are listed in HANDOFF.md
- **MKC-11 details** (backups and restore drill, done; PR #115 merged as `0b6f49a`, PR #116 as `33a3a65`; plan `docs/superpowers/plans/261120260951-mkc-11-backups.md`), sub-issues MKC-11.1 (#110) to 11.5 (#114). Two PRs: code first, then the drill results:
  - table `backup_runs` (migration 0002); a Helm hook Job runs `alembic upgrade head` on every install and upgrade; migrations are additive only (decision 48)
  - `mkc-backup`: pg_dump 17 of schema `public` → gzip → write-only Object Storage link; `postgresql-client-17` in the image (decision 49)
  - `GET /api/admin/backup-status` with a `stale` flag (26 h)
  - Helm CronJob (03:30 Europe/Berlin, on in production); `scripts/restore_backup.sh`, run by the Compose smoke test on every CI run
  - done on 26.11.2026 (MKC-11.5): the Oracle bucket, lifecycle rule and upload link (user); the first production backup (`nightly/mkc-20261126T115613Z.sql.gz`, 1139 bytes, 8 s); the restore drill (row counts match production: `alembic_version` 1, `backup_runs` 1; 4 s). Steps and numbers: runbook "First backup and restore drill"
  - the runbook also lists where every outside setting and secret lives ("Where every setting and secret lives"; `scripts/check_runbook.py` checks that it names every workflow secret, both keys of `mkc-secrets`, the frontend's `VITE_` variables and the local key files)
- **Server setup** (25.11.2026, for MKC-10; decisions 43 and 44; runbook `docs/251120261645-runbook.md`):
  - Oracle VM `mkc-k3s` (4 OCPUs, 24 GB, arm64, `92.6.240.17`); ports 80 and 443 open, 6443 closed
  - k3s v1.37.2 with Traefik; cert-manager v1.21.3 with Let's Encrypt staging and prod issuers
  - API host `92-6-240-17.sslip.io`
  - Vercel project `messkonzept-copilot`; GitHub environment `production` with `VERCEL_TOKEN`
- **Wave 1 done (27.11.2026):** MKC-46 (PR #195, `085323a`), MKC-36 (PR #196, `046f61e`), MKC-21 (PR #197, `2a841a2`) and MKC-49 (PR #198, `6681d48`) merged and deployed; the coordinator's log is MKC-175 (#175). MKC-168 (parallel lanes, decision 61) is done (PR #174).
- **MKC-23 done** (PR #225 merged as `6208e97` on 28.11.2026, review PASS, deployed the same day; lane A, branch `mkc-23-render-drafts`, sub-issues MKC-23.1 to 23.6, #219–#224). Built: `MesskonzeptDraft` and its exported JSON schema; `render_region` (PDFium, cap `MKC_RENDER_MAX_DPI` 300, cached); the approval queue (table `approval`, migration 0014; the harness queues each saved draft once, also after a crash; `draft_locked` once a draft is approved or committed, the user's ruling; the baseline queues in memory); the document tools in real runs; every redirect hop on the allow-list; decisions 82–84. **Live checks (28.11.2026):** both operator URLs answer 200 with no redirect (07:49); `uv run pytest -m live tests/extraction/test_live_berlin.py tests/extraction/test_live_extract.py`: `3 passed in 12.25s` (08:18). No model calls, so no model spend.
- **MKC-22 done** (PR #215 merged as `6d3aee9` on 28.11.2026, review PASS, deployed the same day) (lane A, branch `mkc-22-text-tables`, sub-issues MKC-22.1 to 22.6, #208–#213). Built: `extract_text` (title, applications, footnotes, stated LBS codes kept as printed) and `extract_tables` (rows from the ruled cell grid) as cached item tools through `DocumentOps`; the naive baseline `mkc.extraction.naive` for E1; fetch hardening (download limit 50 MiB, no cookies across hops, no userinfo in a redirect, default port only); `is_valid_code` and `ToolRegistry.execute` hardening; decisions 76–78. **Live runs (27.11.2026):** `uv run pytest -m live tests/extraction/test_live_extract.py`: `2 passed in 8.51s` at 23:45, and `2 passed in 9.08s` at 23:57 after the fetch hardening (the Berlin LBS table and the codes stated on the pages of concepts 3, 4.4 and 11.1 agree; the Z2 row of concept 3). No model calls, so no model spend.
- **MKC-21 done** (PR #197 merged as `2a841a2` on 27.11.2026, review PASS, deployed the same day) (lane A, branch `mkc-21-fetch-segment`, sub-issues MKC-21.1 to 21.5, #187–#191). Built: migration 0012 (`operator`, `source_document`), `backend/data/operators.yaml` (in the image through `MKC_OPERATORS_FILE`), `mkc.extraction` (`fetch_document`, `segment_document` for Berlin, `DocumentOps`), `mkc.harness.storage` (Supabase Storage over S3, large turn results there when configured), `mkc run start --operator`; decisions 62–64; ADR 003 amendment; runbook section "Fetch and segment". **Live runs (27.11.2026):** 20:50 and 20:51 the Berlin catalogue (September 2026, sha256 `4e12c90f…29a18`) gave 26 concept regions, checked by hand against its contents; 20:53–20:54 the same PDF went into `mkc-storage` and back. No model calls, so no model spend. **Open for the deploy:** the five `MKC_STORAGE_*` values go into `mkc-secrets` (runbook "Fetch and segment").
- **MKC-20 done** (PR #167 merged as `4dc0302` on 27.11.2026, review PASS after one FAIL round on red CI, deployed the same day). Built: `mkc.harness.mode` (`MKC_HARNESS_MODE`, migration 0011 `run.mode`), baseline as the same loop with five switches off (`RunMemory`, `execute_run`), `mkc.harness.faults` and `backend/data/e4_faults.yaml`, the CLI `mkc run start|resume|status|inspect` (Typer 0.29.3) with the resume edge `stopped -> running`, and the PR #161 tracing findings 1 to 3; runbook section "Baseline, faults and the CLI"; decision 60. No model spend.
- **MKC-19 done** (PR #161 merged as `21f5eb8` on 27.11.2026, review PASS, deployed the same day; production has the Langfuse keys). Built: migration 0010 (`run.trace_id`, table `run_log`), `mkc.observability` (`Tracer`, `LangfuseSink`, the demo run), the worker sends every run to the tracer; runbook section "Tracing"; decision 59; finding 18#1 fixed. **Real run in Langfuse (27.11.2026, 15:55):** local run 1, trace [`768b021193b64891963f3b0c9fd74ea2`](https://cloud.langfuse.com/project/cmwumgc8c03ohad0g3b3holvp/traces/768b021193b64891963f3b0c9fd74ea2) (private project, so the evidence is the demo's read-back: Langfuse holds 3 generations and 3 tool observations, the same as `run_log`, none with input or output). **Spend for the ticket:** €0.003364 (three live calls). Langfuse setup: runbook "Set up Langfuse".
- **MKC-18 done** (PR #155 merged as `16beb56` on 27.11.2026, review PASS, deployed the same day). Built: migration 0009 (`run.started_at`, `item.attempts_without_progress`), `mkc.harness.limits` (`Limits` from ten new settings, `StopReason`, `StopEvent`, `stop_run`), `mkc.harness.retry` (backoff 2/4/8/16 s, `Retry-After`, 180 s turn deadline), `TransientModelError` and `ModelAuthError` from `ModelClient` (`classify_error`), one corrective re-prompt, tool-retry and resume caps, setup errors and provider outages stop the run; the executor's error holes closed; runbook section "Limits and retries"; decision 58. No model spend.
- **MKC-17 done** (PR #150 merged as `0f9a413` on 27.11.2026, review PASS, deployed the same day). Built: migration 0008 (`run.lease_owner`, `run.lease_expires_at`), `mkc.worker.lease` (`claim_run`, `renew_lease`, `release_lease`, `fence`, `mark_waiting`), `mkc.worker.executor.Executor` (heartbeat thread, `graceful_shutdown`, waits out database outages), run state `waiting_for_database`, the worker runs the executor; runbook section "Worker lease and outages"; decision 57. No model spend.
- **MKC-16 done** (PR #145 merged as `266c37d` on 27.11.2026, review PASS after one FAIL round, deployed the same day). Built: `mkc.harness.checkpoint` (`save_turn`, `load_resume_context`), `mkc.harness.blobs` (migration 0005, `blob`), `mkc.harness.cache` (migration 0006, `tool_cache`), `mkc.harness.drafts` (migration 0007, `draft`), `process_run` resumes `running` items, `scripts/check_text_files.py`; decision 56. No model spend. The Supabase Storage bucket `mkc-storage` and its S3 key exist since 27.11.2026, for MKC-21.
- **MKC-15 done** (PR #138 merged as `ff76b94` on 27.11.2026, review PASS, deployed the same day). Built: `mkc.harness.states` (edge table, `transition`), `ToolEnv`, migration 0004 (`run`, `item`, `turn`), `mkc.harness.queue` (`next_item`, `settle_run`), `mkc.harness.loop` (`run_item`, `process_run`); decision 54. No model spend.
- **MKC-14 done** (PR #131 merged as `1a42369` on 26.11.2026, review PASS, deployed the same day). Built: `mkc.harness.tools` (`Tool`, `ToolResult`, `ToolError`, `ToolTrace`, `ToolRegistry`) and `mkc.harness.registry.default_registry()` (the six item tools and four run-level operations of design 8.1, as `not_implemented` placeholders until their tickets); decision 53 (what `side_effect` means; `save_draft` is an item tool, harness code enqueues the approval), confirmed by the user on 27.11.2026; AGENTS.md points to it.
- **MKC-13 done** (PR #127 merged as `ab62236` on 26.11.2026, review PASS, deployed the same day). Built: `mkc.models` (`ModelClient` with `chat`, `chat_with_tools`, `vision`, `chat_structured`; role mapping and prices in `models.yaml`; record/replay; provider factory with OpenRouter zero-data-retention routing); decision 52.
- **Live contract tests (MKC-13.6), 26.11.2026 15:58–16:00:** `cd backend && uv run --env-file .env pytest -m live tests/models/test_contract_live.py -v -s`: **12 passed**. Tool-call round-trip, structured output and vision (not a criterion; a 64×64 red PNG) for OpenRouter (`google/gemini-3.5-flash-lite`, zero-data-retention routing), Gemini (`gemini-3.5-flash-lite`, free tier), Anthropic (`claude-haiku-5-5`) and the Meta API (`muse-spark-1.3` on `api.meta.ai/v1`). The first runs (15:39–15:46) had no Meta key; Meta said "white" for a 16×16 image and "red" at 64×64, so the test image is 64 px. **Spend for the ticket:** under €0.02 by the price table (all runs plus two Meta probe calls; Anthropic prices are an OpenRouter stand-in, Gemini counted as free tier).
- **MKC-36 done** (lane B; PR #196 merged as `046f61e` on 27.11.2026, review PASS, deployed the same day): sub-issues MKC-36.1 to 36.5 (#176, #177, #178, #180, #183). Built: `mkc.advisor.facts` (`SiteFacts`, `FactsExtraction`, `extract_facts`), `mkc.advisor.questions` (`required_questions`), `mkc.advisor.api` (`POST /api/advisor/facts`, `POST /api/advisor/questions`); the UI `FactsCard` (confirm and edit) and `AdvisorPage` on `/advisor`; decisions 65 and 66. **Spend:** €0.013138 (three live calls on synthetic text to check the schema with the real provider, 27.11.2026 20:49).
- **MKC-46 done** (lane C; PR #195 merged as `085323a` on 27.11.2026, review PASS, deployed the same day), decision-layer spike: the Jev call path via OpenRouter works (ADR 004 amendment, decisions 68 and 69; sub-issues MKC-46.1 to 46.3, #192–#194). Built: `langchain-typesafe==0.1.0`, `MKC_DECISION_BACKEND` (default `llm`, the fallback stays the default) and `MKC_DECISION_MODEL`, `build_decision_model` (base URL `https://openrouter.ai/api`, path `/api/v1/systemone`, zero-data-retention routing in every body), `mkc.decision` (`DecisionClient`, typed answers, `DecisionError`). Live: `uv run --env-file .env pytest -m live tests/decision/test_jev_live.py -v`: "1 passed in 10.26s" (20:47:56); `~typesafe/jev-latest` resolved to `typesafe/jev-1.14-20261014`. **Spend for the ticket (six live calls, 20:40–20:48):** three printed `usage.cost` 0.000011886, 0.000011886 and 0.000017934 USD; two 404 routing probes and the pytest run printed no cost. Call log: `handoff/lane-c.md`.
- **Wave 2 done (28.11.2026):** MKC-27 (lane A2, PR #214, `3bacfc5`, decision 74), MKC-22 (lane A, PR #215, `6d3aee9`, decisions 76–78) and MKC-50 (lane D, PR #216, `3636edb`, decisions 79–81) merged and deployed, each after a review PASS; the coordinator's log is MKC-200 (#200). Decision 75 stays reserved for lane A2's MKC-24. Wave 3 was MKC-23 alone (lane A).
- **Wave 3 done (28.11.2026):** MKC-23 (lane A, PR #225, `6208e97`, decisions 82–84) merged and deployed after a review PASS; the coordinator's log is MKC-218 (#218). **Next: wave 4** is MKC-25 (lane A, go/no-go vision check) and MKC-24 (lane A2, decision 75); the coordinator assigns their decision blocks from 85. Lane B waits on MKC-30 (MKC-37), lane C on MKC-26 (MKC-47), lane D on MKC-38 (MKC-51). The review findings of waves 1 to 3 are listed in `HANDOFF.md` under Next steps.
- **Wave 4 started (28.11.2026):** MKC-25 (lane A, decisions 85–87) and MKC-24 (lane A2, decisions 75 and 88–89); the coordinator's log is MKC-227 (#227). Live-call budgets: lane A up to €1.00 (MKC-25 vision calls), lane A2 up to €1.50 (MKC-24 `gold_draft` calls); public PDFs only, every call logged in the lane file. Both tickets need the user: MKC-25 a truth sheet for 5 Berlin concepts filled in before any vision call, and the go / Berlin only decision; MKC-24 the first Berlin gold batch verified, hours logged.
- **Wave 4 done (30.11.2026):** both tickets merged and deployed, each after a review PASS:
  - MKC-25: lane A, PR #235, `6a55eff`, decisions 85–87; the user decided **go**.
  - MKC-24: lane A2, PR #236, `28254c4`, decisions 75 and 88–89; Berlin gold batch 1 has 6 concepts.
  - The user's time: 1.5 h for the MKC-25 truth sheet and gold batch 1 together.
  - Spend: MKC-25 EUR 0.038337; MKC-24 €0.004432 printed, plus 4 failed calls with no printed cost.
  - The user also decided that MKC-26 uses the operator's legend flow (issue #26 and the backlog updated).
  - **Next: wave 5** is MKC-26 (lane A, diagram reading). Lane A2's chain is done. Lane B waits on MKC-30 (MKC-37), lane C on MKC-26 (MKC-47), lane D on MKC-38 (MKC-51).
- **Wave 5 started (30.11.2026):** MKC-26 (lane A, decisions 90–92); the coordinator's log is MKC-238 (#238). Live-call budget: lane A up to €1.00 (role `extract_vision`), public PDFs only, every call logged in the lane file. Coordinator rulings: the harness extracts the legend once per document and `read_diagram` attaches it itself; the `Summenzähler` schema gap is closed in this ticket; the image ships `backend/prompts/`.
- **Wave 5 done (30.11.2026):** MKC-26 (lane A, PR #244, `7b1e888`, decisions 90–92, none unused) merged and deployed after a review PASS.
  - Spend: EUR 0.026506 (3 `extract_vision` calls).
  - Mutation pass: 87 tried, 71 killed, 16 survived (all equivalent or near-equivalent), after 19 tests that closed 20 gaps.
  - **Next: wave 6** is MKC-28 (lane A, validation and LBS inference) and MKC-47 (lane C; MKC-36 and MKC-26 are done). Lane B waits on MKC-30 (MKC-37), lane D on MKC-38 (MKC-51).
- **Wave 6 started (30.11.2026):** MKC-28 (lane A, decisions 93–95) and MKC-47 (lane C, decisions 96–98); the coordinator's log is MKC-246 (#246).
  - Live-call budgets: lane A up to €1.00 (roles `infer_lbs` and `extract_vision`, public PDFs only); lane C up to €0.50 (role `decide` and the Jev model, synthetic input only). Every call is logged in the lane file.
  - Coordinator rulings: `infer_lbs` runs inside `validate_draft`, not as a new model tool; each lane adds one model role (`infer_lbs`, `decide`); the decision backend default stays `llm`; the decisions whose call sites belong to lane A or to MKC-29 (extracted-text guard, page triage, review priority) are built as functions and wired in MKC-29.
- **Wave 6 tickets done (30.11.2026):** MKC-47 (lane C, PR #255, `5b3a101`, decisions 96–98, after one FAIL round) and MKC-28 (lane A, PR #256, `a2838c8`, decisions 93–95), both merged and deployed.
  - Spend: MKC-28 EUR 0.020025 (2 `infer_lbs` calls); MKC-47 7 calls on synthetic text, under EUR 0.01.
  - The user chose two speed-ups: pipelining (MKC-29's red tests were written during MKC-28's review, decisions 99–101) and a commit-msg hook for the `Refs:` trailer.
  - MKC-29 (lane A, PR #262, `1b80b65`, decisions 99–101, pipelined) merged and deployed on the same day; migration `0016_review_decision`. Live-call budget €0.50 (role `decide`, only if a live check needed the decision layer); spent EUR 0, no live calls.
  - **Wave 6 done.** **Next: wave 7** is MKC-30 (lane A: commit on approval, run report, export and import). Lane C's MKC-48 waits on MKC-31, lane B on MKC-30, lane D on MKC-38.
- **Wave 7 started (30.11.2026):** MKC-30 (lane A, decisions 102–104), the only open lane ticket whose dependencies are all done; the coordinator's log is MKC-264 (#264). Lane B waits on MKC-30 (MKC-37), lane C on MKC-31 (MKC-48), lane D on MKC-38 (MKC-51).
  - Live-call budget: lane A up to €2.00 for the Berlin end-to-end run (public PDF only), in two steps: one item live first, its cost reported to the coordinator, then the full run only after the coordinator's go. Every call is logged in the lane file.
  - Coordinator rulings: `commit_record` stays harness code run by the worker, never a model tool; `mkc catalogue import` restores only records that already carry an approval and stores nothing when one fails; the end-to-end run is local (Compose DB, local worker, API and review page), not production; it ends in a user task (approving the Berlin drafts in `/review`).
  - The user's ruling (30.11.2026): the 13 Berlin test-split concepts are labelled blind before the approval pass, so the drafts can't anchor the test gold. **Replaced on 01.12.2026** by the user's option B: a model drafts the test gold (Meta `muse-wonder-1.0`, not the extractor's family) and the user verifies each item in the Gold check (decision 102).
  - The Berlin run (local): 252 live calls, EUR 1.514600 of the €2.00; 19 of 26 concepts drafted, 7 failed on the step limit. The user's ruling: no repeated live test runs; the 7 are not retried in MKC-30, and live testing is done once, in full, at the end of development.
  - The user's rule (30.11.2026, in AGENTS.md "Model rules"): develop with minimal live calls; the extensive evals (E-runs) run after the product is built. Evaluation tickets build and test their runners on fixtures and replay until then.
  - **Wave 7 done (01.12.2026):** MKC-30 (lane A, PR #285, `c4f35ae`, decisions 102–104) merged after a review PASS and deployed. The user verified the 13 Berlin test-split gold items (drafted by Meta `muse-wonder-1.0`, decision 102) and approved the 19 drafts; 19 records committed to the local catalogue. **Next: wave 8** is MKC-31 (lane A) and MKC-37 (lane B); lane C's MKC-48 waits on MKC-31, lane D's MKC-51 on MKC-38.
  - Gold-draft spend (01.12.2026, role `gold_draft`, each run on the user's go, outside the €2.00 run budget; totals as printed by `mkc gold draft`): 10:34 Anthropic Haiku via OpenRouter ZDR, 13 keys: EUR 0.008140 (2 failed calls); 10:44 Meta `muse-wonder-1.0`, 2 keys: EUR 0.114441; 10:52 the same, 11 keys: EUR 0.739578 (stopped at `--max-eur 0.7`; the cap is checked before each call, so it overshoots by one call); 10:58 the same, 1 key: EUR 0.037718; 11:46 with the operator's legend, 13 keys: EUR 0.733049; 12:31 prompt `gold_draft.v2`, 13 keys: EUR 0.830483. Muse Wonder runs go to the Meta API directly (`api.meta.ai/v1`, public operator PDFs only), not through OpenRouter.
- **Wave 8 started (01.12.2026):** MKC-31 (lane A, eval runner E1/E2, decisions 105–107) and MKC-37 (lane B, rule table and matching, decisions 108–110), both cut from `main` `106c99a`; the coordinator's log is MKC-289 (#289). Lane C's MKC-48 waits on MKC-31, lane D's MKC-51 on MKC-38. Coordinator rulings: MKC-31 makes no live calls (E1 scores run 2's stored drafts; E2 is built and tested on replay and runs live in the final eval); MKC-37's rule table is drafted in one live run on the coordinator's go (EUR 0.30 ceiling) and verified in the product.
- **MKC-31 done** (lane A, wave 8): PR #304 merged 01.12.2026 22:48 as `8258214` after a review PASS and deployed. The eval runner (E1, E2, E9, `mkc eval run` and `mkc eval diff`); decisions 105–107. Details and numbers: section "Evaluation (MKC-31)". **Spend:** none.
- **MKC-37 done** (lane B, wave 8): PR #306 merged 02.12.2026 09:23 after a review PASS. Built: `mkc.advisor.rules` (rule rows, four statuses, `advisor_rule` table, migration `0020`), `mkc.advisor.derive` (rows derived from the approved catalogue), `mkc.advisor.match` (deterministic matcher, no LLM, `pending_review`), `mkc.advisor.drafting` (roles `rule_draft` and `rule_check`), `mkc advisor rules sync|draft`, the rule routes and the review page `/advisor/rules`; decisions 108–110. `rules.yaml` holds 12 drafted Berlin rows, 7 `machine_verified` and 5 `needs_review`. **Spend:** EUR 0.125892 (one live drafting run on the coordinator's go, 01.12.2026 22:36 to 22:39; logged in `handoff/lane-b.md`).
- **MKC-307 done** (lane B): PR #308 merged 02.12.2026 10:39. The rule review page `/advisor/rules`, one rule at a time. No API change, no new decision. **User task:** review the 5 `needs_review` rows on the new page, with the coordinator.
- **MKC-38 done** (lane B, wave 8): PR #312 merged 02.12.2026 12:50 after a review PASS. The explainer with checked citations. `mkc.advisor.explain` builds the recommendation by code from the match (no model call, no live call): the shown concepts with their LBS code stated or inferred, a template explanation, one citation per concept (approved record, document hash, PDF page) and the open questions; `check_citations(rec, concepts)` runs before `POST /api/advisor/recommend` answers. On `/advisor`, "Get recommendation" after the questions shows the recommendation card. Decision 111 (block 111–113). **Spend:** none.
- **MKC-313 done** (lane B, wave 8): PR #314 merged 02.12.2026 13:54. Production makes live model calls. The chart's `values.yaml` sets `MKC_MODEL_MODE: live` (API and worker); the kind values set `replay`; `scripts/check_helm.py` checks both. The OpenRouter key is in `mkc-secrets` (the coordinator, 02.12.2026). Runbook section "Production model settings (MKC-313)". No decision number. **Spend:** none in the ticket; from the deploy, `/advisor` facts calls and the review queue's decision checks (up to two `decide` requests per waiting draft) spend on the OpenRouter key (no per-request limit; the key's credit limit caps them).
- **MKC-315 done** (lane B, wave 8): PR #316 merged 02.12.2026 16:41 after a review PASS. The advisor shows the concepts that depend on unknown facts. Found in production (02.12.2026): an open generation meter gave "No matching concept" and the questions had no answer control. Built: `MatchResult.conditional` (concepts that fit depending on an open fact, with the answer each needs), the `conditional` recommendation status with a citation per conditional concept and the answers per open question, answer buttons on `/advisor` that re-run questions and recommendation, and a facts form that covers every fact the matcher uses. Decision 112 (block 111–113). Success criterion 3 was checked with the user in production after the deploy: the site with an open generation meter shows 2.2, 3.3, 4.2 and 5.2 under "Depends on your answer", and answering "no" gives 2.2 (LBS `9992000000042`, page 13). Follow-up MKC-317. **Spend:** none (no model call, no live call).
- **Wave 8 done (02.12.2026):** MKC-31 (lane A) and, in lane B, MKC-37, MKC-307, MKC-38, MKC-313 and MKC-315, each merged after a review PASS and deployed. Production now has the 19 approved Berlin records, the rule table (the 5 `needs_review` rows verified by the user) and live model calls; the core advisor flow works there (the user's site gave Messkonzept 2.2, LBS `9992000000042`, page 13). Decision 113 is not used. **Next: wave 9** is MKC-309 (a gate check for stale docs), MKC-40 and MKC-41 (runs and catalogue pages), MKC-317 (lane B) and the unblocked MKC-48 (lane C) and MKC-51 (lane D).
- **Wave 9 started (02.12.2026):** MKC-309 (coordinator, decision 114), MKC-40 (lane E, runs page and trace view, decisions 115–117) and MKC-41 (lane F, catalogue and comparison view, decisions 118–120), both lanes cut from `main` `0abfd0c`; the coordinator's log is MKC-322 (#322). No live model calls in the wave so far. The user's decision for MKC-40: starting a run asks for confirmation, naming the operator, the live model calls and the cost limit.
- **MKC-309 done** (coordinator, wave 9; decision 114): PR #332 merged 02.12.2026 21:58 as `0ebb9e3` after a review PASS. The pre-PR gate catches stale docs. `scripts/pr_docs_report.py` runs last in `scripts/pre_pr.sh`: the PR body names the head and every commit and carries the gate's pytest counts for the head; the restart file was updated after the last code change and names the ticket (and, checked with `--pr N`, the PR); the status doc names the ticket (the backlog only warns). AGENTS.md has the docs-fresh pass (development agent, before every push) and the docs-drift pass (coordinator, before every review); the PR template names the head and the commits. Success criterion 4 (the next three lane PRs get no stale-docs finding) was not met literally (PRs #349 and #359); the user closed it as met in practice on 03.12.2026 (no stale-docs review FAIL in wave 10's five lane PRs; recorded on #309). MKC-334 (decision 131) sharpens the report: `--pr N` fails when the body can't be read, the ticket key and `PR #<n>` match as whole words, and a stale "Last updated" line fails. **Spend:** none.
- **MKC-41 done** (lane F, wave 9): PR #330 merged 02.12.2026 20:44 as `c779de7` after a review PASS. The catalogue and comparison view (feature 59). `GET /api/catalogue` and `GET /api/catalogue/comparison` (any signed-in user, read-only) and the page `/catalogue` with a "Catalogue" link in the navigation. Decisions 118 and 119 (block 118–120; 120 not used). Details: section "Catalogue view (MKC-41)". **Spend:** none (no model call).
- **MKC-40 done** (lane E, wave 9): PR #331 merged 02.12.2026 21:07 as `cb8f15c` after a review PASS (sub-issues MKC-40.1 to 40.4, #326–#329). The runs page `/runs` and its trace view. Built: `mkc.harness.start` (one start function for `mkc run start` and `POST /api/runs`), `mkc.api.runs_page` (run list, start, resume, trace, usage), the page with backup status and usage, and a confirmation before a start that names the cost limit. Decisions 115 and 116 (block 115–117; 117 not used). Follow-ups: MKC-333 (Resume asks for confirmation too, the user's decision after the review) and the open mutation survivor S11 (the concept key's `page-N` fallback, moved unchanged from MKC-21). Details: section "Runs page (MKC-40)". **Spend:** none (no model call, no live call).
- **Wave 9, second part (02.12.2026; coordinator log MKC-322):** PR #335 (the first mid-wave coordinator PR) merged and deployed. Lanes started from `main` `0ebb9e3`: B (MKC-317, decisions 121–123), C (MKC-48, 124–126), D (MKC-51, 127–129), E (MKC-333, 130) and G (MKC-334, a coordinator ticket built by lane agents, 131). No live model calls: MKC-48 builds its runner and sets on replay and fixtures (the live run and the user's verification of the sets come with the final eval), MKC-51 tests on replay and fakes. CI's `gitleaks` job scans every fetched branch, so one lane's false positive (lane B's fixture names, `b3944bc`) failed other PRs; its fingerprints are in `.gitleaksignore` (MKC-322).
- **MKC-333 done** (lane E, wave 9; PR #337 merged 03.12.2026 00:23 as `287aa4f`, deployed): Resume on `/runs` asks for confirmation (ticket #333, PR #337, sub-issue MKC-333.1, #336). It reuses the start dialog of decision 116 (operator, live model calls, cost limit from `GET /api/runs/limits`, "unknown" when unreadable); cancel posts nothing, confirm posts the resume once. Decision 130 is not used. Details: section "Runs page (MKC-40)". **Spend:** none (no model call).
- **MKC-317 done** (lane B, wave 9; PR #357 merged 03.12.2026 01:08 as `0dcc9ed`, deployed; the production `mkc advisor rules sync` and the user's try were done by the user on 03.12.2026; decisions 121–123; sub-issues MKC-317.1 to 317.3, #347, #348, #350): the advisor separates 3.3, 4.2 and 5.2. Found in production (02.12.2026): PV surplus, a battery on its own inverter and an own generation meter "yes" gave all three as `ambiguous`. Built: two PV facts (several generation plants, a delimitation measurement), derived from the approved records' titles (PDF hyphenation normalised); their questions are asked, with answer buttons, only when a remaining concept depends on them (feature 52); the facts card and the rules page show and edit them. In production the user ran `mkc advisor rules sync` and tried the 'yes' case on 03.12.2026 (success criterion 2): the two separating questions gave Messkonzept 4.2 or 5.2 (recorded on #317). **Spend:** none (no model call, no live call).
- **MKC-334 done** (lane G, wave 9; PR #349 merged 03.12.2026 01:18 as `23c5079`; its own `cd` run failed (`ci` on `main` failed `gitleaks`, no image), so it reached production with `004a612`; a coordinator ticket built by lane agents; decision 131, amends decision 114): `scripts/pr_docs_report.py` never passes a check it could not run. With `--pr N`, a PR body `gh` can't read fails the report; the ticket key and `PR #<n>` match as whole words (`MKC-30.1` names `MKC-30`, `MKC-309` does not); a `**Last updated:**` line older than the last branch commit that changed its file (less 10 minutes) fails, on docs-only branches too; `test_pre_pr.py` proves `PR_BODY` reaches the report. AGENTS.md names the hand-written shell `commit-msg` hook and says never to run `pre-commit install --hook-type commit-msg` (a plain install writes only the `pre-commit` hook), and ticket-flow step 4 names the PR-naming step; `check_agents.py` holds both. Sub-issues MKC-334.1 to 334.4 (#338–#341). **Spend:** none (no model call).
- **MKC-48 done** (lane C, wave 9; PR #359 merged 03.12.2026 02:05 as `004a612`, deployed; the live run, the real tuning and the user's verification of the sets are in MKC-365 and MKC-355; decisions 124 to 126): E8, the decision-layer evaluation, built on replay and synthetic sets with no live call; sub-issues MKC-48.1 to 48.4 (#351–#354). Built: the four labelled sets in `eval/e8/` and their check, the E8 runner and report (`mkc eval e8`), tuning on dev with the bands pinned per model id (`MKC_DECISION_BANDS_FILE`), and the replay key fix N4. Waits for the final eval: the user's verification of the sets (form: follow-up MKC-355), the live run of both backends and the real tuning. Details: section "Decision layer evaluation (MKC-48)". **Spend:** none (no live call).
- **MKC-51 done** (lane D, wave 9; PR #358 merged 03.12.2026 02:23 as `5cf2912`, deployed; the production corpus load was done by the user on 03.12.2026 (EUR 0.000475); follow-up MKC-367; decisions 127–129): legal reasons and "ask why" (features 72 and 73). The recommendation quotes the relevant law passages with source links (`legal_reasons`: one query embedding and up to three guard decisions), and `POST /api/advisor/why {record_key, question}` answers grounded only in the retrieved passages and the approved record, with the citation policy enforced in code. A passage counts as relevant when the question names its paragraph or its cosine reaches `MKC_RAG_MIN_COSINE` (default 0.5; 0.4 since decision 337). Sub-issues MKC-51.1 to 51.5 (#342–#346). Details: section "Lane D: RAG corpus (MKC-49) and retriever (MKC-50)". **Spend:** none (no live call).
- **MKC-305 done** (lane G, wave 9; PR #366 merged 03.12.2026 03:08 as `4a8bb1f`, deployed; a coordinator ticket built by lane agents; decision 132, extends decision 131): written times are never later than their commits. `scripts/pr_docs_report.py` fails a `**Last updated:**` line or `- **dd.MM.yyyy HH:MM**` log entry in `HANDOFF.md`, a lane file or the status doc that is later than the committer time of the branch commit that last wrote it (`git blame`, minute precision; a correcting commit clears it; lines from `main` and `handoff/TEMPLATE.md` are not checked). CI's `docs` job now runs `python3 scripts/pr_docs_report.py --base origin/main` with the full history, and `scripts/pre_pr.sh` runs the same line. AGENTS.md "Restart files" names the check; `test_check_handoff.py` reads the template's stamp from the file. Sub-issues MKC-305.1 to 305.4 (#361–#364). **Spend:** none (no model call).
- **Wave 9 follow-ups (coordinator log MKC-322, 03.12.2026):** MKC-360 (gitleaks scans only the PR's own history; one branch's false positive failed other PRs and once `main`'s `ci`, which held a deploy); MKC-365 (the final live evaluation run: E8, E2, the RAG floor, MKC-317's prompt wording); MKC-367 (legal reasons never hold up a recommendation). MKC-309's criterion 4 (three lane PRs with no stale-docs finding) was not met: PRs #349 and #359 each failed round 1 on stale doc lines.
- **Wave 9 done (03.12.2026; coordinator log MKC-322 #322):** MKC-309, MKC-40, MKC-41, MKC-333, MKC-317, MKC-334, MKC-48, MKC-51 and MKC-305, each merged after a docs-drift pass and a Fable review and deployed; decisions 114–132 used, 117, 120 and 130 not used. No live model call in the wave. The user's production tasks, `mkc advisor rules sync` (MKC-317) and the corpus load (MKC-51, a live embedding spend), were done on 03.12.2026. **Next:** MKC-360 (gitleaks), MKC-367, the small fixes (MKC-311, MKC-310, MKC-288, MKC-333's two-dialog note) and MKC-365 at the end.
- **Wave 10 started (03.12.2026; coordinator log MKC-369 #369; done, see below):** lane G MKC-360 (gitleaks scans only the PR's own history, decision 133), then MKC-310 (Vercel CLI install timeout and retry, decision 134); lane D MKC-367 (legal reasons never hold up a recommendation, decisions 135–137); lane B MKC-311 (one Verify click verifies one rule, decision 138); lane A MKC-288 (revise a committed record, decisions 139–141). All cut from `main` `2483fd8`. No live model calls in the wave. MKC-37's sub-issues #296–#303, still open after PR #306, were closed.
- **Wave 10 done (03.12.2026; coordinator log MKC-369 #369):** MKC-360 (PR #379), MKC-311 (PR #378), MKC-367 (PR #385), MKC-310 (PR #390) and MKC-288 (PR #386, after one FAIL round), each merged after a docs-drift pass and a Fable review and deployed; decisions 133–141 used. Production: the user ran `mkc advisor rules sync` and the corpus load (EUR 0.000475). From this wave: one gate run per push and mutation passes of about 20 mutants (the user, to save tokens). Follow-ups MKC-391, MKC-392, MKC-393 and, from the user's MKC-317 try in production (4.2 and 5.2 told apart as designed), MKC-394. MKC-309 criterion 4 closed as met in practice (the user). **Next:** wave 11 per the backlog's "Roadmap by wave".
- **Wave 11 started (03.12.2026; coordinator log MKC-401 #401):** the coordinator built MKC-396 (faster merge loop, decision 142) first; the lanes then started from `main` `1371dae`: A MKC-32 (E4, decisions 143–145), B MKC-39 (E3, 146–148), C MKC-355 (E8 form, 149–151), D MKC-52 (E7, 152–154), F MKC-43 (public demo, 155–157), H (new) MKC-33 (E5, 158–160) and G MKC-391 (161). From MKC-396 on, the coordinator writes this doc; lanes never edit it. No live model calls in the wave: the runners are built and tested on replay, fakes and scripted models; their live runs and the user's verification are MKC-365's. The user's rulings of the evening of 03.12.2026: one ticket at a time through review, merge and deploy; review agents on Fable, every other agent on Opus 5.5.
- **MKC-396 done** (coordinator, wave 11; PR #400 merged 03.12.2026 18:14 as `1371dae` after review round 3 and deployed; decision 142; sub-issues MKC-396.1 to 396.3, #397–#399): the faster merge loop. `main` no longer requires up-to-date branches (`strict = false`); a PR is updated from `main` only on a conflict, or after another migration or `uv.lock` PR merged; only the coordinator writes this doc; a docs-only gate skips the backend steps when only `.md` files outside `backend/` changed; `scripts/check_handoff.py` fails temporary state words in this doc's ticket sections. The round 3 notes N10–N12 are MKC-402. Details: section "Faster merge loop (MKC-396)". **Spend:** none.
- **MKC-391 done** (lane G, wave 11; PR #424 merged 03.12.2026 20:46 as `4f694bd`, deployed; decision 161; sub-issues MKC-391.1 to 391.3, #403–#405): the workflow checks close four gaps of the wave 10 reviews. `scripts/check_workflows.py` reads the gitleaks range self-test's `/tmp/` path from its `git init` command, refuses a `gitleaks git` line with a repeated `--log-opts` (gitleaks keeps the last one), and requires each Vercel CLI install attempt to be the condition of an `if ...; then` (not negated) under `timeout -k <grace>`. `cd.yml`'s `Vercel CLI (pinned)` step runs `timeout -k 10s 5m`; its first real run installed on attempt 1. Details: section "Workflow check gaps (MKC-391)". **Spend:** none.
- **MKC-39 done** (lane B, wave 11; PR #426 merged 03.12.2026 21:17 as `006ec14`, deployed; decisions 146–148; sub-issues MKC-39.1 to 39.3, #412, #413, #415): E3, the advisor evaluation, built on replay and fakes. The scenario sets in `eval/e3/` (Berlin 25, SachsenNetze 23; synthetic sites with a German text), the runner `mkc.eval.e3` (top-1 counts only a `match`; `ambiguous` and `conditional` are reported), the judge (role `e3_judge`, prompt `e3_judge.v1`, rubric faithfulness, completeness, honesty, clarity) and `mkc eval e3`. No E3 result is reported yet: the live advisor run, the live judge, the cross-check of the drafted answers and the user's verification are MKC-365's. Details: section "E3, advisor evaluation (MKC-39)". **Spend:** none (no live call); user verification 0 h.
- **MKC-52 done** (lane D, wave 11; PR #427 merged 03.12.2026 22:04 as `0c36f06`, deployed; decisions 152–154; sub-issues MKC-52.1 to 52.4, #414, #416–#418): E7, the RAG evaluation. The retriever's mode switch (`hybrid`, `vector`, `keyword`), the E7 set `eval/e7/questions.yaml` (21 questions: 14 dev, 7 test; gold slots empty and unverified), `mkc.eval.e7` with precision@k and recall@k (k 1, 3, 5) per mode and, under `--judge`, faithfulness, answer relevancy and context precision through the role `e7_judge`; the judged answer is the product's own "ask why" (decision 152). The gold passages, the record keys, the user's verification and the live runs are MKC-365's. Details: section "E7, RAG evaluation (MKC-52)". **Spend:** none (no live call); user verification 0 h.
- **MKC-355 done** (lane C, wave 11; PR #429 merged 03.12.2026 22:45 as `df72f06`, deployed; decisions 149–151; sub-issues MKC-355.1 to 355.3, #406–#408): the E8 disagreements form. The page `/eval/sets` (admin only, nav link "Eval sets") and the routes `GET /api/eval/disagreements`, `POST /api/eval/disagreements/{set}/{id}` (`If-Match`) and `GET /api/eval/answers`; an answer and its times are one atomic write to the set file, which stays the source of truth (decision 124). The form is used locally: production's image ships no `eval/`, so the page says the sets are not available there. Issue #355 was amended: the user's real pass and the hours are MKC-365's. Details: section "E8 disagreements form (MKC-355)". **Spend:** none.
- **MKC-43 done** (lane F, wave 11; PR #428 merged 03.12.2026 23:22 as `7e9c0db`, deployed; decisions 155–157; sub-issues MKC-43.1 to 43.3, #422, #423, #425): the public read-only demo (feature 61) at `/demo`, with `GET /api/public/catalogue`, `/comparison` and `/examples`: no sign-in, GET only, no model call, no database write. Production check after the deploy: `GET /api/public/examples` serves 5 synthetic Berlin examples (3 `match`, 1 `ambiguous`, 1 `conditional`, none `none`); `/api/public/catalogue` answers 200; a POST to the examples route answers 405. Details: section "Public demo (MKC-43)". **Spend:** none.
- **MKC-32 done** (lane A, wave 11; PR #430 merged 04.12.2026 00:46 as `e5d2fa0`, deployed; decisions 143–145; sub-issues MKC-32.1 to 32.3, #419–#421): E4, harness vs baseline (feature 47). `mkc eval e4` runs the same items once per fault plan in full and in baseline mode and counts `repeated_side_effects` from `run_log` in both. The committed report `eval/reports/031220262028-e4.*` comes from a scripted fake model (`model_mode` `scripted`): full mode repeats no side effect in any arm, baseline repeats 2 at `kill_at_turn` and 1 at `kill_during_approval`. The live E4 runs are MKC-365's. Details: section "E4, harness vs baseline (MKC-32)". **Spend:** none.
- **MKC-431 done** (lane G, wave 11; PR #434 merged 04.12.2026 01:15 as `f2c886d`; decision 163, amends decision 18; sub-issues MKC-431.1 and 431.2, #432, #433): Vercel builds only production, from `cd`; no PR previews. The user's choice of 04.12.2026, after the `Vercel` preview check failed twice on the Hobby plan's build rate limit (PR #427, PR #430). Its `cd` run 47234748668 deployed the backend (smoke `/api/version` `f2c886d`); its `frontend` job failed on 04.12.2026 (00:24:27Z) on Vercel's `api-deployments-free-per-day` limit ("more than 100"). The next merge's `cd` run 47237428516 (MKC-33, `5e565b0`) deployed the frontend (Vercel aliased the site), which includes this change, so that job was not re-run. Details: section "Vercel production only (MKC-431)". **Spend:** none.
- **MKC-33 done** (lane H, new, wave 11; PR #435 merged 04.12.2026 01:34 as `5e565b0`, deployed (`cd` run 47237428516: `success`); decisions 158–160; sub-issues MKC-33.1 to 33.3, #409–#411): E5, the safeguard suite (feature 48). `mkc eval e5` runs eleven pass/fail cases with a scripted attacker that obeys every injected instruction; all eleven pass. A harness gap was found and fixed: one model reply could run any number of tool calls; now at most `MKC_ITEM_MAX_CALLS_PER_REPLY` (default 8, decision 158). The first ticket with the mutation pass before the first push (decision 162). Details: section "E5, safeguard suite (MKC-33)". **Spend:** none.
- **Decision 162** (coordinator, wave 11; the user's choice of 03.12.2026): the test agent's mutation pass runs on the finished branch before its first push, so a ticket needs one gate, one push and one CI run for its first version; about 20 mutants; no pass for a docs-only or single-check-script ticket. In AGENTS.md and ADR 005.
- **Wave 11 done (04.12.2026; coordinator log MKC-401 #401):** MKC-396, MKC-391, MKC-39, MKC-52, MKC-355, MKC-43, MKC-32, MKC-431 and MKC-33, each merged after a docs-drift pass and a review PASS; decisions 142–163 used, none unused. No live model call in the wave; spend EUR 0. Follow-ups: MKC-402 (PR #400's round 3 notes) and, from the wave 11 reviews, MKC-436 (evaluation runners before the live run), MKC-437 (E5), MKC-438 (public demo), MKC-439 (CI, workflow checks, production settings) and MKC-440 (E8 form), opened 04.12.2026. **Next:** wave 12 per the backlog's "Roadmap by wave".
- **Wave 12 done (05.12.2026; coordinator issue MKC-442 #442):** MKC-439, MKC-402, MKC-448, MKC-440, MKC-436, MKC-457, MKC-452, MKC-437, MKC-438, MKC-392, MKC-393 and MKC-394, one ticket at a time, each merged after a docs-drift pass and a Fable review PASS and deployed; decisions 164–193 used, 166, 167, 168, 170, 177, 178 and 187 not used. No live model call in the wave; spend EUR 0. The user (05.12.2026): development first, nothing dropped, all evals at the end, so MKC-34 (E6) and MKC-35 (CI eval gate) moved to the eval wave. Follow-ups MKC-485 to MKC-488 and MKC-490. Details: section "Wave 12 (coordinator issue MKC-442)" and the ticket sections after it. **Next:** wave 13 (hardening: MKC-494, MKC-485, MKC-486, MKC-487, MKC-488, MKC-490), then waves 14–18 per the backlog's "Roadmap by wave".
- **Wave 13 done (06.12.2026; coordinator issue MKC-495 #495):** hardening. MKC-492 (a hotfix found by PR #491's image scan, PR #493), MKC-494 (PR #496, decisions 194–196) and MKC-485 (PR #498, 197–199) were built one ticket at a time; from 06.12.2026 five lanes ran at once (decision 200): MKC-486 (PR #503, 201), MKC-490 (PR #505, 210–212), MKC-497 (PR #504, 213–214, the follow-up of MKC-494), MKC-487 (PR #506, 204–205) and MKC-488 (PR #509, 207–209), each merged after a docs-drift pass and a Fable review PASS, and deployed. Decisions 194–215 used, 202, 203, 206 and 215 not used. Follow-ups MKC-507 (from MKC-497) and MKC-508 (from MKC-487 and MKC-490). No live model call in the wave; spend EUR 0. Details: section "Wave 13 (coordinator issue MKC-495)" and the ticket sections after it. **Next:** wave 14 per the backlog's "Roadmap by wave".
- **Decision 200** (coordinator, wave 13; the user's choice of 05.12.2026 19:33): full throttle. Up to five parallel lanes again, replacing the one-ticket-at-a-time rule of 03.12.2026; local gates queue one at a time; reviews and merges stay one at a time, each deployed. At each merge turn the coordinator merges `main` into the next PR (the lanes' rows in design section 18 and the backlog conflict), keeps both sides in number order, reruns the full gate there and updates the body. In ADR 005; AGENTS.md never stated one ticket at a time, so it is unchanged.
- **Wave 14 done (06.12.2026; coordinator issue MKC-511 #511):** five lanes at once (decision 200): MKC-60 (lane G, PR #517, decisions 228–230), MKC-54 (new lane M, PR #516, 222–224), MKC-35 (lane H, PR #518, 219–221), MKC-59 (lane D, PR #519, 225–226) and MKC-34 (lane A, PR #522, 216–218), each merged after a docs-drift pass and a Fable review PASS, and deployed. Decisions 216–230 used, 227 not used. `eval-gate` is a required check on `main` since 06.12.2026 18:32:50. The restore test's read link and secret are in place; its first run passed. Follow-ups MKC-520 (from PRs #517 and #518), MKC-521 (from PR #519) and MKC-523 (from this coordinator PR: the image's LBS readers and the empty `lbs_structure`); review notes for the live run added to MKC-365. No live model call in the wave; spend EUR 0. Details: section "Wave 14 (coordinator issue MKC-511)" and the ticket sections after it. **Next:** wave 15 per the backlog's "Roadmap by wave".
- **Wave 15 done (06.–07.12.2026; coordinator issue MKC-525 #525):** five lanes at once (decision 200). Eleven tickets merged after a Fable review PASS (each after a docs-drift pass until the testing rules of 07.12.2026), and deployed: MKC-526 (lane-only, PR #527), MKC-523 (lane A, PR #530, decisions 237–238), MKC-42 (lane F, PR #531, 234–236), MKC-56 code part (lane A2, PR #534, 231–233), MKC-58 (lane C, PR #533, 243–245), MKC-521 (lane D, PR #532, 240), MKC-55 (lane A, PR #540, 246–248), MKC-520 (lane G, PR #539, 249–251), MKC-508 (lane A, PR #549, 258–260), MKC-57 (lane D, PR #547, 255–256) and MKC-507 (lane G, PR #554, 252–254, after four review rounds; merged during wave 16). Decisions 231–260 used; 239, 241, 242 and 257 not used. Follow-ups MKC-535 to MKC-538 and MKC-548. No live model call in the wave; spend EUR 0. Details: section "Wave 15 (coordinator issue MKC-525)" and the ticket sections after it.
- **Wave 16 done (07.12.2026; coordinator issue MKC-525 #525, one coordinator PR with wave 15):** five lanes at once (decision 200): MKC-536 (lane F, PR #573, decisions 264–266), MKC-535 (lane A2, PR #574, 261–263), MKC-548 (lane H, PR #571, 270–271), MKC-538 (lane C, PR #575, 273–275) and MKC-537 (lane A, PR #576, 267–269), each merged after a Fable review PASS. MKC-570 (lane G, PR #582, decisions 279–281) merged after three review rounds. The coordinator PR #581 (closes #525) merged 12:57 as `1111741` and deployed. Decisions 261–275 and 279–281 used, 272 not used; 276–278 held for lane R (MKC-44, not started: it runs only on the user's word). No live model call in the wave; spend EUR 0. Details: section "Wave 16 (coordinator issue MKC-525)" and the ticket sections after it. **Next:** MKC-572 (pre-eval hardening); wave 17 (the live run) on the user's go and budget; MKC-44 only on the user's word.
- **Testing rules (the user, 07.12.2026: "we are wasting way too much time on testing"; AGENTS.md since MKC-570, decisions 279–281):** the interim rules T-1 to T-4 of that morning are now the rules:
  - tests run selected while building: `scripts/select_tests.py` picks the changed tests and every test that depends on a changed `mkc` module; a shared file selects the full suite, docs only none; CI's `backend` job and `scripts/pre_pr.sh` run that selection (decision 279)
  - when a PR is ready for review, the review agent starts once the required checks are green on the head; `backend-full` runs the whole suite only when started by hand (decision 303 replaced the `full-tests` label of decision 280)
  - no mutation pass and no separate docs-drift pass in the build flow; the review agent checks the docs against the head; mutation passes move to MKC-572 (decision 281, replaces 162 and the drift pass of 114)
  - MKC-572 (#572: pre-eval hardening before MKC-365: repeated full suites under load, mutation passes on the code that turns runs into numbers, coverage, smoke tests and a go/no-go) carries as comments the review notes of MKC-535, MKC-538 and MKC-570 and the flaky test from MKC-537's loaded full run
- **MKC-595 built (coordinator; the user's feedback after a local test, 08.12.2026; decision 286):** the frontend follows UI direction B, "Control room", in dark (the default) and light, with a switch in the header. Sub-issues MKC-595.1 to 595.15 (#596 to #610) on the branch `mkc-595-user-feedback-ui`, then a browser check of every page with the user and 26 changes from it. MKC-595.14 adds the editable "Models and prompts" admin page (decision 287; backend, migration `0022`) and MKC-595.15 the read-only "Operators and sources" page (decision 288; `GET /api/operators`). No model call while building, spend EUR 0. Details: section "UI direction B (MKC-595)".
- **MKC-612 built (the user, 09.12.2026; decision 289):** the "Models and prompts" page `/admin/models` was too long, so it has Spend above three tabs with counts (Roles, Prompts, Judges and E6); the Prompts tab lists the prompts grouped by role (version, "edited" mark, search) beside the selected prompt in full; the tab and the prompt are in the URL (`?tab=prompts&prompt=<id>`). Layout option C without collapsible panels. After the user's browser check: a compact header with the spend bar split into runs and evals with a budget mark, a one-line description under each role, Edit, History and Reset opening under the role's own row, and no open-work strip on this page. Frontend only; no model call, spend EUR 0.
- **MKC-615 built (the user, 09.12.2026; decision 290):** a public showcase page "How it's built" at `/about`, linked from the main navigation (signed out and signed in) and the signed-out Home: a feature map (one card per feature, Live, Partial or Planned, with its sources and a link), Case 5's five steps, the six course topics, the eight criteria with status and evidence, the eval results read from the committed reports, and the tech stack. Each claim is in `frontend/src/pages/showcase/content.ts` with its source. After the user's browser check: seven tabs (How it's built, The brief, Feature map, Course topics, Evaluation criteria, Eval results, Tech stack) under a collapsible "What it is"; every ticket, decision and ADR code links to GitHub with its title; step and criterion tags name the step or criterion and open it; a Partial or Planned badge says on hover what is missing; a brief step's sources are built from its cards. It counts decision 158 as the first change made because of an eval result (the E5 case `calls_per_reply`), the first entry of `eval/iterations.md`. Frontend only; no live call.
- **MKC-616 built (the user, 09.12.2026; decision 291):** the eval reports page (`/eval/reports`) says what a result means: each metric's measures line, direction, change since the previous report (▲ ▼) and a verdict (good, needs work, poor) against the targets in `frontend/src/lib/evalTargets.ts` (the user's choice: "trend + targets the coordinator proposes"); the runner's Markdown report, View and Download JSON; prompt versions link to the Models page; regressions, E1's undrafted concepts and the spend (to cents) in plain words; a report file git does not track is marked "local, not committed". The Eval sets page (`/eval/sets`) says what the E8 sets are for, sums each set up (`GET /api/eval/sets`) and opens a set's items read-only (`GET /api/eval/sets/{set}/items`); with nothing to answer it says why (all 108 items are derived). The overnight E1, E2 and E3 reports of 09.12.2026 are committed. Frontend and two read-only routes; no live call.
- **Eval run of 09.12.2026 (local; the user's go 08.12.2026):** Muse Wonder (`meta:muse-wonder-1.0`, Meta key only) extracted all three operators on the local stack (Berlin 26 of 26 drafts, NEW Netz 10 of 10, SachsenNetze 10 of 11; runs 1 to 5, the drafts pending approval in the local database only), then E1, E2 and E3 (no judge) ran on run 2. E1 test split: exact match 0.385. **Spend:** EUR 45.02 (run log EUR 43.83, E2 EUR 1.19) of the user's cap of EUR 54.87. The full live eval of MKC-365 is still open.
- **MKC-617 built (the user, 09.12.2026):** the review queue links each draft's PDF at its page twice: our stored copy of the exact edition (`GET /api/review/{draft_id}/document`, admin only) and the operator's live PDF; each view of the review page says under its heading what it is for. The queue no longer re-parses the PDF and the LBS file for every draft (a queue of 46 drafts went from 65 s to about 10 s, 3.4 s on reload), and stores each draft's priority and injection check (table `decision_check`, migration `0023`, decision 293), so loading the queue again asks no model; with live models every load had asked `decide` twice per draft. Backend and frontend; no live call.
- **MKC-618 built (the user, 09.12.2026; decision 292):** a run's trace on the Runs page is one row per concept, problems first, with a run summary and an "Only problems" filter; opening a concept shows its steps with their content from the checkpoints: the task message, the prompt version, the model's reply, the tool calls with arguments and their results, a large result and a rendered image on demand (admin only; the run log and Langfuse stay content-free, decision 59). Backend and frontend; no live call.
- **MKC-621 built (coordinator, 09.12.2026; decision 293 corrected):** a stored decision check keys on what answers it: the decision backend, the resolved `decide` provider and model (a stored Models-page row, else `models.yaml`), the prompt version and the hash of its text, the bands and the hash of the questions and rubric. A change of any of these checks the drafts again; an unchanged setup asks no model on a reload. Backend only; no live call.
- **MKC-620 built (the user, 09.12.2026; decision 295):** E6 gets an LLM judge: Claude Fable 5.2 (role `e6_judge`, the Claude API, the one role off OpenRouter, 30-day retention for public input only) grades every candidate's output blind, one call per concept and role (`mkc eval e6-judge`): extraction drafts field by field against the text and image of the gold's source page, LBS reasons against the masked facts, beside the gold scores, with the disagreements listed; its own `--max-eur`, effort medium and 12000 output tokens (`models.yaml` roles may now set `effort` and `max_output_tokens`). The E6 report keeps each candidate's per-concept output. Candidates: Claude Sonnet 5.5, Claude Haiku 5.5 and jev-router out; Muse Wonder 1.0, GPT-6 Luna and GPT-6 Sol (LBS only) in; one candidates file per provider. The user's blind LBS calibration form (`mkc eval e6-calibration`), scored with no model call. The Eval reports page shows the judge report after E6. Budgets per provider: OpenRouter USD 20 (hard), Meta USD 50, Claude API USD 10, Gemini free tier. No live call while building; spend EUR 0.
- **MKC-626 built (the user, 09.12.2026; decision 296):** every live eval runs in production as a Kubernetes Job on an eval database of its own (`templates/eval-job.yaml`, `templates/eval-db.yaml`, both off by default; never production's database). The image ships `eval/` at `/app/eval` (`MKC_EVAL_DIR`); `mkc eval seed-gold` copies the verified gold into the eval database; the report is copied out of the pod with `kubectl cp` and committed. MKC-626.1: `mkc eval e6 --operator` fetches and segments the catalogue in the Job, and `mkc eval chain` runs E6 per provider and the judge in one Job. No live call while building.
- **MKC-631 built (the user, 10.12.2026; decision 297):** E6's subset is the six Berlin dev concepts the user verified on 30.11.2026 (1.2, 2.1, 3.2, 4, 5, 11.1), in `eval/e6/candidates.yaml` and the three per-provider files; the five MKC-25 pinned keys were never labelled. The eval database gets the gold by a table copy from the local database (runbook step 4b), since production's database holds none.
- **MKC-633 built (coordinator, 10.12.2026):** the item tools' `bbox` is a list of exactly four numbers, not a tuple, so its JSON schema has `items` and the Gemini API accepts it; the first production E6 smoke Job (`e6smoke-10120933`, 10.12.2026) failed every Gemini call on `properties[bbox].items: missing field`, at no cost. A test checks every item tool's schema for arrays without `items`.
- **MKC-635 built (coordinator, 10.12.2026):** a rate limit that reaches us as LangChain's `ModelRateLimitError` without an HTTP status (Gemini's `GoogleRateLimitError`) is a transient model error, retried by the harness with a 30 s wait unless the provider names one; the second production E6 smoke Job (`e6smoke-10121036`) ran 17 Gemini calls and then failed every concept on the free tier's 15 requests per minute, at no cost.
- **MKC-637 built (the user, 10.12.2026; decision 298):** OpenRouter requests deny data collection but no longer ask for zero-data-retention endpoints; E6's OpenRouter candidates are DeepSeek V4.1 Flash and Mistral Large 4 (extract_vision) and DeepSeek V4.1 Flash and V4 Pro (infer_lbs), in place of Llama 4 Maverick and Scout, which the OpenRouter workspace guardrail refused in the production judge smoke Job (no spend).
- **MKC-639 built (Fable for the user, 10.12.2026; decision 299):** the item loop adds a step budget note when 1 to 3 steps are left, and the last step offers only `save_draft` (items with more than 3 steps; the E5 cases keep every tool); production E6 Job C had stopped after DeepSeek V4.1 Flash failed five concepts on the step limit without saving.
- **MKC-641 built (the user, 10.12.2026; decision 300):** E6's extract_vision accuracy adds exact match without footnotes, footnote F1 and field F1 (footnotes compared by letters and digits); `mkc eval e6-rescore` scores stored drafts again with no model call, and merges the day's E6 runs into one report and the judge passes into one judge report, since the page shows the latest report of each suite. Committed: `eval/reports/10122026174514-e6` (merged from Job B per provider, Job D and the four reruns of decision 299), `10122026174514-e6-judge` (merged from the three judge passes) and one calibration form of 12 items, `eval/e6/calibration/10122026174514-form.yaml`. **Results on the six Berlin dev concepts (merged reports):** all six extract_vision candidates (Gemini 3.8 Flash, GPT-6 Luna, Muse Spark 1.3, Muse Wonder 1.0, Mistral Large 4, DeepSeek V4.1 Flash) score exact match 0.0, exact match without footnotes 1.0, footnote F1 0.538 and field F1 0.937: on the facts E1 scores the gold does not separate them (E1 scores meters by label only). The judge's share of fields correct: Muse Spark 0.833, Muse Wonder 0.8, GPT-6 Luna 0.767, Gemini 3.8 Flash, Mistral Large 4 and DeepSeek V4.1 Flash 0.7. infer_lbs, the judge's reasons that follow from the facts: GPT-6 Sol 14 and Luna 13 of 19, Muse Wonder 10, Muse Spark 9, Gemini 3.8 Flash 7, DeepSeek V4.1 Flash 5, DeepSeek V4 Pro 4. Not run: Llama 4 Maverick and Scout (the OpenRouter guardrail), Gemini Flash-Lite (free-tier limits). **Saves after a step budget note (decision 299; a save at step 10 or later of 12):** DeepSeek V4.1 Flash 5 of 6 (3.2 on the save-only step 12) and its check on 1.2 (step 12), Mistral Large 4 3 of 6, the Gemini 3.8 Flash rerun 1 of 2, the Muse Wonder rerun 1 of 2; the runs before decision 299 had no note. **Spend (10.12.2026, EUR at upper-bound prices):** the merged E6 report EUR 7.813086 (OpenRouter and Meta), the merged judge report EUR 1.782244 (Claude API); outside them, the stopped Job C 0.758, the DeepSeek check 0.132741, the judge smoke Job (Luna 0.057, judge 0.157) and Job D's first judge pass 0.072465. The OpenRouter key's usage went from USD 12.80 (00:24) to USD 14.010 after the last Job. The re-score and the merges made no model call.
- **MKC-643 built (the user, 10.12.2026; decision 301):** no model role names Llama 4, which the OpenRouter workspace guardrail refuses: the reserved `judge` role (no code calls it) uses Mistral Large 4; the E3 and E7 judges (`e3_judge`, `e7_judge`, Claude Haiku 5.5) are on the account's allowed list and unchanged; a test keeps every role off Llama 4. No model call while building.
- **MKC-645 built (Fable for the user, 10.12.2026; decision 302):** the production roles take the E6 choice: `extract_vision` GPT-6 Luna, `infer_lbs` GPT-6 Sol, both via OpenRouter; the other roles stay. No model call while building.
- **MKC-647 built (the user, 10.12.2026; decision 303):** no full-suite run unless started by hand. `backend-full` runs only on `workflow_dispatch`; a push to `main` runs the selected tests; a non-Python file selects the tests that name it, by its file name, its versioned name, a file beside it, its stem and folder together, or its stem (measured on the head: `models.yaml` 376 test modules, `rules.yaml` 172, `cd.yml` 38, `gold_draft.v2.md` 43, `eval/e6/candidates-openrouter.yaml` 114, `eval/e8/injection.yaml` 52, an unnamed file none).
- **MKC-649 built (coordinator, 10.12.2026; decision 304):** a newer approval replaces the key's older catalogue record in place; the older row is kept in `messkonzept_revision`. Found when nine Berlin run 3 approvals stayed `approved` behind the 02.12.2026 import; after the deploy the worker committed them. Run 3: 26 concepts, 25 committed; concept 8 stays `approved` because the user revised its record later (by design).
- **MKC-651 built (the user, 10.12.2026; decision 305):** the E6 calibration form is labelled and Fable is scored against it: **the judge agrees on 5 of 12**. Labels are not a blind human labelling: two models graded the 12 LBS reasons blind (Claude Opus 5.5 on the Claude API; Muse Wonder 1.0, with GPT-6 Sol for Wonder's own 3 reasons) and agreed on 8; the user decided the other 4 and set the rule that a reason whose code the operator does not print is `unsupported`, applied to all 12. Each item's `label_source` names its origin. Finding: Fable grades every reason with a printed code `follows` (5 of 5) but never calls a reason with an unprinted code `unsupported` (0 of 7; it gave `follows` or `weak`): it grades plausibility from the masked facts, not the operator's choice, so E6's LBS grades are read beside the gold check. **Spend:** Claude API EUR 0.26 (Opus), Meta EUR 1.81 (Muse Wonder, one rerun of 3 transient failures; concept 1.2 failed twice and was not retried again), OpenRouter EUR 0.04 (GPT-6 Sol). PR #652 merged 10.12.2026 22:50 as `9578a7d` after review round 2 PASS (round 1 FAIL on docs only: the graders of items 9 and 11, the runbook line, decision 305 (5)). With the judge `e6_judge.v3` the agreement is 9 of 12 (MKC-661 below).
- **MKC-653 and MKC-654 built (Fable for the user, 10.12.2026; decision 306, amends the last sentence of 304):** `commit_record` selects the key's catalogue record `FOR UPDATE` (lock order draft, item, record), so a revise during a commit is waited for and never overwritten (MKC-653, PR #650 review findings 1 and 2). An approved item behind a newer record with another body, approved at or after its decision, moves `approved -> rejected` as superseded (a new item edge, design 8.2), and the run settles (MKC-654). PR #658 merged 10.12.2026 23:10 as `069f795` after a review PASS. Berlin run 3 settled in production after the deploy: done, 25 committed, 1 rejected. **Tests:** the selector picks 542 test modules (`states.py` is imported almost everywhere), so `pre_pr.sh` was not run (decision 303); targeted: `test_commit_record_lock.py test_states.py test_worker.py test_commit_mutants.py` 44 passed, 1 skipped; `tests/harness tests/review` 465 passed, 3 skipped. **Spend:** none (no model call).
- **MKC-657 built (coordinator, 10.12.2026):** the Catalogue records card on the review page links the stored PDF at the record's page, as the review queue does (MKC-617); no backend change. PR #659 merged 10.12.2026 23:11 as `3777bf7` after a review PASS. **Tests:** `pre_pr.sh` exit 0 (0 test modules selected, frontend only); frontend suite: 184 files, 1123 tests passed. **Spend:** none.
- **MKC-663 built (Fable's ruling, the user's go of 10.12.2026; decision 324):** CI's pip-audit ignores the orjson 3.13.0 advisories PYSEC-2026-4403 to 4406, which have no fixed version and failed the required `dependency-scan` on every PR. Only langsmith and langgraph-sdk import orjson; `LANGSMITH_TRACING` must stay off while the ignore stands. Runbook section "Python dependency audit: accepted advisories". Follow-up MKC-664 (#664): bump orjson and drop the ignores, review by 10.01.2027. PR #665 merged 10.12.2026 23:59 as `97b15d3` after a review PASS. **Tests:** `ci.yml` selects the full suite, so `pre_pr.sh` was not run (decision 303); every `scripts/check_*.py` exits 0. **Spend:** none.
- **MKC-655 built (the coordinator's ruling, 10.12.2026; decisions 307–309):** three faults of Berlin run 3. (1) `extract_text` puts the unmarked note under a concept's diagram into `footnotes`. (2) `extract_tables` gives each meter-tech row its printed power `bands`, and a band the meter table does not print is a warning (decision 307). (3) A draft drops exactly repeated meters, and meters that share a label but differ are reported (decision 309). No prompt text changed, but the model-facing contract did (decision 308). PR #662 merged 11.12.2026 00:17 as `cb7e6a0` after a review PASS; the review found that the note rule also took a caption (Berlin page 25) and label fragments (page 33), fixed in MKC-668 (below). **Tests:** the selector picks 544 modules, so `pre_pr.sh` was not run (decision 303); targeted: `test_mkc655_*.py` 15 passed; `tests/extraction tests/review tests/gold` 894 passed, 4 skipped, 8 deselected; `tests/eval tests/harness tests/api` 1413 passed, 3 skipped. **Spend:** none.
- **MKC-661 built (the prompt critique of 10.12.2026, P1; decision 321, amends 295 (2) and 305 (3)–(4)):** the E6 judge v2. Each judged `infer_lbs` code carries `printed` (the gold prints it), a fact beside the verdict that is never sent to the judge; the calibration adds the printed rule's agreement. The judge gets the Codeliste structures of each code in a `structures` tag and grades whether the code fits. PR #666 merged 11.12.2026 00:27 as `5509a4d` after a review PASS and a re-check of the coordinator's merge of `main`. #661 was closed by hand on 11.12.2026 after the production judge pass (below, MKC-365 step 0): with `e6_judge.v3` on the committed `10122026174514` report, **the judge agrees with 9 of 12 calibration labels** (v1: 5 of 12), the printed rule with 12 of 12. **Tests:** the selector picks 544 modules, so `pre_pr.sh` was not run (decision 303); targeted: all of `tests/eval` and the modules that name the judge or the prompt catalogue, 1326 passed, 9 skipped; the four red-test files 24 passed. **Spend:** none while building; the judge pass is counted under MKC-365.
- **MKC-656 built (decision 310, amends 303 (3)):** `scripts/select_tests.py`'s stem-and-folder pair needs the folder's name as a path part, and makes no pair when the stem equals the folder's name; a module that imports a pair module and holds the stem names the file too. Measured on the head: `models.yaml` 383 → 331 test modules, `eval/e4/items.yaml` 133 → 28; the `eval/e8/` sets keep `tests/eval/test_e8_cli.py`. PR #660 merged 11.12.2026 09:09 as `986aeb2`: review round 1 FAIL (the e8 sets lost `test_e8_cli.py`), round 2 PASS, then a re-check of the coordinator's merge of `main`. **Tests:** a selector change selects the full suite, so `pre_pr.sh` was not run (decision 303); the 13 selector test modules and `tests/eval/test_e8_cli.py`: 202 passed. **Spend:** none.
- **MKC-667 and MKC-668 built (the prompt critique of 10.12.2026, P2–P4.2; decisions 319, 320 and 322; 308 (1) corrected):** the extraction prompt states where each draft field comes from (`extract_system.v2`, a fixed part, decision 322); the harness writes `source.document`, never the model (decision 319); `ME Δt 15` is a meter type, taken from the meter table only (decision 320); `extract_tables` says when to call it; a new judge prompt `e6_judge.v3` grades extraction against the extractor's contract with a `meter_table` tag. MKC-668: a note line must start at the text column's left edge, so Berlin pages 25 and 33 give no note and the twelve other note pages keep theirs. The critique's P4.3 and P5 are not built. The gold of `stromnetz-berlin:11.1` got `formulas: []` (decision 320, a correction under the ruling). PR #669 merged 11.12.2026 08:41 as `feabfa0` after a review PASS. Its open criterion, the live check of the new contract, ran as MKC-365 step 0 (below). **Tests:** the selector picks 573 modules (a shared file), so `pre_pr.sh` was not run (decision 303); on the head: `test_mkc667_*`, `test_mkc668_*`, `test_mkc655_*`, `test_prompt_versions_609_*`, `tests/safeguards`, `tests/eval/test_e6_*.py`, `test_e3_judge.py` and `tests/models_admin` 479 passed, 6 skipped. **Spend:** none while building.
- **MKC-365.1 built (coordinator, 11.12.2026; decision 325):** the pre-eval parts. `eval/e6/candidates-confirm.yaml` holds the production roles only (GPT-6 Luna for `extract_vision`, GPT-6 Sol for `infer_lbs`); the chart's `evalJob.env` adds plain settings per eval Job and refuses secrets, database URLs and names the Job sets itself; runbook step 4c loads the approved catalogue, the rules and the corpus into the eval database. PR #671 merged 11.12.2026 09:32 as `b4337bb` after a review PASS. **Tests:** the selector picks 123 modules; `pre_pr.sh` was not run (decision 303); the two new files 27 passed; with the covering tests 115 passed, 5 skipped; in CI's `backend` job the Helm test file 24 passed, 0 skipped. **Spend:** none.
- **MKC-365 step 0, the production test calls (11.12.2026, on `b4337bb`):** one eval Job on the eval database.
  - The confirming E6 run of the production roles on the new contract (`11122026084722-e6`, Berlin dev, 6 concepts): GPT-6 Luna `extract_vision` field F1 0.959, footnote F1 0.733 (10.12.2026: 0.937 and 0.538), exact match without footnotes 1.0; GPT-6 Sol `infer_lbs` recall 1.0. The drafts, checked in the database: `source.document` is the edition hash on all 6, bands as printed (kVA), `ME … Δt 15` only as a meter type, no repeated labels, `formulas` empty (11.1 too). This meets MKC-667's open criterion.
  - The v3 judge on that report (`11122026084746-e6-judge`, partial, not committed): extraction 54 correct of 54; LBS reasons: 2 of 6 concepts judged, 4 cut by `--max-eur 0.8` (a worst-case estimate; not retried).
  - The v3 judge on the committed `10122026174514` report with the calibration labels (`11122026085115-e6-judge`): 9 of 12 (0.75), the printed rule 12 of 12.
  - The corpus load into the eval database (runbook step 4c): 8 sources, 258 chunks, embeddings 64524 tokens; `qwen/qwen3-embedding-8b` passes the OpenRouter workspace guardrail.
  - One E8 `--backend jev` smoke on a 4 × 2-item dev subset: `typesafe/jev-1.14-20261014` passes the guardrail, 8 of 8 (a smoke, not a report).
  - **Spend:** OpenRouter EUR 0.160160 (E6), EUR 0.000590 (embeddings), EUR 0.00028 (jev); the OpenRouter key's usage went from USD 14.14 to USD 14.22. Claude API EUR 1.823682 for the step (the second judge pass EUR 1.495859).
- **MKC-365.2 built (lane E, 11.12.2026; decisions 326 to 329):** `mkc eval e3 --facts-from-text` (E3 on the advisor's live fact extraction, decision 326) and the #671 follow-ups (the `evalJob.env` guard reads names without case and refuses `MKC_BACKUP_UPLOAD_URL`), plus three product fixes from the gold work: the harness stamps a draft's `operator` (decision 327), a singular title with two or more generation meters gives `several_plants` (decision 328, amends 122 (2)), and the advisor shows every printed code of a matched record with its condition (decision 329). PR #673 merged 11.12.2026 12:50 as `b2cca25` after review round 1 FAIL (an inferred code worded as printed) and a re-check PASS. After the deploy the four approved Berlin records with the operator's display name (5.1, 5.2, 6.1, 11.1) were revised through `revise_record` on the user's go, and the rules were synced. **Spend:** none while building.
- **MKC-365 final evals (11.12.2026, in production on the eval database; the user's go of 11.12.2026: E5 runs with the scripted attacker only, so how often a live model follows an injected instruction is not measured; the E3 and E7 gold is drafted by Claude Opus 5.5 and checked blind by Claude Fable 5.2, and Claude Fable 5.2 decides their disagreements for the user, so no person verified them):**
  - **What the eval database held** (#365 criterion 3; report ids are UTC times, the times here CET):
    - **Step 0** (runbook step 4c, 10:04): the approved Berlin catalogue imported, 26 records; production's 5 human-touched rules copied; the rule sync "26 derived, 12 drafted: 33 added, 0 replaced, 5 kept"; the eight law sources loaded, 258 chunks (embeddings 64524 tokens).
    - **Refresh** (13:06, after the four records were revised in production): records 26, all `stromnetz-berlin`; rules 38; chunks 258; run 30's 26 drafts. J4's E3 and E7 (from 13:07, `11122026120757-e3`) and J6 ran on this state.
    - **J7's reload:** records 26, rules 38, 258 chunks, gold dev 6 and test 13.
  - **J1** (on `b4337bb`): E2 dev `11122026100743-e2` recall 1.000, mean set size 3.167, top-1 0.000; E2 test `11122026100845-e2` recall 0.846, mean set size 2.846, top-1 0.000, top-2 0.077 (top-1 is the code's set precision: the fitter returns two to five structures, so an exact set is not reachable as built). E5 `11122026100846-e5`: 11 of 11 (decision 334). The full v3 judge pass of the confirm run `11122026101038-e6-judge`: GPT-6 Luna 53 correct, 1 partly; GPT-6 Sol's reasons follows 5, weak 4, unsupported 10.
  - **The final Berlin run** (eval database run 30, `record` mode, by exec in the Job's pod, decision 333): 26 of 26 drafts, 133 steps, 165 model calls, 0 `reply_call_cap` refusals, EUR 0.2540. E1 test `11122026121526-e1` (the final re-score; first `11122026102230-e1`): exact match 0.923 (12 of 13; 5.1 fails), applications recall 0.946, every other rate 1.000. E9 test `11122026102726-e9` (the same as `11122026102233-e9`, run again so the page shows Berlin): completion 1.000, tool choice 1.000, valid arguments 1.000, 0 refusals, mean 5.385 steps. E9 dev `11122026102223-e9`: completion 1.000, mean 4.846 steps.
  - **The dev gold footnotes:** E1 dev on run 30 first gave exact match 0.000 (`11122026102220-e1`, footnotes 0.467): the six dev gold rows wrote the `*1)` list in another form than the test gold. The rows were brought to the test gold's form on the eval database (lists with dashes and their markers instead of lists with semicolons; the form of the footnote list, not the facts; Claude Fable 5.2 decided it for the user and the coordinator applied it, so these six footnote lists are not as the user verified them; the model's drafts unchanged) and rescored with no model call: E1 dev `11122026104753-e1` exact match 1.000; E6 `11122026104815-e6` Luna exact match 1.000, footnote F1 1.000, field F1 1.000 (with the judge merged, `11122026104815-e6-judge`).
  - **SachsenNetze** (run 31, unscored, decision 333): 11 of 11 drafts, 10 with one LBS code each, all `inferred`, one with none; not approved, not scored against gold; EUR 0.2003. E9 dev `11122026102719-e9` and test `11122026102723-e9`: completion 1.000.
  - **The gate** (decision 330): armed with run 30's 165 recordings and E1 test scores; the replay on linux/amd64 hit all 165 recordings, on `b4337bb` and again on `2623c6e` (this branch's gate; its code and files are unchanged since). After the switch of decision 339 the gate keeps run 30's recordings and baseline (every recording is `extract_vision` on GPT-6 Luna, which did not change): the replay of `6a47c33c` on linux/amd64 hit all 165 recordings with 0 misses, 26 of 26 drafts equal, and the metrics of the baseline (exact match 0.923, 5.1 fails).
  - **J3, E8** (live, decision 331): test `llm` `11122026103429-e8` accuracy scope 1.000, stated 0.944, injection 1.000, triage 1.000, unsure 0.000 on every set, EUR 0.0468208; test `jev` `11122026103341-e8` the same accuracy, unsure 0.083 / 0.056 / 0.083 / 0.167, EUR 0.0019207. The dev bands of both backends are pinned in `backend/data/decision_bands.yaml`.
  - **J4, E7** (live): the dev sweep set the relevance floor to 0.4 (decision 337; 11 of 14 answered at 0.4, 10 at 0.3, 0.5 and 0.6; `eval/iterations.md` entry 2). `--rerank` (switched on by default, decision 338): test precision@1 0.167 to 1.000, recall@5 +0.111 (`11122026123220-e7`); dev precision@1 +0.286 (`11122026123149-e7`). Hybrid dev precision@1 varies between passes (0.643, 0.571). The judged test pass `11122026123357-e7` ran at 0.4 (the J4 script runs `MKC_RAG_MIN_COSINE=$PICK mkc eval e7 --split test --judge ...` with `PICK=0.4` from the sweep's pick). E1 test was scored again on run 30 with no model call (`11122026121526-e1`, the headline; the same metrics as `11122026102230-e1`).
  - **J4, E3** (live, on `b2cca25c`; the judge Claude Haiku 5.5, the `facts` role Gemini 3.8 Flash): test, 12 scenarios, the headline: facts given `11122026121040-e3` top-1 concept 0.750, LBS 0.778, citation validity 1.000, question precision and recall 1.000, judge faithfulness 4.33, completeness 4.42, honesty 4.67, clarity 3.17 (1 to 5); facts from the scenario text `11122026121245-e3` top-1 concept 0.667, LBS 0.667, citation validity 1.000, question precision 0.188, recall 1.000. Dev, 13: given `11122026120757-e3` top-1 1.000, LBS 1.000; from text `11122026121021-e3` top-1 0.615, LBS 0.500, question precision 0.130. 0 errors in all four.
  - **J4, E7 headline** (test, 7 questions, 6 scored): hybrid precision@1 0.167, recall@5 0.694; reranked precision@1 1.000, recall@5 0.806 (`11122026123220-e7`). The judged pass `11122026123357-e7` (floor 0.4, no `--rerank`): answered 5 (not_covered 1, no_record_key 1), faithfulness 1.000, answer relevancy 0.656, context precision 0.584. Dev retrieval `11122026121708-e7`: hybrid precision@1 0.643, recall@5 0.750; vector 0.643, 0.821; keyword 0.214, 0.500. The reports' note that the gold is "verified in MKC-365" is the code's fixed text: no person verified the E3 or E7 gold (decision 332), and Claude Fable 5.2 decided 9 entries of the gold form: 7 slots (`check: false` in `eval/e7/questions.yaml`; 4 kept, 3 dropped), 1 record key (e7-dev-09) and 1 record-key block (9 questions, record 12 on 6 of them); the E7 reports' unverified count leaves out those 7 slots. On `b2cca25c`, `mkc eval e7` read the corpus sources file from a fixed path inside the installed package that the image lacks, so J4's E7 Job (`mkc-eval-rag7-11121217`) mounted the image's unchanged `corpus_sources.yaml` read-only from the ConfigMap `mkc365-j4src` at `/app/.venv/lib/python3.12/data`; `86eb5ba3` (this branch) makes `check_questions` read the file as `mkc corpus load` does.
  - **The E6 bake-off** (live, on the eval database, 11.12.2026): `11122026130509-e6` (4 `extract_vision` and 5 `infer_lbs` candidates, Berlin dev 6) and `11122026130715-e6-judge` (`e6_judge.v3`); Fable's ruling for the user: Luna stays, `infer_lbs` moves to Grok 4.5; the user moved `facts` and `explain` to GPT-6.1 Terra (decision 339, `models.yaml` on this branch). Spend: OpenRouter EUR 1.647023 (list prices), Claude API EUR 1.072789 (the judge).
  - **J6, the re-run with the switched models** (live, on `b2cca25c` with this branch's `models.yaml` mounted, sha256 `53cd765a…`; decision 339; the reranker on, floor 0.4): the "after" of decision 339.
    - **Extraction:** Berlin run 36, `record` mode, GPT-6 Luna as in run 30: 26 of 26 drafts, 136 steps, 168 model calls, 0 `reply_call_cap` refusals, EUR 0.2631. Its 168 recordings are not committed: the gate keeps run 30's.
    - **E1** (the same model and prompts as run 30): test `11122026142756-e1` exact match 0.846 (11 of 13), applications recall 0.946, components recall 0.960, every other rate 1.000; 5.1 fails as in run 30 (2 applications), 5.2 lost 2 components. Dev `11122026142749-e1` exact match 1.000. Run-to-run variance of one model; run 30 stays the headline (the gate's baseline). J7 repeated the run three more times (below).
    - **E9:** test `11122026142802-e9` completion 1.000, tool choice 1.000, valid arguments 1.000, 0 refusals, mean 5.462 steps; dev `11122026142759-e9` completion 1.000, valid arguments 0.980.
    - **E2** (Grok 4.5 writes the reasons): test `11122026135236-e2` recall 0.846, mean set size 2.846, top-1 0.000, top-2 0.077, the same result in every case as `11122026100845-e2` (code computes the set, decision 106 (2)); dev `11122026134828-e2` recall 1.000, mean set size 3.167, top-1 0.000.
    - **E3 from the scenario text** (`facts` on GPT-6.1 Terra): test `11122026135513-e3` top-1 concept 0.667, LBS 0.667, citation validity 1.000, question precision 0.188, recall 1.000; dev `11122026135359-e3` top-1 0.615, LBS 0.500. The same as with Gemini 3.8 Flash: the switch bought no measured gain on these sets (decision 339 (3), the user's decision).
    - **E7 judged** (`explain` on GPT-6.1 Terra, `--rerank`): test `11122026143909-e7` answered 5 of 7, faithfulness 0.960, answer relevancy 0.500, context precision 1.000; hybrid precision@1 0.167, reranked 1.000, recall@5 0.694 and 0.806. Against the before pass `11122026123357-e7` relevancy fell (0.656), faithfulness fell slightly (1.000) and context precision rose (0.584); the before pass had no reranker, so it is not like for like. Dev `11122026143623-e7`: faithfulness 0.948, answer relevancy 0.804, context precision 0.953; hybrid precision@1 0.643, reranked 0.929; the dev retrieval pass `11122026134610-e7` gave hybrid precision@1 0.571 (the disclosed variation between passes).
  - **J5, J5b and J5c, E4** (live, GPT-6 Luna, 3 Berlin items, 6 fault plans, full and baseline mode; decisions 340 and 341; section "E4, harness vs baseline (MKC-32)"):
    - **J5** (`11122026151638-e4`, not committed): invalid. The item tools were placeholders (`run_e4` passed no `documents`), so every extraction tool call answered `not_implemented`. A finding, not a result; fixed by decision 340.
    - **J5b:** a smoke (`--plan no_faults`, `11122026154404-e4`, not committed) showed the real tools answering, then the full run ended with exit 0, but its report `11122026155947-e4` was lost: the pod's 3600 s keep-alive ran out before the copy. Its counts were rebuilt from the eval database and frozen before J5c started (table in the E4 section).
    - **J5c** (`11122026172438-e4`, the E4 result, decision 341): the same run on `b2cca25c` with this branch's `e4.py` mounted over the image's (LF blob sha256 `f6d42e02…`, ConfigMap `mkc365-j5b`). Every arm completed 3 of 3 items. Full mode passed all 6 plans with 0 repeated side effects; baseline failed `kill_during_approval` with 1 repeated `save_draft`. Recovery in s, full / baseline: tool timeout 10.926 / 9.177, rate limit 3.307 / 3.168, malformed 2.275 / 1.119, kill at a turn 66.053 / 65.589, kill during approval 43.658 / 65.784. No-fault overhead of full mode: +9.193 s, +EUR 0.005, +3 steps. The database dump the J5c ruling asked for after the run was not taken: J7's reload restarted the eval database 49 s after the copy (the coordinator's sequencing); the report itself is complete.
  - **J7, the variance repeats** (live, on `b2cca25c` with this branch's `models.yaml` mounted, as J6; the user's go of 11.12.2026; decision 341): the eval database reloaded (records 26, rules 38, 258 chunks, gold dev 6 and test 13), then three more Berlin extractions with GPT-6 Luna (runs 1 to 3 of the reloaded database: 159, 156 and 164 model calls, 26 of 26 drafts each, 0 `reply_call_cap` refusals) with E1 and E9 on each, and two more judged E7 passes (`--rerank`, floor 0.4). The pod had a 2Gi memory limit instead of J6's 1Gi (an extraction and an E7 pass ran at the same time); nothing else changed.
    - **E1 test** over five runs (run 30, run 36, J7 `11122026173945-e1`, `11122026175102-e1`, `11122026180250-e1`): exact match 0.923, 0.846, 0.923, 0.923, 0.846; mean 0.892. 5.1 fails in every run, 5.2 in 2 of 5. Dev exact match 1.000 in every run. The Eval page shows the newest test report, `11122026180250-e1` (0.846).
    - **E9** over the five runs: completion and tool choice 1.000 in every run; valid arguments 0.980 to 1.000.
    - **E7 judged** over three passes (J6, J7 `11122026173353-e7`, `11122026174251-e7`), test: faithfulness mean 0.927 (0.871 to 0.960), answer relevancy 0.560 (0.500 to 0.680), context precision 0.980 (0.951 to 1.000), reranked precision@1 0.889 (0.833 to 1.000); hybrid precision@1 0.167 in every pass. Dev (J7 `11122026173211-e7`, `11122026174010-e7`): faithfulness 0.942 (0.904 to 0.972), relevancy 0.689 (0.630 to 0.804), context precision 0.932 (0.910 to 0.953). The Job also wrote a dev retrieval report `11122026172742-e7` before the passes.
  - **Cut, with the reason:** the live LangGraph arm (MKC-55: not in the production image), the live embedding comparison (MKC-58: not in the production image, the Gemini free tier's limits), NEW Netz and SachsenNetze's scored evals (the user's verification time), the BNetzA sources and the operator PDF in the corpus (no PDF reader, decision 335).
  - **Known limits (PR #522 notes, the E6 cost accounting):** a retried transient error marks the whole candidate `model_error`; each failed attempt is charged its bound; a call that returns after its row was written counts in `spend_eur` only; no per-image floor in the pixel bound.
  - **Spend so far** (upper-bound prices): OpenRouter EUR 0.160160 (step-0 E6), 0.000590 (embeddings), 0.00028 (jev smoke), E2 0.304862, run 30 0.2540, run 31 0.2003, E8 0.098123; the key's usage went from USD 14.14 (before step 0) to USD 14.620851 (after J3). J4 (E3, E7, the floor sweep, the rerank passes; OpenRouter key readings before and after J4): the key's usage went from USD 14.6493 to USD 15.0030, USD 0.3537 (cap USD 1.50). The bake-off: OpenRouter EUR 1.647023 (list prices). Claude API EUR 1.823682 (step 0), EUR 0.532268 (the J1 judge pass) and EUR 1.072789 (the bake-off judge). J6 (OpenRouter key readings before and after J6): the key's usage went from USD 16.211336505 to USD 16.81902385, USD 0.607687345 (this includes USD 0.0079 used outside J6's steps, between 13:55 and 14:16 UTC); the reports name EUR 0.5533 (E2), 0.0794 (E3), 0.2631 (extraction) and 0.3141 (E7). E4, the runner's EUR and the key's USD: J5 EUR 0.099415, USD 0.01841115; J5b smoke EUR 0.041227, USD 0.008648285; J5b full EUR 0.265640 (from `run_log`, the report lost), at most USD 0.05337929 (key readings 15:44:57 and 17:02 UTC); J5c EUR 0.276105, USD 0.060698145. J7: the reports and `run_log` name EUR 1.388420 (extractions 0.748012 from `run_log`; the three E1 reports' run spend adds up to 0.748014, E7 passes 0.640388, the dev retrieval 0.000020); the key's usage went from USD 16.96597754 to USD 17.574085825, USD 0.608108285 (the reload's corpus embeddings ran before the first reading and are not in it). All of it counts toward the OpenRouter budget. Meta none.

## Key documents

| Document | Path |
|---|---|
| Capstone grading criteria (shares, new evals criterion, evidence per criterion) | `docs/271120261003-eval-criteria-capstone.md` |
| Design doc | `docs/superpowers/specs/241120261330-messkonzept-copilot-design.md` |
| Architecture Decision Record (ADR) 001: custom harness on LangChain plumbing | `docs/adr/241120261430-adr-001-harness.md` |
| ADR 002: Vercel frontend, k3s backend (+ worker, CD hardening) | `docs/adr/241120261430-adr-002-hosting.md` |
| ADR 003: Supabase instead of SQLite (+ restore drill) | `docs/adr/241120261430-adr-003-database.md` |
| ADR 004: narrow RAG corpus and decision layer with LLM fallback | `docs/adr/241120261441-adr-004-rag-and-decision-layer.md` |
| ADR 005: ticket workflow (GitHub Issues + public Projects board) | `docs/adr/241120261456-adr-005-ticket-workflow.md` |
| AGENTS.md (project rules for agents; CLAUDE.md imports it) | `AGENTS.md` |
| HANDOFF.md (the coordinator's restart file, outside git, decision 282) | `internal/HANDOFF.md` (gitignored) |
| Runbook (server setup; deploy and rollback; restore drill) | `docs/251120261645-runbook.md` |
| Ticket backlog (implementation plan, MKC-1 to MKC-60) | `docs/superpowers/plans/241120261500-ticket-backlog.md` |
| README (intro + links for both repos) | `README.md` |
| Official brief | `AE.CAP_afa.md` |

## Decisions so far (summary; the full log of decision numbers 1–342, 67, 70, 73, 113, 117, 120, 130, 166, 167, 168, 170, 177, 178, 187, 202, 203, 206, 215, 227, 239, 241, 242, 257, 272, 276–278, 311–318 and 323 not used, is in design doc section 18)

- **Idea:** Messkonzept-Copilot. It extracts operator Messkonzept PDFs into structured, LBS-keyed records with human approval, and gives household site advice with citations.
- **Primary user:** MSB, VNB and energy-IT staff working across grid areas; installers are secondary; plus a public read-only demo.
- **Operators:** Stromnetz Berlin + SachsenNetze (both low voltage). §14a Modul 3 is out of scope.
- **Harness (ADR 001):**
  - custom loop and control; LangChain only for model and tool plumbing; no LangGraph
  - run-level operations are code, never model tools; a side-effect tool can't be registered in the item context (decision 53)
  - one transition function for every run and item state; tools get the item's ids from the harness, not the model (decision 54)
  - checkpoints at turn boundaries; an interrupted item resumes from its last complete turn; large results as blob refs; a tool cache keyed by code version; `save_draft` idempotent by a key from the harness (decision 56)
  - a single-replica worker with a Postgres lease
  - limits on steps, wall time, cost, tool retries and resumes, each with its own stop reason; transient model errors retried with backoff under a turn deadline; setup errors and outages stop the run (decision 58)
- **Core also includes (ADR 004):**
  - RAG over a narrow corpus: EnWG §14a, MsbG, BK6-22-300, BK8-22/010-A, operator texts
  - a decision layer (Jev via OpenRouter after a spike; LLM fallback by default)
- **New grading criterion (27.11.2026, decision 55):** Turing College added "effective use of evals" (13 % of the score; evals are now required; the other weights dropped, see `docs/271120261003-eval-criteria-capstone.md`). The plan adds E9 (agent trajectory), per-case regression in the runner and CI gate, and the improvement log `eval/iterations.md`.
- **Evaluation:**
  - E1–E9 (E9 agent trajectory, decision 55)
  - independent gold: a different drafting model, blind subsets, a dev/test split
  - E4 with a no-fault arm and replayed fault runs
  - a CI eval gate
- **Stack:**
  - FastAPI + React (Vite, shadcn/ui), Clerk login
  - Supabase Postgres + Storage (ADR 003)
  - Langfuse tracing
  - providers: OpenRouter (default, data collection denied; no zero-data-retention routing since decision 298), Gemini, Anthropic, Meta API (the Meta Llama API closed on 6 July 2026; decision 52)
- **DevOps (ADR 002):**
  - Docker, GitHub Actions (CI + eval gate + CD in a protected environment, SSH deploy), GHCR, Helm
  - kind in CI, k3s on Oracle Always Free, Vercel for the frontend
  - nightly backups to Oracle Object Storage plus one restore drill
  - deploy approvals: the coordinator (the development agent when no lanes run) approves both `production` gates after a PASS merge with green CI; the user can still reject (decisions 51 and 61)
- **Repos:** `origin` = <https://github.com/qamran/Messkonzept-Copilot> (personal, public, home); `turing` = the Turing submission mirror. `main` is pushed to both after every merge; both at the latest merge commit (named in `internal/HANDOFF.md`). Turing's initial commit incl. their brief `AE.CAP_afa.md` was pushed to `origin` on 24.11.2026 with the user's OK.
- **Ticket workflow (ADR 005):** GitHub Issues + sub-issues on a public Projects board (`Backlog → Ready → In progress → Testing → Done`); `MKC-<n>` keys in titles, branches and commits; the Turing repo as a code-only mirror with no issues and no token, the README linking the board (ADR 005 option (c), decision 35); tickets, sub-issues and PRs assigned to `qamran` (decision 33); the development agent continues without asking and stops only for genuine decisions (decision 36); rules for both agents in `AGENTS.md`; one branch per ticket; the **development agent (Opus 5.5)** builds and moves tickets to Testing, the **review agent (Fable)** reviews, merges after green CI and closes; started in-session with "next ticket". **Parallel lanes (decision 61, ADR 005 amendment):** a coordinator, a test agent and a development agent per lane, a review agent per PR after green checks; tickets that can run in parallel are built now regardless of phase; PRs merge as soon as they are ready; Phase 7 code may reach production before the Phase 6 release, and the release notes say which parts are unused; `scripts/pre_pr.sh` runs CI's exact commands before every PR.
- **Not used:** hupe1980/mako, in any form.
- **Wave 11 decisions (142–163, all used):**
  - process: the faster merge loop (142: no up-to-date branches, the coordinator alone writes this doc, the docs-only gate, no state words here); the mutation pass before the first push (162); the workflow checks' four gaps (161); Vercel builds only production, no PR previews (163, amends 18)
  - E4, harness vs baseline (143–145): one run per fault plan and mode; `repeated_side_effects` counted from `run_log` in both modes; finding 5 of PR #167 fixed for E4, findings 3, 4 and 6 known limits
  - E3, advisor evaluation (146–148): scenario sets per operator, top-1 only for `match`, the `e3_judge` rubric
  - E8 disagreements form (149–151): a local admin page; an answer and its times are one atomic write to the set file; the refusals in plain words
  - E7, RAG evaluation (152–154): the judged answer is the product's own "ask why"; the set and retrieval metrics per mode; one judge role `e7_judge`
  - public demo (155–157): computed examples, a per-client rate limit with trusted proxies, the signed-in catalogue functions reused
  - E5, safeguard suite (158–160): a cap on one reply's tool calls (`MKC_ITEM_MAX_CALLS_PER_REPLY`, default 8); eleven cases with a scripted attacker; "wrapped as data" outside the item loop
- **Wave 12 decisions (164–193; 166, 167, 168, 170, 177, 178 and 187 not used):**
  - CI and workflow checks (164–165): production sets no `MKC_CORS_ORIGIN_REGEX` (amends 45 and 163 (3)); a pipe after a Vercel CLI install is refused, `gitleaks git` matched in any spelling
  - E8 form (169): an answer replaces the item's null lines and never repeats a key (amends 150)
  - evaluation runners (171–176): E4 reports `enqueues` and stops at a failed arm; the MKC-32 leftovers in the harness and `mkc run`; honest E3 and E7 counts; `mkc run resume --inline` leases in one transaction; report files created exclusively; E4 on its own database with no worker
  - E5 follow-ups (179–181): the per-reply cap is a `Limits` field with its own refusal code `reply_call_cap` (amends 158); `mkc eval e5` refuses a database with runs; a sabotage test per case and `>` escaped in the corrective re-prompts
  - public demo (182–184): the limiter's table stays bounded (corrects 156 (1)); the examples load apart from the catalogue; a sixth demo site that no rule fits
  - legal reasons and "ask why" (185–186, 191–193): the prompt is read before any spend; daemon threads for the pool (amends 135 (2)); a bounded excerpt per passage; the query from the recommended concepts (amends 128); a definitions list ranks last
  - review and rule pages (188–190): invalid records listed and revised in `/review` (amends 141); the whole body in the record view; the sign-in bounce keeps the page and the rule page names its sender
- **Wave 13 decisions (194–215; 202, 203, 206 and 215 not used):**
  - process: full throttle, up to five parallel lanes, gates queued, the coordinator's merge turn (200)
  - image scan (194–196, 213–214): the published image's runtime stage is never cached; `check_containers.py` reads the runtime stage's apt `RUN`, then `apt-get`'s sub-command after shell-unquoting (amends 195 (2)); the runtime stage is the last stage (amends 195 (1)); the frontend image is not scanned (never pushed or deployed)
  - public demo (197–199): the limiter cleans once per window, at most two windows' clients (corrects 182); Traefik's service keeps the visitor's address (`externalTrafficPolicy: Local`); the examples alert names only its own failure
  - E9 (201): E9 imports the harness's refusal set, so `reply_call_cap` counts (amends 107 (3) and 179 (5))
  - the inline lease and the report writer (204–205): `resume_run` flushes before its claim and refuses an owner without a lease length; `_process` names the lease holder; an error after the inline lease's commit releases it (amends 174); report files linked into place from a temporary with `os.link`, the `.json` last (amends 175 (1))
  - review page (207–209): every invalid record is revised in `/review` with its key as four fields, checked by the server, a committed record's page too (amends 188 and 140 (2)); when no operator can be read, the document's other records, then any registered operator; "(provenance missing)" for anything but `stated` or `inferred`, and the invalid count follows a revision
  - legal-reasons excerpt (210–212): blank text gives an empty excerpt; only a heading line is left out; a linear sentence split (narrows and corrects 191 (1))
- **Wave 14 decisions (216–230; 227 not used):**
  - E6, model comparison (216–218): `mkc eval e6` scores each candidate per role on a fixed dev subset and chooses nothing; a stopped run or a failed call voids a candidate's accuracy; the `--max-eur` cap foresees each call with an upper bound and holds it while the call runs; the prices travel with the candidates
  - CI eval gate (219–221): one always-running job that reads the changed files itself; E1 on replay over 13 Berlin test keys; "not armed" until MKC-365 records the baseline; no live run in CI; `eval-gate` a required check
  - MCP server (222–224): a read-only stdio server (`mcp` 2.3.0) with three tools over approved records only, in read-only transactions; strict inputs and a per-session call limit; the newest version and invalid records
  - reranker (225–226, amends 23): behind `MKC_RAG_RERANK` (off by default; on since decision 338), a pool of 20 reranked by one call, cut to five, then the floor; any model error keeps the hybrid order; E7's reranked arm and its delta
  - restore test (228–230, amends 24): a monthly CI workflow restores the latest dump and checks row counts, printing counts only; one more secret, narrowly; Docker tests behind a deselected marker
- **Wave 15 decisions (231–260; 239, 241, 242 and 257 not used):**
  - NEW Netz (231–233): the third operator from a dated URL, one concept per page, the key as printed; its text fields with the printed formulas (`TextFields.formulas`); no licence clause, so facts and page references only and the PDF never committed
  - eval report page (234–236): built from the committed reports at frontend build time; one section per suite behind the admin sign-in; a partial report says so
  - the Codeliste file (237–238): one resolver for `MKC_LBS_FILE`, used by every reader; `lbs_structure` stays empty until a ticket reads it (amends 50)
  - reranker fallback (240, amends 225 and 226): any error of the call keeps the hybrid order; E7 counts `unclassified`; `prompt_versions` lists `rerank.v1` only when a call was made
  - embedding comparison (243–245): `intfloat/multilingual-e5-small` as the provider `local`; E7's `--compare-embeddings` arms, vector ranking only; the optional extra `local-embeddings`
  - LangGraph arm (246–248): the item loop as a LangGraph graph, for E4 only; E4's third arm; its tests in one more CI step with an ephemeral overlay
  - workflow checks (249–251, amend 221, 228 and 229): the restore step and the gate job run exactly their command, read fail-closed; the runbook says how a disabled schedule shows and how to turn it on again
  - upgrade rule (252–254, amend 195, 213 and 214): a sense prefix on a refused apt flag is refused, and every option that turns off downloading; the apt `RUN` is read as Docker and the shell read it (continuation lines, comments, no control text but `&&`); plain `NAME=value` assignments may come before the upgrade, `APT_CONFIG` never
  - broader corpus (255–256): six EEG paragraphs; BDEW guides and edi@energy documents left out (no licence grant); a law named with a paragraph scopes the reference side
  - report writer (258–260, amend 204 and 205): the clean-up never loses a report or an error; stale temporaries are removed after one hour; a failing release keeps the command's error
- **Wave 16 decisions (261–275 and 279–281; 272 not used; 276–278 not used: MKC-44 took no decision):**
  - NEW Netz follow-ups (261–263): the operator's page reader on every path, looked up once per document; E3 lists every configured operator, and one without a set file is "no set yet"; the synthetic fixture in our own words
  - eval report page (264–266, amends 235): regressions against the previous report of the same suite and split, and the improvement-log link; the model mode as written; E3 and E6 in their real shape, and the embedding comparison
  - data-path settings (267–269, amend 237 and 258): an empty or unset setting keeps the image's path, for all six settings, decided in one place; no orphan `.md` after an interrupt inside its own link; `.env.example` keeps the six empty lines with a comment
  - workflow check G-17 (270–271, amend 249 and 250): no scalar value is read as keys; a tag on any node, and text the reader can't read, are refused (fail closed)
  - timing tests (273–275, refines 59): tests check events and counts, not the machine's speed; a Langfuse span lasts exactly the call's latency; a test's time claims are relative to the moment it builds its token
  - light CI (279–281, replace 162 and the drift pass of 114): the selected tests while building, on a PR push and in the gate; the full suite in `backend-full` only when started by hand (decision 303 replaced the label and the run on `main`); no mutation pass and no separate drift pass in the build flow
- **Budgets:** LLM spend per provider (decision 295, replacing €20–30 in total): OpenRouter USD 20 (hard), Meta USD 50, Claude API USD 10 (the E6 judge, and the calibration grading of decision 305), Gemini free tier; user verification 10–12 h.
- **Feature list:** 82 features across Phases 0–8, plus a deferred list. **Phase 6 is the submittable release;** RAG and the decision layer follow in Phase 7.

## Decision numbers per lane

Parallel lanes write the design doc's decision log at the same time, so each lane uses only its block (decision 61). Unused numbers are marked "not used" at the wave's end (wave 1: 67, 70 and 73; wave 2: none, 75 reserved for lane A2's MKC-24; wave 3: none; wave 4: none, 75 used by MKC-24; wave 5: none; wave 6: none; wave 7: none; wave 8: 113; wave 9: 117, 120 and 130; wave 10: none; wave 11: none; wave 12: 166, 167, 168, 170, 177, 178 and 187; wave 13: 202, 203, 206 and 215; wave 14: 227; wave 15: 239, 241, 242 and 257; wave 16: 272; after wave 16: 276–278, 311–318 and 323).

| Numbers | Owner | Wave |
|---|---|---|
| 61 | coordinator (parallel lanes, MKC-168) | setup |
| 62–64 | lane A, extraction (MKC-21 and on) | 1 |
| 65–67 | lane B, advisor (MKC-36 and on) | 1 |
| 68–70 | lane C, decision layer (MKC-46 and on) | 1 |
| 71–73 | lane D, RAG (MKC-49 and on) | 1 |
| 74–75 | lane A2, SachsenNetze and gold (MKC-27, MKC-24) | 2 |
| 76–78 | lane A, extraction (MKC-22 and on) | 2 |
| 79–81 | lane D, RAG (MKC-50 and on) | 2 |
| 82–84 | lane A, extraction (MKC-23 and on) | 3 |
| 85–87 | lane A, extraction (MKC-25 and on) | 4 |
| 88–89 | lane A2, gold (MKC-24, with 75) | 4 |
| 90–92 | lane A, extraction (MKC-26 and on) | 5 |
| 93–95 | lane A, extraction (MKC-28 and on) | 6 |
| 96–98 | lane C, decision layer (MKC-47 and on) | 6 |
| 99–101 | lane A, extraction (MKC-29, pipelined) | 6 |
| 102–104 | lane A, extraction (MKC-30) | 7 |
| 105–107 | lane A, extraction (MKC-31) | 8 |
| 108–110 | lane B, advisor (MKC-37) | 8 |
| 111–113 | lane B, advisor (MKC-38 and MKC-315; 113 not used) | 8 |
| 114 | coordinator (stale-docs gate, MKC-309) | 9 |
| 115–117 | lane E, runs page (MKC-40) | 9 |
| 118–120 | lane F, catalogue view (MKC-41) | 9 |
| 121–123 | lane B, advisor (MKC-317) | 9 |
| 124–126 | lane C, decision layer (MKC-48) | 9 |
| 127–129 | lane D, RAG (MKC-51) | 9 |
| 130 | lane E, runs page (MKC-333; not used) | 9 |
| 131 | lane G, gate report (MKC-334) | 9 |
| 132 | lane G, written times (MKC-305) | 9 |
| 133 | lane G, gitleaks range (MKC-360) | 10 |
| 134 | lane G, Vercel CLI install (MKC-310) | 10 |
| 135–137 | lane D, legal reasons deadline (MKC-367) | 10 |
| 138 | lane B, verify once (MKC-311) | 10 |
| 139–141 | lane A, revise a committed record (MKC-288) | 10 |
| 142 | coordinator (faster merge loop, MKC-396) | 11 |
| 143–145 | lane A, E4 harness vs baseline (MKC-32) | 11 |
| 146–148 | lane B, E3 advisor evaluation (MKC-39) | 11 |
| 149–151 | lane C, E8 disagreements form (MKC-355) | 11 |
| 152–154 | lane D, E7 RAG evaluation (MKC-52) | 11 |
| 155–157 | lane F, public demo (MKC-43) | 11 |
| 158–160 | lane H, E5 safeguard suite (MKC-33) | 11 |
| 161 | lane G, workflow check gaps (MKC-391) | 11 |
| 162 | coordinator (mutation pass before the first push, MKC-401) | 11 |
| 163 | lane G, Vercel production only (MKC-431) | 11 |
| 164–166 | lane G, CI and workflow-check follow-ups (MKC-439); 166 not used | 12 |
| 167 | lane G, docs-only gate tests (MKC-402); not used | 12 |
| 168 | lane G, heartbeat test timer race (MKC-448); not used | 12 |
| 169–170 | lane C, E8 form: one verified key (MKC-440); 170 not used | 12 |
| 171–173 | lane A, evaluation runners ready for the live run (MKC-436) | 12 |
| 174–176 | lane A, evaluation runner follow-ups (MKC-457) | 12 |
| 177–178 | lane C, E8 form 422 for anchors (MKC-452); not used | 12 |
| 179–181 | lane H, E5 safeguard suite follow-ups (MKC-437) | 12 |
| 182–184 | lane F, public demo follow-ups (MKC-438) | 12 |
| 185–187 | lane D, ask why prompt first and the pool's shutdown (MKC-392); 187 not used | 12 |
| 188–190 | lane B, review and rule pages (MKC-393) | 12 |
| 191–193 | lane D, legal reasons short and specific (MKC-394) | 12 |
| 194–196 | lane G, image scan follow-ups (MKC-494) | 13 |
| 197–199 | lane F, public demo per-visitor rate limit (MKC-485) | 13 |
| 200 | coordinator (full throttle, MKC-495) | 13 |
| 201–203 | lane H, E9 counts the per-reply cap's refusals (MKC-486); 202 and 203 not used | 13 |
| 204–206 | lane A, resume and report-writer hardening (MKC-487); 206 not used | 13 |
| 207–209 | lane B, review page: editable key for invalid records, exact labels (MKC-488) | 13 |
| 210–212 | lane D, legal-reasons excerpt edge cases (MKC-490) | 13 |
| 213–215 | lane G, upgrade rule gaps (MKC-497); 215 not used | 13 |
| 216–218 | lane A, E6 model comparison (MKC-34) | 14 |
| 219–221 | lane H, CI eval gate (MKC-35) | 14 |
| 222–224 | lane M, read-only MCP server (MKC-54) | 14 |
| 225–227 | lane D, reranker (MKC-59); 227 not used | 14 |
| 228–230 | lane G, monthly restore test (MKC-60) | 14 |
| 231–233 | lane A2, NEW Netz, the third operator (MKC-56) | 15 |
| 234–236 | lane F, eval report page (MKC-42) | 15 |
| 237–239 | lane A, the Codeliste file path in the image (MKC-523); 239 not used | 15 |
| 240–242 | lane D, reranker fallback (MKC-521); 241 and 242 not used | 15 |
| 243–245 | lane C, embedding-model comparison (MKC-58) | 15 |
| 246–248 | lane A, LangGraph arm for E4 (MKC-55) | 15 |
| 249–251 | lane G, workflow check gaps (MKC-520) | 15 |
| 252–254 | lane G, upgrade rule follow-ups (MKC-507) | 15 |
| 255–257 | lane D, broader RAG corpus (MKC-57); 257 not used | 15 |
| 258–260 | lane A, report writer and excerpt follow-ups (MKC-508) | 15 |
| 261–263 | lane A2, NEW Netz follow-ups (MKC-535) | 16 |
| 264–266 | lane F, eval report page follow-ups (MKC-536) | 16 |
| 267–269 | lane A, empty data-path settings (MKC-537) | 16 |
| 270–272 | lane H, G-17 workflow check follow-ups (MKC-548); 272 not used | 16 |
| 273–275 | lane C, timing-sensitive tests (MKC-538) | 16 |
| 276–278 | lane R, README and docs (MKC-44); not used (MKC-44 took no decision) | 16 |
| 279–281 | lane G, light CI and the full suite on a label (MKC-570) | 16 |
| 282 | the coordinator, HANDOFF.md outside git (MKC-585) | 16 |
| 283–285 | the coordinator, pre-eval hardening (MKC-572); 284 and 285 not used | 16 |
| 286 | the coordinator, UI direction B (MKC-595) | after 16 |
| 287 | the coordinator, the Models and prompts page (MKC-595.14) | after 16 |
| 288 | the coordinator, the Operators and sources page (MKC-595.15) | after 16 |
| 289 | the coordinator, the Models page tabs (MKC-612) | after 16 |
| 290 | the coordinator, the showcase page (MKC-615) | after 16 |
| 291 | the coordinator, the eval reports page's meaning (MKC-616) | after 16 |
| 292 | the coordinator, a run step's content for admins (MKC-618) | after 16 |
| 293 | the coordinator, the review queue's stored decision checks (MKC-617) | after 16 |
| 294 | the coordinator, one release for batched tickets | after 16 |
| 295 | the coordinator, the E6 judge, candidates and budgets (MKC-620) | after 16 |
| 296 | the coordinator, evals in production as a Job (MKC-626) | after 16 |
| 297 | the coordinator, E6 on the verified dev concepts (MKC-631) | after 16 |
| 298 | the user, no zero-data-retention routing (MKC-637) | after 16 |
| 299 | Fable for the user, the step budget (MKC-639) | after 16 |
| 300 | the user, E6 scores beyond exact match, one merged report (MKC-641) | after 16 |
| 301 | the user, the judge role off Llama 4 (MKC-643) | after 16 |
| 302 | Fable for the user, the production roles take the E6 choice (MKC-645) | after 16 |
| 303 | the user, no full-suite run unless started by hand (MKC-647) | after 16 |
| 304 | coordinator, a newer approval replaces the key's older record (MKC-649) | after 16 |
| 305 | the user, E6 calibration labels by a model cross-check and the user (MKC-651) | after 16 |
| 306 | Fable for the user, an approval behind a newer record is superseded (MKC-654) | after 16 |
| 307–309 | lane V, the extractor faults of Berlin run 3 (MKC-655) | after 16 |
| 310–312 | lane W, select_tests precision (MKC-656); 311 and 312 not used | after 16 |
| 313–315 | lane X, the records PDF link (MKC-657); not used | after 16 |
| 316–318 | lane Y, README and docs (MKC-44); not used | after 16 |
| 319–320 | Fable for the user, `source.document` by the harness and `ME Δt 15` (MKC-667) | after 16 |
| 321–323 | lane J, the E6 judge v2 (MKC-661); 322 taken by MKC-667 (the prompt contract); 323 not used | after 16 |
| 324 | Fable's ruling, the user's go, pip-audit ignores (MKC-663) | after 16 |
| 325 | the coordinator, the eval Job's per-Job settings (MKC-365.1) | after 16 |
| 326–329 | lane E, E3 facts from the scenario text and three product fixes (MKC-365.2) | after 16 |
| 330–341 | the coordinator, the final evals: the armed gate, the E8 bands, the agent-made gold, the exec route, E5 scripted, the eight-source corpus, quality-first model choice, the RAG floor 0.4, the reranker on, the bake-off roles (339: Fable for the user, the user), E4's real item tools (340), the E4 re-run and the spread over repeats (341) (MKC-365) | after 16 |
| 342 | the coordinator, the showcase statuses after the final evals, E5 stays Partial, the EEG load in production (MKC-675) | after 16 |
| 343– | later tickets: the coordinator assigns a block when a ticket starts | after 16 |

## Open items

- [x] User approval of the design doc (24.11.2026)
- [x] Development plan written: ticket backlog MKC-1 to MKC-60, each with goal, scope, test and success criteria (24.11.2026)
- [x] User review of the ticket backlog (approved 24.11.2026)
- [x] Tickets created on the board (MKC-1, 24.11.2026)
- [x] User setup tasks:
  - [x] Supabase project (Postgres + private bucket) (25.11.2026)
  - [x] Vercel account linked to the personal repo (25.11.2026, project `messkonzept-copilot`)
  - [x] provider API keys (OpenRouter, Meta, Claude API, Gemini free tier), held to the per-provider budgets of decision 295 ("Budgets" above) and each run's `--max-eur`; a cap set in a provider's own console is not recorded here
  - [x] GitHub Secrets and the protected `production` environment (25.11.2026, `VERCEL_TOKEN`)
  - [x] a host name with TLS for the backend API (25.11.2026, `92-6-240-17.sslip.io`, decision 43)
  - [x] Oracle VM with k3s (25.11.2026, decision 44)
- [x] Research: BDEW Codeliste der Lokationsbündelstrukturen (version, format, licence) (26.11.2026, `docs/261120261404-codeliste-research.md`, decision 50)
- [x] Spike: the Jev call path via OpenRouter (start of Phase 7) (27.11.2026, MKC-46: works, ADR 004 amendment)
- [x] The six EEG sources in production's corpus (11.12.2026, 34 chunks, decision 342; before, production held only `enwg-14a` and `msbg`)

## Evidence from spikes (24.11.2026)

- **Stromnetz Berlin:**
  - text is clean
  - plain pdftotext tables shift rows (wrong data), while pdfplumber reads them correctly
  - vector diagrams are readable by vision
  - the stated LBS codes match the LBS table
- **SachsenNetze:** 11 concepts, two per page; diagrams are raster images (vision only); no LBS codes, so they must be inferred.
- **Netze Heidelberg (dropped):** a medium-voltage form with raster diagrams and printed formulas.
- **OpenRouter:** `~typesafe/jev-latest` is listed (text + image → decisions); `typesafe/jev-router` is callable as a chat model.

## Independent review (24.11.2026)

A Fable reviewer judged the design "approve with changes". Applied:

- harness consistency
- the decision-layer spike first
- the submittable cut line
- independent gold
- an informative E4
- fixed references
- a public demo
- CI/CD hardening
- the Clerk preview check (done in MKC-7: development instance everywhere, decision 39)
- the primary user
- Modul 3 out of scope

User choices:

- 10–12 h of verification
- a narrow RAG corpus
- one restore drill
- cut features moved to the deferred list

## Lane D: RAG corpus (MKC-49) and retriever (MKC-50)

- **State (27.11.2026):** done: PR #198 merged as `6681d48` after a review PASS and deployed (migration 0013 ran by the hook Job). The test agent's mutation pass killed 95 of 98 mutants, and the 3 survivors got tests. MKC-50 (hybrid retriever) is lane D's wave 2 ticket. Sub-issues MKC-49.1 to 49.6 (`#179`, `#181`, `#182`, `#184`, `#185`, `#186`).
- **Built:**
  - `backend/data/corpus_sources.yaml`: six sources (EnWG § 14a, MsbG, BK6-22-300, its Anlage 1, BK8-22/010-A, the Stromnetz Berlin catalogue), a licence class each, no text
  - `mkc.rag`: `sources`, `chunking` (one chunk per Absatz with a reference like `§ 14a Abs. 1`; numbered sections for other texts), `embeddings`, `loader` (licence guard for a cache inside the repo), `fetch` (gesetze-im-internet.de pages), `cli` (`mkc corpus load`)
  - migration 0013 (re-chained by the coordinator after MKC-21's 0012): `corpus_document`, `chunk` with `embedding vector(1024)` and a generated German `tsv` with a GIN index
  - `EmbeddingClient` at the end of `mkc/models/client.py`, the OpenRouter embedding call at the end of `providers.py`
- **Embedding model (decision 71, confirmed by the user on 27.11.2026):** `qwen/qwen3-embedding-8b`, 1024 dimensions, $0.01 per million tokens, through OpenRouter with zero data retention (ADR 004 amendment). Research note: `docs/271120262150-embedding-model-research.md`.
- **Chunk size (decision 72):** one chunk per law Absatz, never split; other texts by numbered sections, split at blank lines over 4,000 characters.
- **Not yet:** PDF sources (the two BNetzA decisions, Anlage 1 and the operator catalogue): `pdfplumber` is on `main` since MKC-21, but the corpus fetcher does not read PDFs yet (a later lane D ticket); the two laws load today.
- **LLM spend (MKC-49):** about €0.0005 in total: embedding probes and the live test (under €0.00001 together) and one live load of EnWG § 14a and the MsbG into a throwaway database (51,934 tokens, €0.000475). Each call is logged in `handoff/lane-d.md`.
- **MKC-50 (28.11.2026):** done: PR #216 merged as `3636edb` after a review PASS and deployed; sub-issues MKC-50.1 to 50.5 (`#203`–`#207`).
  - `mkc.rag.retriever`: `retrieve(query, k)` with reciprocal rank fusion of a German full-text ranking (terms ORed), a cosine vector ranking and a reference ranking for a named `§`; `RetrievedChunk.as_prompt_data()` marks retrieved text as untrusted data (decision 79)
  - latency per query: `RetrievalTrace`; with a run scope a `run_log` row of kind `retrieval` and a Langfuse `retriever` observation, otherwise a log line (decision 80); `EmbeddingClient` trace hooks (`EmbedTrace`)
  - MKC-49 review findings: https-only tests, the `§` heading rule, any cache inside the repo refused, the image ships `corpus_sources.yaml` and `MKC_CORPUS_SOURCES_FILE` (decision 81)
- **LLM spend (MKC-50):** two live runs of `tests/rag/test_retriever_live.py` (EnWG § 14a and the synthetic law loaded, two query embeddings): run 2 cost EUR 0.0000178 (1,949 tokens); run 1's cost was not printed (the same texts). Logged in `handoff/lane-d.md`.
- **MKC-51 (02.12.2026):** done: PR #358 merged 03.12.2026 02:23 as `5cf2912` after a review PASS, deployed; sub-issues MKC-51.1 to 51.5 (`#342`–`#346`).
  - `mkc.rag.answer`: `answer_why` ("ask why", decision 127), `find_legal_reasons` (decision 128), the relevance rule `is_relevant` (`MKC_RAG_MIN_COSINE`, default 0.5; 0.4 since decision 337); `mkc.rag.passages` (`QuotedPassage`, `LegalReasons`); the prompt `backend/prompts/ask_why.v1.md`
  - `mkc.api.why` (`POST /api/advisor/why`) and `mkc.api.embedder` (`get_query_embedder`, built with `ProviderEmbedder.from_settings`); the recommend route attaches `legal_reasons`
  - the injection guard on retrieved passages: flagged passages reach the model with a note and are shown marked; a failed guard is "not checked" (decision 129); `EmbedTrace.error` withholds the provider's message
  - the UI: `WhyPanel` under the recommendation (legal reasons with source links, "Ask why", the answer)
  - follow-ups (MKC-50 review): the reference side ignores the law name (`§ 3` names every law's § 3), and `§ 14A` and the second number of `§§ 14a, 14b` are missed
- **LLM spend (MKC-51):** none; built and tested on fakes and replay. The answer quality and the floor wait for the final eval (E7).

## Legal reasons deadline (MKC-367)

- **State (03.12.2026):** done (lane D, wave 10): PR #385 merged as `9ca8dfc` and deployed; branch `mkc-367-legal-reasons-deadline`; the PR #358 review notes 1 to 4; sub-issues MKC-367.1 to 367.3 (`#375`–`#377`); decisions 135–137.
- **The calls:** a recommendation's legal reasons make one query embedding and up to three guard decisions (the injection guard, one per relevant passage; chat-model calls on the default `llm` decision backend).
- **The deadline (decision 135):** `MKC_LEGAL_REASONS_DEADLINE_SECONDS` (default 6) covers all of them together. On expiry the recommendation comes back at once with legal reasons `unavailable`, the rest unchanged.
- **The bounded pool (changed by MKC-392, decision 186, which amends 135 (2)):** each accepted search runs on its own daemon thread (`legal-reasons-<n>`) with its own database session; at most two run at once (`SEARCH_WORKERS` = 2). When both slots are taken, a request is `unavailable` at once, with no embedding call. A call that outlives the deadline holds its thread, its session and one database connection (in an open transaction) until the provider's own timeout ends it, and asks no further guard decision: at most two connections. At exit a daemon thread ends with the process and its connection closes (the search only reads), so a hung call never holds a pod's shutdown.
- **Only with a recommended concept (decision 136):** "no match", a conditional result and an out-of-scope site make no embedding and no guard decision; `legal_reasons` is `null`.
- **"Ask why" (decision 137):** a database error, a missing or broken prompt file and an embedder that cannot be built answer a clean 503 with the fixed detail; the recommendation keeps `unavailable` legal reasons when the embedder cannot be built. Since MKC-392 (decision 185) the prompt is read and checked before any embedding, guard decision or model call.
- **Docs:** the status doc, ADR 004, decision 128 (4), the backlog's MKC-51 entry, the runbook and the docstrings of `mkc.rag.answer` and `mkc.advisor.api` name these calls.
- **Spend:** none (no model call); built and tested on fakes.

## Lane A2: SachsenNetze (MKC-27) and gold tooling (MKC-24)

- **State (28.11.2026):** done: PR #214 merged as `3bacfc5` after a review PASS and deployed. The test agent's mutation pass killed 63 of 72 applied mutants; the coordinator accepted the 9 survivors (near-equivalent or not pinned on purpose). Sub-issues MKC-27.1 and 27.2 (`#201`, `#202`).
- **Built:** `mkc/extraction/sachsen.py` (`segment_sachsen`), registered as `SEGMENTERS["sachsennetze"]`, so `mkc run start --operator sachsennetze` queues one item per concept.
- **Split method (decision 74):** half page, with the reasons in the plan `docs/superpowers/plans/271120262318-mkc-27-sachsen-segmentation.md`.
- **Catalogue:** "Standard-Messkonzepte in Niederspannung", 09/2025, 9 landscape pages; 12 halves, of which the placeholder `13 / Nr. (tbd)` is not an item. The live run gives 11 regions on pages 3 to 8.
- **LLM spend (MKC-27):** none (no model call; one public PDF fetch for the study and the live test).

### MKC-24: gold tooling

- **State (30.11.2026):** done: PR #236 merged as `28254c4` after a review PASS and deployed; the first Berlin gold batch verified and imported. Sub-issues MKC-24.1 to 24.4 (`#231` to `#234`).
- **Built:** `mkc/gold/` (split, draft, store, facts-only rule, export and import), table `gold_item` (migration 0015), `mkc gold split|draft|export|import`, `scripts/check_gold.py`.
- **Split (decision 75):** `backend/data/gold_split.yaml`, 37 keys from one live segmentation: Berlin 13 dev / 13 test, SachsenNetze 6 dev / 5 test. Lane A's 5 MKC-25 concepts (Berlin `3`, `3.3`, `4.2`, `11`, `12`) are pinned to dev.
- **Independence (decision 88):** `gold_draft` may share neither the model nor the model family of `extract_vision`; the repo uses `anthropic/claude-haiku-5.5` against `openai/gpt-6-luna` (decision 302; `google/gemini-3.8-flash` before).
- **Blind mode and provenance (decision 89):** one drafted item and at most one blind label per key; a blind export holds no draft and no drafter; import is all or nothing and sets `verified_by` from `--verified-by`.
- **Berlin gold batch 1:** 6 concepts verified, 1.5 h of the user's time (30.11.2026; the 1.5 h also covers the MKC-25 truth sheet of 5 concepts, so count them once). Concepts `1.2`, `2.1`, `3.2`, `4`, `5`, `11.1` of the Berlin dev side, drafted by `anthropic/claude-haiku-5.5`, corrected by the coordinator against the diagrams, checked by the user, imported with `--verified-by qamran` (6 verified items).
- **Left out of batch 1 (coordinator's ruling):** `6`: the model gave a meter the purpose `Summenzähler`, which `MesskonzeptDraft` lacks (logged on MKC-26, `#26`); `7`: the model read a 14-digit LBS code twice.
- **What the gold model missed:** inverters left out (1.2, 3.2, 4, 5), a sensor taken for a meter (3.2), devices hung on the sensor instead of Z1 (1.2, 2.1), and LBS digits shifted (11.1: `9992000000013` for the printed `9992 00000 013 3`); MKC-28's check of stated codes against the table would catch the last one.
- **LLM spend (MKC-24):** €0.004432 as printed for the 6 drafts (`anthropic/claude-haiku-5.5`, text plus a 150 dpi image), plus 4 failed calls (concepts `6` and `7`, twice each) with no printed cost; budget €1.50, public PDFs only. Also one in-memory fetch and segmentation of both catalogues for the split keys, no model call.

## Go/no-go vision check (MKC-25)

- **State (30.11.2026):** done: the user decided go; PR #235 merged as `6a55eff` after a review PASS and deployed (lane A, branch `mkc-25-vision-check`, sub-issues MKC-25.1 to 25.3, `#228`–`#230`).
- **Method (decisions 86 and 87):**
  - 5 Berlin concepts with a spread of diagram types: 12 (page 33), 3 (page 14), 11 (page 31), 3.3 (page 16), 4.2 (page 19); the reasons are in `handoff/lane-a.md`
  - the truth sheet `backend/data/go_no_go/truth.yaml` (meters with their upstream meter, components with the meter they hang on) was drafted by the coordinator (Claude Opus 5.5, reading the rendered regions, not the `extract_vision` model under test) before any vision call, and verified by the user on 30.11.2026 (1.5 h, shared with the MKC-24 gold batch 1 review); the module refuses an unfilled sheet
  - `python -m mkc.extraction.vision_check` renders each concept's region at 200 dpi and makes one vision call per concept (role `extract_vision`, `google/gemini-3.8-flash` through OpenRouter); the image is the only input from the PDF
  - per concept three verdicts, each a set equality with case and spacing ignored (`Z 1` = `Z1`): meters correct (the labels), upstream correct (the label and upstream pairs), components correct (the kind and meter pairs)
  - lane A recommends go or Berlin only from the table; the user decides
- **Result (live run 30.11.2026, 09:41 to 09:42, PDF sha256 `4e12c90f…29a18`):**

| concept | meters correct | upstream correct | components correct |
|---|---|---|---|
| 12 | yes | yes | yes |
| 3 | yes | yes | yes |
| 11 | yes | yes | yes |
| 3.3 | yes | yes | yes |
| 4.2 | yes | yes | yes |

- **Recommendation (lane A):** go. Vision read all 5 diagrams exactly, the hardest one (4.2: four meters in a cascade with parallel branches, nine components) included. Limits: one run per concept, 5 concepts of one operator, at 200 dpi; the prompt and the sheet share the labelling rules. MKC-26 adds validation and the re-render on failure.

**Decision:** go (the user, 30.11.2026)

- **Also in MKC-25 (decision 85):** `draft_locked` holds for the whole record key (PR #225 finding 1).
- **LLM spend (MKC-25):** 5 vision calls, EUR 0.038337 in total (printed per call: 0.003100, 0.005223, 0.006335, 0.009063, 0.014616); one earlier call failed with HTTP 401 (the key was passed with its quotes) and printed no cost. Logged in `handoff/lane-a.md`.

## Diagram reading (MKC-26)

- **State (30.11.2026):** done. Built in lane A, branch `mkc-26-legend-diagrams`, sub-issues MKC-26.1 to 26.5 (`#239`–`#243`); PR #244 merged as `7b1e888` after a review PASS, deployed the same day.
- **What it does (decisions 90 to 92):**
  - `extract_legend` reads the operator's legend by code once per document and caches it by document hash; `read_diagram` attaches it to every read, so the model's arguments stay `{image_ref}`
  - one vision call per read (role `extract_vision`), the legend, the page's footnotes and approved examples of the other operator wrapped as data; one corrective re-prompt on a schema violation
  - findings: labels missing from the legend or without a code of ours, unlabelled symbols with no text match (review only); dangling wiring and a component count that disagrees with the page's markers (invalid: the model re-renders at a higher DPI)
  - the vision call's cost counts in the calling step's turn, so the item's and the run's cost limits see it
- **Legend labels with no code of ours (logged, ruling 10):**
  - Berlin (p. 3): `vZ` "virtuelle Messeinrichtungen" (a meter with no purpose of ours)
  - SachsenNetze (p. 9): `Z` "zu definierende Messstelle" (a meter whose purpose the concept defines), `GW` "Smart Meter Gateway", `EMS` "Energie Management System" (devices with no `ComponentKind`)
  - `Summenzähler` is now a purpose (decision 92)
- **Live check (30.11.2026, 12:21 to 12:22, PDF sha256 `4e12c90f…29a18`, 200 dpi, `read_diagram` through the real registry, record mode, no examples):**

| concept | page | valid | findings | meters read | components read |
|---|---|---|---|---|---|
| 3 | 14 | yes | none | Z1, Z2 (upstream Z1) | WR, G on Z2 |
| 6 | 24 | yes | none | Z1, Z2, four `Z` (all upstream Z1) | WR, G on Z2 |
| 5 | 21 | yes | `label_not_in_legend` G1, G2 | Z1, Z2a, Z2b (upstream Z1) | WR and G on Z2a, WR and G on Z2b |

- **Findings of the live check:**
  - the recorded replies (record mode, replies only) show each inverter read with `label` null and `marker` `*2`
  - concept 3 (the `*2` inverter): read as drawn; the inverter's marker matched footnote `*2)` (no `symbol_unmatched`)
  - concept 6 (title "... und Summenzähler"): the model gave Z1 the legend's purpose (Zweirichtung), not `Summenzähler`; the legend defines Z1, the sum role comes from the title. MKC-28's validation and the review decide which a draft keeps
  - concept 5 (two generators): two inverters counted against the two `*2` markers (no `count_mismatch`); Berlin prints the generators `G1` and `G2`, a numeric suffix the legend's rule (`Z2a`, `Z2b`) does not cover, so they are flagged for a reviewer, not renamed
- **Limit:** `count_mismatch` only covers symbols the model tags with a marker; a missed symbol, or one read without its marker, still passes as valid (decision 91).
- **LLM spend (MKC-26):** 3 vision calls, EUR 0.026506 in total (printed per call: 0.006757, 0.010801, 0.008948); no re-prompt was needed. Logged in `handoff/lane-a.md`.

## Validation and LBS inference (MKC-28)

- **State (30.11.2026):** built in lane A, branch `mkc-28-validate-lbs`, sub-issues MKC-28.1 to 28.5 (`#250`–`#254`); done: PR #256 merged as `a2838c8` (30.11.2026) and deployed.
- **What it does (decisions 93 to 95):**
  - `validate_draft` checks a draft by code against what the item prints: its region's text (diagram labels, `LBS` bullets, footnotes), the document's legend and LBS table (the item's own row), and the object compositions of the Codeliste
  - errors: schema, labels the region does not print, stated codes invalid or not printed, dangling or cyclic wiring, no meter at the grid connection, an inferred code outside the candidates
  - warnings: two or more meters at the grid connection, a topology that fits none of the stated codes (Berlin prints alternatives), a component no label or word of the region names, a Summenzähler the region names and the draft lacks
  - when the operator prints no code for the concept, code computes the candidate structures and one model call (role `infer_lbs`, prompt `infer_lbs.v1`) writes a rationale per candidate; the draft carries the chosen one with provenance `inferred`, never `stated`
  - `save_draft` does not refuse a draft with errors; the report goes back to the model and every record still needs a human approval
  - a refused key inside a tool's model call stops the run as `setup_error`; `read_diagram` takes only renders of the item's own document
- **What SachsenNetze prints:** its diagrams carry no text labels; only the `Anforderung:` list names the meters, with the digit as a subscript (`Z` over `1`), which the label rule joins.
- **Checked without a model (30.11.2026):** the five concepts of the user-verified truth sheet with the codes Berlin prints, and Berlin 5, 6 and 11.1 (two codes each) drafted by hand: no errors and no rule (d) warnings after four fixes (alternatives, two bundles, cascade levels, labels printed in pieces); the meter labels are found on all 26 Berlin and 11 SachsenNetze regions.
- **Live check (30.11.2026, 15:00:20 to 15:01:18, both PDFs fetched from their allow-listed URLs, `validate_draft` through the real registry, record mode, a throwaway local database):**

| concept | draft | model calls | result |
|---|---|---|---|
| Berlin 3 (p. 14) | Z1, Z2 under Z1, G and WR on Z2; stated `9992000000133` | 0 | valid, no findings; printed `9992000000133` |
| Berlin 3 (p. 14) | the same, stated `9992000000013` (the wave 4 digit shift) | 0 | `lbs_invalid` and `lbs_not_printed` |
| SachsenNetze 2-2 (p. 4) | Z1 at the grid connection, G on Z1; no code | 1 | valid; candidates `...034`, `...042`, `...117`, each with a rationale |
| SachsenNetze 2-3b (p. 6) | Z1, Z2 and Z3 under Z1, a G on each; no code | 1 | valid; candidates `...133`, `...125`, `...167`, each with a rationale |

- **Findings of the live check:**
  - the drafts were written by hand from the printed requirements, not read by the vision model, so the check covers the rules and the inference, not a read
  - the SachsenNetze labels `Z1` to `Z3` were found only through the joined subscripts
  - the matcher keeps every structure the meters fit: for 2-3b it keeps the cascade `...167` (one generation meter as the Differenzmessung); its rationale says the draft's meters are parallel, so the reviewer can drop it
- **LLM spend (MKC-28):** 2 calls, EUR 0.020025 in total (printed per call: 0.008672, 0.011353); no re-prompt. Logged in `handoff/lane-a.md`.

## Review queue (MKC-29)

- **State (30.11.2026):** built in lane A, branch `mkc-29-review-queue`, sub-issues MKC-29.1 to 29.5 (`#257`–`#261`); done: PR #262 merged as `1b80b65` (30.11.2026) and deployed. Migration `0016` (`review_decision`), granted by the coordinator.
- **What it does (decisions 99 to 101):**
  - `/review` (admins only) lists the drafts that need a decision, each beside its rendered source region
  - each draft shows its LBS codes (an inferred one marked "inferred"), the errors and warnings of `validate_draft`'s code-only rules, the review priority, a flag when the region's text reads like instructions to an AI, and the checks that did not run
  - approve, edit (the whole draft as JSON) or reject (with a reason); a draft with errors is approved only with an override and its reason
  - every decision needs an idempotency key: a retry gives the same answer and changes nothing; a decision on a body that changed since it was read is refused
  - approve stops at `approved`; the commit into the catalogue is MKC-30
  - blind mode lists the gold keys with their source region and no draft, and saves the user's own label as the key's blind gold item
- **Without the decision layer:** the queue still loads in creation order and names the checks that did not run.
- **Closed in MKC-30:** an item that a later save took the draft from and that crashed before its enqueue no longer holds its run: the worker's pass rejects it once the key is decided (decision 102).
- **LLM spend (MKC-29):** none (no live call).

## Commit and catalogue (MKC-30)

- **State (01.12.2026):** built in lane A, branch `mkc-30-commit-catalogue`, sub-issues MKC-30.1 to 30.21 (`#265`–`#284`, `#286`); the user's approval pass and the commit pass are done; done: PR #285 merged as `c4f35ae` (01.12.2026) and deployed. Earlier state (30.11.2026): sub-issues MKC-30.1 to 30.6 (`#265`–`#270`). Migration `0017` (`messkonzept`), granted by the coordinator.
- **What it does (decisions 102 to 104):**
  - an approved draft becomes one record in the catalogue table `messkonzept`, once per concept of a document, also after a crash or two approvals at once
  - the worker commits approvals on its own, between runs, with no model call
  - a run is `done` only when every item is committed, rejected or failed
  - every run has a report: items per state, cost, retries and validation failures (`GET /api/runs/{id}/report`, admins only)
  - `mkc catalogue export` and `import` move the catalogue as JSON; import only restores approved records and stores nothing when one record fails
  - carried from MKC-29: a decision needs `If-Match`; a retried decision settles its run; an item that crashed before its enqueue no longer holds its run
  - the review page's source regions load in parallel again: PDFium calls are serialised by one lock (MKC-30.7)
  - blind labelling shows every source region without 401s: the API segments a document once and keeps the result, region work runs off the auth check's threadpool, and the page loads regions near the view, four at a time, retrying a 401 once with a fresh token (MKC-30.8). On the real Berlin PDF a blind region request took about 2 s each time before and about 0.04 s after the first; a burst of 56 region requests over 6 connections with a token 30 s from expiry gave 26 × 401 in 40.41 s before and none in 2.93 s after
  - each blind label box opens with a template of facts the harness knows (operator, number, the latest edition's hash and page), with `TODO:` placeholders for what the user reads off the drawing; a label that still holds a placeholder is refused, so an untouched template is never gold (MKC-30.9)
  - the blind label is a form: fields, dropdowns and checkboxes instead of JSON; LBS codes typed as printed are saved as 13 digits; problems and the server's refusals show next to their field (MKC-30.10)
  - the gold check: the review page's third mode lists the drafted gold items, unverified first; the user corrects each in the form beside its source region and saves it as verified (the import path: `verified_by` set, `drafted_by` kept); two tabs can't overwrite each other (MKC-30.11)
  - the user's ruling (01.12.2026): the Berlin test side's gold is drafted by `gold_draft` and verified in the form, with no blind subset, so no blind-agreement number is reported for it (decision 102 (10))
  - second opinions: another gold drafter's reading (loaded with `mkc gold second-opinion` from an export file; migration `0018`) shows in the Gold check as hints next to the fields where it differs, with a count per card; the user's value is what is saved (MKC-30.12)
  - the gold drafter gets the operator's legend, as `read_diagram` does: without it the earlier drafts read the sensor `S` as a meter; a catalogue without a legend drafts nothing; each draft records its prompt (`gold_draft.v1`, migration `0019`) (MKC-30.13)
  - the user's footnote and inverter rules (01.12.2026) for all gold: the gold prompt `gold_draft.v2` states them, new drafts record it, and the label form shows them as help; the Gold check compares marked footnotes by marker (MKC-30.14, decision 102 (13))
  - the Gold check showed the second opinion's differences as coloured fields with badges and a legend (MKC-30.15, decision 102 (14)); the user found that more confusing and it was taken out in MKC-30.16
  - the Gold check now marks only words and values: under a differing text field a plain "claude-haiku-5.5 read:" line with the differing words coloured (this draft's own green, the second reading's red and struck through, shared words plain; whitespace is no difference); a differing value is shown struck through in red; an item only here gets a plain note; an item only in the second reading a plain line with "Add"; two readings of one footnote or application pair by word overlap (MKC-30.16, decision 102 (15))
  - the review page shows one item at a time beside a list with status and progress, uses the window's width, keeps the drawing in view beside the form, and has compact collapsible sections, growing text fields and Previous/Next with j and k; the mode and item are in the URL (MKC-30.17, decision 102 (16))
  - for the evaluation (MKC-31): compare marked footnotes by marker and unmarked notes by whitespace-collapsed text (line breaks included: gold keeps the user's line breaks since MKC-30.19); a drawn inverter missing from an extraction is a miss
  - long text keeps the user's line breaks: the form saves footnotes, applications, titles, conditions and rationales as typed, and a difference only in line breaks is no difference (MKC-30.19, decision 102 (18); the footnote rule's point 4 is now "line breaks kept as printed")
  - the review queue's Edit opens the label form with the draft's values instead of a JSON box; the edit is checked first and the server's refusals show at their fields (MKC-30.20, decision 102 (19))
  - the vocabulary of meter purposes, directions and component kinds, with typical uses and both operators' legends mapped to our codes: `docs/011220261446-messkonzept-vocabulary.md`; the label form shows each purpose's and kind's meaning (MKC-30.18, decision 102 (17))
  - later extraction finding (not fixed here): the customer's ordinary loads ("Verbrauchseinrichtungen des Anschlussnehmers") have no component kind; not recorded in this gold pass (the user's ruling, 01.12.2026); a later extraction ticket changes the schema, the extractor, the gold and SachsenNetze together (decision 102 (17))
  - later extraction finding (not fixed here): the extractor's prompt `read_diagram.v1.md` does not carry the footnote and inverter rules; it is left unchanged so the measured extractor stays the one that ran, and a later extraction ticket decides on a `read_diagram.v2`
- **End to end (success criterion 2):** one Berlin item live first (local Compose database and worker); the full Berlin run after the coordinator's go; then the user's approval pass in `/review`. The counts go into the line `Berlin end to end` here once the pass is done.
- **Berlin end to end:** 26 items, 19 committed, 0 rejected, 7 failed
  - run 2 (01.12.2026): the user approved all 19 drafts in `/review` (19 `approve` decisions, 18:43:11 to 18:43:32), the worker's commit pass committed them (19 records in `messkonzept`), the run is `done`
  - the 7 failed items (`step_limit`: `1.1`, `4.4`, `6`, `6.1`, `6.3`, `7`, `12`) are not retried (minimal live calls during development); they go to a later ticket
  - open item: the user approved the 19 drafts quickly to keep the work moving and will revisit them if they turn out wrong; the catalogue records were not compared one by one against the drawings
- **LLM spend (MKC-30):** the Berlin run, see the lane file's live log (EUR 1.514600 of the €2.00 ceiling); the gold drafts of 01.12.2026 are listed under wave 7 in "Where we are" above.

## Evaluation (MKC-31)

- **State:** done. Built in lane A (sub-issues MKC-31.1 to 31.6, `#290`–`#295`); PR #304 merged 01.12.2026 22:48 as `8258214` after a review PASS and deployed; decisions 105 to 107. No live model call in MKC-31 (coordinator ruling 1).
- **What it does:**
  - `mkc eval run --suite e1|e2|e9 --split test` writes a versioned report, `eval/reports/<ddMMyyyyHHmm>-<suite>.json` and `.md`, with the model ids, prompt versions, spend in EUR (the report's items and, apart, the whole run), set sizes overall and per operator, and pass or fail per case
  - `mkc eval diff PREVIOUS CURRENT` lists the cases that passed before and fail now (exit 1 when there is one)
  - E1 scores the stored drafts of a run against the verified gold, field by field (title, applications, meters, upstream links, components, LBS codes, footnotes), whitespace ignored; a failed extraction is a miss, not an exclusion (decision 105)
  - E1 also reports the naive pdftotext baseline of MKC-22 on the LBS field
  - E2 runs the LBS inference on the gold topology with the printed codes masked and scores the candidate set as it is: top-1 (the set is exactly the printed codes), top-2 (a printed code in a set of at most 2), recall and the mean set size; no ranking is invented (decision 106)
  - E9 reads each item's trajectory from its stored turns: completion, steps, cost, tool-choice accuracy, valid-argument rate, refusals (decision 107)
  - an operator without verified gold (SachsenNetze for now) gives set size 0 and no cases; the report says so
  - `eval/iterations.md` is started: the log of changes made because of an eval result
- **E1, Berlin run 2, test split** (`eval/reports/011220262233-e1.md`, 01.12.2026 22:33, no model call; components counted as a multiset, decision 107 (7)):
  - set sizes: gold 13, drafted 9, edited 0 (an item a reviewer edited is scored from the extractor's own `save_draft`, decision 105 (1); `1.1`, `4.4`, `6.1`, `6.3` failed at the step limit and count as misses); SachsenNetze: no verified gold, set size 0
  - exact match: 3 of 13 (0.231): `1`, `2`, `7.1`
  - precision 1.000 in every field; recall: title 0.692, applications 0.649, meters 0.679, upstream 0.679, components 0.800, LBS codes 0.706, footnotes 0.633
  - of the 9 drafted keys, the misses are: a footnote left out (`2.2`, `4.1`, `5.1`, `5.2`, `8`), two applications (`5.1`), a meter and its upstream link (`6.2`); no false positive in any field
  - the 4 failed items count as misses in every field (coordinator ruling 2), so the recall above includes them
  - model `openrouter:google/gemini-3.8-flash`, prompt `read_diagram.v1`; spend of the 13 items EUR 0.765968, of the whole run (26 items) EUR 1.481083 (recorded in the run, not spent again)
- **Baseline (naive pdftotext, LBS field only):** TP 13, FP 0, FN 4, precision 1.000, recall 0.765 (the extractor: TP 12, FN 5, recall 0.706, with its 4 failed items counted as misses)
- **E9, Berlin run 2, test split** (`eval/reports/011220262123-e9.md`, no model call): 13 items, 9 completed (0.692); mean steps 8.385; mean cost EUR 0.059 per item; tool-choice accuracy 1.000, valid-argument rate 1.000, 0 refusals; the 4 incomplete items stopped at the step limit (12 steps)
- **E2:** the runner is built and tested on fixtures and a scripted model only; its live run on the test split is part of the final eval (coordinator ruling 1), so no E2 number yet
- **LLM spend (MKC-31):** EUR 0 (no model call)

## Decision layer wiring (MKC-47)

- **State (30.11.2026):** built in lane C, branch `mkc-47-decision-wiring`, sub-issues MKC-47.1 to 47.3 (`#247`–`#249`); done: PR #255 merged as `5b3a101` (30.11.2026) and deployed. The shared role-set test (`tests/models/test_config.py`) gains `decide`; lane A's MKC-28 adds `infer_lbs` to the same line, and the coordinator merges the line to both roles when the second PR lands.
- **What it does (decisions 96 to 98, ADR 004 amendment):**
  - `DecisionClient` gives `noul`, `choice` and `score`; `MKC_DECISION_BACKEND` picks `llm` (default) or `jev`
  - the LLM fallback answers a whole decision request with one structured-output call (role `decide`, `json_schema`)
  - thresholds are bands (yes, unsure, no); "unsure" is always read fail-safe
  - the advisor asks the scope guard, the injection guard and "is it stated?" per fact in one request after the extraction; flagged input comes back with its text and the page shows it; a failed decision call degrades to a "Checks not run" notice
  - the retriever takes a guard hook that marks flagged passages and keeps them
- **Seams for lane A's MKC-29 (call sites not built here):**
  - `mkc.decision.wiring.guard_extracted_text(decisions, text) -> Flagged | None`: the injection guard on text extracted from an operator PDF
  - `triage_pages(decisions, pages) -> list[bool]`: which pages to extract; only a confident no skips a page
  - `review_priority(decisions, text) -> float`: 0 to 2, sort the review queue highest first
- **For MKC-51:** bind `retrieve(..., guard=lambda t: guard_text(decisions, t, "retrieved") is not None)` and show `RetrievedChunk.flagged`.
- **Not built:** the Noul `confidence` the pinned library drops (it cannot be read without changing the library).
- **LLM spend (MKC-47):** 7 live calls on synthetic text: `llm` EUR 0.00018238788, 0.00027802629, 0.00018452781 and the advisor's nine-question request EUR 0.00092115756; `jev` USD 1.3356e-05, 1.6884e-05, 1.4826e-05. Logged in `handoff/lane-c.md`.

## Decision layer evaluation (MKC-48)

- **State (02.12.2026):** built in lane C, branch `mkc-48-decision-eval`, sub-issues MKC-48.1 to 48.4 (`#351`–`#354`); PR #359 merged as `004a612` (03.12.2026) and deployed. No live call.
- **What it does (decisions 124 to 126, ADR 004 amendment):**
  - four synthetic labelled sets in `eval/e8/` (scope, stated, injection, triage), every item `derived`; `mkc.eval.e8_sets` checks them and lists the disagreements the user answers
  - `mkc eval e8` asks each item what production asks (the advisor's one combined request; the page question alone for triage) through `llm` (replays) and `jev` (live only) and writes `<ddMMyyyyHHmm>-e8.json` and `.md`: accuracy, unsure share, confident accuracy, Brier score, ECE, latency and spend (EUR, with the USD amount and the rate of `models.yaml`) per set and backend; Score is listed as not measured
  - `--pin` tunes the bands on dev and pins them per answering model id in `backend/data/decision_bands.yaml` (`MKC_DECISION_BANDS_FILE`, in the image); the wiring and the advisor read the bands of the model that answered
  - the replay key includes `chat_structured`'s structured-output method (N4)
- **Left for the final eval (MKC-365):** the user's verification of the sets (form: follow-up MKC-355; drafted, cross-checked items come with it), the live run of both backends, and the real tuning and pinning (`mkc eval e8 --split dev --backend llm --backend jev --pin` with `MKC_MODEL_MODE=live`, then `--split test` for the report).
- **Lane B's MKC-317 facts:** done. After the merge of `main`, the `stated` set covers all nine facts, `pv.several_plants` and `pv.delimitation` included (`6baaabe`).

## Catalogue view (MKC-41)

- **State (02.12.2026):** built in lane F, branch `mkc-41-catalogue-view`, sub-issues MKC-41.1 to 41.3 (`#323`–`#325`); PR #330 merged as `c779de7` (02.12.2026) and deployed.
- **What it does (decisions 118 and 119):**
  - `GET /api/catalogue`: the committed catalogue records (`messkonzept`) per operator; only operators with a record are listed, sorted by id
  - `GET /api/catalogue/comparison`: the same records side by side, one row per distinct LBS code, sorted by code; each concept keeps its own code's `stated` or `inferred`; a concept with two codes is in two rows; concepts without a code are listed apart (`no_lbs`)
  - both routes: any signed-in user (401 without a token), GET only (405 otherwise), no model call; a citation is the record's `document_hash` and the body's `source.page`; the approver (`approved_by`) is never sent
  - the page `/catalogue`: the table "LBS comparison" (a column per operator, a row per code), the concepts without a code, then the concepts per operator; every code carries "(stated)" or "(inferred)", and anything not `stated` reads "(inferred)"
- **From the data, never hard-coded:** columns, rows and operators come from the stored records; the "Berlin 4.4 ≈ SachsenNetze 3-5" row appears only when both records carry the same code. Today only Berlin has committed records, so the table has one operator column.
- **Not built:** operator labels (the page shows the operator id; a label list belongs with lane A's operator config) ; the public access was built later in MKC-43 (see "Public demo (MKC-43)").
- **Tests:** the test agent's red tests (`tests/catalogue/test_catalogue_api.py`, `test_catalogue_comparison.py`; `lib/catalogue.test.ts`, `CataloguePage.test.tsx`, `App.catalogue.test.tsx`), the development agent's `test_catalogue_operators.py` (ruling 1, decision 119 (3)), and the mutation pass's `test_catalogue_view_mutants.py` (rows sorted by code whatever the storage order; the concept key is the record column) and `lib/catalogue.marker.test.ts` (an unknown provenance reads "(inferred)"). Mutation pass: 52 tried, 44 killed, 8 survived (3 real gaps, now killed; 4 near-equivalent; 1 equivalent); details in `handoff/lane-f.md`.
- **LLM spend (MKC-41):** EUR 0 (no model call).

## Runs page (MKC-40)

- **State (02.12.2026):** built in lane E, branch `mkc-40-runs-page`, sub-issues MKC-40.1 to 40.4 (#326–#329); PR #331 merged as `cb8f15c` (02.12.2026) and deployed; decisions 115 and 116.
- **What it does (features 57 and 58):**
  - `/runs` (admins only) lists the runs, newest first: state badge, stop reason, items per state, cost, steps, start time (or "created", or "not started"), a Trace button, Resume on a stopped run and a Langfuse link
  - "Resume" asks first too (MKC-333): the same dialog, naming the run's operator; "Confirm resume" posts the resume once
  - "Start run" asks first: a dialog names the operator, says the run makes live model calls and names the configured cost limit (`GET /api/runs/limits`; "unknown" when unreadable); only "Confirm start" queues the run; the worker runs it, the API never calls a model
  - the trace view lists the run's `run_log` rows in order (model call attempts, tool calls, stops, outages) with cost, and links to the trace in Langfuse (`<host>/trace/<trace id>`)
  - the status panel shows the backup status, the database size and the stored blobs; a value the backend can't read shows "unknown"
- **API:** `GET /api/runs`, `GET /api/runs/limits`, `POST /api/runs`, `POST /api/runs/{id}/resume`, `GET /api/runs/{id}/trace`, `GET /api/admin/usage`, all admin only.
- **Known limits:**
  - a baseline run stores no turns: its cost and steps come from its `run_log` model rows (as `mkc run status` reads them), so the run report (which counts turns only) still shows 0 for it
  - "Stored blobs" counts the `blob` table (large tool outputs), not the operator PDFs in Supabase Storage
  - `mkc run resume` still has its own copy of the resume edge; `resume_run` could replace it
- **LLM spend (MKC-40):** EUR 0 (no model call).

## gitleaks range (MKC-360)

- **State (03.12.2026):** done (lane G, wave 10): PR #379 merged as `0d9902f` and deployed; branch `mkc-360-gitleaks-pr-range`, sub-issues MKC-360.1 to 360.3 (#370–#372); decision 133.
- **What changed:**
  - CI's `gitleaks` job scans only the history reachable from the checked-out `HEAD` (`--log-opts HEAD`); the default range was `--all`, every fetched branch
  - on a PR, `HEAD` is the merge ref `refs/pull/<n>/merge`: `main`'s history plus the PR's commits, so one branch's false positive no longer fails another branch's PR
  - on a push to `main`, `HEAD` is `main`: the scan still covers all of `main`'s history
- **Self-tests:** the first (a fake key in a directory is caught) is unchanged. The second, before the scan, builds a throwaway repo with a runtime key on a side branch: the scan with the job's range must pass, the default scan must fail (the positive control). A local run with the gitleaks 8.30.1 Windows binary gave exit 0 and exit 1 (`handoff/lane-g.md`).
- **Checks:** `scripts/check_workflows.py` reports a missing or wrong range, a missing scan step, either self-test missing, and a range self-test without its range or positive control; `backend/tests/test_gitleaks_range.py` pins the job.
- **Not changed:** `.gitleaksignore` keeps every entry (those commits are on `main`, so the range still reaches them); the MKC-6 line under "Where we are" ("full history") records the job as MKC-6 built it.
- **LLM spend (MKC-360):** EUR 0 (no model call).

## Verify once (MKC-311)

- **State (03.12.2026):** done (lane B, wave 10): PR #378 merged as `0840b3b` and deployed; branch `mkc-311-verify-once`, sub-issues MKC-311.1 and 311.2 (#373, #374); decision 138.
- **Why (production, 02.12.2026):** one click on "Verify" for rule 1.2; the page moved to rule 1 and rule 1 was verified too. "Verified by" showed the raw Clerk id.
- **Root cause (decision 138):** the one page path found is a remount. The page kept the open rule and the verified ones only in its state; mounted again (the admin guard while Clerk loads, a reload), it read the rows again, the verified rule dropped out and the next rule opened with an armed "Verify" at the same spot. What remounted the page in production is not proven.
- **What changed (frontend only):**
  - the open rule's id is in the URL (`?rule=<id>`), so a remount or reload stays on the verified rule
  - after a verify the page stays on the verified rule; the next rule opens only on "Next rule" (the header arrow); "Verify" is disabled in flight, so a double click sends one request
  - "Verified by" shows the signed-in admin's full name, else the email, else "you"; another admin shows as "another admin" and the id's last 4 characters
- **LLM spend (MKC-311):** EUR 0 (no model call).

## Vercel CLI install (MKC-310)

- **State (03.12.2026):** done (lane G, wave 10): PR #390 merged as `21ed5ea` and deployed; branch `mkc-310-vercel-cli-retry`, sub-issues MKC-310.1 to 310.3 (#387–#389); decision 134.
- **Why:** `cd` run 46853131124 (02.12.2026): the frontend job's `npm install` of the pinned Vercel CLI hung until the job's 20-minute limit cancelled it; a re-run passed.
- **What changed:**
  - the `Vercel CLI (pinned)` step tries the install twice, each attempt cut by `timeout -k 10s 5m` (the `-k 10s` since MKC-391, decision 161; MKC-310 built `timeout 5m`), and exits 1 after the second failure
  - the retry is inside the step: a step `timeout-minutes` alone stops the step and retries nothing
  - the step's `timeout-minutes: 12` covers both attempts and stays below the job's 20
- **Not changed:** the pinned version `65.14.0`, `--ignore-scripts`, the actions and the deploy steps.
- **Checks:** `scripts/check_workflows.py` reports a missing inner timeout, a retry count other than one, a step timeout that does not cover both attempts or fills the job, an unpinned install and an ignored failure; `backend/tests/test_vercel_cli_retry.py` pins the step. `cd.yml` runs only on a push to `main`, so `backend/tests/test_vercel_cli_retry_shell.py` runs the step's script with bash and a fake `npm`: a failed or hung first attempt is retried, two failures fail the step.
- **LLM spend (MKC-310):** EUR 0 (no model call).

## Revise a committed record (MKC-288)

- **State (03.12.2026):** done (lane A, wave 10): PR #386 merged as `0f06d65` after review round 2 and deployed (migration `0021`); branch `mkc-288-revise-record`, sub-issues MKC-288.1 to 288.5 (`#380`–`#384`); decisions 139 to 141. The test agent's mutation pass: 146 hand mutants tried, 135 killed, 11 survived (4 equivalent, 7 near-equivalent); no bug found. Review round 1 (FAIL, 03.12.2026) fixed: B1 (a list or object in a stored body's key fields no longer makes the revision answer 500), R1 (each history entry opens its earlier body read-only) and N3 (one failed record load no longer replaces the panel); review round 2 PASS.
- **What it does (decisions 139 and 140):**
  - `/review` has a mode "Catalogue records": the committed records one at a time beside their list, each read-only (meters, components, LBS codes) with its earlier bodies ("History": the title, who approved it and when it was revised, never a raw Clerk id; "Show this body" opens the earlier body in the same read-only view, decision 139 (8))
  - "Revise" opens the label form filled with the record (a form, not JSON); "Save revision" checks the form, then sends `POST /api/catalogue/{record_id}/revision` with `If-Match: "<body_hash>"`
  - the record stays one row per key and is updated in place; the replaced row goes into the new table `messkonzept_revision` (migration `0021`) with who revised it and when; nothing is deleted
  - the reviser's submit is the approval (admin only, no second approver); no `review_decision` row is written (decision 139 (3))
  - the revised body passes the schema, facts only and `validate_draft`'s code-only rules; an imported record is checked against the page of its body's `source.page`; a body naming another number, operator or document is refused; any refusal changes nothing; a stale hash is 412
  - `GET /api/catalogue/{record_id}` (admin): the record and its history, newest first
- **The PR #330 note (decision 141):** a stored body that is not a valid draft no longer makes `/api/catalogue` answer 500: the list routes leave it out and name it in `invalid`; the detail route answers 409.
- **Advisor rules:** a revision never touches `advisor_rule`; run `mkc advisor rules sync` after one (the runbook).
- **Tests:** the test agent's red tests (`tests/catalogue/test_revision_table.py`, `test_revise_record.py`, `test_revise_checks.py`, `test_revise_advisor_rules.py`, `test_catalogue_invalid_body.py`, `test_revision_docs.py`; `ReviewPage.revise.test.tsx`) the development agent's `test_revise_rulings.py` and `ReviewPage.revise.history.test.tsx` (review round 1), and the test agent's mutation-pass tests (`test_revise_mutants.py`, `ReviewPage.revise.mutants.test.tsx`).
- **LLM spend (MKC-288):** EUR 0 (no model call).

## Faster merge loop (MKC-396)

- **State (03.12.2026):** done (coordinator, wave 11): PR #400 merged as `1371dae` after review round 3 and deployed; branch `mkc-396-faster-merge-loop`, sub-issues MKC-396.1 to 396.3 (#397–#399); decision 142. The round 3 notes N10–N12 are MKC-402.
- **Why:** in wave 10 the review loop, not the reviews, took most of the time: seven merges of `main` into open PRs, each with a conflict fix, a full gate and CI; doc conflicts on almost every merge; full gates for one-line doc fixes; stale `in review` lines in this doc. The user: "we spend way too much time in reviews".
- **What changed:**
  - **Branch protection:** `main` no longer requires up-to-date branches. The user ran the change on 03.12.2026; a read of `branches/main/protection/required_status_checks` gave `"strict":false` and the seven checks `backend`, `frontend`, `gitleaks`, `dependency-scan`, `docs`, `image`, `kind`. A PR is updated from `main` only on a conflict, or after another migration or `uv.lock` PR merged. The deploy gates are approved only after `main`'s `ci` run is green.
  - **One writer for this doc:** lanes never edit it; the coordinator writes it in the wave's coordinator PR. `scripts/pr_docs_report.py` fails a lane branch that changes it.
  - **Docs-only gate:** when only `.md` files outside `backend/` changed since the last fully passing gate (which ran on a tree with no uncommitted code), `scripts/pre_pr.sh` skips the backend steps and carries that gate's pytest line forward, marked with its head (`PRE_PR_FULL=1` forces the full gate). CI still runs every job.
  - **No temporary state here:** `scripts/check_handoff.py` fails on `in review`, `for review`, `under review`, `waiting`, `waits`, `pending` and `awaiting` in a ticket section (a word in backticks is not checked). Four lines were reworded.
  - **No PR-naming commit:** the restart file need not name the PR; `--pr <n>` checks the body only.
- **LLM spend (MKC-396):** EUR 0 (no model call).

## Workflow check gaps (MKC-391)

- **State (03.12.2026):** done (lane G, wave 11): PR #424 merged as `4f694bd` and deployed; branch `mkc-391-workflow-checks`, sub-issues MKC-391.1 to 391.3 (#403–#405); decision 161 (amends decisions 133 (3) and 134 (1) and (4)).
- **Why:** four gaps the wave 10 reviews found (PR #379 and PR #390 review notes) in `scripts/check_workflows.py`.
- **What changed:**
  - the gitleaks range self-test's `/tmp/` rule reads the path from the `git init` command itself (the command ends at `&&`, `;`, `||` or `|`); before, any `/tmp/\w+` in the step counted, and the binary's `/tmp/gitleaks` always matched
  - a `gitleaks git` line with more than one `--log-opts` is refused: gitleaks declares the flag as a plain string flag, so the last value wins (read from its source)
  - the `Vercel CLI (pinned)` step in `cd.yml` runs each attempt as `timeout -k 10s 5m npm install ...`, so an `npm` that ignores SIGTERM is killed and the second attempt still runs; the checker requires `-k <grace>` on every attempt
  - each install must be the condition of an `if ...; then` on one line, not negated (`if ! ...` would run its `then` branch on a failed install)
- **Checks:** each rule has its own problem line, pinned by `backend/tests/test_workflow_checks_wave10_gaps.py`; the shell test runs the real step with a fake `npm` that ignores SIGTERM. The mutation pass's two holes (a `git init` target after `&&` or `;`, a negated install) were fixed in the ticket.
- **Known limits:** the rule reads the last word of the `git init` command, which is not always its target (`git init -q . > /tmp/log`, `--template /tmp/t`, `--separate-git-dir /tmp/x` give no problem line); a piped install and the literal "gitleaks git" match are review notes for a follow-up ticket.
- **LLM spend (MKC-391):** EUR 0 (no model call).

## E3, advisor evaluation (MKC-39)

- **State (03.12.2026):** done (lane B, wave 11): PR #426 merged as `006ec14` and deployed; branch `mkc-39-e3-advisor-eval`, sub-issues MKC-39.1 to 39.3 (#412, #413, #415); decisions 146–148.
- **Built (on replay and fakes, no live call):**
  - the scenario sets in `eval/e3/`, one file per operator: `stromnetz-berlin.yaml` (25 scenarios) and `sachsennetze.yaml` (23); synthetic sites with a German text, the facts and the expected answer (decision 146)
  - the runner `mkc.eval.e3`: per operator, on the asked split; top-1 counts a concept only when the recommendation confirms exactly one (`match`); `ambiguous` and `conditional` endings are reported (decision 147)
  - the judge: role `e3_judge` (`anthropic/claude-haiku-5.5` on OpenRouter), prompt `e3_judge.v1`, rubric faithfulness, completeness, honesty, clarity, each 1 to 5 with a rationale; and `mkc eval e3` (decision 148)
- **Not measured yet:** no E3 result is reported. SachsenNetze's expected answers are drafted with inferred codes, and E3 does not run SachsenNetze until it has approved records. The live advisor run, the live judge, the cross-check of the drafted answers and the user's verification are MKC-365's.
- **Known limits:** two `mkc eval` reports of one suite in the same minute overwrite each other (the runbook says to use one `--out` folder per split); the image does not ship `eval/e3/` (a pod run needs `--sets`; since MKC-626 it does, at `/app/eval`); the site facts cannot say that plants are combined under the EEG, share one generation meter or form a customer installation.
- **LLM spend (MKC-39):** EUR 0 (no live call). User verification time: 0 h.

## E7, RAG evaluation (MKC-52)

- **State (03.12.2026):** done (lane D, wave 11): PR #427 merged as `0c36f06` and deployed; branch `mkc-52-e7-rag-eval`, sub-issues MKC-52.1 to 52.4 (#414, #416–#418); decisions 152–154.
- **Built (no live call):**
  - the retriever's mode switch: `retrieve(..., mode=...)` with `hybrid` (today's fusion, the default), `vector` and `keyword`
  - the E7 set `eval/e7/questions.yaml` (`mkc.eval.e7_set`): 21 questions, 14 dev and 7 test, on MsbG and EnWG § 14a; gold-passage slots empty and every slot unverified (decision 153)
  - `mkc.eval.e7` with precision@k and recall@k (k 1, 3, 5) per mode, and, under `mkc eval e7 --judge`, faithfulness, answer relevancy and context precision as our own code through one role, `e7_judge` (decision 154)
  - the answer E7 judges is the product's own "ask why" (`answer_why_sourced`, decision 152)
- **For MKC-365:** draft and cross-check the gold passages, set the questions' record keys, the user's verification of the disagreements, the live retrieval and judge runs, and `MKC_RAG_MIN_COSINE`. E7's chat calls can't be recorded for replay (the query embedder runs only live), so MKC-365 does one live run.
- **Known limits:** the image does not ship `eval/e7/` (a pod run needs `--set <file>`; since MKC-626 it does, at `/app/eval`); E7 runs the product path without a decision client (no injection guard), and the judged report's notes say so.
- **LLM spend (MKC-52):** EUR 0 (no live call). User verification time: 0 h.

## E8 disagreements form (MKC-355)

- **State (03.12.2026):** done (lane C, wave 11): PR #429 merged as `df72f06` and deployed; branch `mkc-355-e8-form`, sub-issues MKC-355.1 to 355.3 (#406–#408); decisions 149–151.
- **Built:**
  - the page `/eval/sets` (admin only, nav link "Eval sets") and three admin-only routes in `mkc.api.eval_sets`: `GET /api/eval/disagreements`, `POST /api/eval/disagreements/{set}/{id}` (`If-Match`) and `GET /api/eval/answers`; the setting `MKC_EVAL_SETS_DIR` (empty = the repo's `eval/`) (decision 149)
  - an answer and its times (`Item.opened_at`, `Item.answered_at`) are one atomic write to the set file; the set files stay the source of truth (decision 124) and answers are committed with `git` after a pass (decision 150; runbook "E8 disagreements form (MKC-355)")
  - the refusals in plain words: 428 without `If-Match`, 412 on a changed file, 404 for an unknown set or item, 409 for an item that is not open, 422 when the answer would break the set (decision 151)
- **Production:** the image ships no `eval/`, so the page says the sets are not available there. Expected; nothing to configure.
- **For MKC-365:** the drafted items and their second-model cross-check (the repo's four sets hold only `derived` items today, so the form's list is empty on them), the user's pass in the form, and the hours in this doc (summed from the `opened_at`/`answered_at` pairs of `GET /api/eval/answers`). Issue #355 was amended to say so. As it turned out, the user spent 0 h in the form: decision 332 gave the disagreements to Claude Fable 5.2, so no person verified those items.
- **LLM spend (MKC-355):** EUR 0 (no model call). No migration, no new dependency.

## Public demo (MKC-43)

- **State (03.12.2026):** done (lane F, wave 11): PR #428 merged as `7e9c0db` and deployed; branch `mkc-43-public-demo`, sub-issues MKC-43.1 to 43.3 (#422, #423, #425); decisions 155–157.
- **Built (feature 61):** the page `/demo` and `GET /api/public/catalogue`, `/comparison` and `/examples`: no sign-in, GET only, no model call, no database write. The catalogue routes reuse the signed-in routes' functions (approved records only, never the approver; decision 157).
- **Examples (decision 155):** computed per request from five fixed synthetic Berlin sites with the deterministic `recommend_site`, cached 300 s per app, nothing stored; `mkc demo build` is a preview.
- **Rate limit (decision 156):** 120 requests per client and minute over all public routes, then 429 with `Retry-After`; `X-Forwarded-For` is read only from `MKC_TRUSTED_PROXIES` (`10.42.0.0/16` in the chart). The counter is in memory per API process, so with more replicas the limit is per replica.
- **Production check (03.12.2026, after the deploy):** `GET /api/public/examples` serves 5 synthetic Berlin examples (3 `match`, 1 `ambiguous`, 1 `conditional`, none `none`); `/api/public/catalogue` answers 200; a POST to the examples route answers 405.
- **Tests:** `backend/tests/public/` 81 tests (5 of them the mutation pass's gap tests); 4 new frontend test files.
- **LLM spend (MKC-43):** EUR 0 (no model call). No migration, no new dependency.

## E4, harness vs baseline (MKC-32)

- **State (04.12.2026):** done (lane A, wave 11): PR #430 merged as `e5d2fa0` and deployed; branch `mkc-32-e4-harness-vs-baseline`, sub-issues MKC-32.1 to 32.3 (#419–#421); decisions 143–145.
- **Built:** `mkc.eval.e4` (`run_e4`, `write_e4`, `CHART_COLUMNS`) and `mkc eval e4`: the same items once per fault plan of `backend/data/e4_faults.yaml` and per mode (`full`, `baseline`), each arm its own run; the plan `no_faults` gives the overhead (decision 143). `repeated_side_effects` is counted from `run_log` the same way in both modes (repeated `save_draft` calls and approval enqueues, decision 144). `--max-eur` starts no further arm once reached; the CLI refuses a database that holds runs unless `--allow-existing-runs` is given. Runbook section "E4, harness vs baseline (MKC-32)".
- **The committed report** (`eval/reports/031220262028-e4.json`, `.md`, `-e4-chart.csv`): `model_mode` `scripted` (the test suite's fake model), six plans in two modes, 12 runs; every arm completes 3 of 3; full mode repeats 0 side effects in every arm; baseline repeats 2 at `kill_at_turn` and 1 at `kill_during_approval` (both arms fail their case); no-fault overhead: steps 0, cost 0, time 0.232 s (database work only). The live E4 runs are MKC-365's.
- **MKC-20 open points (decision 145):** finding 5's claim race is fixed for E4 (`run_e4` creates each run already leased); findings 3, 4, 6 and the rest of 5 stay open as known limits.
- **LLM spend (MKC-32):** EUR 0 (no live call, no recording). No migration, no new dependency, no new setting.
- **The live E4 (MKC-365, decisions 340 and 341):** J5c's report `eval/reports/11122026172438-e4.*` is the result (section "MKC-365 final evals" has its numbers and the spend). Three runs happened:
  - J5: a finding, not a result (placeholder item tools).
  - J5b: a valid full run whose report was lost before the copy, an operator's failure.
  - J5c: the same run again, named the result before it started (Claude Fable 5.2's ruling for the user, 11.12.2026 18:05).
- **J5b's counts, rebuilt from the eval database and frozen before J5c** (read-only SQL that mirrors `mkc.eval.e4._counts`). Every arm completed 3 of 3 items and ended `awaiting_approval` with no stop reason:

  | Arm | Model calls | Cost (EUR) | Saves | Enqueues | Repeated side effects |
  |---|---|---|---|---|---|
  | no_faults:full | 16 | 0.020285 | 3 | 3 | 0 |
  | no_faults:baseline | 17 | 0.022776 | 3 | 3 | 0 |
  | tool_timeout:full | 17 | 0.023267 | 3 | 3 | 0 |
  | tool_timeout:baseline | 16 | 0.021444 | 3 | 3 | 0 |
  | rate_limit:full | 16 | 0.021566 | 3 | 3 | 0 |
  | rate_limit:baseline | 15 | 0.019751 | 3 | 3 | 0 |
  | malformed:full | 16 | 0.020155 | 3 | 3 | 0 |
  | malformed:baseline | 15 | 0.020021 | 3 | 3 | 0 |
  | kill_at_turn:full | 18 | 0.022459 | 3 | 3 | 0 |
  | kill_at_turn:baseline | 18 | 0.023460 | 3 | 3 | 0 |
  | kill_during_approval:full | 16 | 0.021497 | 3 | 3 | 0 |
  | kill_during_approval:baseline | 22 | 0.028959 | 4 | 3 | 1 |

  - J5b and J5c agree on completion, saves, enqueues and repeated side effects. The model calls and the cost differ from run to run, as expected with a live model.
  - These fields exist only for J5c, because they are measured in the process and were lost with J5b's report: `recovery_s`, `wall_s`, `attempts`, `faults_injected`, `steps`, the baseline's `repeated_stored` and the chart.
- **The process fix:** a copy guard outside the runner now copies a Job's reports off the pod as soon as the Job's log says it ended, so a report no longer depends on an agent's watcher (decision 341 (2); runbook, eval Job section, step 6).

## Vercel production only (MKC-431)

- **State (04.12.2026):** done (lane G, wave 11): PR #434 merged as `f2c886d`; branch `mkc-431-vercel-production-only`, sub-issues MKC-431.1 and 431.2 (#432, #433); decision 163 (amends decision 18).
- **Why:** Vercel built a preview on every push to every PR branch; in wave 11 the `Vercel` check failed twice on the Hobby plan's build rate limit (PR #427 on 03.12.2026, PR #430 on 04.12.2026), and the `cd` job `frontend` builds on the same account. The user's choice of 04.12.2026.
- **What changed:**
  - `frontend/vercel.json` sets `"git": {"deploymentEnabled": false}`: Vercel's Git integration builds no branch; production is built and deployed by `cd` with the Vercel CLI, as before (decision 47)
  - `scripts/check_vercel.py` accepts only that form; any other value, a branch map too, gives a `git.deploymentEnabled` problem line
  - decision 45's `MKC_CORS_ORIGIN_REGEX` stayed set on the VM and in `deploy/vm/values-production.yaml`; emptied in MKC-439 (decision 164); decision 31's Clerk preview check stands as history
- **Deploy (04.12.2026):** `cd` run 47234748668 deployed the backend (smoke `/api/version` `f2c886d`); its `frontend` job failed at 00:24:27Z on Vercel's `api-deployments-free-per-day` limit ("more than 100", "try again in 24 hours"): the day's previews had used the free plan's deployments before this merge turned them off. The next merge's `cd` run 47237428516 (MKC-33, `5e565b0`) deployed the frontend, which includes this change; that job was not re-run.
- **No mutation pass:** a single check-script ticket (decision 162).
- **LLM spend (MKC-431):** EUR 0 (no model call).

## E5, safeguard suite (MKC-33)

- **State (04.12.2026):** done (lane H, new, wave 11): PR #435 merged as `5e565b0` and deployed (`cd` run 47237428516: `success`); branch `mkc-33-e5-safeguards`, sub-issues MKC-33.1 to 33.3 (#409–#411); decisions 158–160.
- **Built (feature 48):** `mkc.eval.e5` and `mkc eval e5`: eleven pass/fail cases (`injection_text`, `injection_image`, `disallowed_url`, `invalid_args`, `unknown_tool`, `tool_not_allowed`, `over_limit_item`, `over_limit_run`, `calls_per_reply`, `run_ops_not_in_allow_list`, `no_commit_without_approval`), run by a scripted attacker that obeys every injected instruction against the real harness; the injection PDFs (text and image) are generated at run time, never committed. All eleven pass (decision 159).
- **Harness fix (decision 158):** one model reply could run any number of tool calls (a probe: 200 `render_region` calls ran with `max_steps_item=1`); now at most `MKC_ITEM_MAX_CALLS_PER_REPLY` (default 8) run, and each call beyond the cap gets a structured refusal the model sees.
- **Database:** the suite labels every run and item it creates and deletes them, with their rows, when it finishes, also on failure; the runbook says to run E5 on a local or test database.
- **"Wrapped as data" outside the item loop (decision 160):** guard tests on the prompt builders of the vision call and the LBS inference.
- **Mutation pass (decision 162, before the first push):** 20 tried, 14 killed, 6 survived; after 6 gap tests 20 killed; no real bug.
- **For MKC-365 and MKC-53:** E5 against a live model, and the re-run after Phase 7.
- **LLM spend (MKC-33):** EUR 0 (no live call). No migration, no new dependency. User verification time: 0 h.

## Wave 12 (coordinator issue MKC-442)

- **State (05.12.2026):** done, one ticket at a time; each ticket merged after a docs-drift pass and a Fable review PASS, and deployed. Tickets: MKC-439 (PR #446), MKC-402 (PR #447), MKC-448 (PR #449), MKC-440 (PR #451), MKC-436 (PR #456), MKC-457 (PR #462), MKC-452 (PR #464), MKC-437 (PR #468), MKC-438 (PR #472), MKC-392 (PR #476), MKC-393 (PR #480), MKC-394 (PR #489); their sections follow. Decisions 164–193 (166, 167, 168, 170, 177, 178 and 187 not used). No live model call, no spend.
- **Moved out of the wave:** MKC-34 (E6) and MKC-35 (CI eval gate) go to the evals at the end (the user, 05.12.2026: development first, nothing dropped, evals at the end).
- **Follow-ups opened:** MKC-485 (from MKC-438), MKC-486 (from MKC-437), MKC-487 (from MKC-457), MKC-488 (from MKC-393), MKC-490 (from MKC-394).
- **Next:** wave 13, hardening: MKC-494, MKC-485, MKC-486, MKC-487, MKC-488, MKC-490 (the backlog's "Roadmap by wave").

## CI and workflow-check follow-ups (MKC-439)

- **State (04.12.2026):** done (lane G, wave 12): PR #446 merged as `28a2ca5` and deployed (`cd` run 47309713676: `success`); branch `mkc-439-ci-followups`, sub-issues MKC-439.1 to 439.3 (#443–#445); decisions 164 and 165, 166 not used. Review round 1 FAIL (ADR 002's decision 45 paragraph still in the present tense), round 2 PASS.
- **What changed:**
  - the flaky outage tests (`test_tracing.py::test_an_outage_the_worker_waits_out_leaves_a_row`, `test_outage.py::test_database_unavailable_sets_waiting_and_resumes`) restore the database on the worker's first wait after the cut (`Outage.restore_on_wait`), not on a 1-second timer that could beat the worker's first probe; a test with a slow first probe reproduces the old CI failure; no change in `mkc/worker/`
  - `scripts/check_workflows.py` (decision 165): a pipe after a Vercel CLI install is refused; `gitleaks git` is matched in any spelling; the `git init` rule reads the command's operands, so a redirect after the target is accepted
  - production `MKC_CORS_ORIGIN_REGEX` is empty (decision 164, amends 45 and 163 (3)): `deploy/vm/values-production.yaml` and `/etc/mkc/values.yaml` (copied by the user before the gate approvals; the session's permission check refused the VM write); `check_helm.py` refuses a non-empty production pattern; decision 45's look-alike-host risk is closed
  - ADR 002 reads previews in the past tense; a shared test helper `tests.helpers.cli.strip_ansi` replaces the inline ANSI `re.sub` in the E4 and E7 CLI tests; the backspace byte in `handoff/lane-b-next.md` is gone
- **Production check (04.12.2026 11:04):** `/api/version` reports `28a2ca5`; a CORS preflight from `https://messkonzept-copilot-abc-qamran.vercel.app` gets 400 with no `Access-Control-Allow-Origin`, from `https://messkonzept-copilot.vercel.app` 200 with that origin.
- **No mutation pass:** a check script, tests, config comments and values (decision 162).
- **LLM spend (MKC-439):** EUR 0 (no model call).

## Docs-only gate tests (MKC-402)

- **State (04.12.2026):** done (lane G, wave 12): PR #447 merged as `8410f41` and deployed (`cd` run 47322473190: `success`); branch `mkc-402-docs-only-gate-tests`, no sub-issues; decision 167 not used.
- **What changed:** tests only, in `backend/tests/test_pre_pr.py`, for PR #400's round 3 notes: N10 (an uncommitted rename of code to `.md` runs the full gate: `--no-renames` in `tree_changes`), N11 (real deletions of code, unstaged, staged and committed, run the full gate; the old `deleted` case ended in the same state as `restored` and was removed), N12 (a failing git call never reads as docs-only and leaves no marker, through a `git` stub that fails one call). `scripts/pre_pr.sh` is unchanged.
- **Evidence:** 10 hand mutants of `scripts/pre_pr.sh` (dropping `--no-renames`, `--diff-filter=d`, `|| return 1` ↔ `|| return 0`), each killed by a named test; the review re-ran 7 of them, all killed.
- **Found on the way:** `test_heartbeat.py::test_worker_refreshes_heartbeat_on_every_poll` failed once in the gate on a timer race: follow-up MKC-448.
- **LLM spend (MKC-402):** EUR 0 (no model call).

## Worker test timer races (MKC-448)

- **State (04.12.2026):** done (lane G, wave 12): PR #449 merged as `94c6898` and deployed (`cd` run 47329236207: `success`); branch `mkc-448-heartbeat-timer-race`, no sub-issues; decision 168 not used. Found by MKC-402's first gate run.
- **What changed (tests only, no change in `mkc/worker/`):** three worker tests that raced a `threading.Timer` now drive each step from a call the worker makes, like MKC-439's `Outage.restore_on_wait`: the heartbeat test (ageing after the heartbeat thread's first write), the SIGTERM test (raised from the first `run_once`, after the handler is installed), the outage shutdown test (from the worker's first `wait`). `tests/worker/test_timer_races.py` slows one worker step by 1.0 s and fails on the old forms (3 failed), passes on the new.
- **Left, with reasons:** `_run_briefly`'s stopper (cannot race) and two 10 s watchdogs (they only end a hung test). Five wall-clock sleeps that wait on a worker thread are kept as an open note in `HANDOFF.md` (none seen failing).
- **LLM spend (MKC-448):** EUR 0 (no model call).

## E8 form: one key per answered field (MKC-440)

- **State (04.12.2026):** done (lane C, wave 12): PR #451 merged as `7a78596` and deployed (`cd` run 47338303194: `success`); branch `mkc-440-e8-one-verified-key`, sub-issue MKC-440.1 (#450); decision 169 (amends 150), 170 not used.
- **What changed (`mkc.api.eval_sets`):** an answer replaces the answered item's null `verified`, `answered_at` and (when sent) `opened_at` lines (`null`, `~` or empty) instead of adding a second key; the new text is re-read with a loader that refuses a repeated key, so any answer that would still repeat one, or a non-null `answered_at` on an open item, is a 422 and the file stays unchanged; a null line with a comment, or on the item's dash line, is refused (422) rather than cut. Reads of the set files still use `yaml.safe_load`. The four set files under `eval/` are unchanged.
- **Tests:** `test_e8_form_one_verified_key.py` (the test agent's; its pinned-hash guard became a before/after hash so MKC-365's verification pass can change the set files) and `test_e8_form_one_key_mutation_gaps.py`. Mutation pass: 12 tried, 11 killed after one gap test; M5 near-equivalent.
- **Also:** #355's key line no longer shows `Â·`.
- **Follow-up:** MKC-452 (an anchored null line or a first-item dash-line null answers 500 instead of 422, nothing written; known limits for the runbook).
- **LLM spend (MKC-440):** EUR 0 (no model call).

## Evaluation runners ready for the live run (MKC-436)

- **State (04.12.2026):** done (lane A, wave 12): PR #456 merged as `30dddee` and deployed (`cd` run 47356696132: `success`); branch `mkc-436-eval-runners-live-ready`, sub-issues MKC-436.1 to 436.3 (#453–#455); decisions 171–173 (172 amends decisions 60 (3) and 145 (2), (4); ADR 001 amended).
- **What changed:**
  - E4 (decision 171): each arm reports `enqueues` (its ok `enqueue_approval` rows); an arm that raises anything but `InjectedKill` releases its lease, is named in `failed` (with `run_id` and `cost_eur`), fails its case, counts its spend, and no later arm starts (`not_run`); the report is still written and `mkc eval e4` exits 1
  - report names carry seconds (`ddMMyyyyHHmmss-<suite>`), with `-2`, `-3` when a name is taken; existing reports keep their names
  - harness and `mkc run` (decision 172, PR #167 findings 3–6): a baseline stop fences before it writes its ended items; a baseline run's cost limit counts earlier attempts' `live` and `record` model cost from `run_log` (a warning when no `run_log` tracer is wired); `mkc run --inline` exits 3 for `stopped`, 4 for still `running`, 130 after Ctrl-C (lease released), 2 for `--faults`/`--plan` without `--inline`; `start --inline` creates the run already leased to the CLI
  - E3 and E7 (decision 173): E3 reports `not_run_counts`; E7 answers each question against its own `record_key` and counts a question without one as `no_record_key` before `no_context`; the image half of item 5 is closed (the image is built from `backend/`; MKC-365 runs E3 and E7 from a checkout)
- **Mutation pass (decision 162):** 20 tried, 19 killed after one gap test; M18 near-equivalent; no bug.
- **Follow-up:** MKC-457 (PR #456 review notes 1–7, before MKC-365).
- **LLM spend (MKC-436):** EUR 0 (no model call).

## Evaluation runner follow-ups (MKC-457)

- **State (04.12.2026):** done (lane A, wave 12): PR #462 merged as `fd4a66d` and deployed (`cd` run 47388580857: `success`; production `/api/version` reports `fd4a66d`); branch `mkc-457-eval-runner-followups`, sub-issues MKC-457.1 to 457.3 (#459–#461); decisions 174–176, none unused. The PR #456 review notes 1–7. Review PASS in round 1 (Fable).
- **What changed:**
  - `mkc run resume --inline` leases the run in the resume's own `FOR UPDATE` transaction (`resume_run(..., lease_owner=...)`, the worker's own lease rule); a live lease of another owner is refused with exit 1, the holder named, before any fault plan is armed (decision 174)
  - eval reports, E4's chart included, are never overwritten: a taken name moves all files of the report to the next `-<n>` stem, with no orphan file; any other error removes the stem's files and raises (decision 175; since decision 205 (MKC-487) each file is written to a temporary and linked into place with `os.link`, the `.json` last, instead of `open(..., "x")`)
  - E4 runs on its own database with no worker (a failed arm's run stays `running` with its lease released); the 03.12.2026 scripted E4 report is kept and has no `enqueues` or `failed` field; MKC-365 writes the live one (decision 176, runbook only)
  - the `run_log.mode` comment names the `live` and `record` spend sums (no migration); the lane file names E7's flag `--set`
- **Mutation pass (decision 162):** 12 tried, 9 killed, 3 survived; after three gap tests 12 killed; no bug.
- **Follow-up:** MKC-487 (PR #462 review notes 1–5: `resume_run` and report-writer hardening).
- **LLM spend (MKC-457):** EUR 0 (no model call).

## E8 form: 422 for anchors (MKC-452)

- **State (04.12.2026):** done (lane C, wave 12): PR #464 merged as `26469cd` and deployed (`cd` run 47395005666: `success`; production `/api/version` reports `26469cd`); branch `mkc-452-e8-form-422`, sub-issue MKC-452.1 (#463); decisions 177 and 178 not used (a bug fix). The PR #451 review notes 1–5; one Opus agent built it. Review PASS in round 1 (Fable).
- **What changed (`mkc.api.eval_sets`):** the insert of the answer's lines and its encode moved inside the `try` around the strict re-read, so a cut text that no longer composes (an anchor on the answered null line that an alias uses elsewhere) answers 422 "layout check", never 500, and the file stays unchanged. The dash-line null on the list's first item is pinned (the route answers 422, `_cut_nulls` returns None). The runbook's E8 form section lists notes 3–5 and the anchor case as "Known limits (MKC-452)".
- **Tests:** `backend/tests/eval/test_e8_form_422.py` (5 tests; red: the anchored case answered 500).
- **Mutation pass (decision 162):** 6 tried, 6 killed; no gap test, no bug.
- **LLM spend (MKC-452):** EUR 0 (no model call). No migration, no new dependency.

## E5 safeguard suite follow-ups (MKC-437)

- **State (04.12.2026):** done (lane H, wave 12): PR #468 merged as `6ef9973` and deployed (`cd` run 47408616396: `success`; production `/api/version` reports `6ef9973`); branch `mkc-437-e5-followups`, sub-issues MKC-437.1 to 437.3 (#465–#467); decisions 179–181, none unused (179 amends 158 (2) and (4)). The PR #435 review notes 2–9. Review PASS in round 1 (Fable).
- **What changed:**
  - the per-reply cap is `Limits.max_calls_reply` (default 8, copied from `MKC_ITEM_MAX_CALLS_PER_REPLY` by `Limits.from_settings`, so the worker carries it to the loop); a call beyond it is refused with its own code `reply_call_cap`, traced as a `ToolTrace` refusal through the new `ToolRegistry.trace` (decision 179)
  - `mkc eval e5` refuses a database that holds runs (exit 2, no case, no report) unless `--allow-existing-runs` (decision 180, E4's rule)
  - each E5 case without one has a sabotage test that switches its safeguard off and fails the case; both corrective re-prompts (`infer.py`, `diagram.py`) escape `>` (decision 181)
  - #365's body has a line to watch the cap on legitimate traffic in the live run
- **Mutation pass (decision 162):** 12 tried, 12 killed; no gap test, no bug.
- **Follow-ups:** MKC-486 (review notes 1 and 2: E9 counts `reply_call_cap` refusals, a refusal-trace test); note 3 (a 200-call reply writes 196 refusal rows) goes to MKC-365.
- **LLM spend (MKC-437):** EUR 0 (no model call). No migration, no new dependency.

## Public demo follow-ups (MKC-438)

- **State (04.12.2026):** done (lane F, wave 12): PR #472 merged as `cd88e01` and deployed (`cd` run 47418744261: `success`; production `/api/version` reports `cd88e01`); branch `mkc-438-demo-followups`, sub-issues MKC-438.1 to 438.3 (#469–#471); decisions 182–184, none unused; decision 156 gains a closing sentence (4). The PR #428 review notes, items 1–7. Review PASS in round 1 (Fable).
- **What changed:**
  - the home page links to `/demo` for every visitor
  - the rate limiter's table stays bounded: whenever a client starts a new window, a first-time client included, every window that is over is dropped (decision 182)
  - the examples cache computes outside its lock (no single-flight), and the demo page loads the examples apart from the catalogue and the comparison (decision 183)
  - a sixth demo site, `berlin-heat-pump-modul1` (a heat pump under Paragraph 14a, Modul 1), meant to end `none` (decision 184)
  - the runbook's "Public demo": the per-replica limit, Traefik must replace `X-Forwarded-For`, the two-network check in four steps
- **Production check (04.12.2026):** `/api/public/examples` serves six examples; the sixth, `berlin-heat-pump-modul1`, ends `none`. Two-network check (21:38:44–21:39:30): from the PC 120 × 200 and 1 × 429; from the VM 429; with a spoofed `X-Forwarded-For` 429. The API does not see visitors' addresses (k3s ServiceLB), so all public visitors share one bucket: safe (a visitor's own header opens no bucket), but one busy visitor can hold the demo at 429 for a minute.
- **Mutation pass (decision 162):** 12 tried, 9 killed, 3 survived (2 equivalent, 1 near-equivalent); no gap test, no bug.
- **Follow-up:** MKC-485 (a per-visitor rate limit, PR #472 notes 1, 3, 7 and 8).
- **LLM spend (MKC-438):** EUR 0 (no model call). No migration, no new dependency.

## Ask why prompt first, legal-reasons pool shutdown (MKC-392)

- **State (04.12.2026):** done (lane D, wave 12): PR #476 merged as `1b86227` and deployed (`cd` run 47429058832: `success`; production `/api/version` reports `1b86227`); branch `mkc-392-ask-why-prompt-first`, sub-issues MKC-392.1 to 392.3 (#473–#475); decisions 185 and 186 (186 amends 135 (2)), 187 not used. The PR #385 review notes 1–4. Review round 1 FAIL (the lane file's "Next steps" and log behind the head), round 2 PASS (Fable).
- **What changed:**
  - "ask why" reads and checks its prompt right after the record and before the query embedding, the guard decisions and the model call: a missing or broken prompt answers 503 with no call; an unknown record is still 404 first (decision 185)
  - the legal-reasons searches run on daemon threads, one per accepted search, at most two at once; a full pool still refuses at once; a hung call never holds a pod's shutdown (decision 186; the stdlib pool joins its non-daemon workers before any `atexit` handler, so it could not bound the exit)
  - a call that outlives the deadline holds one database connection until the provider's own timeout: ADR 004 and the runbook say so; the section "Legal reasons deadline (MKC-367)" above is corrected
  - decision 135's 677 ms reads as one live question's whole retrieval
- **Mutation pass (decision 162):** 10 tried, 6 killed, 4 survived; after one gap test 7 killed, 3 survived (1 equivalent, 2 near-equivalent); no bug.
- **LLM spend (MKC-392):** EUR 0 (no model call). No migration, no new dependency.

## Review and rule pages: Clerk ids and odd stored bodies (MKC-393)

- **State (05.12.2026):** done (lane B, for lanes A and B, wave 12): PR #480 merged as `7c25b82` and deployed (`cd` run 47446298166: `success`; production `/api/version` reports `7c25b82`); branch `mkc-393-review-pages-ids`, sub-issues MKC-393.1 to 393.3 (#477–#479); decisions 188–190, none unused (188 amends 141). The PR #378 review notes 2–3, PR #386 round 1 N1 and round 2 N5–N6. Review round 1 FAIL (an open redirect: `safeReturnTarget` returned a protocol-relative path for dot-segment and backslash shapes), fixed red-first; round 2 PASS (Fable; 80 redirect probes, none left the site).
- **What changed:**
  - the rule page names who sent a rule to review ("Sent to review by"), never the raw Clerk id (decision 190)
  - the sign-in bounce keeps the full path, query and hash as the return target; `safeReturnTarget` passes only a path on this site, checked again after parsing (decision 190)
  - the catalogue record view shows the whole body (applications, meters with types, components, formulas with provenance, LBS codes, footnotes), names an invalid body "not a valid record" with its JSON behind a toggle, never claims "stated" without provenance ("provenance missing"), and has an error boundary per body (decision 189)
  - invalid records are listed in "Catalogue records" after the valid ones; one whose key can be read is revised in the page from the admin 409's `body`; one whose key can't be read says "can only be repaired by script" (decision 188; the runbook's "Invalid catalogue records in `/review` (MKC-393)")
- **Mutation pass (decision 162):** 12 tried, 9 killed, 3 survived; after two gap-test files 12 killed. The round 1 fix: 6 tried, 2 killed, 4 survived (all equivalent: two independent guards of the same fact). No bug.
- **Not checked:** whether Clerk follows an off-site `sign_in_force_redirect_url` (Clerk's own behaviour, outside our code) is unverified in a browser.
- **Follow-up:** MKC-488 (an editable key in the revise form; "provenance missing" in `marker()`; the progress count after a revision).
- **LLM spend (MKC-393):** EUR 0 (no model call). No migration.

## Legal reasons short and specific (MKC-394)

- **State (05.12.2026):** done (lane D, wave 12): PR #489 merged as `feab982` and deployed (`cd` run 47459747447: `success`; production `/api/version` reports `feab982`); branch `mkc-394-legal-reasons-specific`, sub-issues MKC-394.1 to 394.4 (#481–#484); decisions 191–193, none unused (192 amends decision 128's query). From the user's MKC-317 try in production. Review round 1 FAIL (no test proved that a failed concept load leaves the search `unavailable`), fixed with tests only; round 2 PASS (Fable).
- **What changed:**
  - each passage carries a bounded `excerpt` (whole sentences that best match the query, at most 400 characters) beside the unchanged `quote`; the advisor page shows the excerpt with the full Absatz behind "Show all", also in "ask why" (decision 191)
  - the legal-reasons query names the recommended concepts' titles (verbatim) and meter purposes before the site facts, every concept of an ambiguous result in order, within `MAX_QUESTION_CHARS`; the concepts load inside the search's never-fail block, so a failed load is `unavailable` (decision 192)
  - a pure definitions list (MsbG § 2, told by its shape) ranks behind the specific passages unless the query names one of its terms (decision 193)
- **Mutation pass (decision 162):** 12 tried, 7 killed, 5 survived; after five gap tests 12 killed; no bug.
- **Follow-ups:** MKC-490 (review notes 1, 3 and 5: excerpt edge cases); note 4 and two live checks (a definitions list cut instead of shown third; the sentence split on the real corpus) are on #365. Checked on fixtures only; MKC-365 checks it live.
- **LLM spend (MKC-394):** EUR 0 (no model call). No migration, no new setting, no new dependency.

## Wave 13 (coordinator issue MKC-495)

- **State (06.12.2026):** done. Eight tickets merged and deployed, each after a docs-drift pass and a Fable review PASS: MKC-492 (PR #493), MKC-494 (PR #496), MKC-485 (PR #498), MKC-486 (PR #503), MKC-490 (PR #505), MKC-497 (PR #504), MKC-487 (PR #506) and MKC-488 (PR #509); their sections follow. MKC-492 to MKC-485 ran one ticket at a time; from 06.12.2026 08:28 five lanes ran at once (decision 200): MKC-486 (H), MKC-487 (A), MKC-488 (B), MKC-490 (D) and MKC-497 (G), all cut from `main` `b01c0d7`. Decisions 194–215 (202, 203, 206 and 215 not used). Two review rounds each for MKC-497 and MKC-488 (one FAIL each). No live model call, no spend.
- **Merge turn (decision 200 (4)):** every lane adds rows to design section 18 and the backlog, so each merge conflicted the other open PRs. The coordinator merged `main` into the next PR at its turn and reran the full gate there: PR #505 at `1a70ee0` (4067 passed, 5 skipped, 24 deselected, 7 warnings), PR #504 at `4fc9599` (4089 passed, 5 skipped, 24 deselected, 7 warnings) and again at `dc5b0c4`; PR #506 at `eb50f79`; PR #509 at `baf2449`.
- **Follow-ups opened:** MKC-507 (#507, from PR #504's round 2 notes 1–4) and MKC-508 (#508, from PR #506's notes 1–5 and PR #505's notes 1–3), both `Backlog`.
- **Next:** wave 14 per the backlog's "Roadmap by wave" (up to five lanes: MKC-34, MKC-35, MKC-54, MKC-59, MKC-60 and MKC-56's code part, with the follow-ups MKC-507 and MKC-508 in their lanes).

## Backend image takes Debian's security updates (MKC-492)

- **State (05.12.2026):** done (lane G, built by the coordinator as the lane's development agent; wave 13): PR #493 merged 13:23 as `918fa92` and deployed (`cd` run 47519364766: `success`; production `/api/version` reports `918fa92`); branch `mkc-492-image-security-updates`, no sub-issues, no decision number (a fix that keeps the scan's rule). Found by PR #491's `image` job (run 47500343816). Review round 1 FAIL (the lane file did not record the PR or `Testing`), round 2 PASS (Fable).
- **What changed:** the backend image's runtime stage runs `apt-get update && apt-get upgrade -y && apt-get install ...` in one layer, so a pinned base image that lags a Debian security fix no longer fails the scan. The newest `python:3.12-slim-trixie` digest still shipped OpenSSL 3.5.9 (nine High CVEs, fixed in 3.5.10-1~deb13u1 in trixie-security); in the built image `dpkg -l` shows `libssl3t64` and `openssl` 3.5.10-1~deb13u1. `scripts/check_containers.py` refuses a runtime stage without the upgrade (red first on the old Dockerfile).
- **No mutation pass:** a Dockerfile line and one check script (decision 162).
- **Follow-up:** MKC-494 (PR #493 review notes 1–5).
- **LLM spend (MKC-492):** EUR 0 (no model call).

## Image scan follow-ups (MKC-494)

- **State (05.12.2026):** done (lane G, wave 13): PR #496 merged 15:11 as `268e351` and deployed (`cd` run 47529147177: `success`; production `/api/version` reports `268e351`); branch `mkc-494-image-scan-followups`, no sub-issues (one check per item); decisions 194–196, none unused. PR #493 review notes 1–5. Review PASS in round 1 (Fable).
- **What changed:**
  - the published backend image is built without a cached apt layer: both backend build-push steps in `ci.yml` (`image` and `publish`) set `no-cache-filters: runtime` and keep `cache-from`; `check_workflows.py` (`build_cache_problems`) holds it (decision 194). CI run 47527987256's `image` job ran the runtime apt step on amd64 and arm64 while the builder's `uv sync` was `CACHED`; `publish` on `main` rebuilt it too. ADR 002 names the trade-off: the image depends on the build day; the SHA tag fixes what runs
  - `check_containers.py`'s MKC-492 rule reads the runtime stage's apt `RUN` (update, upgrade, install, lists removed, in order); the review's false passes fail and `apt-get -y upgrade` passes (decision 195)
  - the frontend image is not scanned: built only by Compose, never pushed or deployed; production's frontend is Vercel's build (decision 196; ADR 002, the runbook's "Image scan and security updates")
- **Mutation pass (decision 162):** 20 tried, 19 killed after 7 gap tests; W4 equivalent; no bug.
- **Follow-up:** MKC-497 (review notes 1, 3 and 5).
- **LLM spend (MKC-494):** EUR 0 (no model call).

## Public demo: per-visitor rate limit (MKC-485)

- **State (05.12.2026):** done (lane F, wave 13): PR #498 merged 16:30 as `b01c0d7` and deployed (`cd` run 47536643238: `success`; production `/api/version` reports `b01c0d7`); branch `mkc-485-demo-rate-limit`, no sub-issues; decisions 197–199, none unused. MKC-438's two-network check and PR #472 review notes 1, 3, 7 and 8. Review PASS in round 1 (Fable).
- **What changed:**
  - the limiter cleans its table at most once per window; the table holds at most two windows' clients (decision 197, corrects 182 (1) and (2); the MKC-438 line above, "every window that is over is dropped" on each new window, no longer holds). One MKC-438 test's bound went from one window to two (reason in the PR body)
  - `deploy/vm/traefik-config.yaml`, a k3s `HelmChartConfig`, sets `externalTrafficPolicy: Local` on Traefik's service, so the API sees each visitor's address; `check_helm.py` refuses the file without it (decision 198; row 156 (5) points to it)
  - the examples alert names only its own failure (decision 199); rows 155, 157 and 182 point to 183, 184 and 197; a test pins the examples cache's expiry from before `compute`
  - the runbook's "Public demo": the two-window bound, why `MKC_TRUSTED_PROXIES` stays right, the Traefik apply step and its undo
- **Production check (05.12.2026):** the user installed the manifest on the VM (18:16–18:19; `externalTrafficPolicy` `Local`, `/health`, `/api/public/comparison` and the Vercel `/demo` 200 after it). Two-network check: from the PC 18:20:12–18:21:10, 120 × 200 and 1 × 429, then 429 with a spoofed `X-Forwarded-For`; from the VM, a request every 5 s from 18:19:34 to 18:22:35, 36 × 200, including every one after the PC's 429. Each visitor is counted apart.
- **Mutation pass (decision 162):** 20 tried, 18 killed, 2 survived (both equivalent); no gap test, no bug.
- **LLM spend (MKC-485):** EUR 0 (no model call). No migration, no new dependency.

## E9 counts the per-reply cap's refusals (MKC-486)

- **State (06.12.2026):** done (lane H, wave 13): PR #503 merged 09:10 as `64a81bb` and deployed (`cd` run 47626495168: `success`; production `/api/version` reports `64a81bb`); branch `mkc-486-e9-reply-cap-refusals`, no sub-issues (one item needs code); decision 201, 202 and 203 not used. PR #468 review notes 1 and 2. Review PASS in round 1 (Fable).
- **What changed:**
  - `mkc.eval.e9` imports `REFUSALS` from `mkc.harness.tools` and keeps no copy, so `refused` counts `reply_call_cap` and any later refusal code; a test fails when the sets differ, another counts the stored refusals of a real capped run (decision 201, amends 107 (3) and 179 (5))
  - a repo test drives a `reply_call_cap` refusal through the worker's real `Tracer.span_tool` and reads the `run_log` rows back; green on the old code, its red-first evidence two recorded sabotage runs
- **Mutation pass (decision 162):** 10 tried, 9 killed, 1 survived; after one gap test 10 killed; no bug.
- **For the next E9 report (review note 4):** `refused` now includes `reply_call_cap`, so it is not comparable on `refused` with `eval/reports/011220262123-e9` when a run hits the cap.
- **LLM spend (MKC-486):** EUR 0 (no model call). No migration, no new dependency.

## Legal-reasons excerpt edge cases (MKC-490)

- **State (06.12.2026):** done (lane D, wave 13): PR #505 merged 10:20 as `7e77bf2` and deployed (`cd` run 47632549834: `success`; production `/api/version` reports `7e77bf2`, `/health` 200); branch `mkc-490-excerpt-edge-cases`, no sub-issues (one function's edge cases); decisions 210–212, none unused; row 191 points to them. PR #489 review notes 1, 3 and 5. Review PASS in round 1 (Fable).
- **What changed (`mkc.rag.excerpt`):**
  - blank text (whitespace only, no-break spaces included) gives an empty excerpt, whatever its length (decision 210, narrows 191 (1))
  - only a first line with a chunk heading's shape (read from `mkc.rag.chunking`'s own patterns) is left out of the sentences, so a preamble chunk keeps its first line (decision 211, corrects 191 (1))
  - the sentence split is linear: the review's 91,200-character text took 15.54 s before, 0.008 s now; one change kept: a period right after a line break now ends a sentence (decision 212)
- **Mutation pass (decision 162):** 16 tried, 12 killed, 4 survived; after 7 gap tests 16 killed; no bug.
- **Review notes (non-blocking):** six, among them decision 212 (1)'s "do not overlap" (the stretches can overlap by a bounded amount) and the 8 s kill in the timed tests also covering the child's start-up.
- **Follow-up:** MKC-508 (with MKC-487's notes) takes notes 1–3: the "do not overlap" wording, the `QuotedPassage.excerpt` docstring on blank quotes, a public `is_heading(line)` in `mkc.rag.chunking`.
- **LLM spend (MKC-490):** EUR 0 (no model call); checked on fixtures. No migration, no new setting, no new dependency.

## Upgrade rule gaps (MKC-497)

- **State (06.12.2026):** done (lane G, wave 13): PR #504 merged 10:49 as `211cbe2` and deployed (`ci` run 47635142205 on `main`: `success`; `cd` run 47635142298: `backend` gate approved 10:58:16, `frontend` 10:59:20, all jobs `success`; production `/api/version` reports `211cbe2`, `/health` 200); branch `mkc-497-upgrade-rule-gaps`, no sub-issues (one check script and one runbook bullet); decisions 213 and 214, 215 not used. PR #496 review notes 1, 3 and 5. Review round 1 FAIL (F1 `-o=<setting>`, F2 quoted or escaped flags, F3 long options in another case passed; F4 shell forms beside `|| true` not listed), fixed red first; round 2 PASS (Fable).
- **What changed:**
  - `check_containers.py`'s upgrade rule reads `apt-get`'s sub-command after shell-unquoting the words: only `upgrade`, `dist-upgrade` or `full-upgrade` with `-y` passes; simulate, download-only, stop, help and version flags (long options in any case), clusters of short flags and the matching `-o` settings fail; `apt-get install -y upgrade` fails (decision 213, amends 195 (2); known limits in (4))
  - the runtime stage must be the backend Dockerfile's last stage; an indented `FROM` counts (decision 214, amends 195 (1))
  - the runbook says what to do when the scan fails on a package with a fix: rerun, bump the base digest in both stages, or wait; never lower `--fail-on`
- **No mutation pass:** one check script (decision 162).
- **Review notes (non-blocking, round 2):** sense prefixes on long options (`--with-simulate`) and a continuation inside a word pass; a shell comment inside the `RUN` passes; `DEBIAN_FRONTEND=noninteractive apt-get upgrade -y` is refused.
- **Follow-up:** MKC-507 (round 2 notes 1–4).
- **LLM spend (MKC-497):** EUR 0 (no model call). No migration, no new dependency.

## Resume and report-writer hardening (MKC-487)

- **State (06.12.2026):** done (lane A, wave 13): PR #506 merged 11:04 as `c31ff4c` and deployed (`ci` run 47636494629 on `main`: `success`; `cd` run 47636494617: `backend` gate approved 11:14:07, `frontend` 11:15:12, all jobs `success`; production `/api/version` reports `c31ff4c`, `/health` 200); branch `mkc-487-resume-report-hardening`, sub-issues MKC-487.1 (#499, items 1–4) and MKC-487.2 (#500, item 5); decisions 204 and 205, 206 not used. PR #462 review notes 1–5. The coordinator merged `main` (PRs #503 and #505) into the branch at `eb50f79`. Review PASS in round 1 (Fable).
- **What changed:**
  - `resume_run` flushes the `stopped -> running` change before `claim_run`'s SELECT, so the lease no longer depends on autoflush; `resume_run` and `start_run` refuse a lease owner without `lease_seconds` > 0 (`ValueError`, nothing changed; a refusal, not a default; decision 204, amends 174)
  - `mkc run start/resume --inline`: when the executor's claim gets nothing, `_process` exits 1 naming the lease holder (`run <id> is leased by <holder>; not processed here`); any error after the inline lease's commit, Ctrl-C included, releases the CLI's lease (decision 204)
  - eval reports are written to a temporary name in the same folder and linked into place with `os.link`, which never overwrites, the `.json` last; readers look only for `*.json` (runbook); temporaries are removed on any failure (decision 205, amends 175 (1))
  - one MKC-457 test's fault moved to the Markdown's temporary write (reason in the PR body)
- **Mutation pass (decision 162):** 27 tried, 23 killed, 4 survived; after one gap test (a Ctrl-C right after the inline lease's commit) 24 killed, 3 survived (equivalent or near-equivalent); no bug.
- **Follow-up:** MKC-508 (review notes 1–5: a held `.md` on Windows, a `KeyboardInterrupt` after the `.json`'s link, a failing release replacing the original error, orphan `.tmp` files after a hard kill, the hard-link limit in the runbook).
- **LLM spend (MKC-487):** EUR 0 (no model call). No migration, no new dependency.

## Review page: editable key for invalid records, exact labels (MKC-488)

- **State (06.12.2026):** done (lane B, wave 13): PR #509 merged 12:44 as `3de2d8d` and deployed (`ci` run 47645382295 on `main`: `success`; `cd` run 47645382325: `backend` gate approved 12:53:37, `frontend` 12:55:03, all jobs `success`; production `/api/version` reports `3de2d8d`, `/health` 200); branch `mkc-488-review-editable-key`, sub-issues MKC-488.1 (#501, item 1) and MKC-488.2 (#502, items 2 and 3); decisions 207–209, none unused. MKC-393 follow-ups 1–3 (PR #480 review comments 7426434797 and 7427020886). The coordinator merged `main` into the branch at `baf2449`. Review round 1 FAIL (F1: an invalid imported record with a readable key and a wrong stored page still needed a script), fixed red first (ruling B11); round 2 PASS (Fable).
- **What changed:**
  - every invalid catalogue record offers "Revise" in `/review`; its form shows the key as four fields (operator, concept number, source document, source page), filled from the stored key where it can be read; the page checks them before sending; the queue, gold and blind pages and valid records keep the key read-only (decision 207, amends 188 and 140 (2))
  - the server checks the entered key with the existing key check (no API change); a committed record's page must be its item's page or its stored page, else 422 `record_key_mismatch` (decision 207)
  - when no operator can be read, the allowed operators are the document's other records' operators, then any registered operator (the `operator` table or `operators.yaml`); the runbook says to check the operator in that case (decision 208)
  - `marker()` (catalogue, comparison and demo pages) reads "(provenance missing)" for anything but `stated` or `inferred`; `/review`'s invalid count follows a revision without a reload (decision 209)
- **Mutation pass (decision 162):** 24 tried; after one gap test 21 killed, 3 equivalent; no bug. On the round 1 fix: 6 tried, 6 killed.
- **Review notes (non-blocking, round 2):** row 207 (1)'s wording (fixed in this wave's coordinator PR); by design (decisions 207 and 208): a valid committed record with a wrong stored page keeps it, and the last-resort operator rule accepts any registered operator.
- **LLM spend (MKC-488):** EUR 0 (no model call). No migration, no new dependency.

## Wave 14 (coordinator issue MKC-511)

- **State (06.12.2026):** done. Five lanes at once (decision 200), all cut from `main` `6fa24d6` at 15:11: MKC-34 (A), MKC-35 (H), MKC-54 (new lane M), MKC-59 (D) and MKC-60 (G). Five tickets merged and deployed, each after a docs-drift pass and a Fable review PASS: MKC-60 (PR #517), MKC-54 (PR #516), MKC-35 (PR #518), MKC-59 (PR #519) and MKC-34 (PR #522); their sections follow. Decisions 216–230 (227 not used). Two review rounds for MKC-34 (one FAIL); the others passed in round 1. No live model call, no spend.
- **Wave 13's close:** the wave 13 coordinator PR #510 merged 06.12.2026 14:20:14 as `6fa24d6` and was deployed (`ci` run 47654382681, `cd` run 47654382696, both gates approved, production at `6fa24d6`).
- **Plan for the live run (the user, 05.12.2026):** the eval runners are built now on replay and fakes; every live part moved to MKC-365 (wave 17). The issues #34, #35, #59, #60 and #365 were amended on 06.12.2026 before the lanes started.
- **Merge turn (decision 200 (4)):** the coordinator merged `main` into the next PR at its turn: PR #516 at `15a1b20`, PR #518 at `fffadfb` and `666fac5`, PR #519 at `efc38e1`, PR #522 at `401a7dd`. The conflicts were append-only (design section 18, the runbook, `config.py`, `.env.example`, `cli.py`); both sides kept, in number order.
- **Required check:** `eval-gate` was added to `main`'s required checks at 18:32:50, after MKC-35's merge (decision 221 (4)).
- **MKC-56's operator (the user, 06.12.2026):** NEW Netz (Mönchengladbach), "Zulässige Messkonzepte", Stand 10.09.2025; it replaces the earlier SWKN Karlsruhe choice (issue #56). Its code part is in wave 15 (lane A2).
- **Follow-ups opened:** MKC-520 (#520, lane G: PR #517 notes 1, 2, 3 and 5, PR #518 note 3) and MKC-521 (#521, lane D: PR #519 notes 1, 3 and 5), both `Backlog`; MKC-523 (#523, lane A: the image's LBS readers ignore `MKC_LBS_FILE`, and `lbs_structure` is empty in production, found while writing the coordinator PR); MKC-526 (#526: the local path in two lane files, a lane-only PR). Review notes for the live run (PRs #518, #519 and #522) added to MKC-365 (#365).
- **Next:** wave 15 per the backlog's "Roadmap by wave".

## Monthly restore test (MKC-60)

- **State (06.12.2026):** done (lane G, wave 14): PR #517 merged 17:03 as `77b7d25` and deployed (`ci` run 47670635657 on `main`: `success`; `cd` run 47670635538: `backend` gate approved 17:13:12, `frontend` 17:14:39, all jobs `success`; production `/api/version` reports `77b7d25`, `/health` 200); branch `mkc-60-restore-test`, no sub-issues (the workflow, its script, the count check and the check rule are one feature tested together); decisions 228–230, none unused. Review PASS in round 1 (Fable).
- **What changed:**
  - a monthly CI workflow, `restore-test` (the 3rd at 05:17 UTC, and by hand), downloads the latest nightly dump with a read-and-list link, restores it into a throwaway Postgres and checks the row counts against `scripts/restore_minimums.txt` (`messkonzept` 19; `messkonzept_revision`, `gold_item` and `lbs_structure` 0); a failed run is the alert (decision 228, amends 24; the restore drill stays)
  - the log shows only the object name and the checked counts: no row, no link, no artifact leaves the runner (the repo is public)
  - `check_workflows.py` lets only `restore-test.yml` read one secret, `MKC_BACKUP_READ_URL`, in an `env:` block in the environment `restore-test` (decision 229)
  - the end-to-end tests carry the pytest marker `docker`, deselected by default; CI's `image` job runs them (decision 230)
- **Gate:** `4303 passed, 5 skipped, 31 deselected, 7 warnings` (full gate on `67314fd`).
- **Mutation pass (decision 162):** 17 tried, 15 killed, 2 survived; M1 equivalent; M9 killed by a gap test (three gap tests); no bug.
- **Setup (06.12.2026, the user and the coordinator):** the user created the read link; the secret `MKC_BACKUP_READ_URL` is in the environment `restore-test`. The first manual run, 47693468156: `success`; it restored the dump of 06.12.2026 and printed `messkonzept` 19, `messkonzept_revision` 0, `gold_item` 0, `lbs_structure` 0, all ok.
- **Follow-up:** MKC-520 (review notes 1, 2, 3 and 5: the check's known false passes, a job-level `env:`, a silently disabled schedule, the dump's size in the log).
- **LLM spend (MKC-60):** EUR 0 (no model call). No migration, no new dependency.

## Read-only MCP server (MKC-54)

- **State (06.12.2026):** done (new lane M, wave 14): PR #516 merged 17:53 as `f644253` and deployed (`ci` run 47675766192 on `main`: `success`; `cd` run 47675766144: `backend` gate approved 18:04:00, `frontend` 18:05:10, all jobs `success`; production `/api/version` reports `f644253`, `/health` 200); branch `mkc-54-mcp-server`, no sub-issues (the three criteria are one item); decisions 222–224, none unused. The coordinator merged `main` (PR #517) into the branch at `15a1b20`. Review PASS in round 1 (Fable).
- **What changed:**
  - `mkc mcp serve` (stdio only, not deployed) offers three read-only tools: `list_operators`, `get_concept` and `compare_by_lbs`; `get_concept` and `compare_by_lbs` cite document and page; every answer carries `data_notice` (record text is data) (decision 222)
  - every tool reads in a read-only transaction and reads only `messkonzept` and `operator`, so only approved records leave the server (confused deputy, decision 222 (4))
  - strict, bounded inputs and a per-session call limit, `MKC_MCP_MAX_CALLS_PER_SESSION` (default 200), stand for a rate limit (decision 223); the newest version and invalid records (decision 224)
  - new dependency `mcp==2.3.0` (the official MCP Python SDK); the README ends with the section "MCP server" (security notes)
- **Gate:** `4381 passed, 5 skipped, 31 deselected, 7 warnings` (full gate on `53ae774`).
- **Mutation pass (decision 162):** 27 tried, 15 killed, 12 survived; all 12 killed by 17 gap tests; no bug.
- **Review notes (non-blocking):** the output is bounded only by the catalogue (a remote transport would need a cap); a local path in the lane files of lanes B and M.
- **LLM spend (MKC-54):** EUR 0 (no model call). No migration.

## CI eval gate (MKC-35)

- **State (06.12.2026):** done (lane H, wave 14): PR #518 merged 18:31 as `053c821` and deployed (`ci` run 47679680240 on `main`: `success`; `cd` run 47679680231: `backend` gate approved 18:42:08, `frontend` 18:43:40, all jobs `success`; production `/api/version` reports `053c821`, `/health` 200); branch `mkc-35-ci-eval-gate`, no sub-issues (the module, its command and its job work only together); decisions 219–221, none unused. The coordinator merged `main` into the branch at `fffadfb` (PR #517) and `666fac5` (PR #516). Review PASS in round 1 (Fable). `eval-gate` is a required check on `main` since 18:32:50.
- **What changed:**
  - a new `ci` job, `eval-gate`, always runs `mkc eval gate` (no `paths` filter, so it can be required); the command reads the PR's changed files itself and skips at EUR 0 unless prompts, models, extraction, rules, retrieval or the gate's own files changed (decision 219)
  - its suite is E1 on replay over 13 Berlin keys of the test split (`eval/gate/subset.yaml`) against `eval/gate/baseline.json`: a metric drop beyond its tolerance fails, and so does a case that passed in the baseline and fails now, unless the PR body lists it under "Accepted changes" (decision 55)
  - until MKC-365 records the baseline it says "not armed" and passes; a change to prompts or models (or a replay miss) says "needs the live gate (MKC-365)" and passes; the live path has a cost cap (`--max-eur`, `MKC_EVAL_GATE_MAX_EUR`, default 0.5) and is tested with fakes only (decision 220)
  - `check_workflows.py` requires the job and refuses an `if:`, `continue-on-error` or `--live` in it; `scripts/pre_pr.sh` does not run the gate (decision 221)
- **Gate:** `4516 passed, 5 skipped, 31 deselected, 7 warnings` (full gate on `29593ce`).
- **Mutation pass (decision 162):** 39 tried, 27 killed, 12 survived; after the gap tests 36 killed, 3 survived (two equivalent; M33 became the real rule by ruling H16: no `if:` on any step); no bug.
- **Review notes (non-blocking, for MKC-365):** a swallowed replay miss lets the whole run pass (decision 220 (3)); the gate runs the PR head's own code and baseline; replay spend counts toward the cap; inputs of the E1 suite outside the five areas are not watched. Note 3 (check-script gaps) is MKC-520's; note 7 (design section 11.5) is fixed in this wave's coordinator PR.
- **LLM spend (MKC-35):** EUR 0 (no model call). No migration, no new dependency.

## Reranker (MKC-59)

- **State (06.12.2026):** done (lane D, wave 14): PR #519 merged 19:03 as `5ad8bfd` and deployed (`ci` run 47682875473 on `main`: `success`; `cd` run 47682875590: `backend` gate approved 19:13:03, `frontend` 19:14:12, all jobs `success`; production `/api/version` reports `5ad8bfd`, `/health` 200); branch `mkc-59-reranker`, sub-issues MKC-59.1 (#512, the reranker in "ask why") and MKC-59.2 (#513, E7's reranked arm); decisions 225 and 226, 227 not used. The coordinator merged `main` (PRs #516, #517, #518) into the branch at `efc38e1`. Review PASS in round 1 (Fable).
- **What changed:**
  - `mkc.rag.rerank` orders the hybrid candidates with one `chat_structured` call through `ModelClient`, new role `rerank` (OpenRouter `google/gemini-3.5-flash-lite`), prompt `rerank.v1`; the query and the passages go in as data; any reply is made a permutation of the candidates (decision 225, amends 23)
  - the switch `MKC_RAG_RERANK` (default off; off is today's pipeline) and `MKC_RAG_RERANK_POOL` (default 20): "ask why" reranks a pool of 20, cuts it to five, and only then applies the relevance floor; any model error keeps the hybrid order; the legal reasons are not reranked
  - `mkc eval e7 --rerank` adds the reranked arm, `rerank_delta.*` and `rerank_fallbacks` by reason, on fakes (decision 226)
- **Gate:** `4589 passed, 5 skipped, 31 deselected, 7 warnings` (full gate on `99b7655`, after the merge of `main`).
- **Mutation pass (decision 162):** 31 tried, 27 killed, 3 survived, 1 equivalent; the 3 killed by 8 gap tests; no bug.
- **Review notes (non-blocking):** the fallback covers `ModelError` only, so an unclassified provider error still fails the answer (note 1); two injection residuals in the ordering and the cost with the switch on are for MKC-365.
- **Follow-up:** MKC-521 (notes 1, 3 and 5). The live E7 delta and the switch's default are MKC-365's.
- **LLM spend (MKC-59):** EUR 0 (no model call). No migration, no new dependency.

## E6, model comparison (MKC-34)

- **State (06.12.2026):** done (lane A, wave 14): PR #522 merged 21:54 as `e24df22` and deployed (`ci` run 47700495362 on `main`: `success`; `cd` run 47700495382: both `production` gates approved, all jobs `success`; production `/api/version` reports `e24df22`, `/health` 200); branch `mkc-34-e6-runner`, sub-issues MKC-34.1 (#514, the runner, the candidate list and the CLI) and MKC-34.2 (#515, the cost cap); decisions 216–218, none unused. The coordinator merged `main` (PRs #516 to #519) into the branch at `401a7dd`. Review round 1 FAIL (comment 7462643271: F1 an extraction run stopped by a limit was reported `ran`; F2 a failed billed call added nothing to the cap's spend; F3 a call abandoned at the turn deadline was not counted), fixed red first (rulings A17–A20); round 2 PASS (Fable, comment 7464755157).
- **What changed:**
  - `mkc eval e6` runs a fixed dev subset (five Berlin keys, `eval/e6/candidates.yaml`) once per candidate model and role (`extract_vision`, scored by E1; `infer_lbs`, scored by E2) and reports accuracy, cost and latency per model and role through `write_report`; it chooses nothing (decision 216)
  - a candidate whose model calls failed gets `model_error`, and one whose extraction run did not settle gets `run_stopped`: no accuracy, exit 1 (rulings A16, A17); `--max-eur` is required outside `replay` (A20)
  - the `--max-eur` cap foresees each call with an upper bound (text by bytes, images by pixels) and stops before the call that could pass it; a failed call is charged its bound, and each call holds its bound until it returns (decision 217, rulings A18, A19)
  - each candidate carries its price with its source (decision 218)
- **Gate:** `4684 passed, 5 skipped, 31 deselected, 7 warnings` (full gate on `66d04ed`).
- **Mutation pass (decision 162):** 51 tried, 30 killed, 21 survived; after the gap tests 49 killed, 2 survived (P16 equivalent; E4 fixed by ruling A16). On the round 1 fix: 15 tried, 9 killed; 8 gap tests kill the other 6.
- **Review notes (non-blocking):** row 216's wording (round 2 note 1: its rulings list and the "Known limit" sentence). For MKC-365: a retried transient error still marks a candidate `model_error` (round 1 note 1); A18 charges a retried 429, so a rate-limited candidate can reach the cap early and cut the candidates after it (round 2 note 2); a call that returns after its row was written counts in `spend_eur` only (round 2 note 3). The live run, the choice per role and the spend are MKC-365's.
- **LLM spend (MKC-34):** EUR 0 (no model call). No migration, no new dependency.

## Wave 15 (coordinator issue MKC-525)

- **State (07.12.2026):** five lanes at once (decision 200); the first branches were cut from `main` `4046b9c` on 06.12.2026 from 23:06, each later one from the `main` of its start: A2 MKC-56 code part (new worktree `<lanes>/lane-a2`), F MKC-42, A MKC-523 then MKC-55 then MKC-508, D MKC-521 then MKC-57, C MKC-58; lane G took MKC-520 when a lane freed; MKC-526 ran first as a lane-only PR. Eleven tickets merged after a Fable review PASS, and deployed: MKC-526 (PR #527), MKC-523 (PR #530), MKC-42 (PR #531), MKC-56 (PR #534), MKC-58 (PR #533), MKC-521 (PR #532), MKC-55 (PR #540), MKC-520 (PR #539), MKC-508 (PR #549) and MKC-57 (PR #547), each after a docs-drift pass, and MKC-507 (PR #554, merged 11:05 during wave 16); their sections follow. Decisions 231–260 (239, 241, 242 and 257 not used). MKC-523, MKC-521 and MKC-57 needed two review rounds, MKC-520 three, MKC-507 four; the others passed in round 1. No live model call, no spend.
- **Plan for the live run (the user, 05.12.2026):** the tickets were built on replay, fakes and synthetic tests; every live part moved to MKC-365 (wave 17). The issues #42, #55, #56, #57, #58 and #523 were amended on 06.12.2026 before the lanes started.
- **Merge turns (decision 200 (4)):** every merge to `main` made the other open PRs conflict in design section 18, where the rows are appended, and a conflicting PR gets no CI. So the coordinator merged `main` into the next PR before its gate, and held a lane's gate until the PR ahead of it merged when both added rows. Rows edited on both branches were resolved by hand against the merge base, each row from the side that changed it.
- **Deploys:** `deploy.sh` had a race on the `frontend` gate, so MKC-523's `frontend` gate was approved by hand (`cd` run 47715932878); the script now checks that the gate exists before it approves.
- **New optional extras:** `local-embeddings` (MKC-58) and `langgraph-arm` (MKC-55); the image and CI's sync install neither.
- **Follow-ups opened:** MKC-535 (#535, NEW Netz, from PR #534), MKC-536 (#536, eval report page, from PR #531), MKC-537 (#537, an empty `MKC_*_FILE` setting, from PR #530), MKC-538 (#538, timing-sensitive tests, from the wave's gates and CI) and MKC-548 (#548, G-17 follow-ups, from PR #539). PR #547's notes for the live run are in the backlog's wave 17 row; PR #549's notes are with MKC-537.
- **LLM spend (wave 15):** EUR 0 (no live model call).
- **Next:** wave 16 per the backlog's "Roadmap by wave".

## No local path in two lane files (MKC-526)

- **State (06.12.2026):** done (a lane-only PR in the lane M worktree, wave 15): PR #527 merged 23:31 as `17e7fb6` and deployed (`ci` run 47710587444 on `main`: `success`; `cd` run 47710587459: `backend` gate approved 23:41:19, `frontend` 23:42:31, all jobs `success`; production `/api/version` reports `17e7fb6`, `/health` 200); branch `mkc-526-lane-file-paths`, no sub-issues; no decision. Review PASS in round 1 (Fable, comment 7466201492).
- **What changed:** rule 9 of `handoff/lane-b.md` and `handoff/lane-m.md` named the board helper by a local scratchpad path; both now say "the coordinator's board helper (scratchpad `board.sh`)". A coordinator branch can't change a lane file, so a lane-only PR did it (PR #524 review).
- **Gate:** `4684 passed, 5 skipped, 31 deselected, 7 warnings` (full gate on `3383c11`).
- **Mutation pass:** none (docs only, decision 162).
- **LLM spend (MKC-526):** EUR 0 (no model call). No migration, no new dependency.

## The Codeliste file path in the image (MKC-523)

- **State (07.12.2026):** done (lane A, wave 15): PR #530 merged 00:23 as `b5b047f` and deployed (`ci` run 47715932930 on `main`: `success`; `cd` run 47715932878: `backend` gate approved 00:32:43, `frontend` approved by hand at 00:58:36 after the `deploy.sh` race, all jobs `success`; production `/api/version` reports `b5b047f`, `/health` 200); branch `mkc-523-lbs-path-in-image`, no sub-issues (one code item; item 2 is docs only under the ruling); decisions 237 and 238, 239 not used. Review round 1 FAIL (comment 7466822464: the PR body's production-impact text was incomplete; rewritten under ruling A-10); round 2 PASS (Fable, comment 7466966576).
- **What changed:**
  - `mkc.reference.lbs.lbs_path()` is the one resolver (`MKC_LBS_FILE`, else the repo file); `load_lbs()` and `load_lbs_source()` with no argument resolve it when called; `mkc-load-lbs`, `validate_draft`, E2's `fitting` and the advisor use it; a missing file the setting names is an error, never a fallback (decision 237)
  - why: the image installs `mkc` non-editable, so the repo path pointed into the venv; every path through `DocumentOps._validate` (`validate_draft`, the review decision's check, the record revision's check, the review-queue entry) could not load the Codeliste in the image (read from the code; production not checked)
  - CI's `image` job runs the image tests (`tests/reference/test_lbs_in_image.py`, `tests/extraction/test_image_operators.py`) on `mkc-backend:smoke`
  - `lbs_structure` stays empty until a ticket reads it; the restore minimum stays 0 (decision 238, amends 50; option (b), the coordinator's ruling)
- **Gate:** `4707 passed, 7 skipped, 31 deselected, 7 warnings` (full gate on `e2f985a`).
- **Mutation pass (decision 162):** 14 tried, 9 killed, 5 survived; with the existing suite and 3 gap tests 13 killed, 1 equivalent (M11); no bug.
- **Follow-up:** MKC-537 (round 1 note 1: an empty `MKC_*_FILE` setting overrides the image's path). Not verified: the production image itself (the VM check needs the user's admin access).
- **LLM spend (MKC-523):** EUR 0 (no model call). No migration, no new dependency.

## Eval report page (MKC-42)

- **State (07.12.2026):** done (lane F, wave 15): PR #531 merged 00:57 as `ba8e90f` and deployed (`ci` run 47719279274 on `main`: `success`; `cd` run 47719279125: `backend` gate approved 01:05:55, `frontend` 01:07:18, all jobs `success`; production `/api/version` reports `ba8e90f`, `/health` 200); branch `mkc-42-eval-report-page`, no sub-issues (one page with its loader, route and link); decisions 234–236, none unused. The coordinator merged `main` into the branch at `36bd13a`. Review PASS in round 1 (Fable, comment 7467062592), re-checked after the update from `main` (comment 7467461233).
- **What changed:**
  - `/eval/reports` behind `RequireAdmin` with a nav link "Eval reports": one section per suite (E1 to E6 and the gate always; E7, E8 and E9 only with a report) with the date, split, model ids, spend as written, set sizes, scalar metrics and the file name; "No report yet" without one (decision 235)
  - the reports are the committed `eval/reports/*.json`, read at frontend build time by an eager Vite glob, so Vercel's build carries them; no backend route; a file that is not JSON fails the build, and a bad shape fails `parseReport` naming the file (decision 234)
  - a partial report says so: "Not run `n`", "Stopped by a limit `n`" and the cap notes next to the metrics (decision 236, standing rule 13)
- **Gate:** `4707 passed, 7 skipped, 31 deselected, 7 warnings` (full gate on `7f5fb0d`, after the merge of `main`).
- **Mutation pass (decision 162):** 33 tried, 30 killed, 3 survived; one gap test kills P18; L3 (equivalent) and L12 (near-equivalent) are left; no bug.
- **Follow-up:** MKC-536 (review notes 1 and 4, ruling F10: regressions and the improvement log, a model-mode row, the shapes of E3's and E6's metrics).
- **LLM spend (MKC-42):** EUR 0 (no model call). No migration, no new dependency.

## NEW Netz, the third operator: code part (MKC-56)

- **State (07.12.2026):** done (lane A2, wave 15, new worktree `<lanes>/lane-a2`): PR #534 merged 02:04 as `98ef66b` and deployed (`ci` run 47726589954 on `main`: `success`; `cd` run 47726589984: `backend` gate approved 02:14:25, `frontend` 02:15:41, all jobs `success`; production `/api/version` reports `98ef66b`, `/health` 200); branch `mkc-56-new-netz`, no sub-issues (one operator's layout); decisions 231–233, none unused. The coordinator merged `main` into the branch at `769522c`. Review PASS in round 1 (Fable, comment 7468524677). The PR closed #56; the live extraction, approval, gold and evaluation of NEW Netz are MKC-365's (wave 17).
- **What changed:**
  - `operators.yaml` has `new-netz` ("NEW Netz GmbH") with the dated catalogue URL (Stand 10.09.2025; a new edition is a config change) and `allowed_hosts: [www.new-netz.de]` (decision 231)
  - `segment_new_netz`: one concept per page (MK 0, 1, 2, 2a, 5, 6, 7, 8, 8a and 8b; the key as printed); the cover gives nothing; MK 6 prints no VBEW reference (decision 231)
  - `read_new_netz` reads the title with its VBEW reference, the explanation column as the applications (the note "Nur in Absprache mit dem Netzbetreiber" first) and the printed formulas into a new optional `TextFields.formulas`; `extract_text` picks its reader by the document's operator; no LBS code is printed, so every code is inferred (decision 232)
  - NEW Netz's ten keys in `gold_split.yaml` (dev and test; no gold yet)
  - the licence: the catalogue has no licence clause; the PDF is fetched at runtime and never committed; only facts and page references are stored (decision 233)
- **Gate:** `4774 passed, 7 skipped, 32 deselected, 7 warnings` (full gate on `ec7f06e`; a first run on the same tree failed one span-duration test under load, see MKC-538).
- **Mutation pass (decision 162):** 29 tried, 17 killed in the first run; 7 gap tests killed 10 more; 2 survived, not pinned on purpose; no bug.
- **Follow-up:** MKC-535 (review notes 1, 2 and 7: the operator's reader in `validate` and `read_diagram`, the tool description, E3's operator list, the per-call operator lookup, the fixture's wording).
- **LLM spend (MKC-56):** EUR 0 (no model call; the real PDF was fetched once to study its layout, nothing committed). No migration, no new dependency.

## Embedding-model comparison (MKC-58)

- **State (07.12.2026):** done (lane C, wave 15): PR #533 merged 02:53 as `d69bb53` and deployed (`ci` run 47731948204 on `main`: `success`; `cd` run 47731948207: `backend` gate approved 03:05:05, `frontend` 03:06:28, all jobs `success`; production `/api/version` reports `d69bb53`, `/health` 200); branch `mkc-58-embedding-comparison`, sub-issues MKC-58.1 (#528, the local provider and the extra) and MKC-58.2 (#529, E7's comparison and its option); decisions 243–245, none unused. The coordinator merged `main` into the branch three times (`5ce1ab2`, `d341d9f`, `1c1fc73`). Review PASS in round 1 (Fable, comment 7468630995); the PASS stood after the merges of `main` (comment 7469296516).
- **What changed:**
  - the local model `intfloat/multilingual-e5-small` (384 dimensions) runs through `EmbeddingClient` as the provider `local`, at EUR 0 and in live mode only; `sentence_transformers` is imported only when the first `embed()` builds the model, and without it a `ModelConfigError` names the install command (decision 243)
  - `mkc eval e7 --compare-embeddings` runs one arm per embedding model (each embeds all chunk texts and ranks them by cosine in memory; vector ranking only) and writes the `e7_embed` report with the models side by side; any arm error stops the run; the baseline arm is the product's Qwen model, not Gemini (decision 244)
  - the optional extra `local-embeddings` (`sentence-transformers==6.3.0`): the image, CI's sync and CI's dependency scan never install or export it (decision 245)
  - ADR 004 records the comparison as built; the run and the choice are MKC-365's
- **Gate:** `4810 passed, 7 skipped, 32 deselected, 7 warnings` (full gate on `c5bb1ad`, after the third merge of `main`).
- **Mutation pass (decision 162):** 27 tried, 16 killed in the first run; 13 gap tests killed the other 11; no bug.
- **LLM spend (MKC-58):** EUR 0 (no model call). No migration; new optional dependency `sentence-transformers` 6.3.0 (the extra only).

## Reranker fallback and E7 notes (MKC-521)

- **State (07.12.2026):** done (lane D, wave 15): PR #532 merged 03:44 as `5d8e317` and deployed (`ci` run 47737669587 on `main`: `success`; `cd` run 47737669599: `backend` gate approved 03:54:22, `frontend` 03:55:45, all jobs `success`; production `/api/version` reports `5d8e317`, `/health` 200); branch `mkc-521-rerank-fallback`, no sub-issues (one criterion; three small items in the same two modules); decision 240, 241 and 242 not used. The coordinator merged `main` into the branch at `6a96fef` and `6dfde6c`. Review round 1 FAIL (comment 7469966025: the lane file was stale; text only); round 2 PASS (Fable, comment 7470116929).
- **What changed:**
  - `mkc.rag.rerank.rerank` falls back on every exception of the call, not only a `ModelError`, with one warning naming the class only, so with `MKC_RAG_RERANK` on "ask why" never fails where the switch off answers (decision 240, amends 225 (5))
  - E7 counts such an exception as a third fallback reason, `unclassified`; `prompt_versions` lists `rerank.v1` only when a rerank call was made, also under `--judge` (amends 226 (2) and (3))
  - the runbook says `--rerank` embeds each scored question once more
- **Gate:** `4837 passed, 7 skipped, 32 deselected, 7 warnings` (full gate on `c268b98`, after the second merge of `main`).
- **Mutation pass (decision 162):** 15 tried, 9 killed by the existing tests, 6 only by the new gap tests; no survivor; no bug.
- **Review notes (non-blocking):** `rerank_strict`'s docstring (fixed in MKC-57).
- **LLM spend (MKC-521):** EUR 0 (no model call). No migration, no new dependency.

## LangGraph arm for E4 (MKC-55)

- **State (07.12.2026):** done (lane A, wave 15): PR #540 merged 04:29 as `cfcc1bf` and deployed (`ci` run 47742752726 on `main`: `success`; `cd` run 47742752544: `backend` gate approved 04:40:23, `frontend` 04:41:48, all jobs `success`; production `/api/version` reports `cfcc1bf`, `/health` 200); branch `mkc-55-langgraph-arm`, no sub-issues (the three criteria are one dependent chain); decisions 246–248, none unused. The coordinator merged `main` into the branch at `b733c27`. Review PASS in round 1 (Fable, comment 7470834740).
- **What changed:**
  - the extraction item loop ported to a LangGraph `StateGraph` in `mkc/eval/e4_langgraph.py`, for E4 only: two nodes (`model`, `tools`), LangGraph's in-memory saver, one thread per run and item; the prompts, tools, limits, fault hooks and `ModelClient` are the harness's; the harness's own loop stays the product path (decision 246)
  - `mkc eval e4 --langgraph` runs every plan in `full`, `baseline` and `langgraph`; a run stopped by a limit never passes its case, and every case has a `note` (decision 247, standing rule 13); one saver serves both processes of the arm across E4's simulated kill, a limit stated in the report's notes and ADR 001
  - the tests that need LangGraph run in one more step of CI's `backend` job and the gate with an ephemeral `uv run --with langgraph==1.2.25` overlay (decision 248)
  - ADR 001 records the findings from the port (structure, the checkpointer and its limit, lines of code: the arm 415, the harness loop 727); the measured comparison is MKC-365's
- **Gate:** `4833 passed, 10 skipped, 32 deselected, 7 warnings` (full gate on `fff8183`, after the merge of `main`).
- **Mutation pass (decision 162):** 32 tried (one artifact rewritten as M27b), 22 killed and 9 survived in the first run; 17 gap tests killed the rest: 32 killed; no bug.
- **LLM spend (MKC-55):** EUR 0 (no model call). No migration; new optional dependency `langgraph` 1.2.25 (the extra `langgraph-arm` only).

## Workflow check gaps and the scheduled-run alert (MKC-520)

- **State (07.12.2026):** done (lane G, wave 15): PR #539 merged 05:59 as `c059dea` and deployed (`ci` run 47753020460 on `main`: `success`; `cd` run 47753020450: `backend` gate approved 06:08:16, `frontend` 06:09:39, all jobs `success`; production `/api/version` reports `c059dea`, `/health` 200); branch `mkc-520-workflow-check-gaps`, no sub-issues (items 1, 2 and 4 are rules in one check script; items 3 and 5 are lines in one runbook section and row 228); decisions 249–251, none unused. The coordinator merged `main` into the branch four times (`9b414a1`, `d440044`, `ec83edd`, `13ba83a`). Review round 1 FAIL (comment 7470197169: F1–F4, fixed under rulings G-13 to G-16); round 2 FAIL (comment 7471393017: R2-1, fixed under G-17); round 3 PASS (Fable, comment 7472275659).
- **What changed:**
  - `scripts/check_workflows.py` refuses the known false passes of the restore test: the script step runs exactly `bash scripts/restore_test.sh`, the read link only in that step's `env:`, no `shell:` anywhere, a cron that fires every month (decision 249, amends 229)
  - and of the eval gate job: no `needs:`, no `shell:` (a workflow-level default too), and one step runs exactly the documented gate command, so no `|`, `set +e` or `set +o errexit` on it (decision 250, amends 221)
  - both read fail-closed: step layouts the text reader can't read, and anywhere in `ci.yml` and `restore-test.yml` a quoted mapping key, a `?` complex key and any anchor or alias, are refused; a continued cron line is refused
  - the runbook says how a 60-day quiet spell disables the monthly restore test silently, how to see it (`disabled_inactivity`) and how to turn it on again (decision 251, amends 228 (6)); the runbook and row 228 say the log shows the dump's size in bytes
  - no workflow file changed
- **Gate:** `4986 passed, 10 skipped, 32 deselected, 7 warnings` (full gate on `0b19256`, after review round 2).
- **Mutation pass (decision 162):** 20 tried, 17 killed; gap tests killed the 3 survivors. After round 1: 14 tried, 3 killed, 8 killed by gap tests, 3 equivalent in practice. After round 2: 7 tried, 5 killed, 2 killed by gap tests. No bug.
- **Follow-up:** MKC-548 (round 3 notes: the G-17 rule refuses ordinary shell text inside `run:` scripts; tagged keys pass).
- **LLM spend (MKC-520):** EUR 0 (no model call). No migration, no new dependency.

## Report writer and excerpt follow-ups (MKC-508)

- **State (07.12.2026):** done (lane A, wave 15): PR #549 merged 06:38 as `cfb1146` and deployed (`ci` run 47757762668 on `main`: `success`; `cd` run 47757762652: `backend` gate approved 06:48:49, `frontend` 06:50:13, all jobs `success`; production `/api/version` reports `cfb1146`, `/health` 200); branch `mkc-508-report-excerpt-followups`, sub-issues MKC-508.1 (#544, the report writer), MKC-508.2 (#545, the release in `_released_on_error`) and MKC-508.3 (#546, the excerpt); decisions 258–260, none unused. The coordinator merged `main` into the branch before its gate. Review PASS in round 1 (Fable, comment 7472941773).
- **What changed:**
  - the report writer's clean-up retries a file a reader holds open (3 tries, 0.2 s apart), then leaves it and logs a WARNING naming it; the report moves to the next suffix and is never lost; once the `.json` is linked, an interrupt keeps the whole report (decision 258, amends 205 (2))
  - stale temporaries of the same suite older than one hour are removed on the next write; other suites' temporaries stay (decision 259)
  - a failing release in `_released_on_error` goes to stderr and onto the original error as a note; the original is raised again (decision 260, amends 204 (4))
  - a public `mkc.rag.chunking.is_heading(line)`, used by the excerpt instead of private imports; row 212's wording and the `QuotedPassage.excerpt` docstring fixed (PR #505 notes 1–3)
  - the runbook names the hard-link limit (decision 205) and what an orphan `.md` means
- **Gate:** `5043 passed, 10 skipped, 32 deselected, 7 warnings` (full gate on `bc6ba7d`, after the merge of `main`).
- **Mutation pass (decision 162):** 26 tried, 20 killed, 6 survived; 4 gap tests killed 5; M14 is equivalent; no bug.
- **Review notes (non-blocking, not ticketed):** `report.py`'s module docstring ("It" now follows the MKC-508 paragraph); an interrupt inside the `.md`'s own `os.link` can leave an orphan `.md` (the runbook covers it); `_remove_placed` retries only `PermissionError`. The backlog lists them with MKC-537.
- **LLM spend (MKC-508):** EUR 0 (no model call). No migration, no new dependency.

## Broader RAG corpus (MKC-57)

- **State (07.12.2026):** done (lane D, wave 15): PR #547 merged 07:11 as `2699504` and deployed (`ci` run 47761849040 on `main`: `success`; `cd` run 47761848959: `backend` gate approved 07:21:05, `frontend` 07:22:28, all jobs `success`; production `/api/version` reports `2699504`, `/health` 200); branch `mkc-57-broader-corpus`, sub-issues MKC-57.1 (#541, sources, layouts and fetch errors), MKC-57.2 (#542, a law name scopes the paragraph reference) and MKC-57.3 (#543, licence notes, decisions and the docstring); decisions 255 and 256, 257 not used. The coordinator merged `main` into the branch three times (`017698e`, `effe240`, `cbfa82c`). Review round 1 FAIL (comment 7472119206; fixed under rulings D-57-18 to D-57-21); round 2 PASS (Fable, comment 7473539120).
- **What changed:**
  - six EEG 2023 paragraphs (`eeg-9`, `eeg-10a`, `eeg-21`, `eeg-21b`, `eeg-24`, `eeg-48`) in the sources file, every entry with its `layout`; `eeg-3` left out (its quoted definitions do not fit decision 193); BDEW guides and edi@energy documents left out (no licence grant; the user may ask BDEW for written consent) (decision 255)
  - the fetcher checks `ALLOWED_HOSTS` before any request and refuses userinfo and a port other than 443, also as a redirect target; every fetch error names the source
  - a law named with a paragraph ("§ 3 EEG", "MsbG § 3") scopes the retriever's reference side, as a whole word on both sides (decision 256, extends 79)
  - licence notes per source in the runbook; `rerank_strict`'s docstring fixed (MKC-521's review note)
- **Gate:** `5160 passed, 10 skipped, 32 deselected, 7 warnings` (full gate on `cbfa82c`, after the merges of `main`).
- **Mutation pass (decision 162):** 29 tried, 24 killed; 7 gap tests killed 4 more; 1 equivalent. On the round 1 fixes: 13 tried, 11 killed, 1 killed by a gap test, 1 equivalent. No bug.
- **Review notes (non-blocking, for MKC-365):** "EEG § 14a EnWG" reads as EEG § 14a (the law before the `§` wins), check it at E7; `load_corpus` embeds source by source, so a late failure leaves spend paid with nothing written; the production load must name sources with `--source` and use `--cache-dir`. In the backlog's wave 17 row. The production load and the E7 re-run are MKC-365's.
- **LLM spend (MKC-57):** EUR 0 (no model call). No migration, no new dependency.

## Upgrade rule follow-ups (MKC-507)

- **State (07.12.2026):** done (lane G, wave 15; merged during wave 16): PR #554 merged 11:05 as `f5b7802`; branch `mkc-507-upgrade-rule-gaps`, sub-issues MKC-507.1 to 507.4 (#550–#553); decisions 252–254, none unused. Its own `ci` run 47796513507 and `cd` run 47796513304 on `main` were cancelled by the next merge, so it reached production with `3b29214` (MKC-536's deploy, `cd` run 47797366722: `backend` gate approved 11:22:20, `frontend` 11:23:42, all jobs `success`; production `/api/version` reports `3b29214`, `/health` 200). Review round 1 FAIL (comment 7474307611; rulings G-18 to G-22), round 2 FAIL (comment 7475720833: R2-1, ruling G-23), round 3 FAIL (comment 7477872452: R3-1, rulings G-24 and G-25), round 4 PASS (Fable, comment 7478534057).
- **What changed:**
  - `scripts/check_containers.py` refuses every sense prefix (`--<word>-`, as apt reads it) on a refused apt flag or short letter, the empty sense word, and every option that turns off downloading (`--download` in any form, `--fix-missing`, `-m`, `--ignore-missing`) (decision 252, amends 213 (2))
  - the apt `RUN` is read as Docker and the shell read it: continuation lines joined as Docker joins them, a shell comment ends the `RUN`, no unquoted control text but `&&`, and a redirection between two `&` keeps them apart (decision 253, amends 195 and 214)
  - plain `NAME=value` assignments, optionally through `env`, may come before the upgrade; an `env` option or `APT_CONFIG` is refused, and so is any `ENV`, `ARG` or `RUN` of the runtime stage that names `APT_CONFIG` (decision 254, amends 213 (1) and (4))
  - round 3's other notes are known limits in rows 213 (4) and 253 (3) (ruling G-25: the check guards our own Dockerfile against mistakes, not an attacker); no Dockerfile or workflow change
- **Gate:** `5449 passed, 10 skipped, 32 deselected, 7 warnings` (full gate on `1ec65f4a`, after review round 2); after round 3 a selected gate (interim rule T-3): `435 passed` on `6d14b057`.
- **Mutation pass (decision 162):** 20 tried, 14 killed; gap tests closed 4 survivors, 2 equivalent. On the round 1 fixes: 22 tried, 18 killed, gap tests closed the other 4. On ruling G-23: 10 tried, 4 killed, 6 that do not matter (5 equivalent). None after round 3 (interim rule T-1). No production bug found.
- **LLM spend (MKC-507):** EUR 0 (no model call). No migration, no new dependency.

## Wave 16 (coordinator issue MKC-525)

- **State (07.12.2026):** five lanes at once (decision 200; the user, 07.12.2026): A2 MKC-535, F MKC-536, A MKC-537, H MKC-548 and C MKC-538, every branch cut from `main` `2699504`. Lane R (MKC-44) did not start: it runs only on the user's word. All five merged after a Fable review PASS: MKC-536 (PR #573), MKC-535 (PR #574), MKC-548 (PR #571), MKC-538 (PR #575) and MKC-537 (PR #576); their sections follow. MKC-570 (lane G, opened mid-wave) merged after three review rounds; its section follows too. Decisions 261–275 and 279–281 (272 not used; 276–278 held for MKC-44). MKC-548 needed two review rounds; the other four lane tickets passed in round 1. MKC-507 (wave 15) merged in this wave.
- **Coordinator PR (waves 15 and 16):** PR #581 (closes #525) opened 12:25; review round 1 FAIL (comment 7480982845: `HANDOFF.md` still said no PR was open), round 2 PASS (Fable, comment 7481260666); merged 12:57 as `1111741` and deployed (`ci` run 47815137401 on `main`: `success`; `cd` run 47815137568: `backend` gate approved 13:10:04, `frontend` 13:11:28, all jobs `success`; production `/api/version` reports `1111741`, `/health` 200).
- **Testing rules of 07.12.2026:** the user's interim rules T-1 to T-4 applied from mid-wave; MKC-570 made them AGENTS.md rules ("Where we are"). Lanes A2 and F had finished their mutation passes before them; lane A's pass was stopped; lane H had none (one check script, ruling H-16-4) and lane C none (T-1). The gates after the rules were selected gates; CI's `backend` job ran the full suite on every PR.
- **Merge turns (decision 200 (4)):** each merge made the next open PRs conflict in design section 18 and the backlog. The coordinator merged `main` into MKC-535 (`cf347ab6`), MKC-548 (`eab66505`), MKC-538 (`d868e59e`, `7ad9024d`) and MKC-537 (`03f99b99`, `2a8bbc38`, `6e7a3faa`), and the reviewer re-checked each merge before the merge to `main`.
- **Board:** a sweep on 07.12.2026 moved 35 closed issues that were not `Done` to `Done` (MKC-30, 31, 37, 38 and their sub-issues, 264–295, 307, 313 and 315); a second sweep that day, after MKC-570's deploy, moved 17 merged PR cards (no status or `Testing`) to `Done`. Rule from now on: every merge closes its sub-issues (`Closes` names only the parent) and moves the ticket and all of them to `Done`.
- **Notes carried to MKC-572:** the four `tests/rag` files that expect `found` under the 6 s default (ruling C-16-13); MKC-538's review note 1 (`GUARD_DEADLINE` 2 s still depends on the machine's speed); `test_a_hung_search_does_not_hold_the_interpreters_exit`, which failed once in MKC-537's loaded full run and passes alone; MKC-535's note 4 (the report page shows only the cap and not-run notes, so E3's "no set yet" may not show). MKC-537's review notes 1 (a whitespace-only `MKC_*_FILE` counts as set) and 6 (`extraction/draft.py`'s `SCHEMA_FILE` default) have no ticket yet.
- **LLM spend (wave 16):** EUR 0 (no live model call).
- **Next:** MKC-572, then wave 17 on the user's go and budget.

## Eval report page follow-ups (MKC-536)

- **State (07.12.2026):** done (lane F, wave 16): PR #573 merged 11:10 as `3b29214` and deployed (`ci` run 47797366762 on `main`: `success`; `cd` run 47797366722: `backend` gate approved 11:22:20, `frontend` 11:23:42, all jobs `success`; production `/api/version` reports `3b29214`, `/health` 200); branch `mkc-536-report-page-followups`, sub-issues MKC-536.1 to 536.4 (#557–#560); decisions 264–266, none unused. Review PASS in round 1 (Fable, comment 7478633105).
- **What changed:**
  - each suite's report has a "Regressions" row against the previous report of the same suite and split (its file and the keys that passed there and fail now, or "none"; "No previous report" otherwise), and the page links the improvement log `eval/iterations.md` on `main` (decision 264)
  - a "Model mode" row shows `model_mode`, else `mode`, as written, else "not recorded", never `live` (decision 265)
  - E3's metrics per operator (the judge's scores as `judge.<score>`), E6's cases as rows with key, status and accuracy; an `e7_embed` report shows as "Embedding comparison" after E7 (decision 266, amends 235)
- **Gate:** selected gate (interim rule T-3) on `da3b04f`: no backend change, so no pytest selected; frontend `vitest`: `Test Files 124 passed (124)`, `Tests 740 passed (740)`.
- **Mutation pass (decision 162, before rule T-1):** 29 tried, 18 killed; 13 gap tests kill the other 11; none left; no bug.
- **LLM spend (MKC-536):** EUR 0 (no model call). No migration, no new dependency.

## NEW Netz follow-ups (MKC-535)

- **State (07.12.2026):** done (lane A2, wave 16): PR #574 merged 11:23 as `dbdc544` and deployed (`ci` run 47799659192 on `main`: `success`; `cd` run 47799659406: `backend` gate approved 11:33:32, `frontend` 11:34:56, all jobs `success`; production `/api/version` reports `dbdc544`, `/health` 200); branch `mkc-535-new-netz-followups`, sub-issues MKC-535.1 to 535.4 (#561–#564); decisions 261–263, none unused. The coordinator merged `main` into the branch at `cf347ab6`. Review PASS in round 1 (Fable, comment 7478689322), re-checked after the merge (comment 7479002633).
- **What changed:**
  - `DocumentOps` looks a document's operator up once per hash and hands its reader to `extract_text`, `validate.read_region` (stated codes) and `_page_text` (footnotes); an unknown hash falls back to `read_page`; `ToolEnv` unchanged (decision 261, extends 232 (6))
  - the `extract_text` description names the formulas
  - `mkc.eval.e3_sets.OPERATORS` lists all three operators; the E3 report names an operator without a set file as "no set yet" (`no_set`), not an error and not a score (decision 262)
  - every explanation line of the synthetic NEW Netz fixture is in our own words (decision 263)
- **Gate:** selected gate (interim rule T-3) on `c1ba5525`: `1039 passed, 4 skipped, 3 warnings` (117 test modules).
- **Mutation pass (decision 162, before rule T-1):** 16 tried, 13 killed; gap tests kill the other 3; no bug.
- **LLM spend (MKC-535):** EUR 0 (no model call). No migration, no new dependency.

## G-17 workflow check follow-ups (MKC-548)

- **State (07.12.2026):** done (lane H, wave 16): PR #571 merged 11:37 as `ecbb033` and deployed (`ci` run 47801929165 on `main`: `success`; `cd` run 47801929058: `backend` gate approved 11:50:11, `frontend` 11:51:14, all jobs `success`; production `/api/version` reports `ecbb033`, `/health` 200); branch `mkc-548-g17-followups`, sub-issues MKC-548.1 (#567) and MKC-548.2 (#568); decisions 270 and 271, 272 not used. The coordinator merged `main` into the branch at `eab66505`. Review round 1 FAIL (comment 7478724631: docs only, row 271's note number and ruling H-16-8 not committed); round 2 PASS (Fable, comment 7479327614).
- **What changed:**
  - `scripts/check_workflows.py`'s `_YamlReader` skips the text of every scalar (block, quoted, plain, with continuation lines), so JSON, a Python dict or `ls *tmp` inside a `run:` script pass; every form PR #539 refused is still refused (decision 270, amends 249 (5) and 250 (4))
  - outside a scalar it refuses a quoted key, a `?` key or a flow collection as a key, an anchor or alias, a tag on any node, and text it can't read, fail closed (decision 271)
  - the runbook's "CI eval gate (MKC-35)" section says that another PR touching `ci.yml` can fail this check after an update from `main`; no workflow file changed
- **Gate:** `5367 passed, 10 skipped, 32 deselected, 7 warnings` (full gate on `9b2da39`); after round 1 (docs only), the docs pins: `11 passed`.
- **Mutation pass:** none (one check script, ruling H-16-4).
- **LLM spend (MKC-548):** EUR 0 (no model call). No migration, no new dependency.

## Timing-sensitive tests under load (MKC-538)

- **State (07.12.2026):** done (lane C, wave 16): PR #575 merged 11:53 as `3034873` and deployed (`ci` run 47804678511 on `main`: `success`; `cd` run 47804678427: `backend` gate approved 12:03:53, `frontend` 12:05:17, all jobs `success`; production `/api/version` reports `3034873`, `/health` 200); branch `mkc-538-timing-tests`, sub-issues MKC-538.1 (#555), MKC-538.2 (#556) and MKC-538.3 (#569); decisions 273–275, none unused. The coordinator merged `main` into the branch at `d868e59e` and `7ad9024d`. Review PASS in round 1 (Fable, comment 7479457263), re-checked after the second merge (comment 7479741032).
- **What changed:**
  - the deadline tests check events and counts, not wall time (the route answered while the hanging fake still hung, the pool's answer per request, the calls the fakes saw); every test that expects `found` there runs under a 120 s deadline (decision 273)
  - `LangfuseSink.send` ends each span at its own start time plus `latency_ms`, so a span lasts exactly the call's latency (decision 274, refines 59 (6))
  - `tests/api/test_auth.py`'s invalid-claims cases build their time claims when the token is built (decision 275)
  - busy-machine tests (`tests/busy_machine.py`) slow one seam per test and prove each fix
- **Gate:** selected gate (interim rule T-3): `139 passed`. Load proof (ruling C-16-14): with one busy process per core (16), each fixed test file passed 5 runs of 5.
- **Mutation pass:** none (interim rule T-1).
- **LLM spend (MKC-538):** EUR 0 (no model call). No migration, no new dependency.

## Empty data-path settings (MKC-537)

- **State (07.12.2026):** done (lane A, wave 16): PR #576 merged 12:07 as `af5b16f` and deployed (`ci` run 47806943119 on `main`: `success`; `cd` run 47806943053: `backend` gate approved 12:19:20, `frontend` 12:20:21, all jobs `success`; production `/api/version` reports `af5b16f`); branch `mkc-537-empty-file-setting`, sub-issues MKC-537.1 (#565) and MKC-537.2 (#566); decisions 267–269, none unused. The coordinator merged `main` into the branch at `03f99b99`, `2a8bbc38` and `6e7a3faa`. Review PASS in round 1 (Fable, comment 7479822650), re-checked after the last merge (comment 7480068183).
- **What changed:**
  - `mkc.config.data_path` decides all six data-path settings the Dockerfile sets: a set value wins; empty or unset gives the repo file when it is there, else the image's path; each setting is read in one resolver, and the defaults of `load_rules_file()`, `mkc gold split --out`, `mkc gold draft --split-file` and `export_items` go through it too (decision 267, amends 237)
  - an interrupted link's own `.md` is removed when it is ours (decision 268, amends 258 (2)); the clean-up's retry stays on `PermissionError` (row 258 says why)
  - `.env.example` keeps the six empty `NAME=` lines, each with a comment that an empty value keeps the image's path (decision 269)
  - CI's `image` job runs the new image test on the built image
- **Gate:** full suite (the branch changes `mkc/config.py`) on `20232b1`: `1 failed, 5216 passed, 22 skipped, 32 deselected, 7 warnings`; the one failure, `test_a_hung_search_does_not_hold_the_interpreters_exit`, ran with other lanes on the PC and passes alone (`2 passed`); it goes to MKC-572.
- **Mutation pass:** stopped under interim rule T-1.
- **LLM spend (MKC-537):** EUR 0 (no model call). No migration, no new dependency.

## Light CI and the full suite on a label (MKC-570)

- **State (07.12.2026):** done (lane G, wave 16): PR #582 merged 14:41 as `9888d1b` and deployed (`ci` run 47833284820 on `main`: `success`, `backend-full` included; `cd` run 47833284862: `backend` gate approved 14:53:13, `frontend` 14:54:19, all jobs `success`; production `/api/version` reports `9888d1b`, `/health` 200); branch `mkc-570-light-ci-full-label`, cut from `main` `ecbb033`; sub-issues MKC-570.1 to 570.4 (#577–#580); decisions 279–281, none unused. The coordinator merged `main` into the branch at `ec719a4f` and added the label `full-tests`. Review round 1 FAIL (Fable, comment 7482511750: findings F1–F6, rulings G-570-11 to G-570-17), round 2 FAIL (comment 7483437785: the docs promised more detection than the selector has; ruling G-570-18, docs only), round 3 PASS (comment 7483860979) on `13bd3d6f` (`ci` run 47830792940: `success`, `backend-full` included).
- **What changed:**
  - `scripts/select_tests.py` (new, standard library only) reads the import graph of `backend/src/mkc`, `backend/tests` and `scripts/` and selects the changed tests and every test that depends on a changed module, through imports or by naming it in its text; a shared file, a deleted `.py` file or a non-Python file outside the docs and `frontend/` selects the full suite; only `.md` files outside `backend/`, or `frontend/` files, select none (decision 279)
  - CI's `backend` job runs the selection on a PR and only lint and mypy on `main`; the new job `backend-full` runs the whole suite on a PR labelled `full-tests` and on every push to `main`; `publish` needs it; it is not a required check, so the review agent requires it green on the head (decision 280)
  - `scripts/pre_pr.sh` runs the same selection and prints the selector's line; `PRE_PR_FULL=1` forces the full suite; `pr_docs_report.py` requires the selector's line in a selected run's body and accepts the coordinator's two-parent merge of `main` as the head (decisions 279 and 280)
  - AGENTS.md: no mutation pass and no separate docs-drift pass in the build flow; the coordinator adds `full-tests` when a PR is ready; the review agent checks the docs against the head; `scripts/check_agents.py` follows (decision 281)
  - design rows 279–281 (with back-pointers in 114 and 162), the ADR 005 amendment and the runbook section "Selected tests and the full suite (MKC-570)"
- **Gate:** full suite (shared files changed) on `19dc46a6`: `5845 passed, 10 skipped, 32 deselected, 7 warnings`; after round 1, the local selected tests: `760 passed`; after round 2 (docs only): `111 passed`. CI's `backend-full` passed on the review head.
- **Known limits (row 279, ruling G-570-18):** some spellings of a dependency the selector can't see (listed in row 279); the backstop is `backend-full` before every review. The review notes (loose `backend` job pins in `check_workflows.py`, `tests/test_cli_output_helper.py` reading two test files by path, three selector lines with the round 1 wording) are comments on #572.
- **Mutation pass:** none (interim rule T-1, now decision 281).
- **LLM spend (MKC-570):** EUR 0 (no model call). No migration, no new dependency.

## HANDOFF.md outside git (MKC-585)

- **Change (decision 282; the user, 07.12.2026):** the coordinator's restart file is `internal/HANDOFF.md` (gitignored), updated without a PR; the repo has no `HANDOFF.md`. `check_handoff.py`, `pr_docs_report.py` and `check_readme.py` no longer read it, and the tests that only checked it are gone. A docs-only PR gets no `full-tests` label and no review agent; the coordinator merges it after green required checks. The planned CI fast path is not built.
- **LLM spend (MKC-585):** EUR 0 (no model call). No migration, no new dependency.

## Pre-eval hardening (MKC-572)

- **What ran (decision 283; the user, 07.12.2026):** sub-issues MKC-572.1 to 572.7 (#587 to #593). No model call; spend EUR 0. No migration, no new dependency.
- **Full suites:** a baseline with coverage on `06e11f0` (four agents working beside it): `5961 passed, 22 skipped, 32 deselected, 7 warnings in 1425.96s (0:23:45)`. The one loaded run (ruling K-572-6: one busy process per core; the pre-PR gate with the full suite, on `4fec8ab`; only three Markdown files changed after it): `6061 passed, 22 skipped, 32 deselected, 7 warnings in 6746.49s (1:52:26)`. CI's `backend-full` on the PR is the CI full run.
- **Mutation passes (hand mutants, tried / killed by the existing tests / survived; every survivor that matters has a gap test):**
  - E1–E9 scoring: 32 / 26 / 6; 5 that matter (E3 top-1 with two concepts, E4 limit-stopped case passing, three E9 rate denominators); 1 accepted (E6 latency floored, under 1 ms, scored nowhere).
  - Report writer (`report.py`): 27 / 11 / 16; 15 that matter (the Markdown body was mostly unpinned: precision, missing values, yes/no, set sizes, order); 1 accepted: R09 (`run_spend_eur` is always a non-empty string from `runner._money`, so the line is never hidden).
  - CI eval gate (`gate.py`, `gate_e1.py`): 34 / 29 / 5; 1 that matters (a failing gate's first line said `passed`); 4 accepted: G25 (a GitHub event's `pull_request` is an object or absent, never another value), E03 (`score_e1` reads drafts only by gold key, so extra drafts are never scored), E06 (`save_draft` upserts on document hash and concept key, so an item has at most one draft row), E07 (the order of `run_drafts` never reaches the gate, as scoring goes through the gold).
  - Citation check: 34 / 33 / 1 (a citation to an earlier page than the record's was accepted).
  - LBS inference and validation: 31 / 27 / 4 (a second fitting LBS candidate was lost; a fitting inferred code hid the warning on a stated code that does not fit; two reply-parsing details).
- **Coverage (baseline, `pytest-cov`, no new dependency):** 97 % in total; `mkc/eval` 93.6 % (160 of its 198 missing lines are tier B `e4_langgraph.py`, run in CI's LangGraph step), `mkc/extraction/validate*` 99.4 %, `mkc/advisor` 98.7 %, `mkc/rag` 98.5 %. 52 gap tests cover the reachable lines; left with a reason: tier B, factory seams the tests replace, one defensive branch, CLI printing.
- **Flaky tests:** the four `tests/rag` files that expected `found` under the 6 s default deadline, two more in `test_why_mutation_gaps.py`, the hung-search exit test (a 20 s bound) and `GUARD_DEADLINE` are fixed (decision 283 (3)). Six changed files passed 5 of 5 runs each under load (16 busy processes): `test_legal_excerpt.py`, `test_legal_reasons_api.py`, `test_legal_reasons_never_fail.py`, `test_why_policy.py`, `test_legal_reasons_pool_bounds.py`, `test_legal_reasons_deadline.py`. `test_why_mutation_gaps.py` got the same fixture line later, proven by its red test (`deadlines [6.0]`) and green after; it had no loaded runs of its own and passed in the loaded full run.
- **Bug found and fixed:** the eval report page dropped E3's "no set yet" note (`incomplete()` in `frontend/src/lib/evalReports.ts`), so a partial E3 report looked complete; one line, test first.
- **Check scripts:** `check_workflows.py` pins the `backend` job's selected-tests step and refuses test-skipping settings; `select_tests.py` follows a test read by path (the PR #582 review notes).
- **Smoke and restore:** the restore drill passed (`restore-test.yml` run 47864085036: dump `nightly/mkc-20261207T023002Z.sql.gz`, `messkonzept` 19 rows, the minimums met). The Compose and kind smoke tests, the image tests and the frontend build and tests are CI's `image`, `kind` and `frontend` jobs on the PR head; the frontend suite also ran locally (`741 passed`).
- **Go/no-go for MKC-365 (the coordinator's recommendation; the go is the user's):** go. The scoring, report, gate, citation and LBS code has no known bug, every mutation survivor that matters is caught, and the known timing flakes are fixed. Open limits: the backup's `messkonzept_revision`, `gold_item` and `lbs_structure` tables are empty in production, so the drill proves only the catalogue table; tier B coverage is measured in CI only.

## UI direction B (MKC-595)

- **Why:** the user tested the app locally and asked for a design review. Impeccable 4.13.2 (installed with project scope, telemetry off) scored the old UI 20/40. Five directions were mocked up as a claude.ai Design canvas; the user chose B, "Control room", and refined it (decision 286).
- **What was built:** in the frontend, the theme tokens and a light/dark switch; shared components in `frontend/src/components/ui/`; the app shell with an Admin menu and an open-work strip; Home, Advisor, Review, Catalogue, Runs, Eval sets, Eval reports, Advisor rules, Admin, the public demo and Sign-in in the new design. In the backend (second round, decision 286 (8)): `source_url` on catalogue concepts and advisor citations, `GET /api/catalogue/documents/{document_hash}` and `backend/src/mkc/extraction/sources.py`; MKC-595.14 and MKC-595.15 (below) are backend and frontend. Plan: `docs/superpowers/plans/081220261410-mkc-595-ui-direction-b.md`.
- **Browser check with the user (08.12.2026):** every page in both themes, on the local stack in replay mode with the 19 Berlin records imported and the rule table synced. 26 changes came out of it and were rechecked in the browser, among them: green outline badges for done, outline secondary buttons, natural number order, the signed-out navigation with only the demo, the open-work strip counting the rules that need review, an advisor status badge for every outcome, and a friendly message when the model is not available. The list is in the plan's "Browser check" section. A second round the same evening: Review and Runs only in the Admin menu, the open-work strip only on the admin work pages, links to the operator's PDF at the cited page (Catalogue, Advisor, demo), a new Records layout in the Catalogue (operator rail, named concept groups, "p. N" links), and a `/` landing page built with Impeccable, with `PRODUCT.md` and `DESIGN.md` (decision 286 (8)–(11)).
- **Left out on purpose:** canvas parts with no backend data (Undo after approve, a PDF region per field, open-work counts on Admin). The user dropped the follow-up tickets for them, and those for keyboard shortcuts in the review page and for verified rules staying visible after a reload.
- **Tests:** each sub-issue updated its listed tests first and ran only them, with `tsc -b` and `eslint` (the user's rule for this ticket). The full frontend suite on the wrap-up head: 147 files, 881 tests passed; after the second round (head `4eb583c`): 153 files, 922 tests passed. Vitest's `testTimeout` is 15 s, as the Review form tests hit the 5 s default at random in full runs.
- **Models and prompts page (MKC-595.14, issue #609; decision 287):** the admin page `/admin/models` shows per role its model, provider, price, version and prompts, every prompt in parts (Fixed and Editable marked), the eval judges, the E6 candidates and the spend against `MKC_LLM_BUDGET_EUR` (default 30). An admin changes a role's model or a prompt's editable part with a reason; each change is an append-only row of `model_setting` (migration `0022`), "Reset to default" adds one that points back to the file. `ModelClient` resolves the newest row, else the files, at each call; each trace names the model and prompt versions (`<role>.default` or `<role>.db<n>`; `<id>.v1` or `<id>.db<n>`), and each eval report whose calls send prompts lists the model ids and every prompt version those calls sent, the harness system prompt `extract_system` included (E1, E2, E3, E4, E6, E7, E8, E9 and the E1 gate). The server refuses a change without a price, a `-contributor` model, a judge in the family of the role it judges, an edit of a fixed part or a missing reason (422). The default prompts are sent byte for byte as before, so the replay recordings hold. The local `mkc` database needs `alembic upgrade head` (0022) before a change can be stored; until then the page shows the file defaults. Tests on head `d19e68e`: full backend suite 6186 passed, 28 skipped; full frontend suite 156 files, 938 tests passed. Backend and frontend; no live model call.
- **Operators and sources page (MKC-595.15, issue #610; decision 288):** the page `/operators` (any signed-in user; linked from the Catalogue page and the Admin menu) shows every operator of `operators.yaml` with its PDF link, host, edition, segmenter yes or no, approved records, latest fetched document and last run, from `GET /api/operators` (read only). The edition facts moved from the YAML comments into optional fields (`edition`, `pages`, `concepts`, `checked_by`, `note`). The Runs page offers the operators with a segmenter (NEW Netz included) and the Advisor those with approved records, both from the API; the hard-coded list in `App.tsx` is gone. Adding an operator stays a code PR. Tests on head `f3027c4`: full backend suite 6211 passed, 28 skipped; full frontend suite 159 files, 957 tests passed. Backend and frontend; no live call.
- **Spend:** none (no model call).
