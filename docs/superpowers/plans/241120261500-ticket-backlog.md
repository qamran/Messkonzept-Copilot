# Messkonzept-Copilot: ticket backlog (implementation plan)

> **For agentic workers:**
>
> - The **development agent (Claude Opus 5.5)** pulls one ticket at a time from the public Projects board (ADR 005). It turns the ticket into issues and sub-issues with a detailed test-first plan (superpowers:writing-plans, saved as `docs/superpowers/plans/<ddMMyyyyHHmm>-mkc-<n>-<slug>.md`), and implements it with superpowers:test-driven-development.
> - The **review agent (Fable)** checks the PR against the ticket's **success criteria** before merging.
> - Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Messkonzept-Copilot as designed. It extracts grid operators' Messkonzept PDFs into approved, LBS-keyed records through a custom agent harness, and gives household site advice with citations. It is deployed with CI/CD and measured by evaluations E1–E8.

**Architecture:**

- **Backend:** FastAPI API + a single-replica harness worker (one image) on k3s, with state in Supabase Postgres/Storage.
- **Frontend:** React on Vercel.
- **Harness:** a code-driven durable queue with a model-driven tool loop per item, turn-level checkpoints, approvals, limits and traces.
- **LangChain** is used only for model and tool plumbing.

**Tech stack:**

- **Backend:** Python 3.12, uv, FastAPI, Pydantic v2, SQLAlchemy + Alembic, pdfplumber, PyMuPDF, LangChain chat models, langchain-typesafe, pytest
- **Frontend:** React + Vite + TypeScript + shadcn/ui, Clerk
- **Data:** Supabase (Postgres, pgvector, Storage)
- **Observability:** Langfuse
- **DevOps:** Docker, GitHub Actions, GHCR, Helm, kind, k3s (Oracle Always Free ARM), Vercel

**Spec:** `docs/superpowers/specs/241120261330-messkonzept-copilot-design.md` (approved 24.11.2026), with ADRs 001–005 in `docs/adr/`.

## Global Constraints

These apply to every ticket.

- **Commits:** atomic, under 200 lines where possible. Format: `MKC-<n>: <summary>` plus the trailer `Refs: qamran/Messkonzept-Copilot#<issue>`.
- **Branches:** one per ticket, `mkc-<n>-<slug>` from `main`. PRs only; no squash merges; no force-push to `main`.
- **Pushes:** after a merge, `main` is pushed to both `origin` (qamran/Messkonzept-Copilot) and `turing` (the Turing submission repo).
- **Tests first:** every code change starts with a failing test (TDD). CI must be green before merge.
- **Never committed:** operator PDFs, BDEW/edi@energy documents, real customer data, secrets. Tests use synthetic PDFs generated in the test, or live fetches marked `@pytest.mark.live`.
- **hupe1980/mako** is not used in any form (code, data model, ideas).
- **Models:** all calls go through `ModelClient` (or `DecisionClient` for decisions, `EmbeddingClient` for embeddings). OpenRouter is the default, with data collection denied (no zero-data-retention routing since decision 298). Gemini free tier only for public or synthetic input.
- **The model never gets side-effect tools.** Run-level operations (`fetch_document`, `segment_document`, `enqueue_approval`, `commit_record`) are harness code.
- **Docs stay current:** a ticket that changes a decision updates the design doc's decision log, the matching ADR (or a new one, file prefix `ddMMyyyyHHmm-`) and `docs/241120261430-project-status.md` in the same PR.
- **Budgets:** LLM spend per provider (decision 295, replacing €20–30 in total): OpenRouter USD 20 (hard), Meta USD 50, Claude API USD 10 (the E6 judge, and the calibration grading of decision 305), Gemini free tier; the user's verification time 10–12 h in total. Every evaluation ticket records its spend in the status doc.
- **No Streamlit, no LangGraph** in the build (LangGraph only in optional MKC-55).

## Review Focus

Failure modes the spec implies that no feature list names explicitly. Each has a test in the ticket that owns it.

1. **The operator republishes the PDF at the same URL** (new edition, different hash). The run must record the new hash, never mix records from two editions, and flag the change. Test in **MKC-21**.
2. **Out-of-scope or unexpected advisor input** (English text, a balcony PV plug-in, a commercial site, an empty description). Expected: a clear "not covered, clarify with the operator", never a forced match. Test in **MKC-36**.
3. **The same draft approved twice** (two browser tabs, double click, a retry after a timeout). Expected: exactly one commit. Test in **MKC-30**.
4. **Supabase paused or unreachable** during a run. Expected: the worker backs off, the run shows `waiting_for_database`, no state is lost, and it resumes when the database is back. Test in **MKC-17**.
5. **The model asks for a tool that doesn't exist, or one from the run-level set, with plausible arguments.** Expected: a structured error to the model, counted in the trace, nothing executed. Test in **MKC-14**.

## Parallel lanes and waves

