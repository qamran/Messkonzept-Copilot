# AGENTS.md

Project rules for every agent working in this repo. These rules come from the repo, not from any agent's memory. If a rule here conflicts with an older note somewhere else, this file and the ADRs win; fix the other place.

Read in this order at the start of a session:

1. This file.
2. `internal/HANDOFF.md` (the coordinator's restart file; gitignored, not in git): what is done, in progress, next and blocked, plus a newest-first log. A lane agent then reads its lane file, `handoff/lane-<x>.md`.
3. The ticket you are about to work on: `gh issue view <n> -R qamran/Messkonzept-Copilot`.
4. Background when needed: the design doc (`docs/superpowers/specs/241120261330-messkonzept-copilot-design.md`), the backlog (`docs/superpowers/plans/241120261500-ticket-backlog.md`), the ADRs (`docs/adr/`) and the status doc (`docs/241120261430-project-status.md`).

## Project purpose

Messkonzept-Copilot reads German grid operators' Messkonzept PDFs and turns them into structured records keyed by the BDEW Lokationsbündelstruktur (LBS). A human approves every record before it enters the catalogue. A site advisor then recommends the matching Messkonzept for a household site, with the LBS code, page citations and, from Phase 7, the legal reasons. It is a Turing College AI Engineering capstone (Case 5): a hand-built, reusable agent harness shown on this one workflow and measured against a simple loop.

## Roles

- **Coordinator (Claude Opus 5.5, the main session):** picks the wave and the lanes, creates the worktrees, starts the agents of each lane, owns the shared files (see "Parallel lanes"), runs the merge queue, and writes `internal/HANDOFF.md`. After each merge it pulls `main`, pushes it to the `turing` remote, and approves the `cd` run's two `production` gates itself once the `ci` run on `main` for that merge commit is green (decisions 51, 61 and 142). When a code PR is ready for review, it adds the label `full-tests` (a docs-only PR gets no label and no review; the coordinator merges it after green required checks, decision 282): CI's `backend-full` job then runs the whole suite on the head, and on every later push while the label stays on (decision 280). It runs no separate docs-drift pass (decision 281): the review agent checks the docs against the head. It reports to the user once per merged PR and when a lane is blocked. It never writes lane code; the only edits it makes on a lane branch are the ones the shared-file rules give it (a migration re-chain, `uv lock`, merge conflict resolution). When no lanes run, the coordinator is also the development agent.
- **Test agent (Claude Opus 5.5, Sonnet for small tickets), one per lane:** before the development agent starts, reads the ticket and the design and writes red acceptance tests for every success criterion, committed on the lane branch. It runs no mutation pass in the build flow (decision 281): the red tests and the review are the proof. Mutation passes move to a pre-eval hardening ticket (MKC-572). It never writes or fixes production code.
- **Development agent (Claude Opus 5.5), one per lane:** pulls its lane's ticket, breaks it into sub-issues, works test-first in atomic commits, makes the test agent's tests green, keeps `handoff/lane-<x>.md`, then runs `scripts/pre_pr.sh` once for the first version (no mutation pass before it, decision 281), does a **docs-fresh pass** before every push (fix pushes included: it re-reads every doc line the branch touched, its lane file and the PR body against the head, decision 114), pushes the branch, opens the PR and moves the ticket to `Testing`. It changes a test agent's test only with a reason in the PR body, and never touches another lane's package.
- **Review agent (Fable), one per code PR (a docs-only PR has none, decision 282):** starts only when `gh pr checks` is green and `backend-full` passed on the head (a skipped `backend-full` is not a pass; decision 280). Reviews the PR item by item against the ticket's success criteria and this file, checks the docs against the head (there is no separate docs-drift pass, decision 281), posts its verdict as a PR comment, and merges on PASS. It never writes or fixes the code it reviews.
- **User (`qamran`):** owns decisions on scope and design, and the setup tasks only a human can do (accounts, keys, secrets). The development agent does not ask the user for permission to start the next ticket or step; it stops only for a genuine decision (decision 36).

## Ticket flow

Full rules: ADR 005 (`docs/adr/241120261456-adr-005-ticket-workflow.md`) and design doc section 14.

- **Where:** GitHub Issues with native sub-issues in `qamran/Messkonzept-Copilot`, on the public board <https://github.com/users/qamran/projects/1>. Status: `Backlog → Ready → In progress → Testing → Done`.
- **Keys:** `MKC-<n>` (issue number = key) in the issue title, the branch name (`mkc-<n>-<slug>`) and every commit. Sub-issues are `MKC-<n>.<m>`.
- **The Turing repo is a code-only mirror:** it gets the same commits but has no issues (ADR 005 option (c)). Never create issues there.

Per ticket:

1. Take the highest-priority `Ready` ticket, set it to `In progress`, and **assign it to `qamran`**. Do the same for every sub-issue you create and for the PR.
2. Break it into sub-issues in the ticket format (goal, scope, depends on, interfaces, test, success criteria). Add each to the board and link it to its parent.
3. Branch `mkc-<n>-<slug>` from `main`. Work test-first in atomic commits.
4. Run `bash scripts/pre_pr.sh` (CI's `backend` and `docs` commands, with pytest on the tests `scripts/select_tests.py` selects, the commit check, then `scripts/pr_docs_report.py`). Write the PR body from `.github/pull_request_template.md` (`Closes #<issue>`, the key, the head commit, every commit of the branch, the criteria with evidence, the gate's output as it is, with the PC's folder path replaced by `<repo>`; a selected run's body carries the selector's line `select_tests: selected <n> test modules: ...` as the gate printed it) into a draft file, and check it with `python scripts/pr_docs_report.py --body <file>` (it reads the summary of the gate run on the head; no second gate run is needed). Only when both exit 0: push, open the PR, and set the ticket to `Testing`. No commit names the PR: the restart file need not carry its number. After every later push, rerun the gate on the new head, update the body (head, commit list, gate output) and check it with `python scripts/pr_docs_report.py --pr <n>`. When only `.md` files outside `backend/` changed since the last fully passing gate (its prompts ship in the image; a rename counts both names), the gate is a docs-only gate: it skips the backend steps and carries that gate's pytest line forward, marked with its head (`PRE_PR_FULL=1` forces the full gate; CI still runs every job on every push, and `backend-full` only with the `full-tests` label and on `main`). Decisions 114, 131, 142 and 279.
5. When a code PR is ready for review (a docs-only PR skips this step: no label, no review, the coordinator merges it after green required checks, decision 282), the coordinator adds the label `full-tests`: CI's `backend-full` job runs the whole suite on the head (the label stays on, so fix pushes run it again). The review agent starts once `gh pr checks` is green and `backend-full` passed on the head (a skipped `backend-full` is not a pass), checks the docs against the head, and posts PASS or FAIL (decisions 280 and 281). **PASS + green CI:** it merges with a merge commit (never squash, never rebase), the ticket closes and goes to `Done`, and the coordinator pushes `main` to `turing` and checks that `origin/main` and `turing/main` are the same commit. It then approves the `cd` run's `production` gates (`backend`, then `frontend`) with `gh api -X POST repos/qamran/Messkonzept-Copilot/actions/runs/<run>/pending_deployments` (only after a PASS merge with green CI and once the `ci` run on `main` for the merge commit is green, decision 142), checks the smoke results and logs both approvals in `internal/HANDOFF.md`. The user can still reject a deploy in GitHub (decision 51). **FAIL:** the ticket goes back to `In progress` and the development agent fixes the findings.

**Restart files.** `internal/HANDOFF.md` is the coordinator's restart file. It lives in the gitignored `internal/` folder, outside git, so the coordinator updates it at once, with no commit, PR or review; no check script reads it (decision 282). Each lane has its own, `handoff/lane-<x>.md`, made from `handoff/TEMPLATE.md` and written only by that lane's agents. A lane updates its file in every commit and after every important ticket change: status change, sub-issue created or closed, PR opened or merged, review verdict. A change made outside a branch (on the board, a merge, a push to `turing`) goes into the next commit (the coordinator writes it into its restart file right away). Log times are local time (CET) taken from git and GitHub, never estimated; numbers are copied from tool output, never added up or estimated. A written time is never later than its commit: take it with `date` just before you commit. `scripts/pr_docs_report.py` (in the gate and CI's `docs` job) fails a "Last updated" line or log entry in a lane file or the status doc that is later than the committer time of the branch commit that last wrote it; fix it in a new commit (MKC-305, decision 132). When a session's context passes about 80 %, make sure your restart file is current, tell the coordinator (or, for the coordinator, the user) and recommend a restart.

`main` is protected: PRs only, no force-push, no deletion.

## Parallel lanes

Full rules: decision 61, ADR 005 (amendment of 27.11.2026) and the plan `docs/superpowers/plans/271120261901-parallel-lanes.md`.

- **A lane** is a chain of tickets that owns its own package and tests. Lanes run at the same time; tickets inside a lane run in order. The lanes and waves are in the backlog; their state is in `internal/HANDOFF.md` "Lanes".
- **Phases:** a ticket that can be built in a parallel lane is built now, whatever its phase (the user, 27.11.2026). Phase 7 code may reach production before the Phase 6 release; the release notes say which parts are Phase 7 and still unused.
- **Waiting:** a lane whose next ticket depends on another lane's open ticket pauses; its agents stop rather than build against code that does not exist yet. A lane stays at most one ticket ahead of its slowest dependency.
- **Pipelining (the user, 30.11.2026):** while a lane's ticket is in review, the next ticket's test agent may write its red tests in a second worktree (`<lanes>/lane-<x>-next`), on a branch cut from the open ticket's branch. Tests may name interfaces from open PRs; they stay red until those merge. Its development agent starts only after the open tickets it depends on are merged and `main` is merged into its branch.
- **Agents per lane:** the test agent writes the red acceptance tests first, then the development agent builds, and then the branch is gated, pushed and the PR opened: one gate, one push and one CI run for the first version, with no mutation pass in between (decision 281). Mutation passes move to the pre-eval hardening ticket (MKC-572). Each lane works in its own git worktree on `mkc-<n>-<slug>`; no two agents write the same worktree at the same time. The coordinator's own edits on a lane branch (above) happen only while none of that lane's agents is running in it.
- **Shared files, one rule each:**
  - `internal/HANDOFF.md`: the coordinator only, outside git. Lanes write `handoff/lane-<x>.md`.
  - Migrations: `down_revision` = `main`'s head when the branch was cut. Two lanes cut from the same `main` will both pick the next number, so `test_single_migration_head` (two heads) and `test_revision_ids_are_unique` (one id in two files) fail on the second PR once it is updated from `main`; so after a PR with a migration merges, the coordinator updates every open PR that carries a migration (see "Merge queue"). The coordinator then re-chains that PR's revision: a new id and file name (the next free number) and `down_revision` = the new head. A re-chain commit touches only the migration files and `uv.lock` (decision 131: the restart-file check exempts a commit only when every file in it is one of those).
  - Decision log (design section 18): each lane uses only its block of numbers (status doc); unused numbers are marked "not used" at the wave's end.
  - Status doc: the coordinator only. Lanes never edit the status doc (no sections, no `**Last updated:**` stamp, no decision-table rows); a lane records its state in its lane file and its decisions in design section 18. The coordinator writes the status doc in the wave's coordinator PR, with no temporary state there: no "in review", "waiting" or "pending" lines (`scripts/check_handoff.py` fails on them in a ticket section). `scripts/pr_docs_report.py` fails a lane branch that changes it (decision 142).
  - Runbook, design sections, backlog: each lane edits only its own ticket's section and adds new sections at the end of its own area; the coordinator resolves text conflicts. When a merge of `main` conflicts on a `**Last updated:**` line, keep the later of the two stamps (decision 131).
  - `config.py`, `.env.example`: append-only, one block per lane with a comment naming the ticket.
  - `pyproject.toml`, `uv.lock`: a lane that adds a dependency says so in its PR; after an update from `main` the coordinator runs `uv lock`; the lock is never hand-merged.
  - `mkc/harness/registry.py` item tools: lane A only.
  - Lane A2 owns only the files it creates by name (`mkc/extraction/sachsen*.py`, the gold tooling) inside lane A's package; it changes no lane A file without the coordinator.
  - The board: each agent moves only its own ticket and sub-issues.
- **Merge queue:** one merge at a time, by readiness (green CI and PASS first), not by ticket number; the backlog's dependencies still hold. Review starts only when `gh pr checks` is green and `backend-full` passed on the head (decision 280). `main` does not require branches to be up to date (branch protection `strict = false`, decision 142), so a merge does not make the other PRs stale: the coordinator updates an open PR from `main` (a merge of `main` into the branch, never a rebase) only when GitHub reports a conflict, or when another PR with a migration or a `uv.lock` change merged and this PR carries one too; CI then runs again. The `ci` run on `main` after each merge is the safety net. A FAIL goes back to its lane without blocking the others.
- **A PASS after an update from `main`:** a PASS stands when the update only merged `main` in without conflicts in the lane's own files and CI is green again; the review agent then merges. When the coordinator had to resolve a conflict in the lane's files or re-chain a migration, the review agent re-checks that merge commit (a short verdict on the change) before it merges.
- **The coordinator's own changes** (the status doc, the backlog's lane table; its restart file needs no PR) go into the next ticket PR it builds, or into a short coordinator PR with the same gate and review, under the wave's coordinator issue (one issue per wave, opened by the coordinator when the wave starts). Lane branches are never used for them. The coordinator batches its entries in one PR per wave where it can. **A docs-only PR** (only `.md` files outside `backend/` changed) gets no `full-tests` label and no review agent: the coordinator merges it with a merge commit once the required checks are green (decision 282).
- **Questions:** lanes never ask the user. A design question goes to the coordinator, who asks the user if it is a genuine decision (decision 36).
- **Smoke tests:** the Compose and kind smoke tests use fixed names and ports; only the coordinator runs them, one at a time.
- **Budget:** live model calls need the coordinator's go and are logged per lane.

## Commits

- Format: `MKC-<n>: <summary>` on the first line, a short body, then the trailer `Refs: qamran/Messkonzept-Copilot#<issue>` (the sub-issue being worked on).
- Atomic: one logical change per commit, under 200 lines where possible.
- Never skip hooks or bypass signing.
- A `commit-msg` hook (`scripts/commit_msg_hook.py`, MKC-246) refuses a subject or `Refs:` line the pre-PR gate would refuse, so a typo like `Refs: qamra/` never reaches a pushed commit. The installed hook is a hand-written `/bin/sh` script in the clone's `.git/hooks/commit-msg` that runs `scripts/commit_msg_hook.py`; every worktree shares it. Never run `pre-commit install` with `--hook-type commit-msg` (or any install that writes the `commit-msg` hook) in a clone or worktree: it moves the shell hook to `commit-msg.legacy`, which pre-commit can't run on Windows (`/bin/sh` not found), and every commit fails (decision 131). If a commit fails on the hook, stop and tell the coordinator.

## Tests first

- Every code change starts with a failing test (TDD): write the test or check, run it and see it fail for the right reason, then write the code that makes it pass. Commit the red test before the code where that keeps commits atomic.
- Docs-only rules get a check script in `scripts/` (for example `check_handoff.py`, `check_readme.py`, `check_agents.py`), written the same way.
- CI must be green before merge (from MKC-6; until then, run the check scripts and tests yourself and paste the output into the PR).
- Tests run selected while building (decision 279). `scripts/select_tests.py` picks the test modules a change needs: the changed tests and every test that imports a changed `mkc` module, directly or through other modules. A shared file (any `conftest.py`, `pyproject.toml`, `uv.lock`, migrations, `mkc/config.py`, `mkc/db/models.py`, the selector, `pre_pr.sh`, `ci.yml`) selects the full suite; docs only select none. CI's `backend` job runs the selection on every PR push. `backend-full` runs the whole suite on a PR with the label `full-tests` and on every push to `main` (decision 280). Locally, `PRE_PR_FULL=1 bash scripts/pre_pr.sh` forces the full suite.
- Before a PR, `bash scripts/pre_pr.sh` must exit 0: it runs CI's `backend` and `docs` commands, with pytest on the selected tests (`scripts/check_pre_pr.py` keeps them in step with `ci.yml`), checks every commit's subject and `Refs:` line, lists the commits over 200 lines to disclose, and runs `scripts/pr_docs_report.py` (the PR body names the head and every commit and carries the gate's pytest counts for the head; on a lane branch, the lane file was updated after the last code change and names the ticket; a lane branch leaves the status doc alone). A docs-only gate (only `.md` files outside `backend/` changed since the last fully passing gate, which ran on a tree with no uncommitted code) skips the backend steps and carries that gate's pytest line forward, marked with its head. Claims in a PR or a restart file come from that output, never from a partial run.

## Docs stay current

- A ticket that changes a decision updates, in the same PR: the design doc's decision log (section 18), the matching ADR (or a new ADR in `docs/adr/`) and, in a lane, its restart file `handoff/lane-<x>.md` (the coordinator updates `internal/HANDOFF.md` outside git). The status doc (`docs/241120261430-project-status.md`) is the coordinator's: a coordinator ticket updates it in its own PR; a lane ticket's section is written in the wave's coordinator PR (decision 142).
- New Markdown docs, specs and plans are named `ddMMyyyyHHmm-<topic>.md`.
- Docs are written in plain English: short sentences, lists over long paragraphs.

## Data rules

- **No PDFs in the repo:** operator PDFs and BDEW or edi@energy documents are never committed. Operator PDFs are fetched at runtime from allow-listed URLs. Tests use synthetic PDFs generated in the test, or live fetches marked `@pytest.mark.live`.
- **Gold data** holds only extracted facts and page references.
- **Synthetic only:** all sites are synthetic and the company ("Stadtwerke Musterstadt Messtechnik GmbH") is fictional. No real customer or personal data.
- **No mako:** hupe1980/mako is not used in any form: no code, no data model, no ideas.
- **No secrets in the repo:** `.env` is gitignored; secrets live in GitHub Secrets and Kubernetes Secrets.

## Model rules

- Every model call goes through `ModelClient` (or `DecisionClient` for decisions, `EmbeddingClient` for embeddings; both live in or build on `mkc/models/`). No direct provider SDK calls elsewhere.
- OpenRouter is the default route; its requests deny data collection. Zero-data-retention routing is no longer required (decision 298, the user, 10.12.2026). The one exception is the E6 judge, Claude Fable 5.2 on the Claude API with 30-day retention, for public input only (decision 295). The Gemini free tier is used only for public or synthetic input.
- LangChain is used only for model and tool plumbing (chat models, tool schemas, structured output). The loop and all control logic are our own. No LangGraph in the build (only in optional MKC-55), no Streamlit.
- Budgets (decision 295, the user, 09.12.2026): LLM spend per provider: OpenRouter USD 20 (hard), Meta USD 50, Claude API USD 10 (the E6 judge only), Gemini free tier; each provider's run has its own `--max-eur`, and a run that would not fit is cut in concepts first. The user's verification time 10–12 h in total. Every evaluation ticket records its spend in the status doc.
- **Minimal live calls during development (the user, 30.11.2026):** tickets are built and checked with replay, fakes and synthetic tests. A live call is a single smoke check, only when the code can't be checked otherwise and only with the coordinator's go; failed live items are not retried, they go to a later ticket. The extensive evals and the full live test run once, after the product is built. Evaluation tickets build their runners and test them on fixtures and replay until then.

## Safety rules

- **The model never gets side-effect tools.** A side-effect tool reaches outside its own item: the network, the catalogue, the approval queue, or state that a re-run cannot overwrite by key (decision 53). So `save_draft` (its own item's draft, idempotent) is an item tool, and harness code enqueues the approval. Run-level operations (`fetch_document`, `segment_document`, `enqueue_approval`, `commit_record`) are harness code, never model tools. Tools can't be added at runtime.
- PDF text, images and retrieved passages are untrusted data; prompts wrap them as data.
- No record enters the catalogue without human approval.
- No recommendation without a citation; an inferred LBS code is never shown as if the operator had stated it.
- Workflows triggered by fork PRs get no secrets; `pull_request_target` is not used; deploys run only from `main` in the protected `production` environment.

## Review agent checklist

The review agent starts only when `gh pr checks` is green and `backend-full` passed on the head. It checks each item and writes its evidence in the verdict comment:

- [ ] **Success criteria:** every success criterion of the ticket and its sub-issues is met, item by item.
- [ ] **Tests prove it:** the tests or check scripts prove each criterion; the test was red before the change and is green now; CI is green, and `backend-full` passed on the head (a skipped `backend-full` is not a pass; the coordinator's `full-tests` label starts it, decision 280). In a lane, the test agent's red tests are unchanged at the PR head (`git diff` of its red commit), or each change has a reason in the PR body.
- [ ] **Global constraints:** the rules in this file hold (commit format and size, data, model and safety rules, assignment to `qamran`, merge commit only).
- [ ] **Docs updated:** checked against the head, line by line (no separate drift pass runs before the review, decision 281): the design doc decision log, ADR and, for a lane PR, its restart file `handoff/lane-<x>.md` are current (a coordinator PR has no restart file in git, decision 282), and its log times match git and GitHub. A lane PR touches no status-doc line; a coordinator PR's status doc is current and holds no temporary state (decision 142).
- [ ] **No secrets:** no keys, tokens, `.env` content, real customer data or committed PDFs anywhere in the diff.

Verdict: PASS (merge with a merge commit) or FAIL (findings listed; do not merge).