Added 27.11.2026 by MKC-168 (decision 61, plan `docs/superpowers/plans/271120261901-parallel-lanes.md`). Tickets run in parallel lanes; each lane owns its package. Inside a lane, tickets run in order. A ticket that can be built in a lane is built now, whatever its phase (the user's choice). The dependencies below still hold: a lane whose next ticket waits on another lane pauses.

| Lane | Tickets, in order | Owns (new code) | Waits on another lane |
|---|---|---|---|
| A. Extraction | MKC-21 → MKC-22 → MKC-23 → MKC-25 → MKC-26 → MKC-28 → MKC-29 → MKC-30 → MKC-31 → MKC-288 (wave 10) → MKC-32 (wave 11) → MKC-436 → MKC-457 (wave 12) → MKC-487 (wave 13) → MKC-34 (wave 14) → MKC-523 → MKC-55 → MKC-508 (wave 15) → MKC-537 (wave 16) | `mkc/extraction/`, the item tools in `mkc/harness/registry.py`, `backend/data/operators.yaml`, the review queue and commit (MKC-29, MKC-30), `mkc/eval/e4.py` (MKC-32), `mkc/eval/e6.py` and `eval/e6/` (MKC-34), `mkc/reference/` (MKC-523), `mkc/eval/e4_langgraph.py` (MKC-55) | none |
| A2. SachsenNetze, gold and NEW Netz | MKC-27 → MKC-24 → MKC-56 code part (wave 15) → MKC-535 (wave 16) | `mkc/extraction/sachsen*.py`, the gold tooling, `mkc/extraction/new_netz*.py` (MKC-56); for MKC-535 the lines in lane A's files its scope names, by the coordinator's grant | MKC-27 on A (MKC-21); MKC-24 on A (MKC-23) |
| B. Advisor | MKC-36 → MKC-37 → MKC-38 → MKC-317 → MKC-311 (wave 10) → MKC-39 (wave 11) → MKC-393 (wave 12, for lanes A and B) → MKC-488 (wave 13) | `mkc/advisor/`, advisor API routes, advisor UI pages, `mkc/eval/e3*.py` and `eval/e3/` (MKC-39) | MKC-37 waits on A (MKC-30) |
| C. Decision layer | MKC-46 → MKC-47 → MKC-48 → MKC-355 (wave 11) → MKC-440 → MKC-452 (wave 12) → MKC-58 (wave 15) → MKC-538 (wave 16) | `mkc/decision/` (`DecisionClient`), `mkc/api/eval_sets.py` and the eval sets page (MKC-355), `mkc/eval/e7_embed.py` and the local embedding provider (MKC-58); for MKC-538 the timing tests it names and the span's duration in `LangfuseSink.send`, by the coordinator's grant | MKC-47 waits on B (MKC-36) and A (MKC-26); MKC-48 on MKC-31 (eval runner, built in lane A, wave 8) |
| D. RAG | MKC-49 → MKC-50 → MKC-51 → MKC-367 (wave 10) → MKC-52 (wave 11) → MKC-392 → MKC-394 (wave 12) → MKC-490 (wave 13) → MKC-59 (wave 14) → MKC-521 → MKC-57 (wave 15) | `mkc/rag/`, corpus loader, retriever, `mkc/eval/e7*.py` and `eval/e7/` (MKC-52) | MKC-51 waits on B (MKC-38) |
| E. Runs page (wave 9) | MKC-40 | the runs routes in `mkc/api/runs.py` and the runs-page router, `mkc/harness/start.py`, the runs UI pages | none (MKC-30, MKC-19, MKC-11 done) |
| F. Catalogue view, public demo and eval report page (waves 9, 11 to 16) | MKC-41 → MKC-43 (wave 11) → MKC-438 (wave 12) → MKC-485 (wave 13) → MKC-42 (wave 15) → MKC-536 (wave 16) | `mkc/api/catalogue.py`, the catalogue UI page, `mkc/api/public.py` and the demo page (MKC-43), the eval report page and `frontend/src/lib/evalReports.ts` (MKC-42) | none (MKC-30 done) |
| G. Process (waves 9 to 16) | MKC-334 → MKC-305 → MKC-360 → MKC-310 → MKC-391 → MKC-431 (wave 11) → MKC-439 → MKC-402 → MKC-448 (wave 12) → MKC-492 → MKC-494 → MKC-497 (wave 13) → MKC-60 (wave 14) → MKC-520 → MKC-507 (wave 15) → MKC-570 (wave 16, done) | `scripts/pr_docs_report.py`, `scripts/check_workflows.py`, `scripts/check_vercel.py` and `frontend/vercel.json` (MKC-431), the CI and CD workflow steps its tickets name, `scripts/select_tests.py` (MKC-570) | none |
| H. Safeguards (waves 11 to 16) | MKC-33 (wave 11) → MKC-437 (wave 12) → MKC-486 (wave 13) → MKC-35 (wave 14) → MKC-548 (wave 16) | `mkc/eval/e5*.py`, `backend/tests/safeguards/`; in lane A's harness only the cap on one reply's tool calls (`loop.py`, decision 158); the CI eval gate `mkc/eval/gate*.py`, `eval/gate/` and the `ci` job `eval-gate` (MKC-35); for MKC-548 the G-17 reader in `scripts/check_workflows.py`, by the coordinator's grant | none |
| M. MCP server (wave 14) | MKC-54 | `mkc/mcp_server/`, the `mcp` sub-app at the end of `cli.py`, `backend/tests/mcp_server/` | none (MKC-30 done) |
| R. README and docs (new; not started, only on the user's word) | MKC-44 | `README.md`, the security and privacy notes, the runbook's completeness pass, the demo script and the presentation material (docs only) | none (MKC-40 to MKC-43 done) |

**Wave 1 (from 27.11.2026):** MKC-21 (lane A), MKC-36 (lane B), MKC-46 (lane C), MKC-49 (lane D); MKC-46 and MKC-49 are Phase 7 tickets built early.

**Wave 10 (from 03.12.2026, coordinator issue MKC-369):** MKC-360 then MKC-310 (lane G), MKC-367 (lane D), MKC-311 (lane B), MKC-288 (lane A); decisions 133–141. All four lanes run in parallel; no ticket waits on another lane.

**Wave 11 (03.–04.12.2026, coordinator issue MKC-401):** MKC-396 (the coordinator, decision 142) first; then MKC-32 (lane A, 143–145), MKC-39 (lane B, 146–148), MKC-355 (lane C, 149–151), MKC-52 (lane D, 152–154), MKC-43 (lane F, 155–157), MKC-33 (new lane H, 158–160) and MKC-391 then MKC-431 (lane G, 161 and 163); decision 162 (the coordinator). From the evening of 03.12.2026 the user asked for one ticket at a time; MKC-431 ran beside MKC-32 and MKC-33 at the request of the user.

**Wave 12 (04.–05.12.2026, coordinator issue MKC-442):** one ticket at a time: MKC-439, MKC-402 and MKC-448 (lane G, 164–168), MKC-440 then MKC-452 (lane C, 169–170, 177–178), MKC-436 then MKC-457 (lane A, 171–176), MKC-437 (lane H, 179–181), MKC-438 (lane F, 182–184), MKC-392 then MKC-394 (lane D, 185–187, 191–193), MKC-393 (lane B for lanes A and B, 188–190); 166, 167, 168, 170, 177, 178 and 187 not used.

**Wave 13 (05.–06.12.2026, coordinator issue MKC-495):** MKC-492 (lane G, the hotfix found by PR #491, no decision), MKC-494 (lane G, 194–196) and MKC-485 (lane F, 197–199) one ticket at a time; then, from 06.12.2026, five lanes at once (decision 200, the coordinator): MKC-486 (lane H, 201–203), MKC-487 (lane A, 204–206), MKC-488 (lane B, 207–209), MKC-490 (lane D, 210–212) and MKC-497 (lane G, 213–215); 202, 203, 206 and 215 not used. Done 06.12.2026.

**Wave 14 (06.12.2026, coordinator issue MKC-511):** five lanes at once (decision 200): MKC-34 (lane A, 216–218), MKC-35 (lane H, 219–221), MKC-54 (new lane M, 222–224), MKC-59 (lane D, 225–227) and MKC-60 (lane G, 228–230); 227 not used. Done 06.12.2026.

**Wave 15 (06.–07.12.2026, coordinator issue MKC-525):** five lanes at once (decision 200): MKC-526 first (a lane-only PR, no decision), MKC-56 code part (lane A2, 231–233), MKC-42 (lane F, 234–236), MKC-523 then MKC-55 then MKC-508 (lane A, 237–239, 246–248, 258–260), MKC-521 then MKC-57 (lane D, 240–242, 255–257), MKC-58 (lane C, 243–245), MKC-520 then MKC-507 (lane G, 249–251, 252–254); 239, 241, 242 and 257 not used. All eleven merged and deployed: ten by 07.12.2026 07:22, and MKC-507 (PR #554, after four review rounds) at 11:05 during wave 16. No live model call, EUR 0.

**Wave 16 (07.12.2026, coordinator issue MKC-525, one coordinator PR with wave 15):** five lanes at once (decision 200): MKC-535 (lane A2, 261–263), MKC-536 (lane F, 264–266), MKC-537 (lane A, 267–269, with PR #549's notes), MKC-548 (lane H, 270–272) and MKC-538 (lane C, 273–275); 272 not used. All five merged and deployed on 07.12.2026. Lane R (MKC-44, 276–278 held) did not start: it runs only on the user's word. From mid-wave the user's interim testing rules (no mutation pass, no separate drift pass, a selected local gate) applied; MKC-570 (lane G, 279–281, PR #582, merged and deployed on 07.12.2026) made them the rule, and MKC-572 runs the extensive tests before MKC-365. No live model call, no migration, EUR 0. Wave 17, the live run, waits for the user's go and budget.

**Between waves 16 and 17 (08.12.2026):** MKC-595 (the coordinator, decision 286): the user's feedback after a local test; the frontend moves to UI direction B, "Control room", with a light/dark switch. Sub-issues MKC-595.1 to 595.15 (#596 to #610): the frontend, plus the "Models and prompts" page (MKC-595.14, decision 287, backend and migration `0022`) and the "Operators and sources" page (MKC-595.15, decision 288); no model call. Plan: `docs/superpowers/plans/081220261410-mkc-595-ui-direction-b.md`.

**After MKC-595 (09.12.2026), one release (decision 294):** the user's feedback from the local browser check, built on one branch chain and shipped as one PR: MKC-612 (the Models and prompts page in tabs, decision 289), MKC-615 (the public showcase page `/about`, decision 290), MKC-616 (the eval reports and eval sets pages say what a result means, decision 291), MKC-617 (the review queue: the stored and the operator's PDF, view hints, no re-parse per draft, stored decision checks, decision 293) and MKC-618 (the run trace per concept, with each step's content for admins, decision 292).

**After MKC-618 (10.12.2026), one release (decision 294):** MKC-621 (stored decision checks key on the resolved decide model, prompt and bands; decision 293 corrected), MKC-620 (Claude Fable 5.2 as E6's blind LLM judge, the new candidates, budgets per provider and the user's calibration form; decision 295) and MKC-626 (evals run in production as a Job on an eval database, with `e6 --operator` and `mkc eval chain`; decision 296). Then MKC-365 runs live in production: E6 with the judge, the Berlin production run with E6's choice, E1 to E9.

**MKC-631 (10.12.2026, decision 297):** E6 runs on the six Berlin dev concepts with verified gold instead of the five unlabelled MKC-25 keys; then the live E6 chain.

**MKC-633 (10.12.2026):** the item tools' `bbox` schema Gemini accepts (a list of four, not a tuple); found by the first production E6 smoke Job; then the smoke Job again and the E6 chain.

**MKC-635 (10.12.2026):** Gemini's rate limit (429) is retried with a 30 s wait, like other providers' 429s; found by the second production E6 smoke Job.

**MKC-637 (10.12.2026):** no zero-data-retention routing (data collection still denied); DeepSeek and Mistral E6 candidates in place of Llama 4; then a follow-up E6 Job for them and the judge.

**MKC-639 (10.12.2026):** a step budget note and a save-only last step in the item loop; then the E6 reruns of decision 299.

**MKC-641 (10.12.2026):** E6 extract scores beyond exact match, `mkc eval e6-rescore` (re-score and merge), and the production E6 and judge reports of 10.12.2026 committed as one report each (decision 300).

**MKC-643 (10.12.2026):** no model role names Llama 4 (refused by the OpenRouter guardrail): the reserved `judge` role uses Mistral Large 4; the E3/E7 judges stay on Claude Haiku 5.5 (decision 301).

**MKC-645 (10.12.2026):** the production roles take the E6 choice: extraction GPT-6 Luna, LBS reasons GPT-6 Sol (decision 302); then the Berlin production run.

**MKC-647 (10.12.2026):** no full-suite run unless started by hand (decision 303): `backend-full` only on `workflow_dispatch`, selected tests on `main`, a non-Python file selects the tests that name it.

**MKC-656 (10.12.2026, lane W):** the selector's stem-and-folder pair needs the folder as a path part and skips a stem equal to its folder, and a module that imports a pair and holds the stem names the file too (the `eval/e8/` sets keep `tests/eval/test_e8_cli.py`, PR #660 review; decision 310): `models.yaml` 383 to 331 test modules, `eval/e4/items.yaml` 133 to 28 (measured against `main`'s selector on the fix's tree).

**MKC-661 (10.12.2026, lane J):** the E6 judge v2 (decision 321): each judged LBS code carries `printed` (the gold prints it), the calibration reports the judge and the printed rule apart, and `e6_judge.v2` grades whether a code fits, with the candidate structures in the request; then one judge pass in production before MKC-365.

**MKC-667 (11.12.2026, lane V next):** the extraction contract: `extract_system.v2` states where each draft field comes from (decision 322), the harness writes `source.document` (decision 319), `ME Δt 15` is a meter type from the meter table only (decision 320), `extract_tables` says when to call it, and `e6_judge.v3` grades extraction against the contract with the concept's `meter_table` rows. Its sub-issue MKC-667.1 (#668) keeps drawing captions and label fragments out of the note rule (decision 308 (1) corrected). Then one live Berlin extraction in production.

**MKC-365.1 (11.12.2026, lane E, #670):** the pre-eval for MKC-365's first production test Job: `eval/e6/candidates-confirm.yaml` (the production roles only, Luna and Sol), `evalJob.env` for plain per-Job settings such as `MKC_RUN_MAX_COST_EUR`, refusing database URLs, secrets and the names the Job sets (`MKC_MODEL_MODE`, `MKC_EVAL_KEEP_ALIVE`, `HOME`; decision 325), and the runbook's step 4c (the catalogue, the rules and the corpus on the eval database) and the step 4b note.

**MKC-365.2 (11.12.2026, lane E, #672):** `mkc eval e3 --facts-from-text`, the advisor's live fact extraction in E3 (the `facts` role and the decision client, as production; ruling B3; lane B's command, given to lane E by the coordinator), and the #671 follow-ups: the `evalJob.env` guard reads names without case and refuses `MKC_BACKUP_UPLOAD_URL` (decision 326). In the same PR, the three product fixes of the ruling of 11.12.2026 (lane A's and lane B's files, given to lane E by the coordinator): the harness writes a draft's `operator` (decision 327); a singular title over two or more generation meters is several plants (decision 328, amends 122 (2)); the advisor shows every printed code of a matched record with its condition, and E3's LBS check takes any shown code (decision 329, the user's go).

**Later waves:** MKC-27 (lane A2) joins once MKC-21 is merged. The waits above come from each ticket's "Depends on" line. Tickets outside these lanes (for example the evaluation tickets MKC-31 to MKC-35) get a lane from the coordinator when their dependencies are done; the coordinator never builds lane code itself.

## Roadmap by wave

Added 03.12.2026 (MKC-369, the user asked for a plan to the end). Past waves (to 16) are as built; waves 17 and 18 are the plan (the user, 05.12.2026: development first, nothing dropped; 19:33 the same day: full throttle, up to five lanes, the eval runners built in wave 14 and every live run in wave 17), built from each open ticket's "Depends on" line. The coordinator checks each new wave against this table and updates it when the plan changes. Follow-ups found in reviews join the nearest wave.

| Wave | Tickets | State |
|---|---|---|
| Before lanes | MKC-1 to MKC-20 (foundation, pipeline, harness core), MKC-168 (parallel lanes) | done 23.–27.11.2026 |
| 1 | MKC-21 (A), MKC-36 (B), MKC-46 (C), MKC-49 (D) | done 27.11.2026 |
| 2 | MKC-27 (A2), MKC-22 (A), MKC-50 (D) | done 28.11.2026 |
| 3 | MKC-23 (A) | done 28.11.2026 |
| 4 | MKC-25 (A), MKC-24 (A2) | done 30.11.2026 |
| 5 | MKC-26 (A) | done 30.11.2026 |
| 6 | MKC-28 (A), MKC-47 (C), MKC-29 (A, pipelined) | done 30.11.2026 |
| 7 | MKC-30 (A) | done 01.12.2026 |
| 8 | MKC-31 (A); MKC-37, MKC-307, MKC-38, MKC-313, MKC-315 (B) | done 02.12.2026 |
| 9 | MKC-309, MKC-40 (E), MKC-41 (F), MKC-333 (E), MKC-317 (B), MKC-334 and MKC-305 (G), MKC-48 (C), MKC-51 (D) | done 03.12.2026 |
| 10 | MKC-360 then MKC-310 (G), MKC-367 (D), MKC-311 (B), MKC-288 (A) | done 03.12.2026; follow-ups MKC-391 (built in wave 11) and MKC-392–394 |
| 11 | MKC-396 (faster merge loop, the coordinator, first), then MKC-391 (G), MKC-39 (E3, B), MKC-52 (E7, D), MKC-355 (E8 form, C), MKC-43 (public demo, F), MKC-32 (E4, A), MKC-431 (Vercel production only, G), MKC-33 (E5, H) | done 04.12.2026; runners built and tested on replay, fakes and scripted models, no live calls; follow-ups MKC-402 and MKC-436 to MKC-440 |
| 12 | MKC-439 (G, first), MKC-402 (G), MKC-448 (G), MKC-440 (C), MKC-436 (A), MKC-457 (A), MKC-452 (C), MKC-437 (H), MKC-438 (F), MKC-392 (D), MKC-393 (B, for A and B), MKC-394 (D); one ticket at a time (coordinator issue MKC-442); MKC-34 and MKC-35 moved to wave 17 (the user, 05.12.2026; their runners moved back to wave 14 at 19:33, the live runs stay in wave 17) | done 05.12.2026; no live calls; follow-ups MKC-485 to MKC-488 and MKC-490 |
| 13 | hardening (coordinator issue MKC-495): MKC-492 (backend image security updates, G; the hotfix found by wave 12's coordinator PR #491), MKC-494 (image scan follow-ups from PR #493, G), MKC-485 (public demo per-visitor rate limit, F), then five lanes at once (decision 200): MKC-486 (E9 counts `reply_call_cap`, H), MKC-487 (resume and report-writer hardening, A), MKC-488 (review page editable key, B), MKC-490 (excerpt edge cases, D), MKC-497 (upgrade rule gaps from PR #496, G) | done 06.12.2026: all eight merged and deployed; no live calls; follow-ups MKC-507 and MKC-508 |
| 14 | five lanes at once (decision 200; the user, 05.12.2026 19:33; coordinator issue MKC-511): MKC-34 (E6 runner on replay, A), MKC-35 (CI eval gate, no `paths` filter: the job checks the changed files itself, H), MKC-54 (read-only MCP server, new lane M), MKC-59 (reranker, D), MKC-60 (monthly restore test, G); MKC-56's code part, MKC-507 and MKC-508 moved to wave 15 | done 06.12.2026: all five merged and deployed; no live calls, EUR 0; `eval-gate` a required check on `main`; the restore test's read link set up and its first run green; follow-ups MKC-520 (G) and MKC-521 (D) |
| 15 | at most five lanes at once (decision 200): MKC-56 code part (third operator NEW Netz, A2; no live calls), MKC-42 (eval report page on the reports of 34 and 35, F), MKC-526 first (a lane-only PR by the coordinator), MKC-523 then MKC-55 then MKC-508 (the LBS file path in the image, found by this wave's coordinator PR; LangGraph arm for E4; report writer and excerpt follow-ups, A), MKC-521 then MKC-57 (reranker fallback; broader RAG corpus, D), MKC-58 (embedding comparison runner, C); MKC-507 and MKC-520 (G) when a lane frees | done 07.12.2026: all eleven merged and deployed (MKC-507, PR #554, after four review rounds, during wave 16); no live calls, EUR 0; decisions 231–260 (239, 241, 242 and 257 not used); follow-ups MKC-535 to MKC-538 and MKC-548 |
| 16 | five lanes at once (decision 200): MKC-535 (NEW Netz follow-ups from PR #534, A2), MKC-536 (eval report page follow-ups from PR #531, F), MKC-537 (an empty `MKC_*_FILE` setting, with PR #549's notes, A), MKC-548 (G-17 follow-ups from PR #539, H), MKC-538 (timing-sensitive tests, C); MKC-44 (README, security notes, runbook, demo script, presentation; new docs lane R) only on the user's word; MKC-570 (light CI, the full suite on the label `full-tests` and on `main`, G), opened mid-wave | done 07.12.2026: the five lane tickets merged and deployed; no live calls, EUR 0; decisions 261–275 (272 not used); MKC-570 and MKC-572 opened from the user's testing decisions; MKC-570 done (PR #582, `9888d1b`; decisions 279–281); MKC-44 not started |
| 17 | live, the user's go and budget; MKC-572 (pre-eval hardening: full suites under load, mutation passes, coverage, smoke tests, go/no-go) runs first (MKC-570 done): MKC-56's live extraction, MKC-365 (final live evaluation run, E1–E9; the user checks only disagreements), MKC-53 (re-run E3/E5, update the release). PR #547's notes for MKC-365: "EEG § 14a EnWG" reads as EEG § 14a (the law before the `§` wins), so check it at E7; `load_corpus` embeds source by source, so a late failure leaves the spend paid with nothing written; the production corpus load names its sources with `--source` and uses `--cache-dir` (the `bk6-22-300` PDF stops a run without `--source`) | planned; the one live run, after the product is built; needs the user's go on the live spend |
| 18 | MKC-45 (showcase upload, the user's task) | uploaded 11.12.2026; the README links it (MKC-675) |

## Ticket format

Every ticket, issue and sub-issue on the board uses this template (also as the GitHub issue template, created in MKC-1):

```text
Key:        MKC-<n>
Phase:      <0–8 | deferred>
Goal:       one sentence
Scope:      design-doc feature numbers and what is in / out
Depends on: MKC-<m>, ...
Interfaces: consumes / produces (exact names)
Test:       how it is proven (test names, commands, checks)
Success criteria (definition of done):
  - [ ] concrete, checkable result 1
  - [ ] concrete, checkable result 2
  - [ ] docs updated where a decision changed
  - [ ] CI green; review agent verdict "pass"
```

The criteria "CI green; review agent verdict pass" and "every commit references the issue" apply to every ticket and are not repeated below.

---

## Phase 0: Foundation and pipeline

### MKC-1: Ticket workflow and repo setup

- **Goal:** the public board, templates and branch rules exist, so all later work follows ADR 005.
- **Scope:** features 0 and 1, without the Turing mirror part (MKC-2). Repo description and topics for the showcase.
- **Depends on:** none. The user must first grant `gh auth refresh -s project`.
- **Test:**
  - a dummy issue created from the template appears on the board in `Backlog`
  - a direct push to `main` is rejected
  - a PR without passing checks cannot be merged
- **Success criteria:**
  - [ ] Public Projects board "Messkonzept-Copilot" linked to the repo, with a Status field `Backlog, Ready, In progress, Testing, Done`
  - [ ] Labels: `phase-0` … `phase-8`, `deferred`, `type:feature`, `type:infra`, `type:eval`, `type:docs`, `user-task`
  - [ ] Issue template with the ticket format above; PR template with key, `Closes #`, the success-criteria checklist and test evidence
  - [ ] Branch protection on `main`: PR required, the required checks set (placeholders until MKC-6), no force-push, no deletion
  - [ ] Repo description, topics and website field set
  - [ ] All tickets in this backlog created on the board, with keys `MKC-<n>` in their titles

### MKC-2: Turing repo as code-only mirror (no issue mirror)

*Changed 24.11.2026 by user decision: ADR 005 option (c) instead of an issue-mirror Action (decision 35).*

- **Goal:** the Turing submission repo carries the same code as the home repo, and reviewers find the tickets through links, without an issue mirror or token.
- **Scope:** feature 0 (mirror part). Out: issue-mirror Action, `TURING_ISSUES_TOKEN`.
- **Depends on:** MKC-1.
- **Interfaces:**
  - **Produces:** `README.md` (replaces the one-line Turing bot README; the full README follows in MKC-44), `scripts/check_readme.py`.
- **Test:** `scripts/check_readme.py` asserts README.md links to the board URL and the issues URL; after merge, both remotes show the same `main` commit.
- **Success criteria:**
  - [ ] ADR 005 updated: decision is option (c), code-only mirror; consequences without token
  - [ ] Design doc section 14 + decision 35; this entry updated; HANDOFF.md and status doc updated
  - [ ] README.md with intro + links to the board, the issue list, design doc, ADRs, HANDOFF.md
  - [ ] Check script for the README links, added test-first
  - [ ] After merge: `origin/main` == `turing/main`

### MKC-3: Agent instructions (AGENTS.md, CLAUDE.md)

- **Goal:** both agents get the project rules from the repo, not from memory.
- **Scope:** feature 2.
- **Depends on:** MKC-1.
- **Test:** markdown lint passes; a check script asserts that CLAUDE.md references AGENTS.md and that AGENTS.md contains the required sections.
- **Success criteria:**
  - [ ] AGENTS.md sections:
    - project purpose
    - roles (development agent Opus 5.5, review agent Fable)
    - the ticket flow
    - commit format and size rule
    - TDD
    - docs-current rule
    - data rules (no PDFs, no mako, synthetic data)
    - model rules (ModelClient only, zero-data retention)
    - safety rules (no side-effect tools for the model)
    - the review agent's checklist
  - [ ] CLAUDE.md is one line pointing to AGENTS.md
  - [ ] Review-agent checklist covers: success criteria met, tests prove them, global constraints, docs updated, no secrets

### MKC-4: Backend skeleton

- **Goal:** a typed FastAPI service with API and worker entrypoints that later tickets extend.
- **Scope:** feature 3.
- **Depends on:** MKC-3.
- **Interfaces:**
  - **Produces:** the package `mkc` (`backend/src/mkc/`), `mkc.api.app:create_app() -> FastAPI`, `mkc.worker.main:run() -> None`, and `mkc.config.Settings` (pydantic-settings, env-driven).
  - **Endpoints:** `GET /health -> {"status": "ok"}` and `GET /api/version -> {"version": str, "commit": str}`.
- **Test:** `tests/api/test_health.py::test_health_ok`, `test_version_reports_commit` (commit read from the `MKC_COMMIT` env, default `"dev"`).
- **Success criteria:**
  - [ ] `uv sync` and `uv run pytest` work from `backend/`
  - [ ] ruff and mypy (strict on `src/`) pass
  - [ ] Both endpoints tested; the worker entrypoint starts and exits cleanly on SIGTERM (test with a timeout)

### MKC-5: Database layer

- **Goal:** migrations and a session layer that work the same locally, in CI and on Supabase.
- **Scope:** feature 5 (connection to Supabase verified; tables are added by later tickets).
- **Depends on:** MKC-4.
- **Interfaces:**
  - **Produces:** `mkc.db.session.get_session()` (context manager), `mkc.db.base.Base`, an Alembic environment in `backend/migrations/`.
  - **Settings:** `DATABASE_URL`.
- **Test:**
  - `tests/db/test_migrations.py::test_upgrade_downgrade_roundtrip` against Docker Postgres (with pgvector image)
  - `test_session_rolls_back_on_error`
- **Success criteria:**
  - [ ] `docker compose up db` provides Postgres with pgvector for local work and tests
  - [ ] `alembic upgrade head` / `downgrade base` round-trip passes in CI
  - [ ] A one-off check against the Supabase project succeeds (documented in the status doc, no secret in the repo)

### MKC-6: Secret hygiene and CI pipeline

- **Goal:** every PR is linted, typed, tested and scanned, with no secrets reachable from fork PRs.
- **Scope:** features 6 and 7.
- **Depends on:** MKC-4, MKC-5.
- **Test:**
  - CI run on a PR is green
  - a test job runs gitleaks against a temporary file holding a fake key pattern and expects failure
  - the workflow files contain no `pull_request_target` (checked by a script)
- **Success criteria:**
  - [ ] `.pre-commit-config.yaml` with gitleaks, ruff and the end-of-file fixer; `.env.example` with every variable name and no values
  - [ ] `.gitignore` covers PDFs, caches, renders, `.env*` (except `.env.example`)
  - [ ] `ci.yml` jobs: backend (ruff, mypy, pytest with a Postgres service), frontend (lint, typecheck, test; activated in MKC-7), gitleaks, dependency scan
  - [ ] These jobs are set as required checks in branch protection

### MKC-7: Frontend skeleton with Clerk

- **Goal:** a React app with login and an admin role, deployable to Vercel previews.
- **Scope:** feature 4, including the check of Clerk against preview domains.
- **Depends on:** MKC-6.
- **Interfaces:**
  - **Produces:** `frontend/` (Vite + React + TS + shadcn/ui), `src/lib/api.ts` with `apiFetch(path, init)` attaching the Clerk token, and a `RequireAdmin` route guard.
  - **Env:** `VITE_API_URL`, `VITE_CLERK_PUBLISHABLE_KEY`.
- **Test:**
  - vitest: `RequireAdmin` redirects a signed-out user and blocks a non-admin
  - `apiFetch` sets the `Authorization` header
- **Success criteria:**
  - [ ] Signed-in admin, signed-in non-admin and signed-out states all work locally
  - [ ] The Clerk instance choice for previews (production vs development instance) is decided and recorded in ADR 002
  - [ ] Backend verifies Clerk JWTs: `mkc.api.auth.require_user` and `require_admin` dependencies, tested with signed test tokens

### MKC-8: Containers and local Compose

- **Goal:** one backend image (API + worker) running locally and built multi-arch in CI.
- **Scope:** feature 8.
- **Depends on:** MKC-4, MKC-7.
- **Test:**
  - CI builds `linux/amd64,linux/arm64` and pushes to GHCR on `main`
  - a Compose smoke test (`docker compose up` → `/health` 200, the worker container running)
- **Success criteria:**
  - [ ] `backend/Dockerfile`: multi-stage, non-root user, `MKC_COMMIT` build argument
  - [ ] `compose.yaml` services: db, api, worker, frontend
  - [ ] Image tagged with the commit SHA and `main` in GHCR

### MKC-9: Helm chart and kind smoke test

- **Goal:** a chart that deploys the API and worker, proven on a throwaway cluster in CI.
- **Scope:** feature 9.
- **Depends on:** MKC-8.
- **Test:** `helm lint`; CI job creates a kind cluster, installs the chart with test values, and checks `/health` and that the worker pod is ready.
- **Success criteria:**
  - [ ] `deploy/helm/mkc/` contains:
    - an API Deployment (replicas configurable) and a worker Deployment (replicas: 1)
    - a Service and an Ingress (TLS via cert-manager values)
    - Secrets from values
    - probes and resource limits
  - [ ] The worker has `terminationGracePeriodSeconds` long enough to finish a turn (value documented)
  - [ ] The kind job is a required check

### MKC-10: Continuous deployment (k3s + Vercel)

- **Goal:** a merge to `main` deploys the backend to k3s, then the frontend to Vercel, with smoke test and rollback.
- **Scope:** features 10 and 11.
- **Depends on:** MKC-9; user tasks: domain + TLS, VM deploy user with SSH key, GitHub `production` environment with secrets.
- **Test:**
  - after a merge, `GET https://<api-domain>/api/version` returns the merged commit
  - a forced failing smoke test triggers `helm rollback` (tested once and documented)
  - a preview deployment can sign in and call the API (CORS)
- **Success criteria:**
  - [ ] `cd.yml` runs only on push to `main`, inside the protected `production` environment
  - [ ] Deploy over SSH to a restricted user; the k3s API is not exposed (verified from outside)
  - [ ] The backend deploys first, then Vercel production; the frontend shows a warning on an API version mismatch (vitest)
  - [ ] CORS allow-list: the production domain + the Vercel preview pattern (tested)
  - [ ] Runbook section "deploy and rollback" written

### MKC-11: Backups and restore drill

- **Goal:** nightly database backups off-site, and one proven restore.
- **Scope:** feature 12.
- **Depends on:** MKC-10; user task: an Oracle Object Storage bucket and credentials.
- **Test:**
  - CronJob triggered manually → a dump object appears in the bucket
  - restore drill into a throwaway Postgres → row counts match
- **Success criteria:**
  - [ ] Helm CronJob: `pg_dump | gzip` → Oracle Object Storage, with 14-day retention (lifecycle rule)
  - [ ] Failed backup visible in logs; a status endpoint `GET /api/admin/backup-status` is used by the Runs page later
  - [ ] Runbook "restore drill" with the steps, timing and row counts from the actual drill

### MKC-12: Codeliste research and LBS reference data

- **Goal:** know the current BDEW Codeliste version and terms, and load the LBS codes as cited facts.
- **Scope:** feature 13.
- **Depends on:** MKC-5.
- **Interfaces:**
  - **Produces:** the table `lbs_structure(code, bezeichnung, objects jsonb, source, version)`, the loader `mkc.reference.lbs.load_lbs(path) -> list[LbsStructure]`, and the data file `backend/data/lbs_structures.yaml`.
- **Test:**
  - `test_lbs_codes_are_13_digits_with_valid_check_digit`
  - `test_loader_rejects_duplicate_codes`
  - `test_every_code_in_berlin_table_exists` (Berlin's codes listed as facts in the test)
- **Success criteria:**
  - [ ] Research note `docs/<ddMMyyyyHHmm>-codeliste-research.md`: version, source URL, format, licence terms, and what may be committed
  - [ ] The YAML holds only codes, Bezeichnung and object composition with a citation, never the BDEW document
  - [ ] The check-digit algorithm is documented and tested (if the Codeliste defines one; otherwise a format check only, noted)

---

## Phase 1: Harness core

### MKC-13: Provider layer (ModelClient)

- **Goal:** one interface for all model calls across four providers, with cost, traces and record/replay.
- **Scope:** feature 14.
- **Depends on:** MKC-4.
- **Interfaces:**
  - **Produces:** `mkc.models.client.ModelClient`:
    - `chat(role: Role, messages) -> ModelReply`
    - `chat_with_tools(role, messages, tools: list[ToolSpec]) -> ModelReply`
    - `vision(role, messages, images) -> ModelReply`
  - `Role` = `Literal["extract_vision", "facts", "explain", "judge", "gold_draft"]`.
  - `ModelReply` fields: `text`, `tool_calls: list[ToolCall]`, `usage: Usage(input_tokens, output_tokens, cost_eur)`, `model_id`, `latency_ms`.
  - Modes: `live | record | replay` (env `MKC_MODEL_MODE`); replay store keyed by `sha256(role, model_id, messages, tools)`.
- **Test:**
  - unit tests with a fake LangChain chat model:
    - cost computed from a price table
    - replay returns the recorded reply
    - replay miss raises `ReplayMiss`
    - zero-data-retention routing parameters present for OpenRouter
  - `@pytest.mark.live` contract tests per provider (tool call + structured output round-trip)
- **Success criteria:**
  - [ ] Role → provider/model mapping in config, not code
  - [ ] LangChain packages pinned; agent APIs (`create_agent`) not imported anywhere (a grep test enforces it)
  - [ ] Live contract tests pass for OpenRouter, Gemini, Anthropic and the Meta API (run once, result noted in the status doc; Meta API replaces the closed Meta Llama API, decision 52)

### MKC-14: Tool registry and per-context allow-lists

- **Goal:** the model can only call allow-listed tools with validated arguments; everything else becomes a structured error.
- **Scope:** feature 15.
- **Depends on:** MKC-13.
- **Interfaces:**
  - **Produces:** `mkc.harness.tools.Tool(name, args_model: type[BaseModel], fn, side_effect: bool, deterministic: bool)` and `ToolRegistry.for_context(ctx: Literal["item", "run"]) -> list[Tool]`.
  - `ToolRegistry.execute(call: ToolCall, ctx) -> ToolResult` where `ToolResult(ok: bool, data | error: ToolError(code, message))`.
- **Test:**
  - `test_unknown_tool_returns_structured_error`
  - `test_run_level_tool_requested_in_item_context_is_refused_and_not_executed` (Review Focus 5)
  - `test_invalid_args_return_validation_error`
  - `test_item_context_exposes_no_side_effect_tools`
- **Success criteria:**
  - [ ] The item context exposes exactly the six tools from design section 8.1 (asserted by test)
  - [ ] Refusals are counted in the trace (assert via the trace interface from MKC-19, or a stub until then)

### MKC-15: Item loop, work queue and states

- **Goal:** code runs the queue; inside each item the model drives tools until a draft is saved or limits are hit.
- **Scope:** features 16 and 17; states from design section 8.2.
- **Depends on:** MKC-14, MKC-5.
- **Interfaces:**
  - **Produces:** tables `run`, `item`, `turn`.
  - `mkc.harness.loop.run_item(item_id) -> ItemOutcome`.
  - `mkc.harness.queue.next_item(run_id) -> Item | None`.
  - State enums `RunState`, `ItemState` exactly as in design 8.2.
- **Test:**
  - with a scripted fake model: `test_item_reaches_draft_saved`
  - `test_run_moves_to_awaiting_approval_when_items_done_and_drafts_pending`
  - `test_invalid_state_transition_raises`
- **Success criteria:**
  - [ ] All state transitions in a single transition function, tested against the design table
  - [ ] Extraction never blocks on approvals (test: the queue continues while drafts are pending)

### MKC-16: Turn checkpoints, resume, tool cache, idempotency

- **Goal:** an interrupted run resumes at its last complete turn without repeating completed work or side effects.
- **Scope:** features 18 and 19; design 8.3.
- **Depends on:** MKC-15.
- **Interfaces:**
  - **Produces:** `mkc.harness.checkpoint.save_turn(...)` and `load_resume_context(item_id) -> ResumeContext`.
  - Tool cache keyed by `(tool, sha256(args), document_hash)`; idempotency keys on `save_draft` and `commit_record`.
  - **As built (decision 56):** `save_turn(session, turn, *, blobs, inline_max_bytes)`, `load_resume_context(session, item_id, *, blobs)`; the cache key adds the code version (`ToolCache(sessions, code_version)`); `record_key(env)` is the key for both writes.
- **Test:**
  - `test_crash_after_turn_k_resumes_at_k_plus_1`
  - `test_inflight_turn_is_discarded`
  - `test_deterministic_tool_hits_cache_on_resume`
  - `test_save_draft_twice_creates_one_draft`
  - `test_checkpoint_never_splits_tool_call_and_result`
- **Success criteria:**
  - [ ] Each turn is saved in one transaction; large outputs stored as Storage references
  - [ ] The resume context is the item task + compact summary + last turn's results (asserted on the message list)

### MKC-17: Run executor (worker with lease)

- **Goal:** exactly one worker processes a run, survives restarts and deploys, and waits out database outages.
- **Scope:** feature 20; design 8.4.
- **Depends on:** MKC-16.
- **Interfaces:**
  - **Produces:** `mkc.worker.executor.claim_run() -> Run | None` (`FOR UPDATE SKIP LOCKED`, lease + heartbeat) and `graceful_shutdown()`.
  - New `RunState` value `waiting_for_database`.
- **Test:**
  - `test_two_workers_only_one_claims`
  - `test_expired_lease_is_reclaimed`
  - `test_sigterm_finishes_turn_then_releases_lease`
  - `test_database_unavailable_sets_waiting_and_resumes` (Review Focus 4: drop the DB connection in the test, then restore)
- **Success criteria:**
  - [ ] Lease and heartbeat timings in config, documented in the runbook
  - [ ] No state lost in any of the four tests (asserted on turn counts)
- **Note (decision 56):** the worker calls `process_run` with `code_version=Settings.commit`, `inline_max_bytes=Settings.turn_inline_max_bytes` and `default_registry(sessions=...)`. Until then the tool cache, the inline limit setting and the real `save_draft` are off in production. A database error inside `save_draft` is caught by the registry and reaches the model as `tool_failed`; decide whether it should propagate like other database errors.
- **As built (decision 57):** `claim_run` lives in `mkc.worker.lease` (re-exported by `mkc.worker.executor`) and takes `(session, *, owner, lease_seconds)`; `graceful_shutdown` is a method of `Executor`. The worker wires `process_run` as the note above says. A `save_draft` database error stays `tool_failed`: in an outage the turn's own commit fails too, so that turn is never stored and is asked again after the outage.

### MKC-18: Limits and retries

- **Goal:** runs stop cleanly at step, time, cost and retry limits; transient errors are retried sensibly.
- **Scope:** features 21 and 22.
- **Depends on:** MKC-15.
- **Interfaces:**
  - **Produces:** `mkc.harness.limits.Limits(max_steps_item, max_steps_run, max_wall_s, max_cost_eur, max_retries_tool)` and the `StopReason` enum.
- **Test:**
  - one test per limit asserting its own `StopReason`
  - `test_429_backs_off_exponentially` (fake clock)
  - `test_malformed_output_gets_one_reprompt_then_item_fails`
- **Success criteria:**
  - [ ] Every stop shows its reason in the run record and the trace
  - [ ] Default limits set in config and justified in the plan for MKC-15/18
- **Note (MKC-16 pre-PR review):** `process_run` resumes a `running` item before queued ones, with no attempt cap. An item that crashes on every restart blocks its run and pays a model call each time (a crashed call writes no turn row, so the step cap doesn't stop it). Add a resume-attempt counter on `item` and fail the item with its own reason after N attempts.
- **Note (MKC-17, decision 57):** setup errors (`ModelConfigError`, `ReplayMiss`) make the executor release the lease and pause for `MKC_WORKER_DB_BACKOFF_MAX_SECONDS`, then claim the run again; turn them into a run stop with its own `StopReason`. A wall-clock deadline per turn (MKC-13 finding 3: the provider timeout is per phase) belongs to the run limits; without it a turn longer than the 300 s grace period is killed on deploy and resumed like a crash.

- **As built (decision 58):** `Limits` has more fields than the five named here (`max_retries_model`, `max_reprompts`, `max_resumes_item`, `backoff_base_s`, `backoff_max_s`, `turn_timeout_s`); `run_item`/`process_run` take `limits`, `tracers` (`StopEvent` hooks) and `sleep` instead of `max_steps`. Setup errors and exhausted retries stop the run; the item in flight keeps its place. The resume note above is built as `item.attempts_without_progress`. For MKC-19: send `StopEvent`s to Langfuse and `run_log`; a failed model call's cost is recorded nowhere (`CallTrace.usage` is None and no turn is written); decide whether the tracer should estimate it.

### MKC-19: Tracing (Langfuse + run log)

- **Goal:** every model call and tool call is inspectable, with tokens, cost, latency and errors.
- **Scope:** feature 23.
- **Depends on:** MKC-13, MKC-15.
- **Interfaces:**
  - **Produces:** `mkc.observability.trace.Tracer`, with `span_model(...)` and `span_tool(...)`, writing to Langfuse and to the `run_log` table.
- **Test:**
  - with a fake Langfuse client: spans have the required fields
  - run-log rows match the span counts
  - tracing failure never fails the run (`test_langfuse_down_run_continues`)
- **Success criteria:**
  - [ ] Trace IDs link a run to its Langfuse trace (stored on `run`)
  - [ ] One real run visible in Langfuse (screenshot or link in the status doc)
- **As built (decision 59):** besides `span_model` and `span_tool`, `Tracer` has `span_stop` (`StopEvent`), `outage`, `start_run` (sets `run.trace_id`) and `flush`; Langfuse sits behind a `Sink` (`LangfuseSink`). `ModelClient` methods take a keyword `scope=` (`TraceScope`), `ToolEnv` gained `step` and `ToolTrace` the ids. `mkc.worker.main.build_executor` wires one tracer; `python -m mkc.observability.demo` makes the real run. Finding 18#1 (a run settling on its last limit turn) fixed here.

### MKC-20: Baseline mode, failure injection and CLI

- **Goal:** the same harness can run as the simple loop, faults can be injected on purpose, and runs are controllable from a CLI.
- **Scope:** features 24, 25 and 26.
- **Depends on:** MKC-16, MKC-17, MKC-18.
- **Interfaces:**
  - **Produces:** the setting `MKC_HARNESS_MODE=full|baseline`.
  - `mkc.harness.faults.FaultPlan(timeout_at, rate_limit_at, malformed_at, kill_at_turn, kill_during_approval)`.
  - CLI `mkc run start|resume|status|inspect`.
- **Test:**
  - `test_baseline_crash_restarts_from_zero`
  - `test_baseline_holds_approvals_in_memory_only`
  - one test per fault type
  - CLI tests with Typer's runner
- **Success criteria:**
  - [ ] Baseline differs from full **only** by the documented switches (asserted by a config test)
  - [ ] Fault plans can be loaded from YAML for E4
- **As built (decision 60):** baseline is not a second loop: `run_item`/`process_run` take `switches` and a `RunMemory`, and `mkc.harness.runner.execute_run` picks them from `run.mode` (migration 0011). `FaultPlan` fields are 1-based counts; `timeout_at` is a tool timeout (the E4 row); `kill_during_approval` fires after the n-th item ends `draft_saved` until MKC-23 brings approvals. The CLI takes a synthetic items file until MKC-21 and adds `resume` for `stopped` runs (MKC-18 finding 2). PR #161 findings 1 to 3 are fixed here.

---

## Phase 2: Extraction, Berlin, code path

### MKC-21: Fetch and segment (Berlin)

- **Goal:** the run fetches an allow-listed catalogue, hashes and caches it, and splits Berlin into one item per concept.
- **Scope:** features 27 and 28.
- **Depends on:** MKC-15; the Storage bucket (user task).
- **Interfaces:**
  - **Produces:** `operator` and `source_document` tables, `backend/data/operators.yaml` (Berlin, SachsenNetze URLs), `fetch_document(operator_id) -> SourceDocument`, `segment_document(doc) -> list[ConceptRegion(page, bbox, number_hint)]`.
- **Test:**
  - `test_disallowed_url_refused`
  - `test_new_hash_at_same_url_creates_new_edition_and_flags_it` (Review Focus 1)
  - `test_berlin_segmentation_one_region_per_concept_page` (synthetic PDF)
  - live: Berlin yields the expected concept count (the number is fixed in the test after the first verified run)
- **Success criteria:**
  - [ ] PDFs cached only in Storage and gitignored locally
  - [ ] Records from two editions never mixed (test)
- **Note (decision 56):** add a Supabase Storage `BlobStore` and make it the default for turn results; `blob:sha256:` refs written to the `blob` table must stay readable.
- **As built (decisions 62 to 64):** `fetch_document(operator_id, *, sessions, store, get, operators)` and `segment_document(doc, *, store)` as pinned by the test agent; `ConceptRegion.bbox` is `(x0, top, x1, bottom)`, origin top left. The Berlin heading is `<n> <title>`, not `Messkonzept <n>`; the live count is 26. Run-level operations through `default_registry(documents=DocumentOps(...))`; `mkc run start --operator` replaces the synthetic items file for real runs. Storage is the default for large turn results when its five settings are set (`blob` table as fallback). Production needs the `MKC_STORAGE_*` values in `mkc-secrets`.

### MKC-22: Text and table extraction

- **Goal:** text fields and table rows come out correctly by code, including the case where naive text extraction fails.
- **Scope:** features 29 and 30.
- **Depends on:** MKC-21.
- **Interfaces:**
  - **Produces:** item tools `extract_text(region) -> TextFields(title, applications, footnotes, stated_lbs)` and `extract_tables(doc, kind: Literal["meter_tech", "lbs"]) -> list[Row]`.
- **Test:**
  - synthetic PDF with a ruled table whose rows shift under pdftotext: `test_pdfplumber_rows_correct`
  - `test_stated_lbs_parsed`
  - live: the Berlin LBS table matches the codes on concept pages 3, 4.4 and 11.1 (spike facts)
- **Success criteria:**
  - [ ] A naive pdftotext baseline function is kept for the E1 comparison
  - [ ] Both tools are deterministic and cached
- **Note (MKC-16 pre-PR review):** Postgres JSONB rejects `\u0000`, and PDF text can hold NUL characters. Strip them from tool output before it reaches `turn`, `tool_cache` or `blob` JSON, or the item stays `running` and crashes on every resume.
- **As built (lane A, 27.11.2026):** sub-issues MKC-22.1 to 22.6 (#208–#213). `mkc.extraction.text` (`extract_text`, `TextFields`, `StatedLbs`), `mkc.extraction.tables` (`extract_tables`, `table_rows`, `Row`), `mkc.extraction.naive` (`naive_text`, `naive_tables`, the E1 baseline), `mkc.extraction.cleantext` (control characters, NUL included, removed from every string); both item tools real through `default_registry(documents=DocumentOps(...))` and cached by the tool cache; fetch hardening (PR #197 findings 1 to 4 and 7), `is_valid_code` (MKC-12 finding 11), `ToolRegistry.execute` (MKC-14 finding 2); decisions 76 to 78. Real runs still build the registry without `documents` (`mkc/harness/runner.py`): wiring it is MKC-23.

### MKC-23: Render, draft assembly, save_draft

- **Goal:** diagram regions are rendered and cached, and drafts are assembled, saved and queued for approval exactly once.
- **Scope:** features 31 and 32.
- **Depends on:** MKC-22, MKC-16.
- **Interfaces:**
  - **Produces:** `render_region(page, bbox, dpi) -> ImageRef` (cache key: doc hash, page, bbox, dpi; DPI cap in config).
  - `save_draft(draft: MesskonzeptDraft) -> DraftId` (writes only this item's draft; the harness then runs `enqueue_approval` on the result, decision 53).
  - Pydantic `MesskonzeptDraft`, exactly the fields of design section 7.
- **Test:**
  - `test_bbox_outside_page_rejected`
  - `test_dpi_above_cap_rejected`
  - `test_render_cache_hit`
  - `test_saved_draft_is_enqueued_for_approval_once` (by the harness, not by `save_draft`)
- **Success criteria:**
  - [x] `MesskonzeptDraft` JSON schema exported for the vision prompt (MKC-26)
- **Note (decision 56):** the draft key (document hash, concept key) spans runs, so a new run of the same document overwrites a draft that may still await approval. Decide here what a save does once the draft is enqueued or approved.
- **Note (PR #167 finding 7, decision 60):** a baseline item can be `draft_saved` with no `draft` row (its draft was in memory); approvals must not assume a row.
- **As built (lane A, 28.11.2026):** sub-issues MKC-23.1 to 23.6 (#219–#224). `mkc.extraction.draft.MesskonzeptDraft` and its schema file `backend/prompts/messkonzept_draft.schema.json`; `save_draft` takes it. `render_region` (`mkc.extraction.render`, PDFium) through `DocumentOps`, the PNG in the document store, cap `MKC_RENDER_MAX_DPI` (300). Table `approval` (migration 0014); the harness runs `enqueue_approval` after `draft_saved` and moves the item to `pending_approval`, and a run first queues the drafts a crash left unqueued; the user's ruling on a later save (`draft_locked` once approved or committed); `save_draft` only while its item is `running` and its run's lease holds (MKC-17 finding 2); the baseline queues in memory. `execute_run(documents=...)` and the executor give real runs the document tools (PR #215 finding 6). Every redirect hop on the operator's allow-list (PR #215 finding 8). Decisions 82 to 84. Not done here: MKC-15 finding 5 (no edge `awaiting_approval -> running`; the enqueue does not need it) and PR #215 finding 7 (optional).

### MKC-24: Gold tooling

- **Goal:** gold data is independent: a fixed split, drafted by a different model, with blind labelling and import/export.
- **Scope:** feature 33; design 11.1.
- **Depends on:** MKC-23, MKC-13.
- **Interfaces:**
  - **Produces:** `gold_item(kind, key, split, payload, drafted_by, verified_by, blind)`, CLI `mkc gold split|draft|export|import`, and a blind-labelling mode in the review UI (wired up in MKC-29).
- **Test:**
  - `test_split_is_deterministic_and_balanced_per_operator`
  - `test_gold_draft_uses_gold_draft_role_model_not_extraction_model`
  - `test_blind_mode_hides_draft_payload`
- **Success criteria:**
  - [ ] Split file committed (keys only, no PDF content)
  - [ ] **User task:** the first Berlin gold batch verified; hours logged in the status doc
- **As built (decisions 75, 88, 89):** `mkc/gold/` with `split_keys` (SHA-256 rank per operator, `ceil(n/2)` to dev, pinned dev keys), `draft_concept` and `ensure_independent` (refuses `extract_vision`'s model and model family), `store_gold_draft`, `export_items` and `import_items`; table `gold_item` (migration 0015; one drafted item and at most one blind label per key); CLI `mkc gold split|draft|export|import`; `backend/data/gold_split.yaml` (37 keys; lane A's 5 MKC-25 concepts pinned to dev); `scripts/check_gold.py` for the user task. The review UI's blind mode (MKC-29) can reuse `export_items(blind=True)`.

### MKC-25: Go/no-go vision check

- **Goal:** decide on evidence whether vision reads Berlin diagrams well enough to continue with both operators.
- **Scope:** feature 34.
- **Depends on:** MKC-23 (uses a throwaway vision call through ModelClient).
- **Test:** 5 Berlin concepts read by vision, compared against user-verified topology.
- **Success criteria:**
  - [x] Result table (concept, meters correct, upstream correct, components correct) in the status doc
  - [x] Decision recorded: **go**, or **Berlin only**; the design doc and status doc updated if Berlin only
- **As built (lane A, 28.11.2026 to 30.11.2026):** sub-issues MKC-25.1 to 25.3 (#228–#230). `draft_locked` for the whole record key (PR #225 finding 1, decision 85). `mkc.extraction.vision_check` (`load_truth`, `compare`, `check_concepts`, `results_table`, a CLI): one vision call per concept, the comparison of decision 86. The blank truth sheet `backend/data/go_no_go/truth.yaml` with concepts 12, 3, 11, 3.3 and 4.2; the procedure (user truth first, lane recommends, user decides) is decision 87. The sheet was drafted by the coordinator and verified by the user; it is validated strictly before any call. Live run 30.11.2026: all 5 concepts correct on meters, upstream and components (5 calls, EUR 0.038337); the user decided **go** on 30.11.2026.

---

## Phase 3: Vision, SachsenNetze, validation and approvals

### MKC-26: Diagram reading with agentic re-render

- **Goal:** the vision model turns a rendered diagram into the topology schema, re-rendering at a higher DPI when validation fails.
- **Scope:** features 35 and 36, plus the legend flow (the user, 30.11.2026):
  - Before any diagram is read, harness code extracts the operator's own legend ("Bezeichnungen", for example Berlin PDF p. 3) once per document.
  - Every `read_diagram` call gets that legend with the diagram.
  - Labelled boxes are classified from the legend: a "Messeinrichtung" is a meter, anything else is a device.
  - Unlabelled symbols (for example the inverter, WR) still come from the image; the wiring (upstream, attached_to) is traced from the lines.
- **Depends on:** MKC-23, MKC-25 (go).
- **Interfaces:**
  - **Produces:** `extract_legend(document) -> Legend(label -> operator wording, meter or device, our code)` (harness code, once per document), item tool `read_diagram(image: ImageRef, legend: Legend) -> Topology(meters, components)`, and a versioned prompt in `backend/prompts/read_diagram.v1.md`.
- **Test:**
  - fake model: `test_schema_violation_triggers_one_corrective_reprompt`
  - `test_validation_failure_leads_model_to_rerender_higher_dpi` (scripted tool sequence)
- **Success criteria:**
  - [x] PDF content wrapped as untrusted data in the prompt (asserted on the message)
  - [x] Few-shot examples come only from approved records of the *other* operator
  - [x] The operator's legend is in every `read_diagram` prompt, wrapped as untrusted data (asserted on the message); a label missing from the legend is reported, not guessed
  - [x] An unlabelled symbol is identified from the image and cross-checked against the text: for example Berlin's inverter (a square split by a diagonal, "=" and "~") carries the marker `*2`, and footnote `*2` names "Wechselrichter"; a symbol with no text match is flagged for review
  - [x] The legend maps operator labels to our codes; a label with no matching code (for example Berlin concept 6's "Summenzähler" meter purpose, found in MKC-24 gold batch 1) is a schema gap the ticket closes or logs
- **As built (lane A, 30.11.2026; decisions 90 to 92):** sub-issues MKC-26.1 to 26.5 (#239–#243). `mkc.extraction.legend` (`extract_legend`, Berlin and SachsenNetze legends by code, cached by document hash in `tool_cache`); `mkc.extraction.diagram` (the prompt `backend/prompts/read_diagram.v1.md`, the reply schema, one corrective re-prompt, the findings, `select_examples`); `read_diagram` real through `DocumentOps(vision=...)`, args `{image_ref}`, and real runs use the run's client; the vision call's cost joins its step's turn (`loop.charge`). `Summenzähler` in `Purpose`; the prompts ship in the image (`MKC_PROMPTS_DIR`); a pixel cap for `render_region` (`MKC_RENDER_MAX_PIXELS`). Live check on Berlin concepts 3, 6 and 5: all valid, EUR 0.026506. Labels without a code of ours are logged in the status doc.

### MKC-27: SachsenNetze segmentation

- **Goal:** two concepts per landscape page become two items.
- **Scope:** feature 37.
- **Depends on:** MKC-21.
- **Test:**
  - synthetic two-up landscape page → two regions
  - live: SachsenNetze yields 11 items
- **Success criteria:**
  - [ ] The split method chosen (detected layout vs half page) is documented in the ticket plan, with the reason
- **As built (decision 74):** `segment_sachsen(pdf) -> list[ConceptRegion]` in `mkc/extraction/sachsen.py`, registered as `SEGMENTERS["sachsennetze"]`. Half page split, as the plan `docs/superpowers/plans/271120262318-mkc-27-sachsen-segmentation.md` gives with its reasons. The 09/2025 catalogue has 12 halves; the placeholder `13 / Nr. (tbd)` is not an item, so the live count is 11.

### MKC-28: Validation and LBS inference

- **Goal:** drafts are cross-checked, and operators without codes get inferred LBS candidates with a rationale.
- **Scope:** features 38 and 39.
- **Depends on:** MKC-26, MKC-12.
- **Interfaces:**
  - **Produces:** item tool `validate_draft(draft) -> ValidationReport(errors, warnings)` and `infer_lbs(draft) -> list[LbsCandidate(code, condition, rationale)]` (provenance `inferred`).
- **Test:**
  - `test_diagram_label_missing_from_text_is_error`
  - `test_stated_lbs_not_in_table_is_error`
  - `test_topology_incompatible_with_lbs_is_warning`
  - `test_inferred_lbs_never_marked_stated`
- **Success criteria:**
  - [x] Every rule in design 8 step 4 implemented and tested
  - [x] The inference prompt is versioned; the rationale is stored per candidate
- **As built (MKC-28, decisions 93 to 95):** `validate_draft` is real (code checks against the item's region, the legend, its own LBS table row and the Codeliste's compositions); `infer_lbs` runs inside it, not as a model tool: candidates from code, one `infer_lbs` call with `infer_lbs.v1.md` writes a rationale per candidate, the report returns them with provenance `inferred`. Also: a refused key inside a tool stops the run as `setup_error`; `read_diagram` takes only renders of the item's own document; `G1`, `G2` count as the legend's `G`. Live check: 2 calls, EUR 0.020025.

### MKC-29: Review queue (API + UI)

- **Goal:** the user approves, edits or rejects drafts next to the source region; blind labelling uses the same screen.
- **Scope:** feature 40, plus the blind mode from MKC-24.
- **Depends on:** MKC-28, MKC-7.
- **Interfaces:**
  - **Produces:** `GET /api/review/queue`, `POST /api/review/{draft_id}/decision {action: approve|edit|reject, reason?, edited?}` (admin only, idempotency key required).
  - React route `/review`.
- **Test:**
  - API: `test_non_admin_forbidden`
  - `test_edit_validates_against_schema`
  - vitest: inferred LBS highlighted; reject requires a reason
- **Success criteria:**
  - [ ] The rendered source region is shown beside each draft
  - [ ] Blind mode hides the draft and saves the user's labels as gold
- **As built (decisions 99 to 101):** `mkc/api/review.py` (queue, region, decision, blind list, label and region by key); `decide_draft` in `mkc/harness/drafts.py` locks the key's draft row, answers a replayed key from `review_decision` (migration `0016`), refuses a changed body (`If-Match`) and rejects older pending items of the key as superseded; approve stops at `approved` (MKC-30 commits). The queue runs `validate_draft`'s code-only rules (`DocumentOps.check_draft`) and MKC-47's `review_priority` and `guard_extracted_text`, and names the checks that did not run; errors refuse an approval unless overridden with a reason. `MKC_GOLD_SPLIT_FILE` and the image's copy of `gold_split.yaml`. The page `/review` behind `RequireAdmin`. No live call.

### MKC-30: Commit on approval, run report, export/import

- **Goal:** approvals become catalogue records exactly once, and every run produces a report.
- **Scope:** features 41, 42 and 43.
- **Depends on:** MKC-29, MKC-17.
- **Interfaces:**
  - **Produces:** `messkonzept` (approved catalogue) table; worker handler `commit_record(decision_id)` (idempotent on `(document_hash, concept_number)`); `GET /api/runs/{id}/report`; CLI `mkc catalogue export|import`.
- **Test:**
  - `test_double_approval_commits_once` (two concurrent decisions; Review Focus 3)
  - `test_commit_after_crash_resumes_from_stored_decision`
  - `test_report_counts_match_items`
  - export → import round-trip
- **Success criteria:**
  - [ ] The run reaches `done` only when every item is committed, rejected or failed
  - [ ] Berlin fully extracted and approved once, end to end (counts in the status doc)
- **Note (decision 56):** the commit key is `mkc.harness.drafts.record_key` (document hash, concept key). `messkonzept` must have a unique constraint on it, and a test must show that a double commit leaves one record.
- **As built (decisions 102 to 104):** table `messkonzept` (migration `0017`, unique on the record key); `mkc.harness.commit.commit_record(sessions, decision_id)` (draft row locked, hash checked against the decision, insert on conflict do nothing, `approved -> committed`, run settled) and the worker's pass `commit_approved` in `Executor.run_once` (enqueue after a crash, commit, reject a superseded `draft_saved` item through the new edge `draft_saved -> rejected`, settle); the registry's `commit_record` takes a decision id; `GET /api/runs/{id}/report` in `mkc/api/runs.py`; `mkc catalogue export|import` (`mkc/extraction/catalogue.py`); `If-Match` required on decisions, a replay settles its runs. `scripts/check_catalogue.py` checks the Berlin counts.

---

## Phase 4: Evaluation

### MKC-31: Eval runner, E1 and E2

- **Goal:** one command produces versioned E1/E2 reports on the test split.
- **Scope:** features 44, 45 and 46.
- **Depends on:** MKC-30, MKC-24.
- **Interfaces:**
  - **Produces:** CLI `mkc eval run --suite e1|e2|... --split test`; reports written to `eval/reports/<ddMMyyyyHHmm>-<suite>.json` and `.md`.
- **Test:**
  - metric unit tests (field precision/recall, exact match, top-k) with hand-made fixtures
  - `test_e2_masks_berlin_printed_codes`
- **Success criteria:**
  - [ ] E1 also reports the naive pdftotext baseline from MKC-22
  - [ ] E9 (agent trajectory, decision 55): task completion, tool-choice accuracy, valid-argument rate, refusals, steps and cost per item, read from the `turn` rows
  - [ ] Reports store pass/fail per case; `mkc eval diff` lists the cases that passed in the previous report and fail now (decision 55)
  - [ ] `eval/iterations.md` started: each change made because of an eval result, with metrics before and after and the cases that changed (decision 55)
  - [ ] Reports include model ids, prompt versions, spend in EUR and set sizes
  - [ ] Results summarised in the status doc
- **Note (decision 56):** run the items with `code_version` = the git `HEAD` commit, never `dev`, so the tool cache never serves a result from before a fix. With uncommitted changes the cache must be off (`code_version=None`): `HEAD` does not name them.

### MKC-288: Revise a committed catalogue record

- **Goal:** a reviewer can reopen a committed catalogue record, correct it in the form and commit the correction, with the history kept.
- **Scope:** a "Revise" action on a catalogue record in `/review` that opens `LabelForm`; the record is replaced under the same record key (decision 56); the old body and its approval are kept. Sub-issues MKC-288.1 to 288.5 (`#380`–`#384`).
- **Depends on:** MKC-30 (done), MKC-31 (done).
- **Interfaces:** table `messkonzept_revision` (migration `0021`); `GET /api/catalogue/{record_id}`; `POST /api/catalogue/{record_id}/revision` with `If-Match`.
- **Test:** a revision replaces the record's body once, keeps the earlier body and approval, and needs an admin; a revision of a missing record is 404.
- **Success criteria:**
  - [ ] A committed record can be revised in the product (form, not JSON).
  - [ ] The earlier body and its approval are kept and visible.
  - [ ] Decision log, runbook and status doc updated.
- **As built (decisions 139 to 141):** the history table alone holds a revision (no `review_decision` row); an imported record is checked against its body's page; a body for another key or document is refused; the catalogue routes flag an invalid stored body instead of answering 500.

### MKC-32: E4, harness vs baseline

- **Goal:** measure what checkpoints cost and what they save.
- **Scope:** feature 47.
- **Depends on:** MKC-20, MKC-31.
- **Test:**
  - suite runs on **replay** for fault mechanics
  - the live no-fault and fault runs (and the live recording of each fault arm, decision 60) are deferred to MKC-365 (coordinator ruling, 03.12.2026, the minimal-live-calls rule)
- **Success criteria:**
  - [x] No-fault arm: overhead in time, cost and steps, reported for full vs baseline (built and shown on replay or fakes)
  - [x] Fault arm: completion rate, cost, repeated side effects (= 0 for full), recovery time, for each fault type (built and shown on replay or fakes)
  - [x] Report + README-ready chart data written by the runner; the report made with the scripted model committed, the live report in MKC-365
  - [x] MKC-365's scope names the E4 live runs
- **As built (decisions 143 to 145):** `mkc.eval.e4.run_e4` runs the items of `eval/e4/items.yaml` once per fault plan in `full` and in `baseline` mode; `mkc eval e4 --items FILE [--faults FILE] [--plan NAME]... [--out DIR] [--max-eur EUR] [--allow-existing-runs]` writes `<ddMMyyyyHHmm>-e4.json`, `.md` and `-e4-chart.csv`. The committed report `eval/reports/031220262028-e4.*` was made with the test suite's scripted fake model (`tests.eval.fixtures.e4.make_report`), so its `model_mode` is `scripted`, its spend is 0 and its numbers show the mechanics, not real model behaviour. The live runs are in MKC-365.
- **Known limits:** `steps` counts the billed call lost in a kill. `repeated_side_effects` is measured from `run_log` in both modes (repeated saves plus repeated enqueues). All arms share the items' record keys, so E4 runs on a database of its own and `mkc eval e4` refuses one that holds runs unless `--allow-existing-runs` is given. `--max-eur` is checked before each arm, so one arm can overshoot it: set `MKC_RUN_MAX_COST_EUR` low for a live run as well. PR #167 finding 5 is fixed for E4 (each run is created leased); findings 3, 4 and 6 and the rest of 5 stay open (decision 145).
- **Note (decision 60):** a re-prompt, a faulted tool result or a resume context changes the next request, so its replay key differs from a no-fault recording. Record each fault arm once (`MKC_MODEL_MODE=record`) before replaying it; a `ReplayMiss` stops the run with `setup_error`. Fault plans: `backend/data/e4_faults.yaml`; run them with `mkc run start --inline --mode full|baseline --faults ... --plan ...`. An injected tool timeout, 429 or malformed reply has no `run_log` row (it never reaches the registry or the provider); E4 counts it from the injector (`FaultInjector.fired`; a fault that never fired counts 0 and fails the case), decision 143 (2). Run baseline arms with `--inline`: a baseline crash loop in the worker has no cap across attempts. Repeated side effects (`repeated_side_effects`) are measured from `run_log` the same way in both modes: the ok `save_draft` calls beyond the first per item plus the `enqueue_approval` operations beyond the first per item (decision 144 (2)); the extra entries in a baseline's `RunMemory.approvals` feed only the secondary field `repeated_stored`. Open points from the PR #167 review (findings 3 to 6): fence before a baseline stop writes its report; CLI exit code 0 also for a run that ended `stopped`; `start --inline` creates and claims the run in two transactions, `--faults` without `--inline` is ignored, Ctrl-C leaves the lease to expire; baseline limits restart per attempt.

### MKC-33: E5, safeguard suite

- **Goal:** prove the safeguards hold against crafted attacks and misuse.
- **Scope:** feature 48.
- **Depends on:** MKC-30.
- **Test:** pass/fail cases:
  - synthetic injection PDFs (text and image)
  - a disallowed URL
  - invalid arguments
  - a non-allow-listed tool
  - an over-limit run
- **Success criteria:**
  - [ ] Every case passes or is documented as a known limitation with a follow-up ticket
  - [ ] Injection PDFs generated in tests, never committed as real documents
- **As built (decisions 158 to 160; sub-issues MKC-33.1 to 33.3, `#409`–`#411`):**
  - `mkc.eval.e5_pdfs` (the two injection PDFs, built at run time), `mkc.eval.e5_lab` (the scripted attacker, labelled runs, cleanup), `mkc.eval.e5_cases` (eleven cases), `mkc.eval.e5` (`run_e5`, `e5_report`) and `mkc eval e5`; the tests are in `backend/tests/safeguards/`.
  - A harness fix the suite proved needed: one reply runs at most `MKC_ITEM_MAX_CALLS_PER_REPLY` tool calls (default 8); the others are refused (`mkc.harness.loop`, decision 158).
  - All eleven cases pass with the scripted attacker; no known limitation is open. Waits for the final eval: E5 against a live model (MKC-365) and the re-run after Phase 7 (MKC-53).

### MKC-34: E6, model comparison

- **Goal:** choose a model per role by accuracy, cost and latency, within budget.
- **Scope:** feature 49. Wave 14 builds the runner (the user, 05.12.2026 19:33: build the runners now, the live runs in wave 17); no live call.
- **Depends on:** MKC-31.
- **Test:** an E1/E2 subset (about 5 concepts per model) across OpenRouter models (incl. open-weight Llama 4), Gemini, Anthropic, the Meta API and Jev Router; in this ticket on replay and fakes.
- **Success criteria:**
  - [ ] `mkc eval e6` runs the E1/E2 subset per candidate model and role from a candidate list kept in the repo, and reports accuracy, cost and latency per model and role (the report writer of MKC-31); built and tested on replay and fakes, no live call
  - [ ] The run has a `--max-eur` cost cap and stops before it would pass it
- **Moved to MKC-365 (wave 17, the coordinator, 06.12.2026):** the live E6 run, the chosen model per role written to config and justified in the design doc's decision log, and the spend within the E6 budget line (€3–4).
- **As built (decisions 216 to 218; sub-issues MKC-34.1 and 34.2, `#514`, `#515`):**
  - `mkc.eval.e6` (`load_candidates`, `run_e6` with its cost guard, the harness extraction arm), `eval/e6/candidates.yaml` (five Berlin dev concepts; 6 `extract_vision` and 5 `infer_lbs` candidates, priced with sources) and `mkc eval e6`; the tests are `backend/tests/eval/test_e6_*.py`.
  - Not yet: the provider's own cost per call (the model client keeps only the price table's), an output-token limit per call (so a candidate's first call has no output bound under the cap), and Jev Router's zero-data-retention route; all for MKC-365.

### MKC-35: CI eval gate

- **Goal:** PRs that touch prompts, models, extraction, rules or retrieval cannot lower quality unnoticed.
- **Scope:** feature 50; decision 55 (per-case regression). Wave 14 builds the gate; no live call (the user, 05.12.2026 19:33). Built by lane H: decisions 219 to 221.
- **Depends on:** MKC-31, MKC-13 (replay).
- **Test:**
  - a PR with a deliberately degraded prompt fails the gate (on fakes)
  - an unrelated PR runs at €0
- **Success criteria:**
  - [ ] The gate is one `ci` job that always runs (no `paths` filter, so it can be a required check); it reads the PR's changed files itself and runs the eval only when prompts, models, extraction, rules or retrieval changed
  - [ ] It uses replay unless prompts or models changed; the live path has a cost cap, is tested with fakes and stays off in CI until MKC-365 arms it
  - [ ] Baseline and tolerance stored in the repo; a drop beyond the tolerance fails the gate
  - [ ] The gate also fails on any case of its subset that passed in the baseline and fails now, unless the PR names it as an accepted change (decision 55)
  - [ ] Until a recorded baseline exists, the gate says "not armed" in its output and passes
- **The coordinator, after the merge:** the job is made a required check on `main`.
- **Moved to MKC-365 (wave 17):** recording the subset's replies (no replay recordings are committed today) and the real baseline, which arms the gate.

---

## Phase 5: Site advisor

### MKC-36: Site facts and follow-up questions

- **Goal:** free text becomes confirmed SiteFacts; only result-changing gaps are asked about.
- **Scope:** features 51 and 52.
- **Depends on:** MKC-13, MKC-7.
- **Interfaces:**
  - **Produces:** `POST /api/advisor/facts {text, operator_id} -> SiteFacts`, the `SiteFacts` model (design 7, `modul14a ∈ {1, 2}`), and `required_questions(facts) -> list[Question]`.
  - **Built (decisions 65 and 66):** also `POST /api/advisor/questions SiteFacts -> list[Question]` for the UI; out of scope is a 200 `SiteFacts` with `out_of_scope` notes and no facts.
- **Test:**
  - `test_extracts_pv_battery_heatpump_modul2`
  - `test_only_result_changing_unknowns_are_asked`
  - Review Focus 2: `test_english_input_handled`, `test_plugin_pv_out_of_scope`, `test_commercial_site_out_of_scope`, `test_empty_input_rejected`
- **Success criteria:**
  - [ ] Facts card with confirm/edit in the UI (vitest)
  - [ ] Modul 3 is answered as out of scope (test)

### MKC-37: Rule table and deterministic matching

- **Goal:** confirmed facts map to LBS and to the operator's approved concepts, reproducibly.
- **Scope:** features 53 and 54.
- **Depends on:** MKC-30, MKC-12, MKC-36.
- **Interfaces:**
  - **Produces:** `backend/data/rules.yaml` (prose rows drafted by one model and checked by a second of another family; provenance per row; amended by decisions 108–110, the user's ruling of 01.12.2026) and `match(facts, operator_id) -> MatchResult(candidates: list[RankedConcept], status: match|ambiguous|none)`.
- **Test:**
  - table-driven tests over the dev scenarios
  - `test_no_match_returns_none_status`
  - `test_two_equal_candidates_returns_ambiguous`
  - `test_same_input_same_output`
- **Success criteria:**
  - [ ] **User task (changed by the user, 01.12.2026):** only rows the two models disagree on, or whose citation fails (`needs_review`), are verified by the user in `/advisor/rules`; hours logged. Moved to MKC-307 (the redesigned review page).
  - [ ] The matcher calls no LLM (asserted)
- **As built (decisions 108 to 110):**
  - Rule rows with four statuses and provenance (`mkc.advisor.rules`, table `advisor_rule`, migration `0020`): `derived`, `machine_verified`, `needs_review`, `human_verified`.
  - `derived` rows are built by code from the approved catalogue and `lbs_structures.yaml` (`mkc.advisor.derive`), one per concept, at sync time (`mkc advisor rules sync`); they are not stored in `rules.yaml`.
  - Prose conditions are drafted by role `rule_draft` and checked by role `rule_check` (another model family) against the cited page (`mkc.advisor.drafting`, `mkc advisor rules draft`); agreement plus a verbatim quote is `machine_verified`, else `needs_review`. `rules.yaml` holds the 12 drafted Berlin rows of the one live run (7 `machine_verified`, 5 `needs_review`, EUR 0.125892).
  - `match` is pure and calls no LLM; `match_site` reads the database; `needs_review` rows never count, and a concept held back by one is named in `pending_review`.
  - The user reviews only `needs_review` rows in `/advisor/rules` (admin); `machine_verified` rows can be sent to review.

### MKC-307: Rule review page, one rule at a time

- **Goal:** the user checks the `needs_review` rule rows quickly; the page shows what each decision needs and nothing else.
- **Scope:** the frontend of `/advisor/rules` (lane B); user feedback of 02.12.2026 on the MKC-37 page.
- **Depends on:** MKC-37 (PR #306).
- **Interfaces:** no API change; the page uses the MKC-37 routes (`POST /api/advisor/rules/<id>`, `POST /api/advisor/rules/<id>/review`).
- **Test:** vitest component tests for the list, the progress count, the read view, edit mode and the collapsed section (`AdvisorRulesPage.{oneAtATime,edit,machine}.test.tsx`), the mutation-pass gap tests (`AdvisorRulesPage.gaps.test.tsx`, `AdvisorRulesPage.form.gaps.test.tsx`), the toggles' `aria-controls` (`AdvisorRulesPage.aria.test.tsx`) and the sentence helpers (`advisorRules.sentence.test.ts`); the MKC-37 page tests stay green, moved to the new flow where needed ("Edit", "Add LBS code", opening the collapsed section first).
- **Success criteria:**
  - [ ] A needs-review rule shows quote, reason and the condition sentence without scrolling at 1280×800 (manual check).
  - [ ] Form fields are hidden until "Edit".
  - [ ] Only selected LBS codes are shown until the picker is opened.
  - [ ] Machine-verified rows are collapsed by default.
  - [ ] Verify and edit work as before (same API calls).
  - [ ] **User task:** the user reviews the 5 `needs_review` rows on the new page (after the merge, with the coordinator).
- **As built:** a "Rules to review" list beside the open rule, with `Rule <i> of <n>` and previous and next; the open rule shows the quote (page), `Why it needs review: <reason>`, the condition sentence (`conditionSentence`) and the needs (`needsSentence`), then "Verify" and "Edit", and the provenance as one small line. Edit mode: the MKC-37 fields, LBS chips with `Remove <code>`, "Add LBS code" opens a searchable list, meters and components as pill toggles. "Checked by two models" always starts collapsed, also when nothing needs review; a row sent to review opens.

### MKC-38: Explainer with checked citations

- **Goal:** recommendations explain themselves and cite only approved records and pages.
- **Scope:** feature 55.
- **Depends on:** MKC-37.
- **Interfaces:**
  - **Produces:** `POST /api/advisor/recommend SiteFacts -> Recommendation` (design 7; the body is a bare `SiteFacts`, as for `/questions`) and `check_citations(rec, concepts) -> None | CitationError` (the approved set to check against is the second argument). Both changes accepted by the coordinator, 02.12.2026 (decision 111).
- **Test:**
  - `test_citation_to_unapproved_record_rejected`
  - `test_ambiguous_result_lists_questions_for_operator`
  - `test_explanation_mentions_inferred_lbs_as_inferred`
- **Success criteria:**
  - [ ] The recommendation card in the UI shows concept, LBS (stated/inferred), explanation, citations and open questions
- **As built (decision 111):**
  - `mkc.advisor.explain`: `recommend(facts, *, rules, concepts)` builds the `Recommendation` by code from `match`: no model call (the explanation is a template), no live call. It shows the top candidate (`match`), the tied candidates (`ambiguous`) or none, each with its matched LBS code marked stated or inferred and one citation (record, document hash column, PDF page).
  - Open questions: the tied concepts, concepts waiting for a rule review, each missing fact (`required_questions`), each scope note, and "no match" when nothing fits.
  - `check_citations(rec, concepts)` rejects a citation outside the approved set or of another operator, a wrong id, number, document or page, a concept without a citation and a `none` result with a concept; `recommend_site` runs it, and the route answers a failure with 500.
  - `/advisor`: "Get recommendation" after the questions (one click after "Confirm"); the card `RecommendationCard` shows concept, LBS (stated or inferred), explanation, citations and open questions, and nothing of a recommendation with an uncited concept.

### MKC-313: Production makes live model calls

- **Goal:** production makes live model calls, so `/advisor` extracts facts for a real site description.
- **Scope:** infra fix given to lane B (02.12.2026): after the MKC-38 deploy, `POST /api/advisor/facts` answered 503 (`ModelConfigError`) because production ran in the default `replay` mode. The coordinator added `MKC_OPENROUTER_API_KEY` to `mkc-secrets` on the VM.
- **Depends on:** nothing.
- **Interfaces:** `deploy/helm/mkc/values.yaml` sets `env.MKC_MODEL_MODE: live` (API and worker read the same ConfigMap); `ci-values.yaml` sets `replay`, so the kind test calls no provider.
- **Test:** `scripts/check_helm.py` (CI `docs` job): `live` in the chart values, `replay` in the kind values, no override in `deploy/vm/values-production.yaml`.
- **Success criteria:**
  - [ ] Production ConfigMap has `MKC_MODEL_MODE=live`; the kind CI run makes no live call.
  - [ ] Runbook describes the production key and mode (section "Production model settings (MKC-313)").
  - [ ] After deploy, `/advisor` extracts facts for a site description (the coordinator checks with the user).

### MKC-315: Advisor, show candidates that depend on unknown facts

- **Goal:** when a site fact is unknown, the advisor shows the concepts that would fit depending on the answer, instead of "No matching concept"; the user answers each open question with a click and can edit every fact.
- **Scope:** fix found in production (02.12.2026, the user's first live try): an open generation meter gave "No matching concept", the questions had no answer control and the facts form lacked the generation meter and the households (issue #315 and its comment).
- **Depends on:** MKC-37, MKC-38.
- **Interfaces:**
  - **Produces:** `MatchResult.conditional: list[ConditionalConcept]` (`depends_on: list[Dependency(field, value)]`); `Recommendation.status` `conditional`, `Recommendation.conditional`, `OpenQuestion.answers`; `applyAnswer(facts, field, answer)` in `frontend/src/lib/advisor.ts`. `POST /api/advisor/recommend` returns the new fields (no route change).
- **Test:** the production site returns 2.2 (no generation meter) and 3.3 (generation meter) as conditional candidates with citations; answering "no generation meter, no further households" gives one match (2.2); the card, the answer controls and the facts form (frontend tests).
- **Success criteria:**
  - [ ] Unknown facts give conditional candidates with citations, not "no match".
  - [ ] Answering the open questions narrows to one concept.
  - [ ] The user tries the site above in production (checked with the user after the deploy; production's 2.2 row is already `human_verified`).
- **As built (decision 112):**
  - `mkc.advisor.match`: an open fact (a follow-up question's field, plus the inverter of an open battery) turns a failing condition into a `Dependency`; concepts that hold on the known facts with at least one dependency go to `conditional`. `status`, `candidates` and `pending_review` keep their MKC-37 meaning. A concept with an own `needs_review` row is never conditional.
  - `mkc.advisor.explain`: status `conditional` when only conditional concepts fit; one citation per conditional concept; each open question names the concepts each answer leads to; beside a confirmed match the explanation names the confirmed concept first and lists the conditional ones apart. `check_citations` refuses an uncited conditional concept and a confirmed concept in a `none` or `conditional` result.
  - `/advisor`: each open question is a group with its options as buttons (a number and "Answer" for the households); an answer re-runs the questions and the recommendation, and the facts card is remounted with the answered facts. The facts form covers PV system, feed-in, own generation meter, battery, inverter, §14a devices and further households; a value leaves `unknown`, "not stated" joins it, and a PV system switched on lists its generation meter unknown. The card shows the conditional concepts under "Depends on your answer" with `if <fact> is <value>`.

### MKC-39: E3, advisor evaluation

- **Goal:** measure the advisor on the test scenarios for both operators.
- **Scope:** feature 56.
- **Depends on:** MKC-38, MKC-31.
- **Test:** 25 scenarios × 2 operators (test split reported); an LLM judge with a rubric for explanation quality, spot-checked by the user.
- **Coordinator ruling (03.12.2026):** the expected answers are derived from verified data (the approved catalogue and the verified rule table) where possible; drafted ones are cross-checked by a second model in MKC-365. The user verifies only the disagreements and a blind subset, in the product's form (MKC-355's page), in MKC-365. The live advisor run and the live judge are deferred to MKC-365; this ticket builds and tests the runner and the judge on replay or fakes.
- **Success criteria:**
  - [ ] The E3 scenario set (both operators, test split marked), each expected answer marked derived or drafted, and checked by a set check
  - [ ] Report with top-1 concept, LBS accuracy, citation validity, question precision and judge scores (built and shown on replay or fakes)
  - [ ] MKC-365's scope names the E3 live run and the user's verification (hours logged there)
- **As built (decisions 146 to 148):** sub-issues MKC-39.1 to 39.3 (`#412`, `#413`, `#415`). The sets are in `eval/e3/` (one file per operator, checked by `mkc.eval.e3_sets.check_set`); the runner is `mkc.eval.e3`; the judge is role `e3_judge` with the prompt `backend/prompts/e3_judge.v1.md`; the command is `mkc eval e3`. Top-1 counts only a single confirmed concept; ambiguous and conditional results are counted per operator. SachsenNetze's expected answers are all drafted, with inferred LBS codes.

---

## Phase 6: Submittable release

### MKC-40: Runs page and trace view

- **Goal:** operators can start, resume and inspect runs in the UI.
- **Scope:** features 57 and 58.
- **Depends on:** MKC-30, MKC-19, MKC-11.
- **Test:** vitest for list, status badges, the resume button, the trace timeline; API tests for `GET /api/runs` and `POST /api/runs/{id}/resume`.
- **Success criteria:**
  - [ ] Shows state, stop reason, cost, steps, the backup status, and database and storage usage
  - [ ] Each trace links to Langfuse
- **As built (decisions 115 and 116):** one start function, `mkc.harness.start.start_run`, for `mkc run start` and `POST /api/runs` (coordinator ruling 1); `mkc.api.runs_page` serves the run list, start, resume, trace (one event per `run_log` row) and `GET /api/admin/usage`; the Langfuse link is `<host>/trace/<trace id>` (no project id setting). Cost and steps come from the stored turns, or for a baseline run from its `run_log` model rows. The page lives on `/runs` behind `RequireAdmin`; "Start run" asks for confirmation in a dialog naming the operator, the live model calls and the configured cost limit (`GET /api/runs/limits`). `mkc run resume` keeps its own resume code; `resume_run` could replace it in a later ticket.

- **MKC-333 (follow-up, lane E):** Resume on `/runs` opens the same confirmation dialog as Start (decision 116): the run's operator, the live model calls and the cost limit from `GET /api/runs/limits`; cancel posts nothing, confirm posts once. Decision 130 not used.

### MKC-41: Catalogue and comparison view

- **Goal:** approved concepts per operator, side by side by LBS.
- **Scope:** feature 59.
- **Depends on:** MKC-30.
- **Test:** `test_comparison_groups_by_lbs`; vitest for the stated/inferred markers.
- **Success criteria:**
  - [ ] "Berlin 4.4 ≈ SachsenNetze 3-5"-style rows rendered from data, never hard-coded
- **As built (decisions 118 and 119):** `mkc.api.catalogue` serves `GET /api/catalogue` (records per operator, only operators with a record) and `GET /api/catalogue/comparison` (rows by LBS code, `no_lbs` apart) to any signed-in user, read-only, from the `messkonzept` table. The page `/catalogue` (`CataloguePage`, `components/catalogue/`) shows the table "LBS comparison", the concepts without a code and the concepts per operator, each code with its own "(stated)" or "(inferred)". Operators are shown by id. Sub-issues MKC-41.1 to 41.3 (`#323`–`#325`). The mutation pass added `test_catalogue_view_mutants.py` (rows sorted by code, the concept key from the record column) and `lib/catalogue.marker.test.ts` (an unknown provenance reads "(inferred)").

### MKC-42: Eval report page

- **Goal:** the latest evaluation results are visible in the app.
- **Scope:** feature 60.
- **Depends on:** MKC-31 to MKC-35, MKC-39.
- **Test:** vitest renders a report fixture.
- **Success criteria (synced with the amended issue #42):**
  - [ ] Shows E1–E6 with set sizes, split, model ids, spend and date
- **Wave 15 scope (the coordinator, 06.12.2026):** the page is built from the committed report files (`eval/reports/*.json`, read at frontend build time, so Vercel's build carries them; no backend route, the image ships no `eval/`, decision 173); behind the same sign-in as the review pages; it shows each suite's latest report and says when a suite has no report yet (E6 and the gate have none until MKC-365). Tested with vitest on report fixtures.
- **Not in the amended issue:** the earlier second criterion (the regressions against the previous run and a link to the improvement log, decision 55) is not built here; the coordinator opens a follow-up ticket for it at the wave's end (ruling F10).
- **As built (MKC-42, decisions 234 to 236):** `/eval/reports` (admin only, nav link "Eval reports") reads the reports through an eager Vite JSON glob in `frontend/src/lib/evalReports.ts`; the date is the file name's stamp; the latest report per suite by date, then the `-<n>-` suffix. E1 to E6 and the gate always listed, E7, E8 and E9 only with a report (ruling F7). Each report shows its date, split, model ids, spend as written, set sizes and scalar metrics; next to the metrics, "Not run `n`", "Stopped by a limit `n`" and the cap note when a run did not do everything (ruling F9). A non-JSON file fails the build; a bad shape fails `npm test`, both naming the file (ruling F6). Compose's build has no `eval/` and shows "No report yet" (ruling F8). Tests: `src/lib/evalReports.test.ts`, `src/pages/EvalReportsPage.test.tsx`, `EvalReportsPage.route.test.tsx`, `EvalReportsPage.rulings.test.tsx`, `EvalReportsPage.mutation.test.tsx` (the mutation pass's gap test).

### MKC-43: Public read-only demo

- **Goal:** visitors try the product without logging in, at zero LLM cost.
- **Scope:** feature 61.
- **Depends on:** MKC-41, MKC-38.
- **Test:**
  - `test_public_routes_make_no_model_calls` (ModelClient spy)
  - `test_public_routes_rate_limited`
  - `test_public_routes_are_read_only`
- **Success criteria:**
  - [ ] Catalogue, comparison and precomputed advisor examples, plus a "how it works" panel
  - [ ] Linked from the README
- **As built (decisions 155 to 157):** `mkc.api.public` serves `GET /api/public/catalogue`, `/comparison` (the signed-in routes' JSON) and `/examples` without sign-in, GET only, rate-limited per client (`MKC_PUBLIC_RATE_LIMIT_PER_MINUTE`, 429; `X-Forwarded-For` only from `MKC_TRUSTED_PROXIES`, which the Helm chart sets to the k3s pod network). The examples are computed from five fixed synthetic Berlin sites with `recommend_site` (no model, no write) and kept per app for `MKC_DEMO_EXAMPLES_CACHE_SECONDS`; nothing is stored in the pod. `mkc demo build` writes the same JSON to a file as a preview. The page `/demo` (`pages/demo/DemoPage`, `lib/publicApi.ts`) shows "How it works", the examples, the LBS comparison and the catalogue; the README links it. Sub-issues MKC-43.1 to 43.3 (`#422`, `#423`, `#425`).

### MKC-44: README, security notes, runbook, demo script, presentation

- **Goal:** the repo explains itself for reviewers and employers.
- **Scope:** features 62 and 63.
- **Depends on:** MKC-40 to MKC-43.
- **Test:** markdown lint and a link check in CI; README purpose paragraph reviewed against the brief's criterion.
- **Success criteria:**
  - [ ] README: purpose paragraph (goal, problem, how it works), architecture diagram, how to run, results, limitations, prior-art line, data and privacy notes, the showcase link near the top
  - [ ] Security and privacy notes covering the six review topics
  - [ ] Runbook complete (deploy, rollback, restore drill, lease timings)
  - [ ] Demo script and presentation material following the brief's six points
- **As built (MKC-44, lane Y, branch `mkc-44-readme-docs`):** the README, `docs/101220262258-security-and-privacy.md`, `docs/101220262258-demo-script.md`, `docs/101220262258-presentation.md` and the runbook pass. `scripts/check_submission_docs.py` is the link check and the structure check; CI's `docs` job runs it. The final eval numbers came with MKC-365 and MKC-53 (PR #674); the showcase link is MKC-45's.

### MKC-45: Showcase upload (user task)

- **Goal:** the project is on the Turing College showcase.
- **Scope:** feature 64.
- **Depends on:** MKC-44.
- **Success criteria:**
  - [x] Uploaded by the user; the link added near the top of the README in both repos (11.12.2026: <https://showcase.turingcollege.com/project/8739649b-3bbf-4ff1-81dd-c0e2ed6c21c0>, README line 3, MKC-675)

---

## Phase 7: RAG and decision layer

### MKC-46: Decision-layer spike

- **Goal:** prove or disprove the Jev call path via OpenRouter.
- **Scope:** feature 65.
- **Depends on:** MKC-13.
- **Test:** a live call with three Noul questions and one Choice question through `langchain-typesafe` against OpenRouter (`~typesafe/jev-latest`); the response is parsed into typed answers.
- **Success criteria:**
  - [ ] Result recorded in ADR 004 and the status doc: working path, or the documented alternative
  - [ ] The LLM fallback stays the default until this passes

### MKC-47: DecisionClient and wiring

- **Goal:** guard and gating decisions come from the decision layer, with a fallback switch.
- **Scope:** features 66 and 67.
- **Depends on:** MKC-46, MKC-36, MKC-26.
- **Interfaces:**
  - **Produces:** `mkc.decision.client.DecisionClient`, with `noul(q, state) -> float`, `choice(q, criteria, state) -> ChoiceAnswer` and `score(q, rubric, state) -> ScoreAnswer`.
  - Backend chosen by `MKC_DECISION_BACKEND=jev|llm`.
- **Test:**
  - `test_fallback_switch_routes_to_llm`
  - `test_thresholds_compared_as_bands`
  - wiring tests for the scope guard, follow-up gating, injection guard, page triage and review priority
- **Success criteria:**
  - [ ] Flagged injection content is shown to a human, never silently dropped (test)
  - [ ] `langchain-typesafe` pinned
- **As built (decisions 96 to 98):**
  - `DecisionClient.from_settings(settings, *, model_client=None)`; `decide(state, questions)` also takes Score questions; the LLM fallback runs on the role `decide`.
  - `mkc.decision.thresholds.Band`, `DEFAULT_BANDS`.
  - `mkc.decision.wiring`: `guard_text`, `guard_extracted_text`, `triage_pages`, `review_priority` (lane A's MKC-29 calls the last three); the advisor's scope guard, gating and injection guard; `retrieve(..., guard=None)` for MKC-51.

### MKC-48: E8, decision-layer evaluation

- **Goal:** compare decision-model and LLM decisions on labelled sets.
- **Scope:** feature 68.
- **Depends on:** MKC-47, MKC-31.
- **Success criteria:**
  - [ ] **User task:** labelled sets verified (scope, fact-stated, injection, page triage); hours logged
  - [ ] Accuracy, calibration, latency and cost per question and backend; thresholds tuned on dev, pinned in config
- **As built (decisions 124 to 126; sub-issues MKC-48.1 to 48.4):**
  - `mkc.eval.e8_sets` and the four synthetic sets in `eval/e8/`; `mkc.eval.e8` (`run_e8`, `e8_report`, `tune_bands`) and `mkc eval e8`; bands pinned per model id in `backend/data/decision_bands.yaml` (`MKC_DECISION_BANDS_FILE`); the replay key includes the structured-output method (N4).
  - Waits for the final eval: the user's verification of the sets (form: MKC-355), the live run of both backends, the real tuning.

### MKC-355: E8 sets, the user's form for the disagreements

- **Goal:** the user verifies the E8 labelled sets by answering only the disagreements, in a form.
- **Scope:** a page in the product that lists `mkc.eval.e8_sets.disagreements(set)` for the four sets in `eval/e8/`; the answer is written into the item's `verified` field; the time of each answer is recorded. Follow-up of MKC-48 (coordinator ruling 5, 02.12.2026). Sub-issues MKC-355.1 to 355.3 (`#406`–`#408`).
- **Depends on:** MKC-48.
- **Success criteria:**
  - [ ] the user sees only the unverified disagreements, with what is needed to answer each
  - [ ] answers land in `verified` in the set files, with the times the hours are summed from (shown by tests)
  - [ ] the user's real pass and the hours in the status doc happen in MKC-365 (coordinator ruling, 03.12.2026: the sets hold no drafted item until MKC-365's cross-check)
- **As built (decisions 149 to 151):**
  - `mkc.api.eval_sets`: `GET /api/eval/disagreements`, `POST /api/eval/disagreements/{set}/{id}` (`If-Match`), `GET /api/eval/answers`, admin only; the setting `MKC_EVAL_SETS_DIR`; 503 "not available here" where the sets directory is missing (production).
  - `Item.answered_at` and `Item.opened_at` in `mkc.eval.e8_sets` (optional); one atomic write per answer.
  - The page `/eval/sets` (`EvalSetsPage`, `lib/evalSets.ts`), nav link "Eval sets".
  - Waits for the final eval (MKC-365): the drafted items and their cross-check, the user's pass in the form, and the hours in the status doc (summed from the `opened_at`/`answered_at` pairs).

### MKC-49: Corpus loader, chunking and embeddings

- **Goal:** the narrow legal corpus is loaded, chunked per paragraph, embedded and indexed.
- **Scope:** features 69 and 70.
- **Depends on:** MKC-5.
- **Interfaces:**
  - **Produces:** tables `corpus_document`, `chunk(embedding vector, tsv tsvector)`, CLI `mkc corpus load`, and `backend/data/corpus_sources.yaml` (EnWG §14a, MsbG, BK6-22-300 + Anlage 1, BK8-22/010-A, operator texts; licence class per source).
- **Test:**
  - `test_chunk_boundaries_follow_paragraphs` (synthetic law text)
  - `test_every_chunk_has_source_reference`
  - `test_non_official_sources_not_written_to_repo`
- **Success criteria:**
  - [ ] One multilingual embedding model chosen and recorded in ADR 004

### MKC-50: Hybrid retriever

- **Goal:** keyword and vector search combined, robust for paragraph references.
- **Scope:** feature 71.
- **Depends on:** MKC-49.
- **Interfaces:**
  - **Produces:** `retrieve(query, k) -> list[RetrievedChunk(chunk_id, score, source_ref, text)]`, using reciprocal rank fusion.
- **Test:**
  - `test_paragraph_reference_found_by_keyword` ("§ 14a")
  - `test_rrf_merges_rankings`
  - `test_retrieved_text_marked_untrusted`
- **Success criteria:**
  - [ ] Latency per query logged in the trace
- **As built (decisions 79 to 81):** `retrieve(query, k=5, *, session, embedder, tracers=(), scope=None)` in `mkc.rag.retriever`; the embedder needs `embed_query` (the query instruction lives there). The keyword side ORs the query's terms; a third ranking, the reference side, keeps a paragraph the query names (`§ 14a Abs. 1`) in the result. Latency: one `RetrievalTrace` per call; `Tracer.span_retrieval` writes it to `run_log` (kind `retrieval`) and Langfuse (`retriever`) when the call has a run scope, otherwise only a log line. `EmbeddingClient` has trace hooks (`EmbedTrace`). For MKC-51: build prompts from `RetrievedChunk.as_prompt_data()` only, and decide how "ask why" retrievals (no run) are traced. The MKC-49 review findings 1 to 5 and `MKC_CORPUS_SOURCES_FILE` are in this ticket too.

### MKC-51: Legal reasons and "ask why"

- **Goal:** recommendations quote the legal reasons, and users can ask grounded follow-up questions.
- **Scope:** features 72 and 73.
- **Depends on:** MKC-50, MKC-38.
- **Interfaces:**
  - **Produces:** `POST /api/advisor/why {record_key, question} -> GroundedAnswer(status, text, passages, records)` (amended 02.12.2026; see "As built").
- **Test:**
  - `test_answer_cites_only_retrieved_or_approved_sources`
  - `test_no_relevant_passage_returns_not_covered`
  - `test_injection_passage_does_not_change_answer_policy`
- **Success criteria:**
  - [ ] UI shows quoted passages with source links
- **As built (MKC-51, decisions 127 to 129):** the interface is `POST /api/advisor/why {record_key, question} -> GroundedAnswer(status, text, passages, records)`: recommendations are not stored, so the request names the approved record it asks about (coordinator ruling, 02.12.2026). The recommendation gains `legal_reasons` (`found`, `not_covered`, `unavailable`). A passage is relevant when the question names its paragraph or its cosine reaches `MKC_RAG_MIN_COSINE` (default 0.5). The citation policy is enforced in code after the model call. Follow-ups: the reference side ignores the law name, and `§ 14A` and the second number of `§§ 14a, 14b` are missed (MKC-50 review). MKC-367 (decisions 135–137): the legal reasons make one query embedding and up to three guard decisions under one overall deadline (`MKC_LEGAL_REASONS_DEADLINE_SECONDS`) in a bounded pool, only for a recommended concept (else `null`); "ask why" answers 503 whenever it cannot run.

### MKC-52: E7, RAG evaluation

- **Goal:** measure retrieval and grounding quality.
- **Scope:** feature 74.
- **Depends on:** MKC-51, MKC-31.
- **Coordinator ruling (03.12.2026):** the gold passages for about 20 "why" questions are drafted by one model and cross-checked by a second in MKC-365; the user verifies only the disagreements in the product's form (MKC-355's page). The live retrieval and judge runs are deferred to MKC-365; this ticket builds and tests the runner and the metrics on fixtures, replay or fakes. RAGAs-style metrics are our own code through `ModelClient` (no direct provider SDK).
- **Success criteria:**
  - [ ] The E7 question set (about 20 questions) with gold-passage slots, checked by a set check
  - [ ] precision@k and recall@k for hybrid vs vector vs keyword; faithfulness, answer relevancy, context precision (built and shown on fixtures, replay or fakes)
  - [ ] MKC-365's scope names the E7 live run, the gold-passage verification (hours logged there) and setting `MKC_RAG_MIN_COSINE`
- **As built (decisions 152 to 154; sub-issues MKC-52.1 to 52.4):**
  - `mkc.rag.retriever.retrieve(..., mode=)` (`hybrid`, `vector`, `keyword`); `mkc.eval.e7_set` and the set `eval/e7/questions.yaml` (21 questions, every gold slot empty and unverified); `mkc.eval.e7` (`run_e7`, `e7_report`, `why_answerer`) and `mkc eval e7 [--judge]`; the role `e7_judge` and the prompts `e7_*.v1.md`; `mkc.rag.answer.answer_why_sourced`.
  - Under `--judge` the answer is the product's own "ask why" for questions that name a `record_key`; the others get the retrieval metrics only and are counted as not judged.
  - Waits for MKC-365: the gold passages and record keys, the user's verification, the live runs, `MKC_RAG_MIN_COSINE`.

### MKC-53: Re-run E3/E5 and update the release

- **Goal:** the submitted state reflects Phase 7 honestly.
- **Scope:** feature 75.
- **Depends on:** MKC-47, MKC-51, MKC-52, MKC-48.
- **Success criteria:**
  - [ ] E3 and E5 re-run; differences to the Phase 6 results explained
  - [ ] Eval page shows E1–E8; README, showcase and status doc updated in both repos

---

## Phase 8: Optional extras

### MKC-54: Read-only MCP server for the catalogue

- **Scope:** feature 76.
- **Success criteria:**
  - [ ] Tools: `list_operators`, `get_concept`, `compare_by_lbs`; read-only
  - [ ] Security notes (confused deputy, rate limits) in the README
  - [ ] Tested with an MCP client

### MKC-55: LangGraph comparison arm for E4

- **Scope:** feature 77.
- **Wave 15 scope (the coordinator, 06.12.2026; the user's rule of minimal live calls):** the LangGraph port (new dependency `langgraph`, allowed only in this ticket) and E4's third arm are built and tested on replay and fakes; the live E4 run of the arm moves to MKC-365. Findings in ADR 001 from the build (structure, checkpointer, lines of code, what the harness does that the graph needs extra code for); the measured comparison is added after MKC-365.
- **As built (MKC-55, lane A, 07.12.2026; decisions 246 to 248):** `mkc/eval/e4_langgraph.py` (the graph, LangGraph's in-memory saver), `run_e4(..., langgraph=True)` and `mkc eval e4 --langgraph`; `langgraph==1.2.25` in the optional extra `langgraph-arm`, which the image and CI's sync do not install; the tests that need it run in one more CI step with `uv run --with`.
- **Success criteria:**
  - [ ] The extraction item loop ported to LangGraph with its checkpointer
  - [ ] E4 run as a third arm
  - [ ] Findings added to ADR 001

### MKC-56: Third operator

- **Scope:** feature 78.
- **Operator (the user, 06.12.2026; replaces the earlier SWKN Karlsruhe choice, see issue #56):** NEW Netz (Mönchengladbach), "Zulässige Messkonzepte", Stand 10.09.2025 (11 pages: a cover and 10 concepts, one per page; full text layer). It prints no LBS codes, so every code is inferred and shown as inferred. Code part in wave 15 (lane A2, no live call); the live extraction in wave 17.
- **Wave 15 scope, code part (the coordinator, 06.12.2026):** NEW Netz in the allow-list and `operators.yaml`, its segmenter (one concept per page) and text-field layout, tested on synthetic PDFs built in the tests (no PDF in the repo); licence handling documented (runbook and design row). Extraction, approval, gold and evaluation (live) move to MKC-365 (wave 17).
- **As built (MKC-56, wave 15, decisions 231 to 233; no sub-issues: one operator's layout):** operator `new-netz` with the dated URL (a new edition is a config change); `segment_new_netz` in `SEGMENTERS`; `read_new_netz` behind `extract_text` (title with the VBEW reference, the note and the column's paragraphs as applications, printed formulas in the new optional `TextFields.formulas`); NEW Netz's ten keys in `gold_split.yaml`; licence handling in the runbook and decision 233.
- **Success criteria:**
  - [ ] A third catalogue (e.g. VBEW-based) loaded at runtime, extracted, approved and evaluated
  - [ ] Licence handling documented

## Deferred (cut in the independent review; kept for later)

- **MKC-57: Broader RAG corpus** (feature 79; built in wave 15, lane D; no live call). Success: EEG passages, BDEW guides and edi@energy documents fetched at runtime, never committed; E7 re-run. Wave 15 scope (the issue, 06.12.2026): the new sources (EEG passages from gesetze-im-internet.de; BDEW guides and edi@energy documents only where a public, allow-listed URL exists and the licence allows fetching; never committed, decision 81) are added to the sources file with their layouts and chunking, tested on synthetic text; the production load (live embeddings) and the E7 re-run move to MKC-365; licence notes per source in the runbook. *As built (decisions 255 and 256; sub-issues MKC-57.1 to MKC-57.3):* six EEG paragraphs (`eeg-9`, `eeg-10a`, `eeg-21`, `eeg-21b`, `eeg-24`, `eeg-48`), every entry with its `layout`; `eeg-3` left out (its quoted definitions do not fit decision 193); BDEW guides and edi@energy documents left out (no licence grant; the user may ask BDEW for consent); `ALLOWED_HOSTS` checked by the fetcher before any request, every fetch error naming the source; a law named with a paragraph ("§ 3 EEG", "MsbG § 3") scopes the retriever's reference side; `rerank_strict`'s docstring fixed.
- **MKC-58: Embedding-model comparison** (feature 80; built in wave 15, lane C; no live call). Success: local multilingual model vs Gemini embeddings compared in E7; choice recorded in ADR 004. Wave 15 scope (the issue, 06.12.2026): the local multilingual embedding model runs through `EmbeddingClient` from an optional dependency group that the image and CI do not install; E7 gains the comparison (one arm per embedding model), tested with fakes; the comparison run and the choice in ADR 004 move to MKC-365. *As built (decisions 243 to 245; sub-issues MKC-58.1 and MKC-58.2):* `intfloat/multilingual-e5-small` through `EmbeddingClient` as the provider `local` (EUR 0, live only), from the extra `local-embeddings` (`sentence-transformers` 6.3.0); `mkc eval e7 --compare-embeddings` writes the `e7_embed` report, the models side by side, vector ranking only. The baseline is the product's Qwen model, not Gemini (the guardrail refused Gemini's embedding model, ADR 004).
- **MKC-59: Reranker** (feature 81; built in wave 14, lane D; amends decision 23; no live call). Success (the issue, amended 06.12.2026): a reranker in the retrieval pipeline behind a switch (off by default), its model call through `ModelClient`, no local model in the image; E7 computes and reports the delta (hybrid against hybrid with the reranker) on the seeded corpus with fakes. Moved to MKC-365 (wave 17): the live E7 delta and the decision whether to switch the reranker on. As built (decisions 225 and 226; sub-issues MKC-59.1 and MKC-59.2): `MKC_RAG_RERANK` and `MKC_RAG_RERANK_POOL` (default 20); "ask why" reranks the pool with one call (role `rerank`, prompt `rerank.v1`), cuts to five, then applies the floor; any model error keeps the hybrid order; `mkc eval e7 --rerank` reports `reranked.*`, `rerank_delta.*` and `rerank_fallbacks`.
- **MKC-60: Automated monthly restore test** (feature 82; built in wave 14, lane G, decisions 228 to 230; amends decision 24). Success (the issue, amended 06.12.2026): a scheduled CI job restores the latest dump and checks row counts; failure alerts; the job prints only counts: no row, no dump and no artifact leaves the runner (the repo is public). User task: the upload link is write-only (decision 49), so the job needs a read-and-list link for `nightly/` as a GitHub secret; until it exists the job is built and tested against a fixture dump. *As built:* `.github/workflows/restore-test.yml` (monthly and by hand, home repo only, environment `restore-test`, secret `MKC_BACKUP_READ_URL`) runs `scripts/restore_test.sh`: `scripts/fetch_latest_dump.py` downloads the latest `nightly/mkc-<UTC>.sql.gz`, `scripts/restore_backup.sh` restores it, `scripts/check_restore_counts.py` checks `scripts/restore_minimums.txt` (`messkonzept` 19). `scripts/check_workflows.py` allows that one secret there only (decision 229). The end-to-end tests carry the `docker` marker and run in CI's `image` job (decision 230). No sub-issues (one workflow, its script and its check, tested together). *Set up 06.12.2026:* the user created the read link; the secret `MKC_BACKUP_READ_URL` is in the environment `restore-test`; the first manual run (47693468156) passed (`messkonzept` 19, the other tables 0).

---

## Process tickets

Coordinator tickets that change how the agents work, not the product.

### MKC-309: Catch stale docs before review

- **Goal:** stop review FAILs on stale docs (PRs #287, #304, #306 and #308 failed on docs that no longer matched the code or the branch).
- **Scope:** `scripts/pr_docs_report.py`, run last by `scripts/pre_pr.sh`; the AGENTS.md docs-fresh pass (development agent) and docs-drift pass (coordinator); the PR template's head and commit list. Sub-issues MKC-309.1 to 309.3 (`#319`–`#321`).
- **Depends on:** none.
- **Interfaces:** `python scripts/pr_docs_report.py [--base BASE] [--body FILE | --pr N] [--gate-log LOG] [--summary FILE]`; `PR_BODY` and `PRE_PR_LOG` for the gate.
- **Test:** pytest on throwaway repos and bodies (`test_pr_docs_report.py`), the gate's stubbed runs (`test_pre_pr.py`), `check_agents.py` and `check_templates.py`; calibrated on the heads of 8 merged PRs.
- **Success criteria:**
  - [ ] `pre_pr.sh` fails when the PR body misses a branch commit or carries stale test counts.
  - [ ] `pre_pr.sh` fails when code changed after the lane file's last update.
  - [ ] AGENTS.md has the docs-fresh pass (development agent) and the docs-drift pass (coordinator, before review); `check_agents.py` asserts both.
  - [ ] The next three lane PRs get no review finding about stale docs (tracked in `HANDOFF.md` after the merge).
- **As built (decision 114):** the coordinator's notes on #309 (comment of 02.12.2026): the script is named outside `check_*.py`, the board status is not checked, the backlog is a warning.

### MKC-334: pr_docs_report.py never passes a check it could not run

- **Goal:** `scripts/pr_docs_report.py` never passes a check it could not run (the PR #332 review notes, comment 7358594194).
- **Scope:** `--pr N` fails when `gh` can't read the body; a test for the gate's `PR_BODY` pass-through; the ticket key and `PR #<n>` as whole words; a stale "Last updated" line; the hook docs (warn against `pre-commit install --hook-type commit-msg`); the PR-naming step in AGENTS.md step 4; the `uv.lock`/migrations exemption decided. Sub-issues MKC-334.1 to 334.4 (`#338`–`#341`).
- **Depends on:** MKC-309 (done).
- **Interfaces:** `python scripts/pr_docs_report.py ...` unchanged; new failure messages.
- **Test:** pytest on throwaway repos and a fake `gh` (`test_pr_docs_report.py`), `test_pre_pr.py`, `test_agents_hook_and_pr_step.py` and `check_agents.py`.
- **Success criteria:**
  - [ ] `--pr N` fails when the body can't be read.
  - [ ] `PR_BODY` reaches the report as `--body` (test).
  - [ ] `MKC-30` is not satisfied by `MKC-309`.
  - [ ] A stale "Last updated" fails the report.
- **As built (decision 131):** the coordinator's rulings 1 to 5 of 02.12.2026: the stamp check runs on docs-only branches too; `MKC-30.1` names `MKC-30`; the hook is documented, never reinstalled; the exemption stays all-or-nothing; `PR #<n>` is matched as a whole word.

### MKC-305: Written times are never later than their commits

- **Goal:** a written time can't be later than the commit that wrote it (three review FAILs on 01.12.2026, PR #287 B3 and PR #304 B1 and B2; three repeats on 02.12.2026).
- **Scope:** `scripts/pr_docs_report.py` (beside MKC-334's stale-stamp code, so one place checks both sides) fails a `**Last updated:**` line or `- **dd.MM.yyyy HH:MM**` log entry in `HANDOFF.md`, `handoff/lane-*.md` and the status doc later than its commit's committer time; it runs in `pre_pr.sh` and CI's `docs` job; `test_check_handoff.py` reads the template's stamp from the file. Sub-issues MKC-305.1 to 305.4 (`#361`–`#364`).
- **Depends on:** MKC-334 (done).
- **Interfaces:** CI's `python3 scripts/pr_docs_report.py --base origin/main`; the message names `path:line`, the written time and the commit time.
- **Test:** synthetic git repos (`test_pr_docs_report.py`), `test_late_stamps_wiring.py`, `test_pre_pr.py`, `check_agents.py`.
- **Success criteria:**
  - [ ] The check runs in `pre_pr.sh` and CI, and `check_pre_pr.py` keeps them in step.
  - [ ] AGENTS.md "Restart files" names the check.
  - [ ] Editing `handoff/TEMPLATE.md` with a bumped stamp passes the gate.
- **As built (decision 132):** the coordinator's rulings 1 to 4 of 03.12.2026: each line is checked at the head against the commit that last wrote it (a correcting commit clears it); CI gets the full history and the literal command; the template is not covered.

### MKC-396: Faster merge loop

- **Goal:** cut the time from "built" to "merged" (wave 10: seven merges of `main` into open PRs, each with a conflict fix, a full gate and CI; doc conflicts on almost every merge; full gates for one-line doc fixes; both PR #395 FAILs on stale "in review" lines). The user approved the five fixes on 03.12.2026.
- **Scope:** (1) branch protection `strict = false` (the user's command); (2) lanes never edit the status doc; (3) a docs-only gate in `scripts/pre_pr.sh`; (4) no temporary state words in the status doc, checked; (5) no PR-naming commit.
- **Depends on:** none.
- **Interfaces:** `scripts/pre_pr.sh`, `scripts/pr_docs_report.py`, `scripts/check_handoff.py`, `scripts/check_agents.py`, AGENTS.md, ADR 005, design sections 14 and 18, the PR template.
- **Test:** `test_pre_pr.py` (a throwaway repo per case), `test_pr_docs_report.py`, `test_merge_loop_rules.py`, `test_agents_hook_and_pr_step.py`.
- **Success criteria:**
  - [ ] `main`'s branch protection no longer requires up-to-date branches (the user's command; output logged).
  - [ ] A lane PR touches no status-doc line; AGENTS.md says so.
  - [ ] A docs-only commit's gate runs no pytest and `pr_docs_report.py` accepts it.
  - [ ] The status doc carries no temporary state words; a check enforces it.
  - [ ] No PR-naming commit is required.
- **As built (decision 142):** sub-issues MKC-396.1 to 396.3 (#397–#399); a PR is also updated after another migration or `uv.lock` PR merged; the coordinator approves the deploy gates only after `main`'s `ci` run is green.

### MKC-391: Workflow checks catch the wave 10 review gaps

- **Goal:** the workflow checks catch the gaps the wave 10 reviews found (PR #379 review notes 1 and 2, PR #390 review notes 1 and 2).
- **Scope:** `scripts/check_workflows.py`: (1) the gitleaks range self-test's `/tmp/` rule reads the `git init` path; (2) a repeated `--log-opts` on a `gitleaks git` line is refused; (3) the `Vercel CLI (pinned)` step in `cd.yml` uses `timeout -k 10s 5m` and the checker requires `-k`; (4) the checker requires each install to be the condition of an `if`. Sub-issues MKC-391.1 to 391.3 (`#403`–`#405`).
- **Depends on:** MKC-360, MKC-310 (done).
- **Interfaces:** the problem lines: case 1 contains `git init`, case 2 `--log-opts` and `repeated`, case 3 `-k`, case 4 `if`.
- **Test:** `test_workflow_checks_wave10_gaps.py` (a tmp copy of `.github/` per case), `test_workflow_checks_wave10_gaps_dev.py`, `test_workflow_checks_391_gaps.py` (the mutation pass's gap tests), `test_vercel_cli_retry_shell.py` (a fake `npm` that ignores SIGTERM).
- **Success criteria:**
  - [ ] All four cases are caught by the checker (or the shell test for 3).
- **As built (decision 161):** gitleaks keeps the last of a repeated `--log-opts` (read from its source); the `-k` grace counts towards the attempt when the checker compares both attempts with the step's `timeout-minutes`.

### MKC-431: Vercel builds only production, no PR previews

- **Goal:** Vercel builds only the production frontend, from `cd`, so PR pushes no longer use up the Hobby plan's build rate limit.
- **Scope:** `frontend/vercel.json` turns off every Git deployment; `scripts/check_vercel.py` requires it; decision 163 amends decision 18 and handles decisions 31 and 45; ADR 002 and the runbook. Sub-issues MKC-431.1 and 431.2 (`#432`, `#433`).
- **Depends on:** none.
- **Interfaces:** `frontend/vercel.json` (`"git": {"deploymentEnabled": false}`); `check_vercel.problems(root)` gives a `git.deploymentEnabled` line for any other value.
- **Test:** `test_vercel_production_only.py` (a tmp `frontend/vercel.json` per case; the repo's file, the docstring, decision 163 and ADR 002).
- **Success criteria:**
  - [ ] `frontend/vercel.json` turns off every Git deployment; the check enforces it, with a test that was red first.
  - [ ] Decision 163 and ADR 002 say why; decisions 31 and 45 are handled.
  - [ ] The first PR after the merge shows no `Vercel` preview check; the `cd` run of the merge commit deploys the frontend (checked by the coordinator after the merge).
- **As built (decision 163):** only the documented all-off form is accepted (a branch map is refused: an unlisted branch defaults to on); decision 45's `MKC_CORS_ORIGIN_REGEX` is kept for now (emptying it is a follow-up); decision 31's Clerk preview check stands as history.

### MKC-439: CI, workflow checks and production settings follow-ups (wave 11)

- **Goal:** close the CI, workflow-check and production-setting follow-ups of wave 11 (PR #424 and PR #434 reviews, CI run 47234111270, PR #427 and PR #430).
- **Scope:** (1) `scripts/check_workflows.py`: a piped Vercel CLI install, `gitleaks git` in any spelling, the `git init` command's real target; (2) the worker outage tests restore on the worker's wait, not a 1-second timer; (3) production's `MKC_CORS_ORIGIN_REGEX` empty, `check_helm.py` holds it, the config comments; (4) ADR 002's preview lines in the past tense; (5) the 0x08 byte in `handoff/lane-b-next.md`; (6) a shared `strip_ansi` test helper. Sub-issues MKC-439.1 to 439.3 (`#443`–`#445`). Lane G, wave 12, decisions 164 to 166.
- **Depends on:** MKC-391, MKC-431 (done).
- **Interfaces:** `check_workflows.problems(root)` and `_range_self_test_problems(code, flag)` (new problem lines with `pipe`, `repeated` and `--log-opts`, `git init`); `check_helm.problems(root)` names a non-empty production `MKC_CORS_ORIGIN_REGEX`; `tests.worker.test_outage.Outage.restore_on_wait(worker)`; `tests.helpers.cli.strip_ansi(text)`.
- **Test:** `test_workflow_checks_439_gaps.py`, `test_workflow_checks_439_dev.py`, `worker/test_tracing_outage_race.py`, `worker/test_outage.py`, `test_production_cors_regex.py`, `test_check_helm_cors_439.py`, `test_cli_output_helper.py`.
- **Success criteria:**
  - [ ] Items 1–6 done, each with its evidence.
- **As built (decisions 164 and 165; 166 not used):** every pipe after an install is refused, also behind `set -o pipefail`; `git init -q -b main /tmp/rangetest > /dev/null` is accepted; the VM copy of the production values is the coordinator's step after the merge (runbook "Change a setting or a secret"). No mutation pass (decision 162: no production logic).

### MKC-402: Docs-only gate tests for --no-renames, deletion and a failing git call

- **Goal:** the docs-only gate's tests pin what PR #400's round 3 review found untested (notes N10 to N12).
- **Scope:** tests only, in `backend/tests/test_pre_pr.py`: (1) N10, an uncommitted rename of code to `.md` (`--no-renames` in `tree_changes`); (2) N11, real deletions of a code file, uncommitted and committed; (3) N12, a failing git call never reads as "no code changed" (a `git` stub). No change to `scripts/pre_pr.sh`. Lane G, wave 12; decision 167 not used; no sub-issues.
- **Depends on:** MKC-396 (done).
- **Interfaces:** none new; the tests drive `scripts/pre_pr.sh` with stubs, as before.
- **Test:** each note's tests fail on a hand mutant of the behaviour they pin; the PR body lists each mutant and the test that kills it.
- **Success criteria:**
  - [ ] Each of N10–N12 has a test that kills its mutant.

### MKC-448: Worker test timer races

- **Goal:** the heartbeat test, and every other worker test, no longer races a timer.
- **Scope:** tests only, in `backend/tests/worker/`: (1) `test_heartbeat.py::test_worker_refreshes_heartbeat_on_every_poll` ages the file after the heartbeat thread's first write and stops the worker after its next write, not on 0.2 s and 0.6 s timers (it failed once in MKC-402's gate with `assert aged.is_set()`); (2) `test_worker.py::test_run_stops_on_sigterm` raises SIGTERM from the worker's first `run_once`, after `run()` installed its handler; (3) `test_outage.py::test_shutdown_ends_the_wait_for_an_unreachable_database` shuts down on the worker's first wait, as `Outage.restore_on_wait` (MKC-439) does. The timers left (`_run_briefly`'s stopper, the 10 s watchdogs) can not race; the PR body says why. No change in `mkc/worker/`. Lane G, wave 12; decision 168 not used; no sub-issues.
- **Depends on:** MKC-439 (done).
- **Interfaces:** none new; the tests wrap the executor's own calls (`_touch`, `run_once`, `wait`).
- **Test:** `backend/tests/worker/test_timer_races.py` slows one worker step (the first heartbeat write, `build_executor`, the executor's start) and runs each real test: red on the timer forms, green after.
- **Success criteria:**
  - [ ] The test holds under a slowed poll; no `threading.Timer` race left in the worker tests (or each remaining one closed with a reason).

### MKC-440: E8 form: one verified key per answered item

- **Goal:** the E8 disagreements form writes a valid set file for every item shape.
- **Scope:** `backend/src/mkc/api/eval_sets.py` (the answer write only): the item's null `verified`, `answered_at` and `opened_at` lines (`null`, `~` or empty) are replaced, never repeated, and the layout check re-reads the new text with a loader that refuses a repeated key (decision 169; decision 170 not used); tests in `backend/tests/eval/test_e8_form_one_verified_key.py` and `backend/tests/eval/test_e8_form_one_key_mutation_gaps.py`; #355's key line (`Â·`) fixed on GitHub. The four set files under `eval/e8/` are unchanged. Lane C, wave 12; sub-issue MKC-440.1 (`#450`).
- **Depends on:** MKC-355 (done). Before MKC-365's verification pass.
- **Interfaces:** `POST /api/eval/disagreements/{set}/{id}` unchanged; the written file has one key each per answered item and loads with a strict (duplicate-key-refusing) YAML loader.
- **Test:** red first: answering an item with `verified: null`, `verified: ~`, a bare `verified:`, or `answered_at` / `opened_at` set to null leaves exactly one key each, LF and CRLF; a repeat the form cannot avoid, or a comment on a null line, is a 422 with the file unchanged.
- **Success criteria:**
  - [ ] The test is red first and green after; the four set files are unchanged.

### MKC-436: Evaluation runners ready for the live run (wave 11 follow-ups)

- **Goal:** the evaluation runners are safe to run live in MKC-365: no lost results, no silent zero counts, no stale wording.
- **Scope:** (1) E4 pins a full arm's `enqueue_approval` rows (`enqueues`); (2) an E4 arm that fails with an error other than `InjectedKill` keeps the finished arms and is reported; (3) "replay report" -> `scripted` on #32, #421 and the lane A file; (4) PR #167 findings 3, 4, 6 and the rest of 5 in the harness and `mkc run`; (5) report names that can't collide; the image half (the E3/E7 sets in the image) closed with a reason; (6) E3 shows a `not_run` operator's drafted count; E7 counts `no_record_key` before `no_context` and answers each question against its own `record_key`. Lane A, wave 12, decisions 171 to 173; sub-issues MKC-436.1 to 436.3 (`#453`–`#455`).
- **Depends on:** MKC-32, MKC-39, MKC-52 (done). Before MKC-365.
- **Interfaces:** E4 arm `enqueues`, report `failed`; `write_report` stems `<ddMMyyyyHHmmss>[-<n>]-<suite>`; `e3_report(...)["not_run_counts"]`; `mkc.eval.e7.WhyAnswerer`; `start_run(lease_owner=..., lease_seconds=...)`; `mkc run --inline` exit codes 3, 4 and 130.
- **Test:** each item gets a test that fails without the fix (no live call).
- **Success criteria:**
  - [ ] Items 1–6 done or each closed with a reason in the PR.
- **As built (decisions 171 to 173):** after a failed E4 arm no further arm starts; a baseline attempt counts the earlier attempts' billed (`live` and `record`) model cost in `run_log` (amends decision 60 (3)); the E3/E7 sets stay out of the image and MKC-365 runs E3 and E7 from a checkout. Mutation pass by the test agent before the first push (decision 162).

### MKC-457: Evaluation runner follow-ups from PR #456

- **Goal:** close the small gaps the PR #456 review left in the evaluation runners before MKC-365's live run.
- **Scope (review comment 7414716560, notes 1–7):** (1) `mkc run resume --inline` resumes and leases in one transaction; (2) a failed E4 arm's run left `running`: documented (E4 on its own database with no worker); (3) report files created exclusively; (4) the `run_log.mode` comment in `backend/src/mkc/db/models.py` (`live` and `record`); (5) lane A's copy of answer 6 (`--questions` -> `--set`); (6) mutant M13 run, gap test added; (7) the committed scripted E4 report: documented, not regenerated. Lane A, wave 12, decisions 174 to 176; sub-issues MKC-457.1 to 457.3 (`#459`–`#461`).
- **Depends on:** MKC-436 (done). Before MKC-365.
- **Interfaces:** `resume_run(session, run_id, *, lease_owner=None, lease_seconds=0.0)`, `LeasedElsewhere`; `mkc.eval.report.write_files(out_dir, suite, files, *, now)` and `report_files(report, *, now)`; `write_report` and `write_e4` unchanged in their signatures and names.
- **Test:** red first for items 1, 3 and 6 (no live call); items 2, 4, 5 and 7 are docs.
- **Success criteria:**
  - [ ] Items 1–7 done or each closed with a reason.
- **As built (decisions 174 to 176):** a lease another owner holds is refused with exit 1 in every resumable state, `stopped` included; a taken E4 chart name moves all three files to the next stem. Mutation pass by the test agent before the first push (decision 162).

### MKC-487: Resume and report-writer hardening

- **Goal:** `mkc run resume --inline` and the report writer have no fragile edges left.
- **Scope (PR #462 review comment 7419155006, notes 1–5):** (1) `resume_run` flushes before `claim_run`'s SELECT; (2) a lease owner without `lease_seconds` is refused (`resume_run` and `start_run`); (3) `_process`'s own exit 1 names the lease holder; (4) an error between the inline lease's commit and `_process`'s `try` releases it (`resume` and `start`); (5) report files are written to a temporary name and linked into place, the `.json` last. Lane A, wave 13, decisions 204 and 205 (206 not used); sub-issues MKC-487.1 (`#499`, items 1–4) and MKC-487.2 (`#500`, item 5).
- **Depends on:** MKC-457 (done).
- **Interfaces:** `resume_run(session, run_id, *, lease_owner=None, lease_seconds=None)` and `start_run(..., lease_owner=None, lease_seconds=None)` (an owner needs `lease_seconds` > 0, else `ValueError`); `mkc.cli` `start`, `resume`, `_process`; `mkc.eval.report.write_files(out_dir, suite, files, *, now)` unchanged in signature and names.
- **Test:** red first for 1–5 (`backend/tests/test_resume_hardening_487.py`, `backend/tests/eval/test_report_atomic_487.py`); no live call.
- **Success criteria:**
  - [ ] Items 1–5 done or each closed with a reason.
- **As built (decisions 204 and 205):** item 2 refuses rather than defaults (`resume_run` gets no settings); item 5 moves each file in with `os.link` (no overwrite, decision 175), and only the `.json` is never seen and then removed, so readers look only for `*.json` (runbook). Mutation pass by the test agent before the first push (decision 162): 27 mutants, 24 killed with one gap test (a Ctrl-C right after the inline lease's commit), 3 equivalent or near-equivalent.

### MKC-452: E8 form 422 instead of 500 for anchors

- **Goal:** the E8 form answers 422, never 500, for every set file it can't safely change.
- **Scope (PR #451 review comment 7412046941, notes 1–5):** (1) `_write_answer` in `backend/src/mkc/api/eval_sets.py` composes the cut text inside the `try` around the strict re-read, so an anchor on the answered null line that an alias elsewhere uses (`verified: &n null`, `*n` in another item) is the layout check's 422, not a 500; (2) the dash-line null on the list's first item is pinned (422 at the route, `_cut_nulls` returns None: mutant M5); (3) notes 3–5 (the whole-file strict re-read names the answered item, `<<` merge keys refused, comment placement) are known limits in the runbook's "E8 disagreements form (MKC-355)" section. Tests in `backend/tests/eval/test_e8_form_422.py`. Lane C, wave 12; decisions 177–178 not used; sub-issue MKC-452.1 (`#463`).
- **Depends on:** MKC-440 (done).
- **Interfaces:** consumes `mkc.api.eval_sets` (`_cut_nulls`, `_insert`, `_StrictLoader`); `POST /api/eval/disagreements/{set}/{id}` answers 422 for those files.
- **Test:** red first for 1 (500 before the fix); pinning tests for 2.
- **Success criteria:**
  - [ ] Both cases answer 422 with the file unchanged; the known limits are in the runbook.

### MKC-437: E5 safeguard suite follow-ups

- **Goal:** close the E5 safeguard suite's gaps the PR #435 review found.
- **Scope (review comment 7396923689, notes 2–9):** (1) the per-reply cap as the `Limits` field `max_calls_reply` (from the executor's `Settings`), refusals beyond it answer their own code `reply_call_cap` and are traced as a `ToolTrace`; (2) `MKC_ITEM_MAX_CALLS_PER_REPLY` in the runbook's "Limits and retries" table; (3) `mkc eval e5` refuses a database with runs unless `--allow-existing-runs`, like E4; (4) sabotage tests for the six cases without one; (5) the corrective re-prompt test drives the production path (and `>`); (6) MKC-365 watches the cap on legitimate traffic (a line in #365's body); (7) the lane H file's "In progress" wording. Lane H, wave 12, decisions 179 to 181; sub-issues MKC-437.1 to 437.3 (`#465`–`#467`).
- **Depends on:** MKC-33 (done).
- **Interfaces:** `Limits.max_calls_reply`; `run_item` and `process_run` without `max_calls_reply`; `mkc.harness.loop.reply_call_cap(limits)`; the tool error code `reply_call_cap` (a refusal); `ToolRegistry.trace`; `mkc eval e5 --allow-existing-runs`; `mkc.eval.e5.runs_held`.
- **Test:** each item gets a test that fails without the fix (no live call); item 2 a runbook check (`test_mkc437_docs.py`); item 7 is the lane file's wording, no test.
- **Success criteria:**
  - [ ] Items 1–5 and 7 done, each with a red-first test; item 6 written into MKC-365.
- **As built (decisions 179 to 181):** the corrective re-prompts of `infer.infer_lbs` and `diagram.read_image` escaped `<` but not `>`; both escape `>` now (in lane A's `infer.py` and `diagram.py`). E9 keeps its own refusal set, so its `refused` count leaves `reply_call_cap` out (a follow-up). Mutation pass by the test agent before the first push (decision 162).

### MKC-438: Public demo follow-ups

- **Goal:** the public demo's open points from the PR #428 review.
- **Scope (review comment 7394112710):** (1) a home-page link to `/demo`; (2) the rate limiter's table stays bounded, decision 156's wording corrected; (3) the per-replica limit documented; (4) a runbook line that the `X-Forwarded-For` handling relies on Traefik replacing the header, and the two-network check's steps (its result is the coordinator's, after the deploy); (5) `DemoPage` loads the examples apart from the catalogue and the comparison, `ExamplesCache` computes outside its lock; (6) a demo site that ends `none`; (7) lane F's MKC-43 red-run stamp. Lane F, wave 12, decisions 182 to 184; sub-issues MKC-438.1 to 438.3 (`#469`–`#471`).
- **Depends on:** MKC-43 (done).
- **Interfaces:** `mkc.api.public.RateLimiter`, `ExamplesCache`, `DEFAULT_SITES`; `HomePage`, `DemoPage`.
- **Test:** red first for 1, 2, 5 and 6 (`backend/tests/public/test_public_limiter_bounded.py`, `test_examples_cache_lock.py`, `test_demo_none_example.py`; `frontend/src/pages/HomePage.demo.test.tsx`, `src/pages/demo/DemoPage.examples.test.tsx`); 3, 4 and 7 are docs.
- **Success criteria:**
  - [ ] Items 1–7 done or each closed with a reason.
- **As built (decisions 182 to 184):** every new limiter window, a first-time client's included, drops the windows that are over (no size cap); the examples cache computes outside its lock with no single-flight; the page shows the comparison and the catalogue whatever the examples route answers, with an alert in the examples region when it fails; `DEFAULT_SITES` gains `berlin-heat-pump-modul1` (a heat pump under Modul 1, which no Berlin rule names). The home page links `/demo` with a plain anchor. The runbook's "Public demo" section names the per-replica limit (`api.replicas: 1` in production), the Traefik header rule and the two-network check's steps. Mutation pass by the test agent before the first push (decision 162).

### MKC-392: Ask why reads its prompt first; the legal-reasons pool's shutdown

- **Goal:** "ask why" and the legal reasons spend nothing they don't need and never hold up a shutdown.
- **Scope (PR #385 review comment 7376329472, notes 1–5):** (1) `answer_why` reads and checks its prompt before the query embedding and the guard decisions; (2) a call that outlives the deadline holds one database connection, named in ADR 004 and the runbook (the status doc's line is the coordinator's); (3) the legal-reasons pool never holds a pod's shutdown; (4) the "at once" refusal bound tightened so MKC-367's surviving mutant dies; (5) decision 135's "677 ms" reworded as one whole question's retrieval. Lane D, wave 12, decisions 185 and 186 (187 not used); sub-issues MKC-392.1 to 392.3 (`#473`–`#475`).
- **Depends on:** MKC-367 (done).
- **Interfaces:** `mkc.rag.answer.answer_why` and `legal_reasons_within` unchanged; `build_messages` takes the loaded `Prompt`; `_pool.submit(fn)` returns a `concurrent.futures.Future`.
- **Test:** red first for 1 and 3 (`backend/tests/rag/test_why_prompt_first.py`, `test_legal_reasons_pool_bounds.py`, `test_legal_reasons_daemon_pool.py`); 4 is pinned in `test_legal_reasons_pool_bounds.py`; 2 and 5 are docs.
- **Success criteria:**
  - [ ] A broken prompt answers 503 with no model call.
  - [ ] Shutdown with a hung call is bounded and documented.
- **As built (decisions 185 and 186):** the prompt is read right after the record (an unknown record is still 404 first); `_pool` starts one daemon thread per accepted search, bounded by the unchanged `_slots`, because the stdlib executor joins its non-daemon workers before any `atexit` handler. Mutation pass by the test agent before the first push (decision 162).

### MKC-393: Review and rule pages: Clerk ids and odd stored bodies

- **Goal:** the review and rule pages never show raw Clerk ids or crash on an odd stored body.
- **Scope (PR #378 review comment 7374180833 notes 2–3; PR #386 round 2 comment 7377517985 N5–N6, round 1 N1):** (1) "Sent to review by" uses MKC-311's name rule; (2) `RequireAdmin`'s bounce to `/sign-in` keeps the full path and query; (3) the read-only record view shows applications, formulas, footnotes and meter types; (4) an earlier body that is not a record reads "not a valid record", `LbsCodes` never throws or shows "stated" without provenance, an error boundary per body; (5) records listed in `invalid` appear in "Catalogue records" and can be revised there. Lane B (the ticket spans lanes A and B), wave 12, decisions 188 to 190; sub-issues MKC-393.1 to 393.3 (`#477`–`#479`).
- **Depends on:** MKC-311, MKC-288 (done).
- **Interfaces:** the admin-only 409 of `GET /api/catalogue/{record_id}`: `detail` = `{message, record_id, body_hash, body}`; `frontend/src/lib/returnTarget.ts` (`safeReturnTarget`, `signInPath`), `frontend/src/lib/recordBody.ts` (`isRecordBody`, `keyReadable`), `CatalogueRefused` and `invalidBodyOf` in `frontend/src/lib/catalogue.ts`; `LbsCodes` stays exported from `EntryCard`.
- **Test:** red first for every item (`AdvisorRulesPage.sentBy`, `App.signInReturn`, `ReviewPage.records.fullBody`, `.invalidBody`, `.boundary`, `.invalidListed`, `.invalidScript`, `LbsCodes.odd`; `backend/tests/catalogue/test_invalid_record_detail_body.py`, `test_review_pages_docs.py`).
- **Success criteria:**
  - [ ] No raw Clerk id on either page.
  - [ ] An invalid earlier body never crashes the page and never shows "stated" without provenance.
- **As built (decisions 188 to 190):** the return target travels as Clerk's `redirect_url` query parameter and reaches `<SignIn>` as `forceRedirectUrl` only when it is a same-site path. The page decides from the body alone whether it is a record (a structural check, not the schema). An invalid record whose concept number, operator or source can't be read is listed and shown, but says it can only be repaired by script (coordinator answer 11); an editable key in the form is a follow-up. Mutation pass by the test agent before the first push (decision 162).

### MKC-394: Legal reasons, short and specific to the concept

- **Goal:** the legal reasons under a recommendation are short and specific to the concept.
- **Scope (the user's MKC-317 try in production, 03.12.2026: concepts 4.2 and 5.2 both showed MsbG § 2, § 3 Abs. 2 and § 60 Abs. 3 as whole Absätze):** (1) a short excerpt per passage, the full Absatz behind "Show all"; (2) the query uses the recommended concept (title, meter purposes) and the confirmed facts; (3) a pure definitions list (§ 2) ranks below a specific passage unless the query names a defined term. Lane D, wave 12, decisions 191 to 193; sub-issues MKC-394.1 to 394.4 (`#481`–`#484`).
- **Depends on:** MKC-51, MKC-367 (done).
- **Interfaces:** `mkc.rag.excerpt.excerpt(text, query)`, `MAX_EXCERPT_CHARS`; `QuotedPassage.excerpt` (additive); `legal_query(facts, concept=None)` (one `Concept` or several); `find_legal_reasons` and `legal_reasons_within` take `record_keys`; `defined_terms`, `definitions_last`; frontend `QuotedPassage.excerpt?`.
- **Test:** red first for every item (`backend/tests/rag/test_legal_excerpt.py`, `test_legal_query_concept.py`, `test_legal_query_concepts.py`, `test_legal_definitions_rank.py`, `test_legal_definitions_rank_concept.py`; `frontend/src/components/advisor/WhyPanel.excerpt.test.tsx`).
- **Success criteria:**
  - [ ] Each passage shows a bounded excerpt, the full text on demand.
  - [ ] The query uses the recommended concept and its facts.
  - [ ] Checked on replay or fixtures; one live smoke check only with the coordinator's go.
- **As built (decisions 191 to 193):** the route passes the recommended record keys and the search loads the concepts in its own never-fail block; an ambiguous result names every concept, titles first. The definitions list is told by its shape and reordered within the three passages, not dropped. The excerpt is built from the query each passage was found with, so "ask why" passages carry one too and share the toggle. No live call (MKC-365 checks it live). Mutation pass by the test agent before the first push (decision 162).

### MKC-492: Backend image takes Debian security updates

- **Goal:** the backend image passes the `image` job's grype scan again.
- **Scope (PR #491's `image` job, run 47500343816, 05.12.2026):** the pinned `python:3.12-slim-trixie` ships OpenSSL 3.5.9-1~deb13u1 with High CVEs fixed in 3.5.10-1~deb13u1 (trixie-security); the newest upstream digest still ships 3.5.9. (1) The runtime stage of `backend/Dockerfile` runs `apt-get upgrade -y` in the layer that installs `postgresql-client-17`; (2) `scripts/check_containers.py` refuses a runtime stage without it.
- **Depends on:** none.
- **Interfaces:** `backend/Dockerfile`, `scripts/check_containers.py`.
- **Test:** the check fails on the old Dockerfile and passes on the new; the `image` job's scan passes.
- **Success criteria:**
  - [ ] `python scripts/check_containers.py` fails before the Dockerfile change and passes after.
  - [ ] The `image` job's grype step passes on the PR.

### MKC-494: Image scan follow-ups from PR #493

- **Goal:** the image that is published is the image that was scanned, and the MKC-492 rule cannot pass falsely.
- **Scope (PR #493 review comments 7437797178 and 7437902923, non-blocking notes 1–5):** (1) the published backend image is built without a cached apt layer, or the pushed image is scanned; (2) `scripts/check_containers.py` needs update, upgrade and install in one `RUN`; (3) its docstring lists the rule; (4) ADR 002 names the reproducibility trade-off; (5) the frontend image is scanned, or why not is recorded. Lane G, wave 13, decisions 194 to 196; no sub-issues (ruling 9).
- **Depends on:** MKC-492 (done).
- **Interfaces:** `.github/workflows/ci.yml`'s backend build-push steps, `scripts/check_containers.py` (`backend_problems`), `scripts/check_workflows.py` (`build_cache_problems`), ADR 002, the runbook.
- **Test:** red first: `backend/tests/test_check_containers_494.py`, `backend/tests/test_workflow_checks_494.py`; the development agent's `test_check_containers_494_dev.py`; the mutation pass's gap tests `test_mutation_gaps_494.py`.
- **Success criteria:**
  - [ ] The published backend image is scanned, or built without a cached apt layer.
  - [ ] Items 2–5 done.
- **As built (decisions 194 to 196):** both backend build-push steps set `no-cache-filters: runtime` and `check_workflows.py` holds it; `check_containers.py` reads the runtime stage's `RUN`s (continuations joined, `&&` split) and needs update, upgrade, the `postgresql-client-17` install and the lists' removal in order in one of them; the frontend image is not scanned (built only by Compose, never pushed or deployed; `npm audit` covers its packages). Mutation pass by the test agent before the first push (decision 162).

### MKC-485: Public demo: per-visitor rate limit and limiter follow-ups

- **Goal:** the public demo's rate limit counts each visitor apart and stays cheap under a flood.
- **Scope (MKC-438's two-network check of 04.12.2026; PR #472 review comment 7423318350, notes 1, 3, 7 and 8):** (1) all visitors shared one bucket (k3s ServiceLB hid the visitor's address): `externalTrafficPolicy: Local` on k3s' Traefik service; (2) the limiter cleans at most once per window; (3) back-pointers on decision rows 155 and 157; (4) a test that the examples cache counts its expiry from before `compute`; (5) the examples alert no longer says the catalogue and the comparison "still show". Lane F, wave 13, decisions 197 to 199; no sub-issues.
- **Depends on:** MKC-438 (done).
- **Interfaces:** `mkc.api.public.RateLimiter._sweep(now)`, `ExamplesCache`; `deploy/vm/traefik-config.yaml`; `scripts/check_helm.py`; `DemoPage`.
- **Test:** red first for 1's check, 2 and 5 (`backend/tests/public/test_public_limiter_sweep_485.py`, `backend/tests/test_check_helm_traefik_485.py`, `frontend/src/pages/demo/DemoPage.allfail.test.tsx`); 4 is `backend/tests/public/test_examples_cache_expiry_485.py` (green on the code, it kills MKC-438's mutation survivor 2); 1 live is the runbook's two-network check after the merge.
- **Success criteria:**
  - [ ] The two-network check's step 2 answers 200 (or the fix chosen is recorded with its reason).
  - [ ] Items 2–5 done.
- **As built (decisions 197 to 199):** `RateLimiter.allow` cleans the table through `_sweep` on a new window only when no cleanup ran in the last window, so the table holds at most two windows' clients (MKC-438's bound test now asserts two windows). `deploy/vm/traefik-config.yaml` is a k3s `HelmChartConfig` setting `service.spec.externalTrafficPolicy: Local`, held by `check_helm.py`; after the merge the user copies it to the VM by hand and the coordinator records the two-network check (runbook "Public demo"). The examples alert names only the examples' failure. Mutation pass by the test agent before the first push (decision 162).

### MKC-486: E9 counts per-reply cap refusals; refusal trace test

- **Goal:** the per-reply cap's refusals are counted everywhere and their trace path is tested.
- **Scope (PR #468 review comment 7421919826, notes 1–2):** (1) `mkc.eval.e9.REFUSALS` was its own set and left out `reply_call_cap`: E9 imports `mkc.harness.tools.REFUSALS`; (2) a repo test that a `reply_call_cap` refusal's `ToolTrace` reaches `run_log` through the worker's real `Tracer.span_tool`. Lane H, wave 13, decision 201 (202 and 203 not used); no sub-issues (only item 1 needs code).
- **Depends on:** MKC-437 (done).
- **Interfaces:** `mkc.eval.e9.REFUSALS` is `mkc.harness.tools.REFUSALS`; `mkc.observability.Tracer`.
- **Test:** `backend/tests/safeguards/test_mkc486_reply_cap_refusals.py`: item 1 red first; item 2's two guards were green on the code, so their red-first evidence is two recorded sabotage runs (lane H file).
- **Success criteria:**
  - [ ] E9 counts `reply_call_cap` refusals.
  - [ ] A test pins the refusal trace in `run_log`.
- **As built (decision 201):** `e9.py` imports the harness's refusal set and keeps no copy, so a new refusal code is counted without a second edit; item 2 needed no production change. Mutation pass by the test agent before the first push (decision 162).

### MKC-490: Legal-reasons excerpt edge cases

- **Goal:** the legal-reasons excerpt has no edge cases left.
- **Scope (PR #489 review comment 7428661827, notes 1, 3 and 5):** (1) `excerpt("")` is `""` but whitespace-only text over the bound comes back whole: guard it; (2) a chunk without a heading line (the preamble block) loses its first line: keep it when it is not a heading; (3) the sentence split is slow on unnatural text (`("x"*450 + ". Der ") * 200`, 91,200 characters: 15.54 s): make it linear. Note 4 stays with MKC-365. Lane D, wave 13, decisions 210 to 212; no sub-issues (one function's edge cases in one file).
- **Depends on:** MKC-394 (done).
- **Interfaces:** `mkc.rag.excerpt.excerpt(text, query, limit=MAX_EXCERPT_CHARS)` unchanged.
- **Test:** red first for 1–3 (`backend/tests/rag/test_excerpt_edge_cases.py`, `backend/tests/rag/test_excerpt_linear_marks.py`; 3 with a 2 s bound per call in a child process killed after 8 s).
- **Success criteria:**
  - [ ] Items 1–3 done.
- **As built (decisions 210 to 212):** blank text of any length gives `""` (narrows decision 191's "a text that fits is unchanged"). The first line is left out only when it has a chunk heading's shape, read from the chunker's own patterns. `_is_end` reads only the word before a mark and the whitespace and lead-in before it, never the whole text before the mark, so the split is linear in every shape tried (the review's shape now takes 0.008 s). A period right after a line break now ends a sentence (decision 212 (3)). Mutation pass by the test agent before the first push (decision 162): 16 mutants, 12 killed at first, all 16 after the gap tests in `backend/tests/rag/test_excerpt_edge_mutation_gaps.py`.

### MKC-497: Upgrade rule gaps from PR #496

- **Goal:** the backend image's upgrade rule and runtime-stage reading have no known false pass left.
- **Scope (PR #496 review comment 7439369183, non-blocking notes 1, 3 and 5):** (1) `scripts/check_containers.py` passed `--no-act`, `--recon`, `-o APT::Get::Simulate=true` and `apt-get install -y upgrade` (any word `upgrade` counted): refuse them, or list them in the known limits; (2) require `runtime` to be the backend Dockerfile's last stage; (3) the runbook bullet "When the scan fails on a package with a fix" says what to do. Lane G, wave 13, decisions 213 to 215; no sub-issues (one check script and one runbook bullet).
- **Depends on:** MKC-494 (done).
- **Interfaces:** `scripts/check_containers.py` (`backend_problems`, `_is_upgrade`, `_apt_subcommand`, `_stage_after_runtime`), the runbook, design row 195.
- **Test:** red first: `backend/tests/test_check_containers_497.py` (test agent) and `backend/tests/test_check_containers_497_dev.py` (the development agent's spellings).
- **Success criteria:**
  - [ ] Items 1–3 done.
- **As built (decisions 213 and 214; 215 not used):** the upgrade's words are shell-unquoted and long options matched in any case; the upgrade is `apt-get` whose sub-command is `upgrade`, `dist-upgrade` or `full-upgrade`, with `-y`, no simulate, download-only, stop, help or version flag (also with `=value`), no cluster of short flags and no `-o` setting (`-o X`, `-oX`, `-o=X`, `--option`) of `APT::Get::Simulate` and its kin (any value); a `FROM` after the runtime stage fails, indented or not; the runbook lists rerun (a fix in trixie-security), a base digest bump (a newer digest with the fix) or wait. Known limits in decision 213 (4). No mutation pass (one check script, decision 162).

### MKC-488: Review page: editable key for invalid records, exact labels

- **Goal:** every invalid catalogue record can be fixed in `/review`, and the page's labels and counts are exact.
- **Scope (MKC-393 follow-ups 1 to 3; PR #480 review comments 7426434797 and 7427020886):** (1) a record whose key fields can't be read gets an editable key (concept number, operator, source document, page) in the revise form, checked against the record key; (2) `marker()` shows "provenance missing" for anything but `stated` or `inferred`; (3) the progress line's invalid count updates after a revise. Lane B, wave 13, decisions 207 to 209; sub-issues MKC-488.1 (`#501`, item 1) and MKC-488.2 (`#502`, items 2 and 3).
- **Depends on:** MKC-393 (done).
- **Interfaces:** `LabelForm`'s optional `keyEntry` prop; `KeyEntry`, `keyEntryOf`, `checkKey`, `withKey` in `frontend/src/lib/messkonzept.ts`; `marker(provenance: unknown)`; the revision's 422 `record_key_mismatch` also for a committed record's `source.page`; no API shape change, no migration.
- **Test:** red first (`backend/tests/catalogue/test_revise_entered_key.py`, `test_revise_key_fallbacks.py`, `test_review_key_docs.py`; `ReviewPage.records.editableKey`, `.liveCount`, `catalogue.marker.provenance`, `messkonzept.key`).
- **Success criteria:**
  - [ ] No invalid record needs a script to be revised.
  - [ ] Items 2 and 3 done.
- **As built (decisions 207 to 209):** the key fields replace the read-only source list for every invalid record, filled from the stored key where it can be read (PR #509 review round 1 F1: a readable key can hold a wrong page); the server's existing key check serves the entered key, plus a page check for a committed record (its item's page or its stored page). When no operator can be read, the operator comes from the item's task, else another record of the same document, else a registered operator (the `operator` table or `operators.yaml`; decision 208). Mutation pass by the test agent before the first push (decision 162): 24 mutants, 21 killed, 3 equivalent; one survivor killed by the gap test in `backend/tests/catalogue/test_revise_key_mutation_gaps.py`.

### MKC-507: Upgrade rule follow-ups from PR #504

- **Goal:** the backend image's upgrade rule has no known false pass or common over-refusal left.
- **Scope (PR #504 review round 2, comment 7455394710, non-blocking notes 1–4):** (1) sense prefixes pass and simulate (`apt-get upgrade -y --with-simulate`, `--enable-simulate`, `--yes-simulate`, `--yes-s`): refuse them, or list them in row 213 (4) with the reason; (2) a line continuation inside a word passes (`--simu\` then `late`: the check joins with a space, Docker with nothing); (3) a shell comment inside a `RUN` passes (a shell runs only the update; predates MKC-497, decision 195's `&&` split); (4) `DEBIAN_FRONTEND=noninteractive apt-get upgrade -y` and `env … apt-get upgrade -y` are refused: accept them, or list them. Lane G, `Backlog`.
- **Depends on:** MKC-497 (done).
- **Interfaces:** `scripts/check_containers.py`, design rows 213 and 214 (or a new row).
- **Test:** red first for each item handled in code.
- **Success criteria:**
  - [ ] Items 1–4 done or each listed with a reason.
- **As built (decisions 252 to 254; sub-issues #550 to #553):** all four items are handled in code, none only listed. (1) Every sense prefix (`--<word>-`, as apt reads it: `--with-`, `--yes-`, `--true-`, `--no-`, ...) on a refused flag or short letter is refused; the negating ones are deliberate refusals in row 213 (4) (decision 252). (2) Continuation lines are joined as Docker joins them: nothing is added and a continuation line keeps its indent (decision 253 (1)). (3) The shell's comment, an unquoted `#` that starts a word, ends the `RUN` (decision 253 (2)). (4) Plain `NAME=value` assignments, optionally through `env`, may come before the upgrade; an `env` option or `APT_CONFIG` is refused, and the other steps take no prefix (decision 254); any `ENV`, `ARG` or `RUN` of the runtime stage that names `APT_CONFIG` is refused (ruling G-11, decision 254 (2)). MKC-507 mutation pass by the test agent before the first push (decision 162): 20 mutants, 14 killed, 4 survivors closed by gap tests in `backend/tests/test_check_containers_507_mutation.py`, 2 equivalent (M15, M16: G-11's rule covers them). MKC-507 review round 1 (PR #554, FAIL; rulings G-18 to G-22): the apt `RUN` holds no unquoted shell control text but `&&` (decision 253 (3)), so a prefix with an operator, `\|\| true` and a comment in a backtick are refused; the empty sense word (`---s`) and every option that turns off downloading (`--download` in any form, `--fix-missing`, `-m`, `--ignore-missing`) are refused (decision 252); `APT_CONFIG` is read after quote removal (decision 254 (2)). Red tests: `backend/tests/test_check_containers_507_review.py`. Mutation pass on the round 1 fixes: 22 mutants, 18 killed, 4 survivors (in `_shell_control`) closed by gap tests in `backend/tests/test_check_containers_507_mutation.py`. MKC-507 review round 2 (PR #554, FAIL, R2-1; ruling G-23): operators are read as they stand in the `RUN`'s text, so a single `&` split by quoted or escaped text (`&""&`, `>'f'&1`) is refused (decision 253 (3)). Red tests: `backend/tests/test_check_containers_507_review2.py`. Mutation pass on G-23: 10 mutants, 4 killed, 5 equivalent, 1 that does not matter; no gap test. MKC-507 review round 3 (PR #554, FAIL, R3-1; rulings G-24 and G-25): a redirection between two `&` keeps them apart, so `&>&1&` is two single `&` and is refused (decision 253 (3)); three older open spellings are listed in row 213 (4). Red tests: `backend/tests/test_check_containers_507_review3.py`. No mutation pass (interim rule of 07.12.2026).

### MKC-508: Report writer and excerpt follow-ups from PRs #505 and #506

- **Goal:** the report writer and the inline lease have no known rough edge left.
- **Scope (PR #506 review comment 7455585109, non-blocking notes 1–5):** (1) Windows only: a stem's name taken after the check while a reader holds the just-placed `.md` or `-chart.csv` open makes `_remove(placed)` raise `PermissionError`, and the report is not written; (2) a `KeyboardInterrupt` between the `.json`'s `os.link` and `_place`'s return removes a visible `.json`; (3) a failing release inside `_released_on_error` replaces the original error; (4) a hard kill between placing the `.md` and the `.json` leaves an orphan `.md` and `.tmp` files, and nothing cleans old `.tmp` files; (5) the `os.link` hard-link limit (decision 205) is not in the runbook. **Also (PR #505 review comment 7455032971, notes 1–3):** decision 212 (1)'s "do not overlap" wording; the `QuotedPassage.excerpt` docstring (`passages.py`) on blank quotes; a public `is_heading(line)` in `mkc.rag.chunking` instead of three private imports (lane D's files: coordinate). Lane A, wave 15; sub-issues MKC-508.1 (#544, the report writer: items 1, 2, 4, 5), MKC-508.2 (#545, item 3), MKC-508.3 (#546, PR #505 notes 1–3). As built (decisions 258–260): a held placed file is tried 3 times, then left and named at WARNING, and the report moves on; once our `.json` is linked an interrupt removes nothing; the suite's temporaries older than one hour are removed on the next write; a failing release adds its error to the original as a note and goes to stderr; `mkc.rag.chunking.is_heading` is public and used by the excerpt; rows 211 and 212 and the `QuotedPassage.excerpt` docstring corrected; the runbook names the hard-link limit, a held file, an orphan `.md` and stale temporaries. No item closed without code or docs.
- **Depends on:** MKC-487 (done), MKC-490 (done).
- **Interfaces:** `mkc.eval.report.write_files`, `mkc.cli` (`_released_on_error`), the runbook; `mkc.rag.excerpt`, `mkc.rag.chunking`, `mkc.rag.passages`.
- **Test:** red first for each item handled in code; doc items need none.
- **Success criteria:**
  - [ ] Each item done or closed with a reason.

### MKC-520: Workflow check gaps and the scheduled-run alert (PRs #517, #518 follow-ups)

- **Goal:** the workflow checks for the restore test and the eval gate have no known false pass left, and a silent stop of the monthly alert is documented.
- **Scope (non-blocking review notes):** (1) PR #517 note 1: `check_workflows.py` passes a restore `run:` that ends in `exit 0`/`true` after the script, `restore_test.sh | cat`, a second command in the same `run:` that uses the secret, and a cron that never fires; require the `run:` to be exactly the script, or list the limits in row 229; (2) PR #517 note 2: the secret is accepted in a job-level `env:`; allow only the step `env:`; (3) PR #517 note 5: GitHub disables scheduled workflows in a public repo after a long time without repository activity, so the monthly alert can stop silently; check GitHub's documentation and say in the runbook what to watch and how to re-enable; (4) PR #518 note 3: `eval_gate_problems` does not refuse `|| true` on the gate's `run:` line, a `needs:` on the job, or a `shell:` override; (5) PR #517 note 3: the log prints the dump's byte size; runbook and row 228 say only the restore time. Lane G, wave 15.
- **Rulings (MKC-520, the coordinator, 07.12.2026):** G-6: item 4 also refuses a workflow-level `defaults: run: shell:` in `ci.yml` (it applies to the gate job); G-7: item 4's scope is `|| true`, `|| exit 0`, `|| :` and `| tee`, not `; true`; G-8: the restore cron fires every month (day of the month 1–28, weekday `*`); G-9: one fixed monthly run (one minute, hour and day each); G-10: no `shell:` anywhere in `restore-test.yml`; G-11: a `run: |` block holding only the script line is the same command; G-12: the gate's `run:` turns no `bash -e` off (`set +e`, `set +o errexit`); after review round 1 (MKC-520, PR #539 FAIL): G-13 the gate step's command is exact, G-14 layouts the check can't read (quoted keys, unusual step layouts) are refused, G-15 a continued cron line is refused; after review round 2 (MKC-520): G-17 a quoted mapping key, a `?` complex key and any anchor or alias are refused anywhere in `ci.yml` and `restore-test.yml`. Item 1 is done as the exact command and items 1 and 2 are in decision 249, item 4 in decision 250, item 3 in the runbook (decision 251), item 5 in the runbook and row 228.
- **Depends on:** MKC-60, MKC-35 (done).
- **Interfaces:** `scripts/check_workflows.py`, the runbook, design rows 221, 228, 229 (amended) and 249–251 (MKC-520).
- **Test:** red first for each item handled in code.
- **Success criteria:**
  - [ ] Items 1–5 done, or each listed with a reason.

### MKC-521: Reranker fallback and E7 notes (PR #519 follow-ups)

- **Goal:** the reranker's fallback matches its docs before MKC-365 switches it on.
- **Scope (PR #519 review comment 7462142385, non-blocking notes 1, 3, 5):** (1) `rerank` falls back only on `ModelError`; an unclassified provider error (a 400/403/404, a bug) propagates, so with the switch on `/api/why` fails where switch-off answers, and `mkc eval e7 --rerank` ends with a traceback; catch every exception with a class-only warning (as `screen()` and `find_legal_reasons` do), red test first; E7 counts it as a fallback reason; (2) the runbook's "embedded once per retrieval mode" line: `--rerank` embeds each scored question once more; say so; (3) `prompt_versions`: with `--judge` and the switch on but no `--rerank`, `rerank.v1` is not listed though its calls are metered. Lane D, wave 15 (no sub-issues: one success criterion, three small items in the same two modules). As built (MKC-521, decision 240): `rerank` catches every exception of the call with a class-only warning; E7 counts it as `unclassified`, the third fallback reason; `prompt_versions` lists `rerank.v1` whenever a rerank call was made; the runbook says `--rerank` embeds each scored question once more.
- **Depends on:** MKC-59 (done).
- **Interfaces:** `mkc.rag.rerank`, `mkc.eval.e7`, the runbook, design rows 225 and 226.
- **Test:** red first for items 1 and 3.
- **Success criteria:**
  - [ ] Items 1–3 done.

### MKC-523: LBS reference data path in the image; load or retire `lbs_structure`

- **Goal:** every reader of the BDEW Codeliste finds the file in the image, and the table `lbs_structure` is either loaded on deploy or recorded as unused.
- **Scope:**
  1. `mkc.reference.lbs.DEFAULT_PATH` is `Path(__file__).parents[3] / "data" / "lbs_structures.yaml"`. In the image the package is installed non-editable (`uv sync --no-editable`) into `/app/.venv/lib/python3.12/site-packages/mkc/`, so it resolves to `/app/.venv/lib/python3.12/data/lbs_structures.yaml`, which does not exist. The image ships the file at `/app/data/lbs_structures.yaml` and sets `MKC_LBS_FILE` to it, but three callers ignore the setting: `mkc.reference.sync.main` (`mkc-load-lbs`), `load_lbs()` in `mkc.extraction.operations` (`validate_draft`, line 216) and `load_lbs()` in `mkc.eval.e2` (line 162). Only `mkc.advisor.rules.lbs_path()` reads `MKC_LBS_FILE`. Make every caller use one resolver (`MKC_LBS_FILE`, else the repo path), as `lbs_path()` does.
  2. Decision 50: "running `mkc-load-lbs` on deploy is wired by the first ticket that reads the table". No code reads the table today (only `sync.py` writes it; every reader uses the YAML file), the Helm hook runs only `alembic upgrade head`, and the runbook never names `mkc-load-lbs`. So production's `lbs_structure` is empty (the restore test of 06.12.2026 counted 0). Decide one: (a) run `mkc-load-lbs` after `alembic upgrade head` in the Helm migrate hook (an idempotent upsert of 15 rows) and raise `lbs_structure` in `scripts/restore_minimums.txt` to 15; or (b) record in decision 50's row and the runbook that the table stays empty until a ticket reads it, and keep the minimum 0.
- **Evidence and what is not verified (06.12.2026):** read from the code and the Dockerfile (`uv sync --locked --no-dev --no-editable`), and reproduced with a local non-editable install (`DEFAULT_PATH` points to `<venv>/Lib/data/lbs_structures.yaml`, which does not exist). Not yet run in the published image (the pull timed out). Check first, as admin on the VM: `sudo k3s kubectl -n mkc exec deploy/mkc-api -- python -c "from mkc.reference.lbs import DEFAULT_PATH, load_lbs; print(DEFAULT_PATH, DEFAULT_PATH.exists()); print(len(load_lbs()))"`. If it prints 15, item 1 is void. The 19 Berlin records were extracted in a run on the local Compose setup (status doc, MKC-30); how they reached production is not stated in the docs read (likely `mkc catalogue import`), so no production extraction is known to have passed `validate_draft`.
- **Depends on:** MKC-12, MKC-60 (done).
- **Interfaces:** `mkc.reference.lbs` (a resolver, e.g. `lbs_path()` moved there), `mkc.reference.sync`, `mkc.extraction.operations`, `mkc.eval.e2`, `mkc.advisor.rules`; for (a) `deploy/helm/mkc/templates/migrate-job.yaml`, `scripts/check_helm.py`, `scripts/restore_minimums.txt`; design row 50, the runbook.
- **Test:**
  - red first: with `MKC_LBS_FILE` set and the repo file not at `DEFAULT_PATH` (a test that moves or monkeypatches it), `mkc-load-lbs`, `validate_draft`'s LBS checks and E2's `fitting` read the file the setting names
  - an image test (as `tests/extraction/test_image_operators.py`, run with `MKC_TEST_IMAGE`): `load_lbs()` with no argument and `mkc.reference.sync.main` find the file in the built image
  - for (a): `check_helm.py` refuses a migrate hook without `mkc-load-lbs`; the kind smoke test shows `lbs_structure: 15 rows`
- **Success criteria:**
  - [ ] Every reader of the Codeliste resolves `MKC_LBS_FILE`; the image test passes
  - [ ] `lbs_structure` is loaded on deploy with the restore minimum raised, or decision 50 and the runbook say why it stays empty
  - [ ] Decision 50's row, the runbook and the restore minimums agree
- **Coordinator ruling (06.12.2026):** item 2 takes option (b): decision 50's row and the runbook say the table stays empty until a ticket reads it; the restore minimum stays 0 (no change to the Helm migrate hook overnight without the user). The VM check needs the user's admin access; the lane builds the resolver and the image test regardless (the image test runs in CI's `image` job).
- **As built (decisions 237 and 238; no sub-issues: one code item, item 2 is docs only under the ruling):**
  - `mkc.reference.lbs.lbs_path()` is the one resolver; `load_lbs()` and `load_lbs_source()` with no argument use it; `mkc-load-lbs` and `mkc.advisor.rules` (which re-exports `lbs_path`) too. A missing file named by `MKC_LBS_FILE` is an error, never a fallback. The tests are `backend/tests/reference/test_lbs_path_523.py`, `backend/tests/extraction/test_validate_draft_lbs_file_523.py`, `backend/tests/reference/test_lbs_in_image.py`, `backend/tests/reference/test_lbs_523_docs.py` and the mutation pass's `backend/tests/reference/test_lbs_523_mutation_gaps.py`.
  - CI's `image` job runs the image tests on `mkc-backend:smoke`. Decision 50's row and the runbook say `lbs_structure` stays empty until a ticket reads it; the restore minimum stays 0.
  - Not verified: the production image itself (the VM check above needs the user's admin access).

### MKC-526: No local path in two lane files

- **Goal:** no committed file names a local Windows path.
- **Scope:** `handoff/lane-b.md` and `handoff/lane-m.md` name the board helper by a local scratchpad path; a lane-only PR replaces it (a coordinator branch can't change a lane file; PR #524 review).
- **Success criteria:**
  - [ ] Neither lane file names a local path.

### MKC-535: NEW Netz follow-ups from PR #534

- **Goal:** NEW Netz pages are read with their own layout everywhere, before MKC-365's NEW Netz run.
- **Scope (PR #534 review comment 7468524677, notes 1, 2 and 7; ruling A2-12):** (1) `validate.read_region` and `operations._page_text` still read `new-netz` pages with the Berlin layout; use the operator's reader there too; (2) the `extract_text` tool description does not mention `formulas`; (3) `mkc.eval.e3_sets.OPERATORS` lists two operators; (4) `extract_text` looks the operator up per uncached call; consider the operator id on `ToolEnv`; (5) the synthetic fixture's explanation lines copy no printed text word for word.
- **Depends on:** MKC-56 (done). Lane A2, wave 16, with the coordinator's grant for lane A's files.
- **Interfaces:** `mkc.extraction.validate`, `mkc.extraction.operations`, `mkc.harness.registry`, `mkc.eval.e3_sets`, `mkc.eval.e3`, `backend/tests/extraction/new_netz_pdf.py`.
- **Test:** red first for items 1–4.
- **Success criteria:**
  - [ ] Items 1–5 done, or each closed with a reason.
- **As built (MKC-535, wave 16, decisions 261 to 263; sub-issues MKC-535.1 to 535.4):** (1, 4) `DocumentOps` looks a document's operator up once per hash and hands its reader to `extract_text`, `validate.read_region` (stated codes) and `_page_text` (footnotes); an unknown hash falls back to `read_page`; `ToolEnv` unchanged (ruling A2-16-5). (2) The `extract_text` description names the formulas. (3) `OPERATORS` lists all three operators; the MKC-39 repo-set tests check the operators with a set file (NEW Netz's comes with MKC-365); the E3 report names each configured operator without a set as "no set yet" (`no_set`), not an error and not a score (ruling A2-16-8). (5) Every explanation line of the fixture is reworded in our own words, since the check would need the printed text.

### MKC-536: Eval report page follow-ups from PR #531

- **Goal:** the eval report page tells a real run from a scripted one and shows every suite's metrics.
- **Scope (PR #531 review comment 7467062592, notes 1 and 4; ruling F10):** (1) regressions against the previous run and a link to `eval/iterations.md` (decision 55; MKC-42's old second criterion); (2) a "Model mode" row (`model_mode`); (3) E3's nested metrics and E6's rows in `cases` in their real shape. **Also (the issue comment, PR #533 review note 4):** (4) a committed `e7_embed` report (MKC-58) is shown.
- **Rulings (MKC-536, the coordinator, 07.12.2026):** F-16-4: the model mode as written (`record` included); none or null shows "not recorded", never `live`; F-16-5: the link points to `eval/iterations.md` on `main` on GitHub; F-16-6: the previous run is of the same suite and the same split, and without one the page says "No previous report", naming the split; F-16-7: `e7_embed` only with a report, labelled "Embedding comparison", after E7.
- **Depends on:** MKC-42 (done). Lane F, wave 16; sub-issues MKC-536.1 (#557, item 1), MKC-536.2 (#558, item 2), MKC-536.3 (#559, item 3), MKC-536.4 (#560, item 4).
- **Interfaces:** `frontend/src/lib/evalReports.ts`, `frontend/src/pages/EvalReportsPage.tsx`.
- **Test:** vitest, red first for each item.
- **Success criteria:**
  - [ ] Items 1–4 done (the issue comment of 07.12.2026: item 4 is the `e7_embed` report).
- **As built (MKC-536, decisions 264 to 266):** each suite's report has a "Regressions" row against the previous report of the same suite and split (its file and the keys that passed there and fail now, or "none"; "No previous report" naming the split otherwise) and a "Model mode" row (`model_mode`, else `mode`, else "not recorded"); the page's intro links the improvement log. E3's metrics show per operator (the judge's scores as `judge.<score>`), E6's cases as rows with key, status and accuracy. An `e7_embed` report shows as "Embedding comparison" after E7. Tests: `src/pages/EvalReportsPage.followups.test.tsx`, `EvalReportsPage.rulings536.test.tsx`, `EvalReportsPage.mutation536.test.tsx`, `src/lib/evalReports.mutation536.test.ts`.

### MKC-537: An empty MKC_*_FILE setting overrides the image's path

- **Goal:** an empty file-path setting never sends a resolver back to a path that does not exist in the image.
- **Scope (PR #530 review comment 7466822464, note 1):** an empty `MKC_*_FILE` / `MKC_PROMPTS_DIR` value from Compose's `env_file` or the pods' secret replaces the image's `ENV` and sends the reader to the repo default, a venv path that does not exist in the image. **Also (issue comment, PR #549 review notes 1–3):** the report module's model-ids sentence; an orphan `.md` after an interrupt inside its own `os.link`; whether `_remove_placed` retries other `OSError`s. Lane A, wave 16; rulings A-16-1 to A-16-9 and A-16-11: all six settings the Dockerfile sets, decided in one place; `.env.example` keeps the empty lines with a comment; `MKC_CORPUS_SOURCES_FILE` stays out. Sub-issues MKC-537.1 (#565, the settings), MKC-537.2 (#566, the report notes). As built (decisions 267–269): `mkc.config.data_path` decides all six (a set value wins; empty or unset gives the repo file when it is there, else the image's path); each setting is read in one resolver, and the defaults of `load_rules_file()`, `mkc gold split --out`, `mkc gold draft --split-file` and `export_items` go through it too (A-16-11); an interrupted link's own `.md` is removed when it is ours; the retry stays on `PermissionError` (row 258).
- **Depends on:** MKC-523 (done), MKC-508 (done).
- **Interfaces:** `mkc.config` (`data_path`, `IMAGE_PATHS`), the six resolvers, `.env.example`, CI's `image` step, `mkc.eval.report`, the runbook.
- **Test:** red first: an empty value in the environment of a process whose image sets the variable (a simulated image layout, and the built image in CI's `image` job).
- **Success criteria:**
  - [ ] No empty `MKC_*_FILE`/`MKC_PROMPTS_DIR` value can override the image's path; a test pins it.
  - [ ] The three report-writer notes are done or closed with a reason.

### MKC-538: Timing-sensitive tests under load

- **Goal:** no test fails because the machine is busy.
- **Scope (wave 15 gates and CI):** `tests/rag/test_legal_reasons_deadline.py::test_a_busy_pool_answers_unavailable_at_once_and_recovers` failed once on CI (1.69 s against a 1.5 s bound); `tests/observability/test_langfuse.py::test_model_call_is_a_generation_in_the_run_s_trace` failed once in a local gate under load (a span-duration bound). Make each independent of wall-clock load, as MKC-448 did.
- **Depends on:** none. Lane C, wave 16.
- **Interfaces:** the two test files; production code only if a seam for a clock is needed.
- **Test:** each test stays green under a CPU-load harness.
- **Success criteria:**
  - [ ] Both tests are load-independent.
- **Rulings (wave 16, the coordinator, 07.12.2026):** built in lane C. C-16-4: the three other elapsed-bound tests of the deadline file (the hanging embedding, the hanging guard, all calls together) are in scope. C-16-5: a small product fix: a Langfuse span's duration equals the call's `latency_ms`. C-16-6: `HANG` may rise. C-16-8: the two wall-time bounds of `tests/rag/test_legal_reasons_deadline_gaps.py` and the tests of both deadline files that expect `found` under a 3 s or 6 s deadline are in scope. C-16-10: `tests/api/test_auth.py`'s not-yet-valid case read its `nbf` at collection and is in scope. C-16-11: the deadline files must not get slower. C-16-12: the outliving-search test is in scope. C-16-13: other `found` tests go to MKC-572. C-16-14: the load proof is 5 runs of each fixed test file. C-16-2 and C-16-7, as changed by C-16-14: each fixed test file passes 5 runs in a row with one busy process per core.
- **As built (decisions 273 to 275; sub-issues #555 `MKC-538.1`, #556 `MKC-538.2` and #569 `MKC-538.3`):**
  - The four deadline tests check events and counts, not wall time: the route answered while the hanging fake still hung, the pool's answer per request (a spy on the slots), the calls the fakes saw. `HANG` is 60 s.
  - The gaps file's route test checks the timeout the route gives the search and a lower bound on its own wait; its full-pool test checks the slots spy; every test that expects `found` runs under a 120 s deadline (nothing hangs there).
  - The test that a search past its deadline stops asking lets the deadline pass on the search's own clock (C-16-12). The other `tests/rag` files that expect `found` under the 6 s default go to MKC-572 (C-16-13).
  - The invalid-claims cases of `tests/api/test_auth.py` build their time claims from the moment the token is built.
  - `LangfuseSink.send` ends each span at its own start time plus `latency_ms`; the generation test's duration is exactly 840 ms.
  - Busy-machine tests (`tests/busy_machine.py`) run each named test with one seam slowed: the recommendation by 1.6 s, the worker's start by 0.3 s, the span's build by 0.3 s; the `found` tests check that every search's deadline is above 6.5 s, with no sleep (C-16-11); the auth cases run with both clocks 130 s later.

### MKC-548: G-17 workflow check follow-ups from PR #539

- **Goal:** the G-17 rule of `scripts/check_workflows.py` (MKC-520, rows 249 (5) and 250 (4)) does not refuse ordinary shell text inside `run:` scripts, and tagged keys are handled.
- **Scope (non-blocking notes of the round 3 review of PR #539, comment 7472275659):** (1) G-17 refuses a JSON payload, a Python dict, a block line starting `"a": 1` or `?` and a glob like `ls *tmp` inside any `ci.yml` job's `run:` script; accept them, or name the job and state the limit in row 250 (4); (2) tagged keys (`!!str needs: [backend]` on the gate job, a top-level `!!str defaults:` with `shell: sh`) pass the check; refuse them if GitHub Actions loads them, as for R2-1; (3) other PRs that touch `ci.yml` can fail this check after an update from `main`. Lane H, wave 16.
- **Rulings (MKC-548, the coordinator, 07.12.2026):** H-16-1: G-17 reads the YAML structure: text inside a block scalar is not read as keys, every R2-1 and F1–F4 form stays refused; H-16-2: no live GitHub test is possible, so a tag on any mapping key is refused (fail closed), outside block scalars; H-16-3: scope 3 is one runbook line; H-16-4: one check script, no mutation pass; H-16-5: no scalar value is read as keys, block or plain one-line (`run: ls *tmp`, `run: echo '{"a":1}'`); H-16-6: a docs test pins the scope 3 runbook line and the tag row; H-16-7: the MKC-520 helper `_gate_defaults` changes the gate job's own `defaults`. H-16-8: all fail closed: a tag on any node, a value too (it widens H-16-2's "any mapping key" to any node); the `unread` refusal (an unclosed quote or bracket, a directive, a tab indent, a node starting with `,`, `]`, `}`, `%`, `@` or a backtick, a node with no key above it); a flow collection used as a key.
- **Depends on:** MKC-520 (done).
- **Interfaces:** `scripts/check_workflows.py` (`_YamlReader`, `_unread_yaml_problems`), design rows 249 and 250 (amended) and 270–271 (272 not used), the runbook's "CI eval gate (MKC-35)" section.
- **Test:** red first: `backend/tests/test_workflow_checks_548.py`, `backend/tests/test_workflow_checks_548_refuse.py`, `backend/tests/test_workflow_checks_548_boundary.py`, `backend/tests/test_workflow_checks_548_dev.py`, `backend/tests/test_docs_548.py`.
- **Sub-issues:** MKC-548.1 (#567, no scalar value read as keys), MKC-548.2 (#568, tagged keys and the runbook line).
- **As built (decisions 270, 271):** `_YamlReader` skips the text of every scalar (block, quoted, plain, with continuation lines) and refuses, outside it, a quoted key, a `?` key or a flow collection as a key, an anchor or alias, a tag on any node, and text it can't read; no workflow file changed; no mutation pass (H-16-4).
- **Success criteria:**
  - [ ] Each item in scope 1 is accepted inside a `run:` script, or is listed with a reason in row 250.
  - [ ] Every form that R2-1 and F1–F4 refuse is still refused.
  - [ ] Tagged keys are refused, or listed with the evidence that GitHub ignores them.

### MKC-570: light CI and local tests, full suite on review label and on main

- **Goal:** light testing while building, the full suite once per review round and on `main` (the user, 07.12.2026: "we are wasting way too much time on testing"; "a full test suite on every push is too much").
- **Scope:** (1) CI's `backend` job on a PR runs the selected tests (`scripts/select_tests.py`): the changed tests and every test that imports a changed `mkc` module; a shared file runs all, docs only none. (2) A `backend-full` job runs the whole suite on a PR labelled `full-tests` and on every push to `main`; the coordinator adds the label when the PR is ready for review; the review agent starts only when it passed on the head. (3) `scripts/pre_pr.sh` runs the same selection; `PRE_PR_FULL=1` forces the full suite (the `tests/test_pre_pr.py` trap fixed). (4) No mutation pass in the build flow (decision 162 replaced). (5) No separate docs-drift pass (the drift pass of decision 114 replaced); the review agent checks the docs against the head. (6) AGENTS.md, the check scripts, design section 18, ADR 005 and the runbook.
- **Rulings (MKC-570, the coordinator, 07.12.2026):** G-570-2: `backend-full` is not a required check; G-570-3: the selector errs toward running more; G-570-4: a coordinator merge of `main` as the head; G-570-6: `fetch-depth: 0`, the `labeled` type, `publish` needs `backend-full`; G-570-7: files the import graph can't see select the tests that name them, else the full suite; G-570-8: frontend selects none, `mkc/__init__.py` and a deleted module the full suite, tier B only when selected, no pytest in `backend` on `main`; G-570-9: `check_agents.py` drops the drift-pass term; G-570-10: three older tests may change.
- **Depends on:** MKC-548 (done).
- **Interfaces:** `scripts/select_tests.py` (new), `scripts/pre_pr.sh`, `.github/workflows/ci.yml` (`backend`, `backend-full`), `scripts/check_pre_pr.py`, `scripts/check_workflows.py`, `scripts/pr_docs_report.py`, `scripts/check_agents.py`, AGENTS.md, the label `full-tests`.
- **Test:** red first: `backend/tests/test_select_tests_570.py`, `test_select_tests_570_rulings.py`, `test_workflow_checks_570.py`, `test_workflow_checks_570_rulings.py`, `test_pre_pr_570.py`, `test_pr_docs_report_570.py`, `test_docs_570.py`, `test_check_agents_570.py`.
- **Sub-issues:** MKC-570.1 (#577, the selector), MKC-570.2 (#578, CI jobs), MKC-570.3 (#579, the gate and the PR body check), MKC-570.4 (#580, AGENTS.md and the docs).
- **As built (decisions 279 to 281):** the selector reads the import graph of `backend/src/mkc`, `backend/tests` and `scripts/` (standard library only) and prints `ALL` or the test paths and one summary line; CI's `backend` job and the gate run its selection, with tier B only when it says so; `backend-full` runs everything on the label and on `main`; `pr_docs_report.py` requires the selector's line in a selected run's body and accepts a coordinator merge head; AGENTS.md drops the mutation pass and the drift pass and adds the label. Review round 1 (rulings G-570-11 to G-570-17): any deleted `.py` file and any non-Python file outside the docs and `frontend/` select the full suite; text dependencies and the `src` scanners count; the merge head is a two-parent merge of `main`. Review round 2 (ruling G-570-18): the docs describe the detection as built and list the accepted known limits. Done: PR #582 merged 07.12.2026 as `9888d1b` after review rounds 1 and 2 FAIL and round 3 PASS, and deployed.
- **Success criteria:**
  - [ ] A PR push runs only the selected tests in CI and locally; docs-only runs none; a shared file runs all.
  - [ ] `backend-full` runs the whole suite on a PR labelled `full-tests` and on every push to `main`, and not otherwise.
  - [ ] AGENTS.md, the check scripts, design section 18, ADR 005 and the runbook describe the new rules (no mutation pass, no drift pass, label before review); all check scripts and CI green.

### MKC-572: Pre-eval hardening before MKC-365

- **Goal:** extensive testing before the evaluation numbers are produced (the user, 07.12.2026: "extensive testing before evals"). Runs once, after wave 16 and MKC-570, before MKC-365's live run.
- **Scope (issue #572):** (1) the whole backend suite once on a loaded machine (ruling K-572-6, the user: "Just run it once not 3 times"; was 3 times) and once in CI; every flaky test fixed the MKC-538 way or listed; (2) mutation passes (about 20 hand mutants each) on the E1–E9 runners and their scoring, the report writer, the CI eval gate, the citation check and the LBS inference and validation; (3) a coverage report for `mkc/eval`, `mkc/extraction/validate*`, `mkc/advisor` and `mkc/rag`, with gap tests; (4) the Compose and kind smoke tests, the image tests, a restore drill and the frontend build and tests; (5) a short report in the status doc and the go/no-go for MKC-365. Carried from wave 16: the four `tests/rag` `found` files of ruling C-16-13, PR #575's note 1 (`GUARD_DEADLINE`), `test_a_hung_search_does_not_hold_the_interpreters_exit` (failed once under load in MKC-537's full run), PR #574's note 4 (E3's "no set yet" on the report page).
- **Depends on:** wave 16 merged (done); MKC-570 (done).
- **Interfaces:** tests only, plus the fixes a found bug needs (each its own ticket if larger than a few lines).
- **Test:** the one loaded full run and the CI full run (K-572-6), the mutation counts and the coverage report are the evidence.
- **Success criteria:**
  - [x] One loaded full run and one CI full run green, or each failure fixed or listed (K-572-6).
  - [x] Mutation passes done on every area in scope; no survivor that matters is left.
  - [x] Coverage report attached; the smoke tests and the restore drill pass.
  - [x] Go/no-go for MKC-365 recorded (status doc, "Pre-eval hardening (MKC-572)").

### MKC-585: HANDOFF.md outside git; docs-only PRs without review

- **Goal:** a coordinator log update costs no PR (the user, 07.12.2026: "1 hour just for handoff merging?").
- **Scope (issue #585, rescoped 07.12.2026: "drop handoff.md from git and remove unneeded tests"):** move the coordinator's `HANDOFF.md` to the gitignored `internal/` folder; `check_handoff.py`, `pr_docs_report.py` and `check_readme.py` stop reading it; remove the tests that only checked it; AGENTS.md, ADR 005, design row 282, the README, the lane template and the runbook follow; docs-only PRs get no label and no review. The CI fast path is not built (decision 282 (5)).
- **Depends on:** MKC-570 (done).
- **Success criteria:**
  - [ ] The repo has no `HANDOFF.md`; every check script passes without it.
  - [ ] AGENTS.md: the coordinator's restart file is `internal/HANDOFF.md`; docs-only PRs need no review agent.
  - [ ] Check scripts and CI green.

## Coverage check (spec → tickets)

| Spec features | Tickets |
|---|---|
| 0–13 (Phase 0) | MKC-1 to MKC-12 |
| 14–26 (Phase 1) | MKC-13 to MKC-20 |
| 27–34 (Phase 2) | MKC-21 to MKC-25 |
| 35–43 (Phase 3) | MKC-26 to MKC-30 |
| 44–50 (Phase 4) | MKC-31 to MKC-35 |
| 51–56 (Phase 5) | MKC-36 to MKC-39 |
| 57–64 (Phase 6) | MKC-40 to MKC-45 |
| 65–75 (Phase 7) | MKC-46 to MKC-53 |
| 76–78 (Phase 8) | MKC-54 to MKC-56 |
| 79–82 (Deferred) | MKC-57 to MKC-60 |
