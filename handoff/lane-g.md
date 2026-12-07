# Lane G: process tickets (wave 16: MKC-570 light CI and local tests; MKC-507, MKC-520, MKC-60, MKC-497, MKC-494, MKC-492, MKC-448, MKC-402, MKC-439, MKC-431, MKC-391 and wave 10 history below)

**Last updated:** 07.12.2026, 12:18

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md` (decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-570` (#570, light CI and local tests, the full suite on the review label `full-tests` and on `main`; after `MKC-548`, merged); wave 16, coordinator issue MKC-525 (#525)
- **Branch and worktree:** `mkc-570-light-ci-full-label` in `mkc-lanes/lane-g`, cut from `main` `ecbb033`; lane DB `mkc_lane_g`
- **Owns (ruling G-570-1):** `scripts/select_tests.py` (new), `scripts/pre_pr.sh`, `.github/workflows/ci.yml` (`backend` job, new `backend-full` job only), `scripts/check_pre_pr.py`, `scripts/check_workflows.py`, `scripts/pr_docs_report.py`, their tests, `backend/tests/test_pre_pr.py`, AGENTS.md (roles, ticket flow steps 4 and 5, "Tests first", the "Agents per lane" line, review checklist), design rows 279–281 plus back-pointers in 114 and 162, the ADR 005 amendment, the runbook, the backlog's MKC-570 entry, this file
- **Decision numbers:** 279–281 for MKC-570 (design section 18); unused ones are marked "not used"
- **Status doc:** never edited by a lane (decision 142); facts for the coordinator go in a section "For the status doc (MKC-570)" under MKC-570 (the development agent adds it)
- **MKC-507:** merged (PR #554, 07.12.2026 11:05, as `f5b7802`); its state moved to "MKC-507 history" below. **MKC-520:** merged (PR #539, 07.12.2026 05:59, as `c059dea`); see "MKC-520 history".

## Coordinator rulings (lane brief MKC-570, 07.12.2026)

Rules for all lanes (`AGENTS.md` wins on anything not said here):

1. Read `AGENTS.md`, this file, the ticket (`gh issue view 570 -R qamran/Messkonzept-Copilot --comments`) and the design rows it names.
2. This file is the lane's only restart file. Switch its header to the new ticket in the first commit (tickets line, branch and worktree, owns, decision numbers); copy the brief's rules and the lane's rulings here. Update it in every commit. Times from `date` just before the commit, never estimated; numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc (`docs/241120261430-project-status.md`), another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency beyond the ones granted; another one goes to the coordinator first.
5. Commits: `MKC-<n>: <summary>`, short body, then `Refs: qamran/Messkonzept-Copilot#<issue or sub-issue>` directly above the `Co-Authored-By:` and `Claude-Session:` lines (no blank line between them). Check the owner is `qamran/` (not `qamra/`). Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install` (any `--hook-type commit-msg`). If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: from `<worktree>\backend`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest <paths> -q -p no:cacheprovider`. Run only the tests needed. Never set `PRE_PR_FULL=1` (it makes `tests/test_pre_pr.py` fail; this ticket fixes that trap).
8. Gates: see the interim testing rules below (T-3, T-4): selected gates need no slot; the full `pre_pr.sh` is no longer run in wave 16.
9. Board: each agent moves only its own ticket and sub-issues; assign everything to `qamran`. Board helper: the coordinator's board helper (scratchpad `board.sh`).
10. Questions go to the coordinator in the final report; never ask the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (this lane's block), the matching ADR if any, the runbook if behaviour it describes changes, and the backlog's entry for the ticket (sync its criteria with the amended issue).
12. Shared files this wave: `backend/src/mkc/config.py` and `.env.example`: lane A only (MKC-537). Design section 18: append rows at the end in number order. Everything else: only the files the grants name.

Standing rules learned in waves 14 and 15:

- **No local path in any committed file or PR body.** No Windows path (the user folder, the temp folder, the repo folder) in this file, a doc or a PR body. `uv sync` prints the repo folder URL-encoded (`%20` for the space): before saving a PR body, run the coordinator's body scrub (scratchpad `scrub.py`) on it and make sure it prints `left: 0`.
- **Code that scores or reports a run checks how the run ended.** A run stopped by a step, cost or wall limit, or by `model_unavailable`, is never scored as if it finished.
- **After every gate:** one lane-file commit recording the gate's pytest line, the push and the next step; then the docs-only gate, push, body update and `--pr <n>`.
- **The coordinator merges `main` into the branch right before the gate** when other PRs merged meanwhile (decision 200 (4)). Never merge `main` yourself; gate once after the merge.
- Every merge to `main` makes open PRs conflict in design section 18: write rows at the end of section 18 in number order. The last commit before a push records the push, the PR and `Testing`. PR bodies take line counts from the gate's output, never from memory.

Interim testing rules (the user, 07.12.2026: "we are wasting way too much time on testing"; until MKC-570 lands them in AGENTS.md):

- **T-1.** No mutation pass (decision 162 suspended). The red acceptance tests and the review are the proof. Check that no test writes to repo data.
- **T-2.** No separate drift pass. The Fable review checks the docs against the head as part of its checklist.
- **T-3.** Selected local gate instead of `bash scripts/pre_pr.sh`, from the worktree root: (1) `cd backend && uv sync && uv run ruff check . && uv run ruff format --check . && uv run mypy src` (backend changed only); (2) `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest <selected> -q -p no:cacheprovider`: the test files the branch changed plus every test module that imports a changed `src/mkc` module (none selected: say so); (3) frontend changed: `npm ci`, `npm run typecheck`, `npx eslint .`, `npx vitest run`, `npm run build` in `frontend`; (4) every `scripts/check_*.py` exits 0, `npx markdownlint-cli2@0.18.1` on the changed `.md` files, the commit check as `pre_pr.sh` runs it, `python scripts/pr_docs_report.py --base origin/main`; (5) PR body: the selected pytest line marked "selected tests (interim rule 07.12.2026); the full suite is CI's `backend` job"; skip `pr_docs_report.py --body/--pr` and say so in the body.
- **T-4.** Selected gates are light, so they need no gate slot; the full `pre_pr.sh` is no longer run in wave 16.

Lane G rulings for MKC-570 (decisions 279–281):

- **G-570-1.** Scope: issue #570 as written, items 1–6 (and its comment). Grants: as "Owns" above.
- **G-570-2.** `backend-full` is not a required check (a skipped required job counts as passed on GitHub); the review agent requires it green on the head. On `main` it always runs; `cd` keeps waiting for the whole `ci` run.
- **G-570-3.** The selector errs toward running more: unknown or unparsable import → full suite. It prints the selected modules count and the reason.
- **G-570-4.** `pr_docs_report.py`: also accept a coordinator merge-of-`main` commit as the head when the body names the lane's last non-merge commit (PR #571/#574 note).
- **G-570-5.** No mutation pass (T-1). Selected gate (T-3) for this ticket; CI runs the full suite until this ticket's own change lands.

Lane G, MKC-570 coordinator rulings (after the red tests `15668e20`):

- **G-570-6.** Confirmed: the `backend` checkout gets `fetch-depth: 0`; the `pull_request` trigger adds the `labeled` type (a label change rerunning CI is accepted); `publish` needs `backend-full`.
- **G-570-7.** A changed file the import graph can't see (`scripts/*.py`, a non-Python file under `backend/` such as `backend/prompts/*.md` or `backend/data/*`, `backend/Dockerfile`, `compose.yaml`, `deploy/**`, `.github/workflows/cd.yml` or `restore-test.yml`) selects every test module whose text names its file name (basename, e.g. `check_workflows.py`, `infer_lbs.v1.md`); when no test names it, the full suite. `ci.yml` stays a shared file (full suite). Red tests for this first.
- **G-570-8.** Pinned rulings for Q3: a frontend-only change (`frontend/**`) selects no backend tests (the `frontend` job runs vitest); `mkc/__init__.py` → full suite; a deleted `mkc` module → full suite; tier B (LangGraph) runs in the selected `backend` job only when a selected module is one of the tier B files or imports `mkc.eval.e4_langgraph*`, and always in `backend-full`; on a push to `main`, `backend` runs lint and mypy and no pytest (`backend-full` runs the suite).
- **G-570-9.** Q1 and Q2: the AGENTS.md grant covers every sentence about the mutation pass and the drift pass (the Pipelining bullet included); `scripts/check_agents.py` and its tests are granted to replace the "docs-drift pass" term with the new rule (review agent checks docs; no separate drift pass).
- **G-570-10.** Q4: changing `tests/eval/test_e4_langgraph_ci.py`, `tests/test_workflow_checks_60.py` and `tests/test_pre_pr.py` is granted; reasons go in the PR body. Disclose `d22cba21` (over 200 lines).

## In progress

### MKC-570 (`#570`; red tests by the test agent, red commits in the log below)

Sub-issues (development agent, each on the board `In progress`, linked to #570, assigned to `qamran`): `MKC-570.1` (#577, the selector), `MKC-570.2` (#578, CI jobs and `check_workflows.py`), `MKC-570.3` (#579, the gate, `check_pre_pr.py`, `pr_docs_report.py`), `MKC-570.4` (#580, AGENTS.md, `check_agents.py` and the docs).

Red acceptance tests (test agent), five new files under `backend/tests/`:

- `test_select_tests_570.py`: the selector on a synthetic tree (a leaf module, transitive imports, package `__init__`, relative imports, an import inside a function, a literal `importlib.import_module`, a changed test, a changed helper, a test imported by another test, a deleted test, every shared file, docs only, fail closed) plus the real tree (a leaf module gives a strict subset; `config.py` and `db/models.py` give the full suite), standard library only, and the CLI (files, git diff, working tree, an unreadable base).
- `test_workflow_checks_570.py`: the `backend` job runs the selector, has no `uv run pytest -v` step and checks out with `fetch-depth: 0`; `backend-full` exists with exactly the pinned `if:`, runs `uv run pytest -v` (no selector), no `continue-on-error`; `pull_request` lists `labeled`; `publish` needs `backend-full`; `paths` filters stay refused.
- `test_pre_pr_570.py`: `check_pre_pr.py` refuses a gate without the selector or without `PRE_PR_FULL`; the gate (stubs, the real selector through a `python3` stub) runs only the selected tests, none for docs only, the full suite for a shared file, `PRE_PR_FULL=1` or an empty selector output, and prints the selector's summary line; the trap: `tests/test_pre_pr.py -k docs_only` passes with `PRE_PR_FULL=1` in the environment.
- `test_pr_docs_report_570.py`: a selected run's body carries the selector's line (the mark), 0 selected needs no pytest line, a full run needs no mark; G-570-4 (a merge head named by the last lane commit, with that commit's summary).
- `test_docs_570.py`: AGENTS.md (no mutation pass, no drift pass, docs against the head, `full-tests`, `backend-full` green on the head and a skipped one is no pass, "Tests first" names `select_tests.py` and `PRE_PR_FULL=1`), rows 279–281 (naming MKC-570), back-pointers in rows 114 and 162, ADR 005, the runbook, the backlog's `### MKC-570` entry.

Pinned interfaces (the development agent may change one only with a reason in the PR body):

- `scripts/select_tests.py`, standard library only. `select(changed: list[str], root: Path) -> Selection`; `changed` are paths from the repo root (as `git diff` prints them), `root` is the repo root. `Selection.full` (bool), `Selection.tests` (sorted posix paths relative to `backend/`, such as `tests/sub/test_deep.py`; empty when `full`), `Selection.reason` (for a full suite it names the file that caused it, the unparsable file or the unknown `mkc` import).
- CLI: `python scripts/select_tests.py [--root ROOT] [--base BASE] [FILE ...]`. With FILEs they are the changed list; without, `git diff --name-only --no-renames BASE...HEAD` plus the working tree and untracked files (BASE defaults to `origin/main`). Exit 0. stdout: `ALL` alone for the full suite, else one test path per line, nothing for none. stderr: one summary line, `select_tests: full suite: <reason>` or `select_tests: selected <n> test modules: <reason>` (n may be 0). A git failure or an unreadable base selects the full suite.
- Rules: a changed `backend/src/mkc` module selects every test module that imports it directly or through `mkc` modules (an import of `mkc.a.b` also runs `mkc/a/__init__.py`; `from pkg import name` is the submodule when `pkg/name.py` exists; relative imports, imports inside a function and a literal `importlib.import_module("mkc....")` count). A changed test module selects itself and its importers; a changed helper under `tests/` selects its importers. A test with `importlib.import_module(<not a literal>)` is selected for any `mkc` change. Shared files (full suite): any `conftest.py`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/migrations/**`, `mkc/config.py`, `mkc/db/models.py`, `scripts/pre_pr.sh`, `scripts/select_tests.py`, `.github/workflows/ci.yml`. Only `.md` outside `backend/` selects nothing. Fail closed: a file that does not parse (test or `mkc` module), an `mkc` import that resolves to no file, a non-Python file under `backend/` (such as `backend/prompts/*.md`) and a script under `scripts/` select the full suite. A deleted file is never printed.
- The gate calls the selector through `python3` (a path ending `select_tests.py`) with its BASE, runs `uv run pytest` on the selected paths, no pytest when none is selected, and the full `uv run pytest -v` when the selector prints `ALL`, prints nothing or fails, or when `PRE_PR_FULL=1`. Its output carries the selector's summary line. The gate reads that line, not stdout alone: `select_tests: selected 0 test modules` means no pytest; no summary line at all (a stubbed or broken selector) means the full suite. `check_pre_pr.py` refuses a gate without `select_tests` or without `PRE_PR_FULL` (a problem naming each).
- `ci.yml`: `backend-full`'s job-level `if:` is exactly `github.event_name == 'push' || contains(github.event.pull_request.labels.*.name, 'full-tests')` (bare or in `${{ }}`). A refusal names the job in quotes (`'backend'` with `select_tests` or `fetch-depth`; `'backend-full'`; `'publish'` with `backend-full`); a missing `labeled` type gives a problem naming `labeled`.
- `pr_docs_report.py`: the mark is the selector's summary line as the gate printed it into its log; when the log has `select_tests: selected <n> test modules`, the body must carry that line (a missing one fails naming `select_tests`); with 0 selected, a body with the mark and no pytest line passes. G-570-4: when HEAD is a merge commit whose first parent is the last non-merge commit, the body may name that commit as the head, and a summary of that commit counts.

Existing tests the build will touch (expected; reasons go in the PR body): `tests/eval/test_e4_langgraph_ci.py` (orders the tier B line after `uv run pytest -v` in the `backend` job's commands), `tests/test_workflow_checks_60.py` (anchors on `- run: uv run pytest -v` in `ci.yml`), `tests/test_pre_pr.py` (its `_run_gate_in` spreads `os.environ`: the trap; its gate repo has no `origin/main`, so the selector falls back to the full suite there). `scripts/check_agents.py` requires "docs-drift pass" in the Coordinator bullet (`ROLE_RULES`) and in `TERMS`: the pins accept a sentence that says "no docs-drift pass", so it can stay; if the wording drops the term, `check_agents.py` needs a grant (question to the coordinator). `test_docs_570.py` accepts a sentence naming a mutation pass only when it says "no (separate) mutation pass" or points to MKC-572 or the hardening ticket; the "Pipelining" bullet ("in its mutation pass or review") then needs an edit, and it is outside G-570-1's AGENTS.md grant (question to the coordinator).

Red run (test agent, 07.12.2026; red commits `d22cba21`, `9ee210d6`, `b4a1b2c3`, `5019b95b` and the fix commit that adds this line, the red head): from `backend`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest tests/test_select_tests_570.py tests/test_workflow_checks_570.py tests/test_pre_pr_570.py tests/test_pr_docs_report_570.py tests/test_docs_570.py -q -p no:cacheprovider` gave `43 failed, 10 passed, 43 errors in 89.52s (0:01:29)`. Per file: selector `7 failed, 38 errors` (the errors: the fixture's "scripts/select_tests.py is missing"); workflow `18 failed, 4 passed`; gate `4 failed, 1 passed, 5 errors` (the errors: the repo fixture's "scripts/select_tests.py is missing"); report `3 failed, 5 passed`; docs `11 failed`. The 10 passing are guards that must stay green: the pinned `backend-full` accepted (bare and in `${{ }}`), the head passes every workflow check, a `paths` filter refused, the head gate passes `check_pre_pr.py`, and in the report a marked selected line passes, 0 selected without the mark fails, a full run needs no mark, a merge head with an older summary fails, a non-merge head must still be named.

## Next steps

1. MKC-570: the development agent builds to the pinned interfaces until the red tests are green (no mutation pass, T-1), then the docs, then the selected gate (T-3).

## Recent log (MKC-570)

- **07.12.2026 12:18** Development agent: red tests for G-570-7 and G-570-8 (`test_select_tests_570_rulings.py`, `test_workflow_checks_570_rulings.py`): `8 failed, 26 errors` (the errors: "scripts/select_tests.py is missing"). Next: the selector (MKC-570.1).
- **07.12.2026 12:16** Development agent: rulings G-570-6 to G-570-10 copied in; sub-issues MKC-570.1 to MKC-570.4 (#577 to #580) created, on the board `In progress`, linked to #570, assigned to `qamran`. Next: red tests for G-570-7 and G-570-8.
- **07.12.2026 12:07** Test agent: the real-tree selector test reads import lines only (its own text named `mkc.backup`); the mutation pin also accepts a pointer to MKC-572; red run again `43 failed, 10 passed, 43 errors`. Next: the development agent.
- **07.12.2026 12:01** Test agent: red tests for the docs (`test_docs_570.py`); red run recorded under MKC-570 (`43 failed, 10 passed, 43 errors`). Next: the development agent.
- **07.12.2026 11:58** Test agent: red tests for the gate, `check_pre_pr.py`, the `PRE_PR_FULL` trap and `pr_docs_report.py` (`test_pre_pr_570.py`, `test_pr_docs_report_570.py`).
- **07.12.2026 11:57** Test agent: red tests for the `ci.yml` rules (`test_workflow_checks_570.py`).
- **07.12.2026 11:57** Test agent: lane file switched to MKC-570; red tests for the selector (`test_select_tests_570.py`).

## MKC-507 history (wave 15/16; PR #554 merged 07.12.2026 11:05 as `f5b7802`)

### Coordinator rulings (lane brief MKC-507, 07.12.2026)

Rules for all lanes (`AGENTS.md` wins on anything not said here):

1. Read `AGENTS.md`, this file, the ticket (`gh issue view 507 -R qamran/Messkonzept-Copilot`) and the design rows it names.
2. This file is the lane's only restart file. Switch its header to the new ticket in the first commit (tickets line, branch and worktree, owns, decision numbers); copy the brief's rules and the lane's rulings here. Update it in every commit. Times from `date` just before the commit, never estimated; numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc (`docs/241120261430-project-status.md`), another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency beyond the ones granted; another one goes to the coordinator first.
5. Commits: `MKC-<n>: <summary>`, short body, then `Refs: qamran/Messkonzept-Copilot#<issue or sub-issue>` directly above the `Co-Authored-By:` and `Claude-Session:` lines (no blank line between them). Check the owner is `qamran/` (not `qamra/`). Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install` (any `--hook-type commit-msg`). If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: from `<worktree>\backend`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest <paths> -q -p no:cacheprovider`. Run only the tests needed; the full suite runs in the gate. Never set `PRE_PR_FULL=1` (it makes `tests/test_pre_pr.py` fail).
8. The gate queues (PC memory): never run `bash scripts/pre_pr.sh` until the coordinator says this lane holds the gate slot. A docs-only gate (only `.md` outside `backend/` changed since the last fully passing gate) needs no slot.
9. Board: each agent moves only its own ticket and sub-issues; assign everything to `qamran`. Board helper: the coordinator's board helper (scratchpad `board.sh`).
10. Questions go to the coordinator in the final report; never ask the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (this lane's block), the matching ADR if any, the runbook if behaviour it describes changes, and the backlog's entry for the ticket (sync its criteria with the amended issue).
12. Shared files this wave (append-only, one block per lane with a comment naming the ticket): `backend/src/mkc/config.py` and `.env.example` (A, H, M, D, G may each append one block); `backend/src/mkc/cli.py` (A, H, M only); `models.yaml` and the `Role` literal in `mkc/models/types.py` (D only). The coordinator resolves the expected text conflicts at merge time (decision 200 (4)).

Roles and order (decision 162):

1. Test agent: red acceptance tests for every success criterion (and each scope item), run and seen failing for the right reason, committed (one red commit if it fits); the red head and the failing/passing counts in this file. Never production code. Final report: red head, counts, the exact test command, any question.
2. Development agent: sub-issues in the ticket format only if the ticket has more than one separable item (otherwise "no sub-issues" with the reason here and in the PR body), each on the board, linked to the parent, assigned to `qamran`, `In progress`. Builds test-first in atomic commits until the test agent's tests are green; changes a test agent's test only with a reason (kept for the PR body). Updates docs and this file. Then stops and reports "ready for mutation".
3. Test agent, mutation pass: about 10 hand mutants (G-5); gap tests for survivors that matter; tried/killed/survived recorded here; commit.
4. Development agent, when the coordinator grants the gate slot: docs-fresh pass; `bash scripts/pre_pr.sh` once; PR body from `.github/pull_request_template.md` into a draft file; `python scripts/pr_docs_report.py --body <file>`; both exit 0 → push, `gh pr create` (assignee `qamran`), ticket to `Testing`. Then one lane-file commit recording the push, the PR opening time (GitHub `createdAt`) and `Testing`, the docs-only gate on it, push, body update and `python scripts/pr_docs_report.py --pr <n>`.

Standing rules learned in wave 14:

- **No local path in any committed file or PR body.** No Windows path (the user folder, the temp folder, the repo folder) in this file, a doc or a PR body. `uv sync` prints the repo folder URL-encoded (`%20` for the space): before saving a PR body, run the coordinator's body scrub (scratchpad `scrub.py`) on it and make sure it prints `left: 0`.
- **Code that scores or reports a run checks how the run ended.** A run stopped by a step, cost or wall limit, or by `model_unavailable`, is never scored as if it finished.
- **After every gate:** one lane-file commit recording the gate's pytest line, the push and the next step; then the docs-only gate, push, body update and `--pr <n>`. The drift pass flags a lane file that lags its head.
- **The coordinator merges `main` into the branch right before the gate** when other PRs merged meanwhile (decision 200 (4)). Never merge `main` yourself; gate once after the merge.
- **Mutation pass:** about 20 mutants (10 for a small ticket), as before (decision 162). The test agent's red tests stay unchanged unless a reason goes in the PR body.

Lane G rulings for MKC-507 (decisions 252–254):

- **G-3.** MKC-507 (after MKC-520 merges, a new branch from `main`): items 1–4 of the upgrade rule (`scripts/check_containers.py`): refuse each listed false pass or list it with a reason in row 213 (4); accept `DEBIAN_FRONTEND=noninteractive apt-get upgrade -y` and `env … apt-get upgrade -y`. Red tests first.
- **G-4.** Grants: `scripts/check_workflows.py`, `scripts/check_containers.py` and their tests, the runbook, design rows from 249 (and amendments to 213, 221, 228, 229), the backlog's MKC-520/507 entries, this file. No workflow file change unless a check's new rule finds a real violation (then ask the coordinator).
- **G-5.** Mutation pass: about 10 mutants each (MKC-520 touches one check script, so a short pass of about 10 is enough; MKC-507 likewise).
- **G-6.** Sense prefixes: refuse as a group. Any apt sense prefix (`--with-`, `--enable-`, `--yes-`, and the short `--yes-<letter>` forms) on any option the upgrade rule already treats as a no-op (simulate, dry-run, no-act, just-print, recon, download-only and their short letters) is refused.
- **G-7.** `--no-<opt>` and `--disable-<opt>` on those options: refuse (fail closed, the project's pattern); list them in row 213 (4) as deliberate refusals.
- **G-8.** An `APT_CONFIG=…` prefix (bare or through `env`) on the upgrade: refuse; take it out of row 213 (4)'s known limits.
- **G-9.** `env …` covers only `env` followed by plain `NAME=value` assignments. Any `env` option (`-i`, `-u`, `--`, others) is refused. Accepted prefixes: `DEBIAN_FRONTEND=noninteractive` and other plain assignments except `APT_CONFIG`. A prefix on `apt-get install` keeps today's behaviour; the upgrade rule does not widen to install.
- **G-10.** Line continuations: join the way Docker does (the backslash and newline go, the next line's leading whitespace stays). An indented next line therefore starts a new word.
- **G-11** (07.12.2026, after the development agent's report): any `APT_CONFIG` in the runtime stage is refused: an `ENV APT_CONFIG` or `ARG APT_CONFIG` line; `export APT_CONFIG=…` anywhere in a `RUN`; an `APT_CONFIG=` assignment anywhere in a `RUN`. Red test first; row 213 (4) drops the narrower known limit. The coordinator also accepted refusing every sense word (row 252) and accepting `env` with no assignment (row 254).

The coordinator's rulings after review round 1 (PR #554 FAIL, comment 7474307611, 07.12.2026 07:51); red tests first for each:

- **G-18 (F1, F4, note 1).** In the apt `RUN`, after the join and the comment cut, any unquoted shell control text other than `&&` is refused: `||`, `|`, `;`, a single `&`, `(`, `)`, a backtick and `$(`. Quoted text stays accepted. Redirections (`<`, `>`) stay accepted. If the head Dockerfile uses any of these, stop and report (it does not).
- **G-19 (F2).** The empty sense word is refused: `---<flag>` on any refused flag (`---simulate`, `---s`, `---recon`, `---d`).
- **G-20 (F3).** Every option that turns off downloading is refused: any sense word on `download` (with, without, enable, disable, true, false, on, off, 1, 0, yes, no), `--download=<anything>`, and `--fix-missing` / `-m` on the upgrade line. Fail closed; list it in row 213 (4).
- **G-21 (note 2).** G-11 reads `APT_CONFIG` after shell quote removal, so `APT_'CONFIG'` and `APT_"CONFIG"` are refused too.

### MKC-507 state at the merge (review round 4 PASS, comment 7478534057)

#### MKC-507 (`#507`; red head `2887b013`; built at `dbbf4528`; mutation pass done at `a4c20466`; `main` merged as `6d80e7ed`; full gate passed; PR #554 review round 1 FAIL, fixed; review round 2 FAIL, G-23 built at `fe8aa926`; round 2 fixes pushed; review round 3 FAIL (R3-1), G-24 built at `759b1643`; the head is the one after this lane-file commit)

#### Review round 1 (MKC-507, PR #554)

- **07.12.2026 07:51** (GitHub 06:51:34Z) Review agent (Fable): FAIL on head `53d4fbd5`, comment 7474307611. F1: an operator glued to an assignment prefix (`A=1|| apt-get upgrade -y`, `env A=1||`, `A=1 env B=2||`, `A=1|true`) is taken as a plain assignment and the skipped upgrade passes. F2: the empty sense word (`---simulate`, `---s`, `---recon`, `---d`) passes. F3: the other negating spellings of `download` (`--without-download`, `--download=no`, ...) pass, silent with `--fix-missing` or `-m`. F4: a comment inside a backtick substitution hides the steps. Notes: the upgrade's own tail (`|| true`, `| cat`, `&`) is not read; G-11 reads `APT_CONFIG` as written. The coordinator ruled G-18 to G-21 (above).
- **Red tests (test agent):** `backend/tests/test_check_containers_507_review.py`, same fixture as `test_check_containers_507.py` (the head Dockerfile with its apt `RUN` replaced; a refusal is a problem line containing `upgrade`, or `APT_CONFIG` for G-21; an accepted form is `[]`).
  - G-18 (red): F1's prefixes and `A=1;`, `A=1&`, `A=$(false)`, a backtick value; the upgrade's tail (`|| true`, `| cat`, `&`, also with a prefix, `&>/dev/null`); `|| true` or a pipe on the update or the install; `$(` and a backtick as their own command; F4's backtick comment (three layouts); a backtick or `$(` comment inside double quotes (the shell still expands them there; see the question below).
  - G-18 controls (green today, refused for another reason, must stay refused): `-y||true`, `-y|cat`, `-y; true`, `-y;true`, `;` and `&` between commands, the two subshells, `true || apt-get update`.
  - G-18 guards (green): quoted `|`, `||`, `;`, `&`, `(x)`, `'$(x)'` and a backtick in single quotes; a quoted prefix value (`A='x|y'`); redirections (`>`, `2>`, `<`, `>>`, `> log 2>&1`, `A=1>/dev/null`); control text in a comment after the last command and in a Dockerfile comment line; control text in another runtime `RUN`; the head and its apt `RUN` (no G-18 text in it).
  - Ordinary layouts the reviewer saw pass (green): the continuation and comment layouts, `#` inside words, `--with-new-pkgs`, `--no-install-recommends`, `--allow-downgrades`, `-o Dpkg::Options::=...`, prefixes.
  - G-19 (red): `---` on every refused flag (`---simulate`, `---s`, `---recon`, `---d`, `---dry-run`, ..., `---simulate=true`, `---SIMULATE`).
  - G-20 (red): every sense word on `download`, `--download=<anything>` (also empty), F3's silent pairs, `--fix-missing` and `-m` alone and before the sub-command. Controls (green): `--no-download`, `-o APT::Get::Download=false`.
  - G-21 (red): `RUN export APT_'CONFIG'`, `APT_"CONFIG"`, `APT_\CONFIG`, `'APT_'CONFIG`, `APT_''CONFIG`, `ENV APT_"CONFIG"`, `ENV APT_'CONFIG'`, with another variable, and inside the apt `RUN`. Guards (green): `MY_APT_CONFIG_DIR`, `APT_CONFIG_DIR`, `DEBIAN_FRONTEND`.
  - **The test agent's readings beyond the rulings' letter (for the coordinator to confirm):** `2>&1` stays accepted (a redirection) while `&>/dev/null` is refused (dash reads `&` then `>`); a backtick or `$(` inside double quotes is refused (the shell expands them, so a `#` there hides the rest of the `RUN`, as in F4); G-20 also covers `--ignore-missing`, `--yes-m`, `--with-fix-missing` and `-o APT::Get::Fix-Missing=true` (not checked with apt).
  - **Red run:** `80 failed, 72 passed`. Every failure is an empty problem list (the check not yet refusing); no anchor assertion, no exception. With a rough G-18 patch (scratch only) the other container test files stayed green, so no earlier accepted case uses G-18 text.
  - **Command:** from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest tests/test_check_containers_507_review.py -q -p no:cacheprovider`. The other container test files: `213 passed`; `python scripts/check_containers.py` exits 0 on the head.

#### Red tests (MKC-507, test agent)

- `backend/tests/test_check_containers_507.py`. Each case replaces the head Dockerfile's apt `RUN` in a tmp copy (the anchor and the replacement are asserted to be in the written text) and runs `check_containers.backend_problems`; a refusal is a problem line containing `upgrade`, an accepted form is `[]`.
  - Item 1 (red): `apt-get upgrade -y` with `--with-simulate`, `--enable-simulate`, `--yes-simulate`, `--yes-s` is refused.
  - Item 2 (red): a continuation inside a word is joined as Docker joins it (backslash and newline removed, nothing added): `--simu\` + `late`, `-\` + `s`, and `-o APT::Get::Simu\` + `late=true` (each next line at column 0) are refused. Control (green): the same layout with `--simulate` unsplit is refused.
  - Item 3 (red): a shell comment inside the `RUN` (`apt-get update # refresh \`, `apt-get upgrade -y # security fixes \`, `apt-get update #refresh \`, each followed by the `&&` lines) is refused. Guard (green): a whole-line Dockerfile comment between the continuation lines passes (Docker drops it).
  - Item 4 and G-3 (red): `DEBIAN_FRONTEND=noninteractive apt-get upgrade -y`, `env DEBIAN_FRONTEND=noninteractive apt-get upgrade -y` and `DEBIAN_FRONTEND=noninteractive apt-get -y dist-upgrade` pass. Guards (green today for a different reason, the first word is not `apt-get`; they must stay refused once prefixes are accepted): the prefixed upgrade with `-s`, `--simulate` or `-o APT::Get::Simulate=true`, a prefixed `apt-get install -y upgrade`, `echo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y`, `env DEBIAN_FRONTEND=noninteractive echo apt-get upgrade -y`.
  - Guards (green): the head Dockerfile and the plain `apt-get upgrade -y` pass.
- **Not pinned by the red tests (answered by the coordinator's rulings G-6 to G-10; the development agent pins them in `backend/tests/test_check_containers_507_dev.py`):** the other sense-prefix spellings (`--with-dry-run`, `--enable-download-only`, `--yes-d`, ...), `--no-simulate`/`--disable-simulate`, an `APT_CONFIG=...` prefix, `env` options (`-i`, `-u`, `--`), a prefixed `apt-get install`, and a split word whose next line is indented.
- **Red run:** `13 failed, 10 passed in 0.37s`. Every failure is the check not yet refusing (an empty problem list) or, for item 4, the one `upgrade` problem line on an accepted form; no anchor assertion, no exception. Passing (10): the guards and the control. The existing container tests (`test_check_containers_494.py`, `_494_dev`, `_497`, `_497_dev`, `test_mutation_gaps_494.py`) stay green: `116 passed in 0.94s`.
- **Command:** from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest tests/test_check_containers_507.py -q -p no:cacheprovider`. `uv run ruff check` and `ruff format --check` on the file pass.

#### Pinned interfaces (MKC-507; the development agent may change one with a reason in the PR body)

- `check_containers.backend_problems(root)`; a refused upgrade gives a problem line containing `upgrade`; an accepted one gives `[]`.
- The head `backend/Dockerfile` stays unchanged and passes.

#### Sub-issues (MKC-507, development agent)

- Created, assigned to `qamran`, linked to #507 and set to `In progress`: #550 MKC-507.1 (sense prefixes, item 1, G-6, G-7), #551 MKC-507.2 (Docker-style join, item 2, G-10), #552 MKC-507.3 (a shell comment cuts the `RUN`, item 3), #553 MKC-507.4 (an environment prefix on the upgrade, item 4, G-3, G-8, G-9).

#### Built (MKC-507, development agent)

- **Item 2, #551 (G-10):** `_lines` keeps a continuation line's leading whitespace (an instruction's first line still loses it), drops blank continuation lines and every comment line; `_join_continuations` removes the backslash and newline and adds nothing. Own tests in `backend/tests/test_check_containers_507_dev.py`: an indented next line starts a new word (`upgrade\` with an indented `-y` passes; `--simulate\` with an indented `-q` is refused) and a comment line inside a split word is dropped. A join that only glued the lines (indent dropped) failed both indent tests (`2 failed, 2 passed`), so they guard the kept indent.
- **Item 3, #552:** `_without_shell_comment` cuts the joined `RUN` at the first `#` that starts a word (at the start, or after a blank, `;`, `&`, `|`, `(`, `)`, `<`, `>`) outside quotes and not after a backslash, before the `&&` split. Own tests: a comment after the last command passes (it was refused before, red), a `#` inside single or double quotes is not a comment, `lists/*#x` is one word (refused), and `&&# refresh` cuts the `RUN`. Later: an escaped quote opens no quoted text (`echo \" # \"` is cut, refused) and an escaped blank is part of a word (`echo a\ #b` passes; red before the fix); a blank continuation line is dropped (pinned).
- **Item 1, #550 (G-6, G-7):** `_refused_flag` also refuses `--<sense>-<rest>` (the sense is any word before the first dash, as apt reads it: `with`, `enable`, `yes`, `true`, `on`, `1` and the negating `no`, `without`, `disable`, `false`, `off`, `0`; the name lowercased and cut at `=` first) when `--<rest>` or `-<rest>` is a refused flag. A first version took only the six words of G-6 and G-7; `--true-simulate`, `--on-s`, `--off-simulate`, `--1-simulate`, `--0-d` and `--anything-dry-run` passed it (red), so the sense is now any word (the development agent's choice beyond G-6/G-7, fail closed; accepted by the coordinator, row 252 kept as written). Own tests: the other spellings refused (`--with-dry-run`, `--enable-download-only`, `--yes-d`, `--YES-SIMULATE`, `--no-simulate`, `--disable-simulate`, `--without-simulate`, ...); `--with-new-pkgs`, `--no-install-recommends` and `--yes-y` still pass.
- **Item 4, #553 (G-3, G-8, G-9):** `_is_upgrade` reads the upgrade after `_without_env_prefix`: plain `NAME=value` assignments, then optionally `env` and more assignments, are skipped; an `env` option stays as the first word (so the upgrade fails); any `APT_CONFIG` assignment refuses it. `env` with no assignment is accepted (it changes nothing; accepted by the coordinator, pinned in row 254). The update and install steps take no prefix (G-9). Own tests: accepted prefixes (`LC_ALL=C`, two assignments, `env` with assignments, a quoted assignment, `env` alone), refused ones (`APT_CONFIG` bare and through `env`, `env -i`, `-u`, `--`, `--ignore-environment`, an option after an assignment, `OPTS=-y apt-get upgrade`), and a prefixed install still refused. `APT_CONFIG` set by `ENV` or `export` was left as a known limit, then closed by ruling G-11 (below).
- **G-11:** `APT_CONFIG_LINE` (an `ENV`, `ARG` or `RUN` instruction, in any case, naming `APT_CONFIG`) on the joined runtime stage gives `the runtime stage must not set APT_CONFIG`. Red tests in `backend/tests/test_check_containers_507_g11.py` (`13 failed, 3 passed` before the code): `ENV` (both forms, with another variable, on a continuation line, lowercase `env`), `ARG` with and without a value, `RUN export`, `export` and an assignment inside the apt `RUN`, a later `RUN`; guards: the builder stage and a comment line pass, the head passes. Row 254 (2) and row 213 (4) updated, the backlog's line too.
- **Docs:** design rows 252 (item 1), 253 (items 2 and 3) and 254 (item 4); row 213 (4) loses the `APT_CONFIG` limit and lists the G-7 deliberate refusals, the Docker-style join and the accepted prefix; row 214 says a continuation line is not a `FROM`; the runbook's "Image scan and security updates" section has a line on editing the apt `RUN`; the backlog's MKC-507 entry has an "As built" line. ADR 002 (line on the apt `RUN`'s shape) stays true; no change. No Dockerfile or workflow change; `python scripts/check_containers.py` exits 0 on the head.
- **Test changes:** none to the test agent's file; the development agent's cases are in `backend/tests/test_check_containers_507_dev.py` and `backend/tests/test_check_containers_507_g11.py`; the mutation pass's gap tests in `backend/tests/test_check_containers_507_mutation.py`. Rows 253 and 254 name the gap file (its tests pin the join, the comment reader and `ASSIGNMENT`); row 252 has no gap test.
- **Container tests:** `tests/test_check_containers_494.py`, `_494_dev`, `_497`, `_497_dev`, `_507`, `_507_dev` and `tests/test_mutation_gaps_494.py`: `207 passed in 1.51s` (with `_507_g11`).

#### Mutation pass (MKC-507, test agent, ruling G-5)

Hand mutants on the build head `dbbf4528`, in `scripts/check_containers.py`, one at a time: apply, run every container test file (`tests/test_check_containers_494.py`, `_494_dev`, `_497`, `_497_dev`, `_507`, `_507_dev`, `_507_g11`, `tests/test_mutation_gaps_494.py`), restore the original bytes; no mutant was committed (`git status` clean after the run). Baseline on the real code: `207 passed in 1.42s`.

- **Tried 20, killed 14, survived 6** (before the gap tests).
- Killed: M1 `_join_continuations` adds a space; M2 `_lines` strips a continuation line's indent; M3 `_lines` keeps a blank continuation line; M5 a comment starts a word only after a blank (not after `;`, `&`, `|`, ...); M6 no comment cut in `_run_commands`; M7 an escaped character starts a word; M10 the sense branch checks long names only (no `--yes-s`); M11 a fixed list of senses (`with`, `enable`, `yes`); M12 no sense branch; M14 `env` options skipped; M17 `APT_CONFIG_LINE` on `ENV` only; M18 `APT_CONFIG_LINE` case-sensitive; M19 `APT_CONFIG_LINE` on the unjoined stage; M20 `APT_CONFIG_LINE` needs `APT_CONFIG=`.
- Survived and closed by gap tests (4): M4 a continuation seen only when the backslash ends the line (`\` plus a trailing blank then a blank line: the over-refusal of a layout Docker accepts); M8 a backslash inside double quotes escapes nothing (`echo "\"\"" # note` then the apt commands passed: a false pass); M9 quotes ignored by the comment reader (`echo "see # below"` refused: an over-refusal); M13 `ASSIGNMENT` takes any word with `=` (`1X=y apt-get upgrade -y`, `a.b=1 ...`, `-x=1 ...` passed: the shell runs that word as the command).
- Survived, equivalent (2): M15 (an `APT_CONFIG` prefix no longer refused by `_without_env_prefix`) and M16 (the name checked only before `env`): any `RUN` naming `APT_CONFIG` is refused by G-11's `APT_CONFIG_LINE` anyway, so `backend_problems` gives a problem either way. The prefix check is a second guard. No gap test.
- **Gap tests** (`backend/tests/test_check_containers_507_mutation.py`, 6 tests, green on the real code; each checked red on its mutant: M4, M8, M9 and M13 each `1 failed`).
- **Runs on the real code** from `backend/`: the gap file alone `6 passed in 0.20s`; every container test file with the gap file: `213 passed in 1.42s`; the mutation run again with the gap file: 18 of 20 killed, M15 and M16 `213 passed` (equivalent); `python scripts/check_containers.py` exits 0; ruff check and format pass on the gap file.
- **No bug found** in production code. No production file changed.

#### Review round 1 (MKC-507, PR #554 FAIL, comment 7474307611; rulings G-18 to G-22)

- **Rulings (the coordinator, 07.12.2026):** G-18 (F1, F4, note 1): in the apt `RUN`, after the join and the comment cut, any unquoted shell control text other than `&&` is refused (`||`, `|`, `;`, a single `&`, `(`, `)`, a backtick, `$(`); quoted text and redirections stay accepted. G-19 (F2): the empty sense word (`---<flag>`) is refused. G-20 (F3): every option that turns off downloading is refused (any sense word on `download`, `--download=<anything>`, `--fix-missing` / `-m`), listed in row 213 (4). G-21 (note 2): G-11 reads `APT_CONFIG` after shell quote removal. G-22: a backtick or `$(` inside double quotes is refused; `2>&1` accepted, `&>` refused; `--ignore-missing`, `--yes-m`, `--with-fix-missing`, `-o APT::Get::Fix-Missing=true` refused.
- **Red tests (test agent, `96361f9b`):** `backend/tests/test_check_containers_507_review.py`, `80 failed, 72 passed`; unchanged by the development agent.
- **Built (development agent):** G-19 and G-20 in `_refused_flag` and the flag and setting sets (`22473cae`); G-18 as `_shell_control`, which leaves a `RUN` with control text out of `_run_commands` (`a9526240`); G-21 as quote and backslash removal before `APT_CONFIG_LINE` (`18575fab`). Docs: rows 252 (G-19, G-20), 253 (3) (G-18, G-22, the backtick comment), 254 (the G-18 prefix, G-21), row 213 (4) (G-18 refuses the control forms; the G-20 deliberate refusals), the runbook line, the backlog's "As built" line, the module docstring.
- **Mutation pass on the round 1 fixes (test agent, on `b03616d2`):** hand mutants in `scripts/check_containers.py` on `_shell_control` and its use in `_run_commands`, the empty-sense pattern, the new `SIMULATE_FLAGS` and `NO_INSTALL_SETTINGS` entries and the quote removal before `APT_CONFIG_LINE`; one at a time, every container test file run, the original bytes restored (`git status` showed only the gap file). Baseline: `365 passed`.
  - **Tried 22, killed 18, survived 4, equivalent 0** (before the gap tests).
  - Killed: M2 no backtick or `$(` seen inside double quotes; M5 no `2>&1` removal; M6 no `&&` removal; M7 backtick not control; M8 `;` not control; M9 `|` not control; M10 `&` not control; M11 `(` `)` not control; M12 control read before the comment cut; M13 empty sense word not taken (`--[^-]+-`); M14 `--download` dropped; M15 `--fix-missing` dropped; M16 `-m` dropped; M17 `--ignore-missing` dropped; M18 `apt::get::fix-missing` dropped; M19 quote removal drops only `'`; M20 quote removal keeps backslashes; M22 single-quoted text seen.
  - Survived and closed by gap tests (4), all in `_shell_control`: M1 a single quote never closes (`echo 'x'` then `apt-get upgrade -y || true` passed: a false pass); M3 no backslash escape inside double quotes (`echo "\"" || true "\""` passed: a false pass); M4 no backslash escape outside quotes (`echo \' || true \'` passed, a false pass, and `echo a\;b` was refused, an over-refusal); M21 any `$` inside double quotes taken as a substitution (`echo "$HOME"`, `"${PATH}"`, `"$#"` refused: an over-refusal).
  - **Gap tests** (appended to `backend/tests/test_check_containers_507_mutation.py`, 5 tests, 9 cases, green on the real code): with them every mutant is killed (M1 `1 failed`, M3 `1 failed`, M4 `4 failed`, M21 `3 failed`). Gap file alone `15 passed`; every container test file `374 passed`; `python scripts/check_containers.py` exits 0; ruff check and format pass. No bug found in production code; no production file changed.

#### Review round 2 (MKC-507, PR #554 FAIL, comment 7475720833; ruling G-23)

- **07.12.2026 09:03** (GitHub 08:03:27Z) Review agent (Fable): FAIL on head `8b9263d4`, one finding, R2-1: `_shell_control` drops quoted and escaped text before it removes `&&` and the `[n]>&n` redirections, so a single `&` split from another by quoted or escaped text reads as one operator. `apt-get update &""& true`, `&''&`, `&\ &` and `>'/dev/null'&2>&1` (then the upgrade, `wait`, the install, the `rm`) pass at the head; in dash the update runs in the background and the upgrade installs nothing. Note 2: `A=1&""& apt-get upgrade -y` passes. Note 3: `apt-get upgrade -y >'f'&1` passes. F1 to F4 and round 1's notes 1 and 2 closed.
- **Ruling G-23 (the coordinator):** `_shell_control` reads operators as they stand in the RUN's raw text, tracking quotes and escapes in one pass: two `&` are `&&` only when adjacent there; a `[n]>&n` / `[n]<&n` redirection only when its characters are adjacent there. Quoted or escaped text between two control characters keeps them apart. Row 253 (3) and the runbook line state this. A short mutation pass (about 8) after the fix.
- **Red tests (test agent):** `backend/tests/test_check_containers_507_review2.py`, same fixture as the other MKC-507 files.
  - Red (14): in the update step, followed by the upgrade, `wait`, the install and the `rm`: `&""&`, `&''&`, `&\ &`, `>'/dev/null'&2>&1`, `>"/dev/null"&2>&1`, `>""&1`, `2>''&1`, `<''&0`; note 2: `A=1&""&` and `A=1&''&` before the upgrade; note 3 and the upgrade's tail: `>'f'&1`, `>""&1`, `&""& true`, `&""&` then `wait`.
  - Controls (green, refused today for another reason, must stay refused): `|""|`, `& ""&`, `&"">/dev/null`, `>\/dev/null&2>&1`.
  - Guards (green): the head; adjacent `&&` (multi-line and one line); `&\` + `&` at column 0 (Docker joins it to `&&`); `2>&1`, `>/dev/null 2>&1` on the upgrade and on the update, `>&2`, `<&0`; a quoted or escaped `&` (`echo "&"`, `echo 'a&b'`, `echo \&\&`, `>\&1` to a file named `&1`).
  - **Not pinned:** a quoted `"&&"` as plain text (`echo "&&"`, `echo '&&'`) is refused today, before and after G-18: the `&&` split cuts the quoted string, so that RUN is not read as the apt RUN (MKC-494's quote check). Pinning it as accepted would be a new rule; question for the coordinator.
  - **Red run:** `14 failed, 17 passed`. Every failure is an empty problem list; no anchor assertion, no exception. Command: from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest tests/test_check_containers_507_review2.py -q -p no:cacheprovider`.

#### Built, review round 2 (MKC-507, development agent)

- **G-23 (`fe8aa926`):** `_shell_control` keeps each quote, quoted character, backslash and escaped character as a plain `x` (a backtick or `$(` in double quotes stays a backtick), so no two control characters join across them. Review 2 file `31 passed`; every container test file `405 passed`. Docs: row 253 (3), the runbook line, the backlog's "As built" line. The coordinator's answer to the open question: a quoted `"&&"` as plain text stays refused (MKC-494's quote handling unchanged). Corrected after review round 3 (note 1, G-25): not for every spelling; an escaped quote inside double quotes can hide an `&&` from the quote count, a known limit in row 213 (4).

#### Mutation pass on G-23 (MKC-507, test agent, on `03a889e9`)

- Hand mutants on the placeholder handling in `_shell_control` (`fe8aa926`), one at a time; every container test file run (with the review 2 file); the original bytes restored (`git status` clean after the run). Baseline: `405 passed`.
- **Tried 10, killed 4, survived 6: 5 equivalent, 1 that does not matter.** No gap test.
- Killed: P6 no placeholder for a backslash outside quotes nor for the escaped character (`1 failed`); P7 no placeholder for an opening quote nor inside single quotes (`6 failed`); P8 no placeholder for an opening quote nor inside double quotes (`7 failed`); P9 the placeholder is `&` (`7 failed`).
- Equivalent (5), each `405 passed`: P1 no placeholder for the escaped character; P2 none inside single quotes; P3 none for an opening quote; P4 none for a backslash outside quotes; P5 none inside double quotes (substitutions only). Each separation is made twice: a backslash and the character it escapes, or the opening quote and the quoted text or closing quote, each leave an `x`, so dropping one of the two never puts two control characters side by side. The paired mutants P6 to P8 drop both and are killed.
- Survived, does not matter (1): P10 the backslash's placeholder is a digit (`405 passed`). A placeholder can never make an `&`, so it can't create `&&` (true for the placeholder, but the deleted `[n]>&n` redirection did join two `&` into `&&`: review round 3, R3-1, fixed by G-24); a digit can only complete `[n]>&` into a dup (`>&\1` is accepted, which the shell also reads as `>&1`; `>&\` then a blank is accepted, which stops the build with a bad file descriptor). No false pass, so no gap test.
- Seen on the real code: `>&\1` (an escaped digit after `>&`) is refused, though the shell reads it as `>&1`. A harmless over-refusal; not pinned.

#### Review round 3 (MKC-507, PR #554 FAIL, comment 7477872452; rulings G-24, G-25)

- **07.12.2026 10:37** (GitHub 09:37:05Z) Review agent (Fable): FAIL on head `79ef771a`, one finding, R3-1: `_shell_control` deletes each `[n]>&n` / `[n]<&n` redirection before it removes `&&`, so two `&` with a redirection between them read as `&&`. `apt-get update &>&1& true` (and `&2>&1&`, `&<&0&`, `&0<&0&`, `&1>&2&`, `&2>&1>&2&`, `&>&1&>&1&>&1&`, `&>&1&true`, the backslash-newline splits, `A=1&>&1& apt-get upgrade -y`, `apt-get upgrade -y &>&1& true`) passed; in a container the update ran in the background and the upgrade upgraded nothing. Notes 1 to 5 non-blocking.
- **Rulings (the coordinator, wave 16 brief), copied as written:**
  - G-24. R3-1: a redirection (`[n]>&n`, `[n]<&n`) between two `&` must keep them apart: replace it with a space instead of deleting it (or an equivalent minimal change). Red tests first for every R3-1 spelling (the reviewer's list, the backslash-newline split, `A=1&>&1& apt-get upgrade -y`, `apt-get upgrade -y &>&1& true`); fix row 253 (3), the runbook line and the lane file's G-23 mutation note.
  - G-25. Scope stop (the user's "too much time on testing"): round 4 checks only R3-1 and regressions. Round 3 notes 1 (escaped quotes inside an `echo`), 3 (`SHELL ["/bin/true"]`) and 4 (redirection words read as apt's words) go into row 213 (4)'s known limits in one sentence each; note 2 (`<&-` over-refusal) gets one line in row 253 (3). The check guards our own Dockerfile against mistakes, not an attacker. The PR body's "a quoted `"&&"` ... stays refused" and the docstring's `echo` sentence are reworded to be true.
  - Interim testing rules T-1 to T-4 apply (no mutation pass, selected gate).
- **Red tests:** `backend/tests/test_check_containers_507_review3.py` (`61575a62`): 14 red (8 update spellings, 2 continuation splits, 4 on the upgrade), 6 round 3 controls and 10 guards green. Red run: `14 failed, 16 passed in 2.14s`, every failure an empty problem list.
- **Built (`759b1643`):** `_shell_control` turns each redirection into a space, not nothing. Review 3 file `30 passed`; every container test file `435 passed in 14.13s`; `python scripts/check_containers.py` exits 0. The module docstring's `echo` sentence names the escaped-quote limit.
- **Docs:** row 253 (3) (G-24 and the `<&-` over-refusal), row 213 (4) (notes 1, 3 and 4, one sentence each), the runbook line, the backlog's "As built" line, this file's G-23 notes above. No mutation pass (T-1).

#### For the status doc (MKC-507)

- The upgrade rule (decisions 252–254): sense prefixes on a refused apt flag are refused (`--yes-s`, `--with-simulate`; `--no-simulate` too, fail closed); continuation lines are joined as Docker joins them; a shell comment ends the apt `RUN`; `DEBIAN_FRONTEND=noninteractive apt-get upgrade -y` and `env ... apt-get upgrade -y` pass, while an `env` option is refused; the apt `RUN` holds no shell control text but `&&`; the empty sense word and every no-download option (`--download`, `--fix-missing`, `-m`) are refused; and any `APT_CONFIG` in the runtime stage (also quoted) (`ENV`, `ARG`, `export`, an assignment in a `RUN`) is refused (ruling G-11). Mutation pass: 20 mutants, 14 killed, 4 survivors closed by gap tests, 2 equivalent. All four items of PR #504's round 2 notes are handled in code. No live call, no spend.

#### Gate (MKC-507, development agent)

- The coordinator merged `main` (`26995043`: MKC-508 and MKC-57) into the branch as `6d80e7ed`; no conflict in this lane's files. Design section 18 runs 251, 252–254 (this lane), 255–260 (main); rows 211–212 from main, 213–214 from this branch.
- Full gate on `6d80e7ed`: `=== 5257 passed, 10 skipped, 32 deselected, 7 warnings in 844.51s (0:14:04) ===`, `pre-PR gate: all steps passed`.
- Docs-fresh pass: rows 253 and 254 and the backlog's "As built" line name the gap file; the backlog line has the mutation summary; the runbook line names G-11; this file's item 1 and item 4 lines record the coordinator's acceptance.

- Docs-only gate on `7e14dcaa` passed (pytest line carried from `6d80e7e`); the PR body passed `pr_docs_report.py --body` and the scrub (`left: 0`). Pushed `7e14dcaa` with `-u origin`; the PR opened at 07:31 (GitHub `createdAt` 06:31:17Z), assignee `qamran`; `pr_docs_report.py --pr` exit 0. #507 and #550 to #553 set to `Testing`. CI's `ci` run created 06:31:20Z.

### Next steps at the time (MKC-507)

1. MKC-507: round 1 built and the docs updated (development agent); #507, #550, #552 and #553 went back to `In progress` after the FAIL and are in `Testing` again (step 2).
2. Mutation pass on the fix done (22 mutants, 4 survivors closed by gap tests). Full gate on `8953edc1` passed (`== 5418 passed, 10 skipped, 32 deselected, 7 warnings in 1059.44s (0:17:39) ===`); `main` unchanged (`26995043`), no merge. Docs-only gate on `3c9992f2` passed; pushed; the PR body updated (a "Review round 1" section, the mutation summary, both gates), scrub `left: 0`, `pr_docs_report.py --pr` exit 0; #507, #550, #552 and #553 in `Testing`.
3. Review round 2 (Fable): FAIL at 09:03 (R2-1); ruling G-23; red tests in `backend/tests/test_check_containers_507_review2.py`.
4. G-23 built (`fe8aa926`) and the docs updated; #507 and #552 back to `In progress`. Mutation pass on G-23 done (`3f0d3dd1`). Full gate on `1ec65f4a` passed (`== 5449 passed, 10 skipped, 32 deselected, 7 warnings in 1485.36s (0:24:45) ===`, LangGraph tier B `38 passed in 61.50s (0:01:01)`); `main` unchanged (`26995043`). Docs-only gate on `1066f0e9` passed; pushed; the PR body updated (a "Review round 2" section, the G-23 mutation result, both gates), scrub `left: 0`, `pr_docs_report.py --pr` exit 0; #507 and #552 in `Testing`.
5. The coordinator's drift pass on `3ab8380e` (docs-only gate passed there) found three stale lines (FOUND): the PR body's line count for `96361f9` (now 569, the gate's count) and two lines of this file; fixed in this lane-file commit, docs-only gate on its head, pushed, PR body updated. #507 stays `Testing`.
6. Review round 3 (Fable): FAIL at 10:37 (R3-1); rulings G-24 and G-25; red tests `61575a62`, fix `759b1643`, docs updated.
7. Selected gate (T-3) on `6d14b057` passed; pushed `2610d5ce`; the PR body updated (a "Review round 3" section, the selected gate; scrub `left: 0`). This lane-file commit pushed too, the body's head moved to it.
8. Next: review round 4 (R3-1 and regressions only, G-25) once `gh pr checks` is green on the head.

## MKC-520 history (wave 15; PR #539 merged 07.12.2026 05:59 as `c059dea`)

The lane file's header while MKC-520 ran:

- **Tickets, in order:** `MKC-520` (#520, workflow check gaps and the scheduled-run alert; PRs #517 and #518 follow-ups) → `MKC-507` (#507, after MKC-520 merges, a new branch from `main`); wave 15, coordinator issue MKC-525 (#525)
- **Branch and worktree:** `mkc-520-workflow-check-gaps` in `mkc-lanes/lane-g`, cut from `main` `ba8e90f`; lane DB `mkc_lane_g`
- **Owns (ruling G-4):** `scripts/check_workflows.py` and `scripts/check_containers.py` and their tests, the runbook, design section 18 rows from 249 (and amendments to 213, 221, 228, 229), the backlog's MKC-520 and MKC-507 entries, this file. No workflow file change unless a check's new rule finds a real violation (then ask the coordinator).
- **Decision numbers:** 249–251 for MKC-520, 252–254 for MKC-507 (design section 18); unused ones are marked "not used"
- **Status doc:** never edited by a lane (decision 142); facts for the coordinator go in a section "For the status doc (MKC-520)" under MKC-520 (the development agent adds it)

### Coordinator rulings (lane brief MKC-520, 07.12.2026)

Rules for all lanes (`AGENTS.md` wins on anything not said here):

1. Read `AGENTS.md`, this file, the ticket (`gh issue view 520 -R qamran/Messkonzept-Copilot`) and the design rows it names.
2. This file is the lane's only restart file. Switch its header to the new ticket in the first commit (tickets line, branch and worktree, owns, decision numbers); copy the brief's rules and the lane's rulings here. Update it in every commit. Times from `date` just before the commit, never estimated; numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc (`docs/241120261430-project-status.md`), another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency beyond the ones granted; another one goes to the coordinator first.
5. Commits: `MKC-<n>: <summary>`, short body, then `Refs: qamran/Messkonzept-Copilot#<issue or sub-issue>` directly above the `Co-Authored-By:` and `Claude-Session:` lines (no blank line between them). Check the owner is `qamran/` (not `qamra/`). Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install` (any `--hook-type commit-msg`). If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: from `<worktree>\backend`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest <paths> -q -p no:cacheprovider`. Run only the tests needed; the full suite runs in the gate. Never set `PRE_PR_FULL=1` (it makes `tests/test_pre_pr.py` fail).
8. The gate queues (PC memory): never run `bash scripts/pre_pr.sh` until the coordinator says this lane holds the gate slot. A docs-only gate (only `.md` outside `backend/` changed since the last fully passing gate) needs no slot.
9. Board: each agent moves only its own ticket and sub-issues; assign everything to `qamran`. Board helper: the coordinator's board helper (scratchpad `board.sh`).
10. Questions go to the coordinator in the final report; never ask the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (this lane's block), the matching ADR if any, the runbook if behaviour it describes changes, and the backlog's entry for the ticket (sync its criteria with the amended issue).
12. Shared files this wave (append-only, one block per lane with a comment naming the ticket): `backend/src/mkc/config.py` and `.env.example` (A, H, M, D, G may each append one block); `backend/src/mkc/cli.py` (A, H, M only); `models.yaml` and the `Role` literal in `mkc/models/types.py` (D only). The coordinator resolves the expected text conflicts at merge time (decision 200 (4)).

Roles and order (decision 162):

1. Test agent: red acceptance tests for every success criterion (and each scope item), run and seen failing for the right reason, committed (one red commit if it fits); the red head and the failing/passing counts in this file. Never production code. Final report: red head, counts, the exact test command, any question.
2. Development agent: sub-issues in the ticket format only if the ticket has more than one separable item (otherwise "no sub-issues" with the reason here and in the PR body), each on the board, linked to the parent, assigned to `qamran`, `In progress`. Builds test-first in atomic commits until the test agent's tests are green; changes a test agent's test only with a reason (kept for the PR body). Updates docs and this file. Then stops and reports "ready for mutation".
3. Test agent, mutation pass: about 10 hand mutants (G-5); gap tests for survivors that matter; tried/killed/survived recorded here; commit.
4. Development agent, when the coordinator grants the gate slot: docs-fresh pass; `bash scripts/pre_pr.sh` once; PR body from `.github/pull_request_template.md` into a draft file; `python scripts/pr_docs_report.py --body <file>`; both exit 0 → push, `gh pr create` (assignee `qamran`), ticket to `Testing`. Then one lane-file commit recording the push, the PR opening time (GitHub `createdAt`) and `Testing`, the docs-only gate on it, push, body update and `python scripts/pr_docs_report.py --pr <n>`.

Standing rules learned in wave 14:

- **No local path in any committed file or PR body.** No Windows path (the user folder, the temp folder, the repo folder) in this file, a doc or a PR body. `uv sync` prints the repo folder URL-encoded (`%20` for the space): before saving a PR body, run the coordinator's body scrub (scratchpad `scrub.py`) on it and make sure it prints `left: 0`.
- **Code that scores or reports a run checks how the run ended.** A run stopped by a step, cost or wall limit, or by `model_unavailable`, is never scored as if it finished.
- **After every gate:** one lane-file commit recording the gate's pytest line, the push and the next step; then the docs-only gate, push, body update and `--pr <n>`. The drift pass flags a lane file that lags its head.
- **The coordinator merges `main` into the branch right before the gate** when other PRs merged meanwhile (decision 200 (4)). Never merge `main` yourself; gate once after the merge.
- **Mutation pass:** about 20 mutants (10 for a small ticket), as before (decision 162). The test agent's red tests stay unchanged unless a reason goes in the PR body.

Lane G rulings (MKC-520 then MKC-507; decisions 249–251 for MKC-520, 252–254 for MKC-507):

- **G-1.** Branch `mkc-520-workflow-check-gaps` in `mkc-lanes/lane-g`, cut from `main` `ba8e90f`. Read `gh issue view 520` (items 1–5) and later `gh issue view 507` (items 1–4).
- **G-2.** MKC-520: item 1, require the restore workflow's script step `run:` to be exactly the script call (no `exit 0`, `true`, `| cat`, a second command using the secret), and a cron that can fire (valid fields); item 2, the secret only in the step `env:`, not job-level; item 3, check GitHub's documentation on scheduled workflows being disabled after a period without repository activity in public repos (cite the page) and write in the runbook what to watch and how to re-enable; item 4, `eval_gate_problems` refuses `|| true` on the gate's `run:`, a `needs:` on the job and a `shell:` override; item 5, the runbook and row 228 mention the dump's byte size in the log. Red tests first for each code item.
- **G-3.** MKC-507 (after MKC-520 merges, a new branch from `main`): items 1–4 of the upgrade rule (`scripts/check_containers.py`): refuse each listed false pass or list it with a reason in row 213 (4); accept `DEBIAN_FRONTEND=noninteractive apt-get upgrade -y` and `env … apt-get upgrade -y`. Red tests first.
- **G-4.** Grants: `scripts/check_workflows.py`, `scripts/check_containers.py` and their tests, the runbook, design rows from 249 (and amendments to 213, 221, 228, 229), the backlog's MKC-520/507 entries, this file. No workflow file change unless a check's new rule finds a real violation (then ask the coordinator).
- **G-5.** Mutation pass: about 10 mutants each (MKC-520 touches one check script, so a short pass of about 10 is enough; MKC-507 likewise).

The coordinator's answers to the test agent's questions (07.12.2026):

- **G-6.** Yes: also refuse a workflow-level `defaults: run: shell:` in `ci.yml` (it applies to the gate job); a red test first.
- **G-7.** The scope of item 4 is right: `|| true`, `|| exit 0`, `|| :`, `| tee`; not `; true`.
- **G-8.** The restore cron must fire every month: day-of-month 1–28 and weekday `*` (the MKC-60 pin); a cron like `0 0 31 * *` or one that restricts the weekday is refused; red tests first.

The coordinator's answers to the development agent's questions (07.12.2026):

- **G-9.** The stricter reading of G-8 is intended: one fixed monthly run (a single minute, hour and day 1–28, month `*`, weekday `*`). (`1-12` stays accepted as the same as `*`: the test agent's guard `0 0 15 1-12 *` pins it.)
- **G-10.** Keep refusing `shell:` anywhere in `restore-test.yml`.
- **G-11.** The block form with only the script line is fine.
- **G-12.** Refuse `set +e` (and `set +o errexit`) in the gate step's `run:` too, red test first, and update row 250; `; true` then stays out of scope with its reason intact.

The coordinator's rulings after review round 1 (PR #539 FAIL, comment 7470197169, 07.12.2026); red tests first for each:

- **G-13 (F1, F3).** The gate step's command is exact, as decision 249 does for the restore step: the `run:` is exactly the documented `mkc eval gate …` command (a block with only that line allowed); anything else is refused. Update row 250 and drop "no known false pass" claims the code does not back.
- **G-14 (F1, F2).** Read fail-closed: a gate job step or restore step in a layout the check does not understand (extra spaces after `-`, a flow-style step, steps at the key's own indent, quoted keys) is a problem, not a pass. Quoted keys count like plain ones or are refused outright. PyYAML if the scripts can import it in the gate and CI, else regex; say which in the row.
- **G-15 (F4).** A cron line with a continuation is refused.
- **G-16 (notes 1, 2).** Bring "Recent log" and "Next steps" up to date (build, merges, gates, push, PR, this FAIL, times from git and GitHub); add the errexit rule (G-12) to row 221's amendment and to "For the status doc".
- This adds production logic: the test agent runs a short mutation pass (about 10) before the push. No gate until the coordinator grants the slot.

The coordinator's ruling after review round 2 (PR #539 FAIL, comment 7471393017, finding R2-1, 07.12.2026); red tests first from the reviewer's probes:

- **G-17 (R2-1).** End the whack-a-mole with a blunt fail-closed rule: in `restore-test.yml` and in `ci.yml`, refuse ANY quoted mapping key anywhere on a line (`"x":` or `'x':` as a key, not inside a quoted value), ANY `?` complex-key line and ANY YAML anchor (`&name`) or alias (`*name`). Our workflows use none of these, so the real files keep passing (check). Rows 249 and 250 say exactly this. Also notes 1–2 (log order, "Next steps"). Then a very short mutation pass (about 5 on the new rule) and the full gate (the slot after lane D).

### In progress (MKC-520, then)

#### MKC-520 (`#520`, `In progress` after review round 1 FAIL, PR #539; red head `37051936`; built at `88339953`; mutation pass done; round 1 fixes `7a19fe48`, their mutation pass done)

##### Red tests (MKC-520, test agent)

- `backend/tests/test_workflow_checks_520.py` (items 1, 2 and 4). Each variant asserts its anchor is in the head's text, then mutates a tmp copy of `.github/` and runs `check_workflows.problems`.
  - Item 1, the script step (`restore_problems`): the step must run exactly `bash scripts/restore_test.sh`; refused (a problem naming `restore-test.yml`): a `run: |` block ending in `exit 0` or `true` after the script, `set +e` then the script then `exit 0`, `| cat`, `| tee restore.log`, a second command reading `"$MKC_BACKUP_READ_URL"` as a shell variable after the script, before it, and joined with `&&`.
  - Item 1, the cron: refused with a problem naming `restore-test.yml` and containing `cron`: `0 0 31 2 *`, `0 0 30 2 *`, `0 0 31 4 *` (a day the month never has), `60 5 3 * *`, `17 24 3 * *`, `17 5 32 * *`, `17 5 0 * *`, `17 5 3 13 *` (out of range), six and four fields.
  - Item 2: the secret in the job-level `env:` (moved there; and in both the job and the step), and in the cleanup step's `env:`, is refused: only the script step's own `env:` may hand it over.
  - Item 4 (`eval_gate_problems`; a new problem naming `'eval-gate'`): the gate's `run:` with `|| true`, `|| exit 0`, `|| :` or `| tee gate.log`; `needs:` on the job (inline list, scalar, block list); `shell: bash {0}` on the gate step and under the job's `defaults.run`.
  - Guards (green today, must stay green): the head passes `check_workflows.problems(ROOT)`; the head's restore workflow passes; other monthly crons that fire pass (`0 4 1 * *`, `30 23 28 * *`, `0 0 15 1-12 *`); `publish`'s `needs: [... eval-gate]` is not refused.
- `backend/tests/test_docs_520.py` (items 3 and 5). The runbook's "Restore test (monthly, MKC-60)" section names GitHub's 60 days and "disabled", cites `docs.github.com`, says how to see it (`gh workflow list` and the REST state `disabled_inactivity`) and how to re-enable it (`gh workflow enable restore-test...`); its "What the log shows" paragraph and design row 228 name the byte size (`bytes`). Source (item 3, checked by the test agent): GitHub's "Disabling and enabling a workflow" page: "In a public repository, scheduled workflows are automatically disabled when no repository activity has occurred in 60 days."; re-enable with **Enable workflow** on the workflow's Actions page or `gh workflow enable WORKFLOW`. The REST workflow `state` values are `active`, `deleted`, `disabled_fork`, `disabled_inactivity`, `disabled_manually` ("REST API endpoints for workflows"); `gh workflow list --all -R qamran/Messkonzept-Copilot --json name,state,path` lists `restore-test` as `active` today.
- **Red run:** `36 failed, 6 passed in 2.14s` (the two files). Every failure is the check (or doc) not yet refusing (or naming) the case: an empty problem list or a missing doc phrase; no anchor assertion, no exception. Passing (6): the guards. The other `check_workflows` test files plus `tests/test_restore_test_60_dev.py` stay green: `181 passed in 12.25s`.
- **Red commit:** `37051936` (01:06:34; the two test files and this file; 358 insertions, 14 deletions, over 200 lines: disclose in the PR body). The red run on it: `36 failed, 6 passed in 2.33s`.
- **Command:** from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest tests/test_workflow_checks_520.py tests/test_docs_520.py -q -p no:cacheprovider`. `uv run ruff check` and `ruff format --check` on both files pass.

##### Development (MKC-520, development agent)

- **No sub-issues:** items 1, 2 and 4 are rules in one check script (`scripts/check_workflows.py`) with shared tests, items 3 and 5 are lines in one runbook section and design row 228; none ships or is reviewed alone (the PR body says so).
- **Development agent's red tests** (`backend/tests/test_workflow_checks_520_dev.py`, for G-6, G-8 and gaps found while building): a workflow-level `defaults: run: shell:` in `ci.yml` (block and flow style) is refused naming `'eval-gate'`; a gate line continued on the next line with `|| true` is refused; the cron (G-8, read as: minute, hour and day one number each, the day 1–28, the month `*` or `1-12`, the weekday `*`) refuses `0 0 29 * *`, `0 0 30 * *`, `0 0 31 * *`, a weekday (`17 5 3 * 1`, `17 5 3 * 1-5`, `17 5 * * 1`), a daily `17 5 * * *`, a month restriction (`17 5 3 2 *`, `17 5 3 1-6 *`), a list or a step (`17 5 1,15 * *`, `*/5 5 3 * *`, `17 */2 3 * *`); `17 5 28 * *`, `0 0 1 1-12 *`, `59 23 3 * *` pass; the script line continued on the next line (`&& curl ...`) is refused; a `shell:` override on the restore step, job `defaults` or workflow `defaults` is refused. Red run (01:11): `19 failed, 4 passed in 1.31s`.
- **Items 1, 2, 4 built** (`scripts/check_workflows.py`): `_run_command` reads a step's whole `run:` (a block scalar, or a plain scalar with its deeper continuation lines); the restore script step must run exactly `bash scripts/restore_test.sh`; no `shell:` anywhere in `restore-test.yml`; the read link only in the script step's `env:` (not the job's, not another step's); `_monthly_cron_problem` (G-8); the gate job: no `needs:`, no `shell:` (step, job or top-level `defaults`, G-6), no `|` in the gate's command. The old "must not be masked" rule is replaced by the exact-command rule. Run (01:13) on the three MKC-520 files: `6 failed, 59 passed in 3.13s` (the 6 are the docs tests, items 3 and 5, next). `tests/test_workflow_checks_*.py` and `tests/test_restore_test_60*.py`: `260 passed, 7 deselected in 19.41s`. `python scripts/check_workflows.py` exits 0 on the head's workflows.
- **Items 3 and 5 (docs):** the runbook's "Restore test (monthly, MKC-60)" section gains "When the schedule stops" (GitHub's 60 days, quoted from "Disabling and enabling a workflow", <https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows>, and the REST `state` values from "REST API endpoints for workflows", <https://docs.github.com/en/rest/actions/workflows>, both fetched 07.12.2026; what to watch with `gh workflow list --all`; re-enable with `gh workflow enable restore-test.yml` or **Enable workflow**, then one run by hand); its "What the log shows" line names `restored <n> bytes in <s> s`. Design rows: 249 (restore check, items 1, 2, G-8), 250 (gate job, item 4, G-6, G-7), 251 (the disabled schedule, item 3); notes on 221, 228 ((5) bytes, (6) the disabled schedule) and 229. All three numbers used. Backlog MKC-520 entry: rulings G-6 to G-8 and the rows. Run (01:16) on the three MKC-520 files: `65 passed in 3.49s`. `check_runbook`, `check_handoff`, `check_text_files`, `check_lanes`, `check_secret_hygiene`, `check_agents` exit 0.
- **A late gap (red, 01:19):** a cron field in non-ASCII digits (Arabic-Indic `17`) passes `_one_number` (`\d` and `int()` accept it; GitHub's cron does not). Red test `test_a_cron_with_non_ascii_digits_is_refused` in the `_dev` file: `1 failed, 23 passed in 1.68s`. Fixed (01:21): `[0-9]` instead of `\d`; row 229's note names decision 249 (it named 250); row 249 names the non-ASCII digit. Final run (01:21) of `tests/test_workflow_checks_*.py`, `tests/test_restore_test_60*.py`, `tests/test_docs_520.py` and every test file that reads the design doc, the runbook or the backlog: `473 passed, 7 deselected in 129.81s (0:02:09)`; ruff clean; `python scripts/check_workflows.py` exits 0.
- **G-12 (01:24):** red tests in the `_dev` file (`set +e` and `set +o errexit` in a `run: |` gate block; a block with only the gate passes): `2 failed, 25 passed in 1.43s`, each failing on an empty problem list. Then `ERREXIT_OFF` (also `set -u +e`, `set +eu`; not `set -e`, `set +x`, `set +o nounset`) refuses it in the gate step's command. Row 250 (4) and the rulings on rows 249 and 250 updated. Run (01:24) of `tests/test_workflow_checks_*.py`, `tests/test_restore_test_60*.py`, `tests/test_docs_520.py`: `270 passed, 7 deselected in 22.76s`; ruff clean; `python scripts/check_workflows.py` exits 0. Red test and fix in one commit (the coordinator asked for one small commit).
- **The test agent's red tests are unchanged** (`test_workflow_checks_520.py`, `test_docs_520.py` as in `37051936`). The pinned interfaces hold; one addition: a `run: |` block holding only `bash scripts/restore_test.sh` is accepted as the same command.

##### For the status doc (MKC-520)

- `scripts/check_workflows.py` refuses the known false passes of the restore test (exact script command, the read link only in that step's `env:`, no `shell:`, a cron that fires every month) and of the eval gate job (no `needs:`, no `shell:` incl. a workflow-level default; one step runs exactly the documented gate command, so no `|`, `set +e` or `set +o errexit` on it, G-12 and G-13). Both read fail-closed: step layouts the text reader can't read (G-14), and anywhere in `ci.yml` and `restore-test.yml` a quoted mapping key, a `?` complex key and any anchor or alias (G-17), are refused; a continued cron line is refused (G-15). Decisions 249–251. No workflow file changed. LLM spend (MKC-520): EUR 0 (no model call).
- The runbook says how a 60-day quiet spell disables the monthly restore test silently, how to see it (`disabled_inactivity`) and how to re-enable it.

##### Mutation pass (MKC-520, test agent, ruling G-5)

Hand mutants on the build head `88339953`, in `scripts/check_workflows.py`, one at a time: apply, run every `tests/test_workflow_checks_*.py` file plus `tests/test_docs_520.py` and `tests/test_restore_test_60_dev.py`, restore the original bytes; no mutant was committed (`git status` clean after each run). Baseline on the real code: `250 passed in 11.06s`.

- **Tried 20, killed 17, survived 3** (before the gap tests).
- Killed: M1 the script step's command only has to start with `bash scripts/restore_test.sh`; M2 a plain `run:` scalar ignores its continuation lines; M4 the day up to 31; M5 any weekday; M6 any month; M7 `\d` instead of `[0-9]` (non-ASCII digits); M8 no lower bound (day 0); M9 the secret in the job-level `env:` allowed; M10 the secret in another step's `env:` allowed; M11 only an inline `needs: [...]` refused; M12 only `||` refused on the gate's `run:`, not `|`; M13 `ERREXIT_OFF` only `set +e`; M13b no `+o errexit` form; M14 the workflow-level `defaults` shell ignored for the gate; M15 no `shell:` refusal in the restore workflow; M16 no errexit refusal; M17 two spaces needed before the flag.
- Survived: M3 (the continuation reading stops only below indent 8, so a key after `run:` in the same step counts as part of the command): a false refusal of a valid step that lists `run:` before `env:` or another key. M13c (`+e` only on its own: `set +eu`, `set +ex` pass) and M18 (no flag before it: `set -u +e`, `set -x +o errexit` pass): false passes of the errexit rule; the tests had only `set +e` and `set +o errexit`.
- **Gap tests** (`backend/tests/test_workflow_checks_520_mutation.py`, green on the real code, each checked red on its mutant): a restore step with `env:` after `run:` and one with `timeout-minutes:` after `run:` pass, and a gate step with a key after `run:` gets no new problem (kills M3); `set +eu`, `set +ex`, `set -u +e`, `set -x +o errexit` in the gate step are refused (kill M13c and M18); `set -eu`, `set -x`, `set -o pipefail` pass.
- **Runs on the real code** from `backend/`: the gap file alone `10 passed in 0.74s`; every `tests/test_workflow_checks_*.py` file plus `tests/test_docs_520.py` and `tests/test_restore_test_60_dev.py`: `260 passed in 12.56s`; `python scripts/check_workflows.py` exits 0; ruff check and format pass on the gap file.
- **No bug found** in production code. No production file changed.

##### Gate and PR (MKC-520, development agent)

- **Merge of `main`:** the coordinator merged `main` (PR #534) into the branch as `9b414a13` (07.12.2026 02:43:42), no conflicts.
- **Docs-fresh pass (02:44; markdownlint on this file then fixed a duplicate "In progress" heading in the MKC-60 history and a double blank line):** every doc line the branch touched re-read against the head. Fixed: the backlog's MKC-520 rulings line now names G-9 to G-12; rows 249 and 250 name the mutation pass's gap file `test_workflow_checks_520_mutation.py`. The rest matches the code: the runbook section (items 3 and 5), rows 221, 228, 229, 249–251, this file.
- **Full gate:** `bash scripts/pre_pr.sh` on `20310927`, exit 0, every step passed: `=== 4853 passed, 7 skipped, 32 deselected, 7 warnings in 822.70s (0:13:42) ====`. Commits over 200 lines (the gate's count): `3705193` 372 lines (the test agent's red tests), disclosed in the PR body.
- **Docs-only gate** on `5253c2af`, exit 0 (pytest carried from `2031092`). Pushed `5253c2af`; PR #539 opened 07.12.2026 03:01 (GitHub `createdAt` 02:01:12Z), `Closes #520`, assignee `qamran`; #520 moved to `Testing`; `python scripts/pr_docs_report.py --pr 539` exit 0.
- **Follow-up:** `49b7bf28` pushed with the docs-only gate (exit 0) and the body updated; `--pr 539` exit 0.
- **Second merge of `main`:** PR #539 conflicted with `main` after PR #533 merged (no CI ran). The coordinator merged `main` (PR #533) as `d4400447` (07.12.2026 03:07:39); design section 18's new rows conflicted and both were kept in number order (243–245, then 249–251). Checked (03:18): rows 221, 228, 229, 249, 250 and 251 are byte-equal to `49b7bf28`, every row of 221–251 has its four cell bars, no conflict marker left. The merge brings #533's backend code, so a full gate runs again (lane G holds the gate slot).
- **Full gate after the merge:** `bash scripts/pre_pr.sh` on `08256564`, exit 0, every step passed: `=== 4889 passed, 7 skipped, 32 deselected, 7 warnings in 808.01s (0:13:28) ====`. Commits over 200 lines: `3705193` 372 lines (disclosed).
- **Next:** this commit, the docs-only gate on it, push, PR body update (head, commits, both merges, gate output), `--pr 539`; then CI, the drift pass and the review (Fable).
- **Review round 1: FAIL** (Fable, comment 7470197169): F1 the gate's `|| true` passes in layouts `_run_command` does not read; F2 quoted keys pass `needs:` and `shell:`; F3 rows 249 and 250 claim "no known false pass" though `&& …; true`, `if`, `!`, `&`, `$(…)`, `trap`, `shopt -uo errexit` pass; F4 a cron continuation line is not read. #520 back to `In progress`.
- **Round 1 red tests** (`backend/tests/test_workflow_checks_520_r1.py`, G-13 to G-15): `17 failed, 2 passed in 1.99s` (03:52); every failure an empty problem list; the 2 passing are the guards (the exact gate command alone in a `run: |` or `run: |-` block).
- **Round 1 built** (`scripts/check_workflows.py`, regex, not PyYAML: CI's `docs` job runs the check scripts with the runner's own `python3` and installs no package, so PyYAML is not sure to be there, and changing `ci.yml` is outside the lane): `GATE_COMMAND` (G-13; exactly one step runs it, on its `run:` line or alone in a `run: |` block; replaces the `|` rule and `ERREXIT_OFF`); `_layout_problems` (G-14: a quoted key, two or more spaces after a step's dash, a flow-style step, steps at the `steps:` key's indent, a flow `steps: [...]`; in the gate job and in each restore job; quoted keys anywhere in `restore-test.yml`); a cron line with a deeper next line is refused (G-15). Run (03:56) of `tests/test_workflow_checks_*.py`, `tests/test_restore_test_60*.py`, `tests/test_docs_520.py`: `299 passed, 7 deselected in 24.39s`; ruff clean; `python scripts/check_workflows.py` exits 0.
- **A test agent's test changed (reason for the PR body):** `test_errexit_left_on_passes` in `test_workflow_checks_520_mutation.py` asserted that `set -eu`, `set -x` or `set -o pipefail` before the gate pass. G-13 makes the gate command exact, so any line before it is refused; the test is now `test_any_set_line_before_the_gate_is_refused`, and the file's docstring says so.

##### Mutation pass after review round 1 (MKC-520, test agent, ruling G-5)

Hand mutants on `7a19fe48`'s new logic in `scripts/check_workflows.py` (the exact gate command, the fail-closed layout checks, the cron continuation rule), one at a time: apply, run every `tests/test_workflow_checks_*.py` file (the MKC-520 files, `_520_r1` and `_520_mutation` included) plus `tests/test_docs_520.py` and `tests/test_restore_test_60_dev.py`, restore the original bytes; no mutant was committed (`git status` clean after each run). Baseline on the real code: `279 passed in 13.47s`.

- **Tried 14, killed 3, survived 11** (before the gap tests). Killed: N1 the gate command only has to contain `GATE_COMMAND`; N11 no layout check in the gate job; N14 no cron continuation rule.
- Survived and closed by gap tests (8): N2 a second `mkc eval gate` step allowed; N3 `QUOTED_KEY` without the dash-line form (`- "if": false` skips the gate or the restore script unseen); N4 `QUOTED_KEY` double quotes only (`'needs':`); N6 no flow-step check and N10 no layout check in `restore-test.yml` (`- {uses: actions/upload-artifact@...}`: `USES` reads only block-style `uses:`, so the upload and pin rules miss it); N9 no file-level quoted-key check in `restore-test.yml` (a quoted `"push":` trigger passes the trigger rule); N12 the cron continuation read only on the very next line (a blank line, then the deeper line); N13 the continuation only from two columns deeper than the `cron` key.
- Survived, equivalent in practice (3): N5 (two spaces after a step's dash), N7 (steps at the `steps:` key's own indent), N8 (`steps: [...]`): each makes the gate step's and the restore script step's `run:` unreadable, so the exact-command rule (gate) and the exactly-one-script-step and exact-`run:` rules (restore) refuse the file anyway; the layout check is a second guard for them. No gap test.
- **Gap tests** (`backend/tests/test_workflow_checks_520_r1_mutation.py`, green on the real code, each checked red on its mutant): a second gate step after the exact one (N2); a quoted `if` on the gate step's and on the restore step's dash line (N3); a single-quoted `'needs':` on the gate job (N4); a flow-style upload step in the restore test (N6, N10); a quoted `"push":` trigger (N9, PyYAML reads it as `push`); a cron continued after a blank line (N12) and one column deeper than its key (N13), each confirmed by PyYAML as part of the cron.
- **Runs on the real code** from `backend/`: the gap file alone `8 passed in 1.06s`; every `tests/test_workflow_checks_*.py` file plus `tests/test_docs_520.py` and `tests/test_restore_test_60_dev.py`: `287 passed in 15.06s`; `python scripts/check_workflows.py` exits 0; ruff check and format pass on the gap file.
- **No bug found** in production code. No production file changed.

##### Mutation pass after review round 2 (MKC-520, test agent, ruling G-5)

Hand mutants on `bc7f4809`'s G-17 rule in `scripts/check_workflows.py` (`QUOTED_KEY`, `COMPLEX_KEY`, `ANCHOR_OR_ALIAS`, `_unread_yaml_problems` over the whole of both files), one at a time: apply, run every `tests/test_workflow_checks_*.py` file plus `tests/test_docs_520.py` and `tests/test_restore_test_60_dev.py`, restore the original bytes; no mutant was committed. Baseline on the real code: `305 passed in 14.78s`.

- **Tried 7, killed 5, survived 2** (before the gap tests). Killed: R1 no quoted key after `,`; R2 no quoted key after a dash (`-`); R5 any first character after `&`/`*` (the guards `&&`, `2>&1`, `&>` and the repository's workflows fail); R6 the rule over the gate job only in `ci.yml`; R7 the rule over the `restore` job only in `restore-test.yml`.
- Survived, closed by gap tests (2): R3 `COMPLEX_KEY` without the dash-line form (`- ? if` / `: false`, which PyYAML reads as the step's `if: false`); R4 `ANCHOR_OR_ALIAS` only after a blank (an anchor right after `{`, an alias right after `[`: `{&k A: b, B: [*k]}`).
- **Gap tests** (`backend/tests/test_workflow_checks_520_r2_mutation.py`, green on the real code, each checked red on its mutant; PyYAML confirms each form).
- **Runs on the real code** from `backend/`: the gap file alone `2 passed in 0.78s`; every `tests/test_workflow_checks_*.py` file plus `tests/test_docs_520.py` and `tests/test_restore_test_60_dev.py`: `307 passed in 14.77s`; `python scripts/check_workflows.py` exits 0; ruff check and format pass on the gap file.
- **No bug found** in production code. No production file changed.

##### Pinned interfaces (MKC-520; the development agent may change one with a reason in the PR body)

- Every refusal of the restore workflow names `restore-test.yml`; a cron refusal also contains `cron`. Every refusal of the gate job names `'eval-gate'`.
- The restore script step's `run:` is exactly `bash scripts/restore_test.sh` (the head's form); the secret only in that step's `env:`.
- The head's workflows stay unchanged and pass.

### Next steps at the time (MKC-520)

1. MKC-520: review round 2 FAIL (05:05, R2-1); ruling G-17 built and green at the head, docs updated; the test agent's mutation pass on it is done (7 tried, 5 killed, 2 survived, both closed by gap tests).
2. Full gate passed on `0b192569` (`4986 passed`, see the log); next: the docs-only gate, push, the PR #539 body, `--pr 539`, #520 to `Testing`; then CI, the drift pass and review round 3.

## MKC-60 history (wave 14; PR #517 merged 06.12.2026 17:03 as `77b7d25`)

The lane file's header while MKC-60 ran:

- **Tickets, in order:** `MKC-60` (#60, automated monthly restore test; wave 14, coordinator issue MKC-511 #511)
- **Branch and worktree:** `mkc-60-restore-test` in `mkc-lanes/lane-g`, cut from `main` `6fa24d6`; lane DB `mkc_lane_g`
- **Owns (ruling G7):** the new workflow file (`.github/workflows/restore-test.yml`), `scripts/check_workflows.py` and its tests, the restore scripts (`scripts/restore_backup.sh`, `scripts/row_counts.sql`) if needed, a minimums file, new tests, the runbook (backup and restore-drill sections), design section 18 rows from 228, the backlog's MKC-60 entry, this file. Built: `scripts/fetch_latest_dump.py`, `scripts/restore_test.sh`, `scripts/check_restore_counts.py`, `scripts/restore_minimums.txt`; outside G7, for ruling G9: `backend/pyproject.toml` (`addopts`, `markers`), `backend/tests/models/test_guards.py` (one assertion), `ci.yml`'s `image` job (two steps); also ADR 003 (one line) and the design lines that point to 228 (row 24, section 16's backup bullet, section 20 item 82)
- **Decision numbers:** 228–230 (design section 18); unused ones are marked "not used"
- **Status doc:** never edited by a lane (decision 142); facts for the coordinator go in a section "For the status doc (MKC-60)" under MKC-60 (the development agent adds it)

### Coordinator rulings (lane brief MKC-60, 06.12.2026)

Rules for all lanes (`AGENTS.md` wins on anything not said here):

1. Read `AGENTS.md`, this file, the ticket (`gh issue view 60 -R qamran/Messkonzept-Copilot`) and the design rows it names.
2. This file is the lane's only restart file. Switch its header to the new ticket in the first commit; copy the brief's rules and the lane's rulings here. Update it in every commit. Times from `date` just before the commit, never estimated; numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc (`docs/241120261430-project-status.md`), another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency beyond the ones granted; another one goes to the coordinator first.
5. Commits: `MKC-<n>: <summary>`, short body, then `Refs: qamran/Messkonzept-Copilot#<issue or sub-issue>` directly above the `Co-Authored-By:` and `Claude-Session:` lines (no blank line between them). Check the owner is `qamran/` (not `qamra/`). Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install` (any `--hook-type commit-msg`). If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: from `<worktree>\backend`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest <paths> -q -p no:cacheprovider`. Run only the tests needed; the full suite runs in the gate. Never set `PRE_PR_FULL=1`.
8. The gate queues (PC memory): never run `bash scripts/pre_pr.sh` until the coordinator says this lane holds the gate slot. A docs-only gate needs no slot.
9. Board: each agent moves only its own ticket and sub-issues; assign everything to `qamran`. Board helper: the coordinator's `board.sh <issue> "<Status>"` (scratchpad).
10. Questions go to the coordinator in the final report; never ask the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (this lane's block), the matching ADR if any, the runbook if behaviour it describes changes, and the backlog's entry for the ticket (sync its criteria with the amended issue).
12. Shared files this wave (append-only, one block per lane with a comment naming the ticket): `backend/src/mkc/config.py` and `.env.example` (lane G may append one block). `cli.py`, `models.yaml` and the `Role` literal are other lanes'.

Role order (decision 162): test agent (red tests), then the development agent (sub-issues only if the ticket has more than one separable item, build until green, docs, "ready for mutation"), then the test agent's mutation pass (about 10 mutants, G8), then the development agent with the gate slot (docs-fresh pass, gate, PR body, push, PR, `Testing`).

Lane G rulings:

- **G1.** A scheduled workflow (monthly cron, plus `workflow_dispatch`) in its own file (e.g. `.github/workflows/restore-test.yml`; never triggered by a PR or a push) downloads the latest `nightly/` dump, restores it into a throwaway Postgres (reuse `scripts/restore_backup.sh` and `scripts/row_counts.sql`) and checks the row counts of the catalogue and gold tables against minimums kept in the repo.
- **G2.** The backup upload link is write-only (decision 49). The job reads with a new read-and-list credential for `nightly/` as a GitHub secret (name it, e.g. `MKC_BACKUP_READ_URL`); creating it is the user's task, which the coordinator asks for. Until it exists, the job fails with a clear message (a restore test that cannot run must alert). Build and test against a fixture dump (a synthetic `pg_dump` made in the test); no real dump is read in development.
- **G3.** The repo is public: the job prints only counts and the dump's object name and date; no row, no dump and no artifact leaves the runner; the downloaded file is deleted at the end (`if: always()`).
- **G4.** Alert: a failed scheduled run fails the job, and GitHub notifies the workflow's owner. No write permission (`issues: write` and the like) unless shown to be needed; then ask the coordinator first.
- **G5.** `scripts/check_workflows.py` today allows secrets in `cd.yml` only (production environment). Add a narrow, tested exception: the restore workflow may read only that one secret (an environment of its own, e.g. `restore-test`, if that fits the check's model); `ci.yml` stays secret-free. Keep every action pinned to a SHA and `permissions: contents: read`.
- **G6.** Amends decision 24 (one drill instead of an automated test); the runbook's restore-drill section gains the job and the user's credential step (create the read link, its expiry, renew by hand like the upload link).
- **G7.** Grants: the new workflow file, `scripts/check_workflows.py` and its tests, the restore scripts (`scripts/restore_backup.sh`, `scripts/row_counts.sql`) if needed, a minimums file, new tests, the runbook, design rows from 228, the backlog's MKC-60 entry, the lane file.
- **G8.** Mutation pass: about 10 mutants (a workflow and a check script; mostly shell). The workflow's shell is tested by running its script locally against the fixture dump.

The coordinator's answers to the test agent's questions (06.12.2026):

- **G9.** Docker in pytest: the tests that start containers must not run in CI's `backend` job or in a local gate by default (no image pulls there). Give them a pytest marker (e.g. `docker`), deselect it by default the way the repo already deselects its marked tests, and run them opt-in (an env switch locally). In CI, run them once in the `image` job (which already has Docker and runs the Compose smoke test with `restore_backup.sh`), as one added step; touch only that step in `ci.yml` (lane H also edits `ci.yml`; the coordinator resolves the merge). Change the test agent's skip condition for this, with this ruling as the reason. Run them locally once with the switch on (Docker Desktop is running).
- **G10.** Oracle's listing format: check it against Oracle's documentation for pre-authenticated requests that allow object listing, and adjust the script and the fake bucket if it differs; cite the doc page in the design row.
- **G11.** Minimums: `messkonzept` 19 (production holds the 19 approved Berlin records imported on 02.12.2026); every other table 0 unless the repo records a production count; the runbook says the user raises them as the catalogue grows.
- **G12.** The object name's UTC stamp is the date; no separate line.
- **G13.** Confirmed: the home-repo guard, the artifact/cache/`continue-on-error` refusals, and any environment name except `production`. Name the environment `restore-test` in the workflow and the runbook, and the secret `MKC_BACKUP_READ_URL`.

The coordinator's rulings after the build (06.12.2026):

- **G14.** The two added `image`-job steps (`astral-sh/setup-uv`, pinned as in `backend`, then the `-m docker` pytest run) are accepted.
- **G15.** The `-m docker` marker instead of an env switch is accepted.
- **G16.** The edits outside G7 are confirmed: `backend/pyproject.toml` (`addopts`, `markers`), the `test_guards.py` assertion, ADR 003's line, design row 24 and the pointers to 228, `scripts/fetch_latest_dump.py`.

### In progress (MKC-60, then)

#### MKC-60 (`#60`, `Testing`; red head `9e14f522`; built; mutation pass done on `aaa52209`; PR open)

##### Red tests (MKC-60, test agent)

- `backend/tests/test_workflow_checks_60.py` (G1, G3 to G5). The head's `restore-test.yml`: it exists; its triggers are exactly `schedule` and `workflow_dispatch`; one monthly cron (day 1 to 28, month and weekday `*`); top-level `contents: read` and no job write; every job's `if:` is exactly `check_workflows.HOME_GUARD` (with or without `${{ }}`: any other condition could skip the run silently); it reads only `secrets.MKC_BACKUP_READ_URL`, handed over only in an `env:` key (never in `run:` or `with:` text); the job that reads it has an `environment:` other than `production`; a step runs `scripts/restore_test.sh`; that job's last step has `if: always()` (or `${{ always() }}`) and runs `rm`; a failed restore fails the job (G4: no `continue-on-error` anywhere, exactly one script step, with no `if:` and no `||` or `; true` after the script); no `actions/upload-artifact`, `actions/cache` or `actions/upload-pages-artifact`.
- Same file, `check_workflows.problems` on a copy of `.github/` with the head's restore workflow mutated: it passes the file unchanged; it refuses, with a line naming `restore-test.yml`, a missing file, another secret, the upload secret, `toJSON(secrets)`, a `push`, `pull_request` or bare `push` trigger, no environment, `environment: production`, no home guard, `continue-on-error: true` on the job, an `upload-artifact` or `cache` step, `contents: write` and an unpinned checkout; it refuses the restore workflow copied under another name. Guards (green today, must stay green): the head passes the check; the read secret in `ci.yml` and in a new workflow is refused.
- `backend/tests/test_restore_test_60.py` (G1 to G3). `scripts/restore_minimums.txt` names `messkonzept` and `gold_item`, each a table of `Base.metadata`. `scripts/check_restore_counts.py`: equal and above pass (other tables ignored); below a minimum or a missing table exits 1 naming the table; no counts, a malformed or negative minimum, or an empty minimums file fail.
- Same file, `scripts/restore_test.sh` without Docker (a `docker` stub first on `PATH`): an unset or empty `MKC_BACKUP_READ_URL` fails naming it and calls no `docker`; an empty listing fails naming `nightly/`; a listing HTTP 500 (the listing was asked for) or a download 404 (the listed dump was asked for) fails without the link's token in the output, and `MKC_RESTORE_DIR` holds no file; a restore that fails (the stub `docker` exits 1 and logs `MKC_RESTORE_DIR`'s files) had the `.sql.gz` in `MKC_RESTORE_DIR` while `docker` ran, and none after.
- Same file, with Docker (the real `restore_backup.sh`, a fake bucket on 127.0.0.1): the latest `nightly/mkc-<UTC>.sql.gz` is picked and is the only download (older and junk names serve a non-dump), restored and passes; the output names the object and each table's count, never the row sentinel or the token; the download and the container are gone; a dump without a minimums table fails naming it; a dump with a bad `COPY` row fails without the row's value. psql's error context quotes that value: checked by hand, `restore_backup.sh` on that dump prints the sentinel twice today.
- **Fixture dump:** a synthetic plain-SQL file in pg_dump's shape (`CREATE SCHEMA public;`, `CREATE TABLE`, `COPY ... FROM stdin`), gzipped in the test. Not made with `pg_dump`: it is not on this PC's `PATH`, and the CI runner's client may not match the pg17 server. Checked by hand: `restore_backup.sh` restores it (`gold_item|2`, `messkonzept|3`, exit 0).
- **Docker tests** (as the test agent wrote them; changed by ruling G9, decision 230: now marked `docker`, deselected by default, run in CI's `image` job) are skipped only when no Docker daemon answers and `CI` is unset. (The test agent's note, before G9: CI's `backend` job has no `container:`, so they would run there and pull `pgvector/pgvector:pg17`. Since G9 they are deselected there.)
- **Red commits:** `1195e35` (the two test files and this file; 909 insertions, 10 deletions, over 200 lines: disclose in the PR body); `9e14f522`, the gap commit after the advisor's review (G4's alert, the restore folder, the requests asked for; 76 insertions, 13 deletions). **Red run** on `1195e35`: `48 failed, 3 passed, 5 errors in 1.84s`; after the gap tests: `51 failed, 3 passed, 5 errors in 1.70s`. Every failure is a missing file: `restore-test.yml missing` (31), `check_workflows.py must name a missing restore-test.yml` (1), `scripts/check_restore_counts.py missing` (9), `scripts/restore_minimums.txt missing` (9), `scripts/restore_test.sh missing` (6). The 5 errors are the five happy-path tests: their module fixture runs the missing script. Passing (3): the guards `test_the_head_passes_the_workflow_check`, `test_the_read_secret_in_ci_is_refused` and `test_the_read_secret_in_a_new_workflow_is_refused`.
- **Command:** from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest tests/test_workflow_checks_60.py tests/test_restore_test_60.py -q -p no:cacheprovider`. `uv run ruff check` and `ruff format --check` on both files pass.

##### Pinned interfaces (MKC-60; the development agent may change one with a reason in the PR body)

- `.github/workflows/restore-test.yml`; the secret `MKC_BACKUP_READ_URL`, only via `env:`; every job's `if:` with `HOME_GUARD` (the Turing mirror runs Actions and never has the secret); the reading job's own `environment:` (not `production`; `restore-test` fits); a step runs `scripts/restore_test.sh`; the last step has `if: always()` and runs `rm`.
- `check_workflows.problems(root)`: every refusal of the restore workflow names `restore-test.yml`; the file's absence is refused.
- `scripts/restore_minimums.txt`: one `table|minimum` per line; `#` comments and blank lines ignored.
- `python scripts/check_restore_counts.py <minimums file>`: `table|count` lines on stdin; exit 0, or 1 naming the table; non-zero on a malformed line, a negative minimum, an empty minimums file or no counts.
- `bash scripts/restore_test.sh` (no arguments, from the repo root), env: `MKC_BACKUP_READ_URL` (ends in `/o/`), `MKC_RESTORE_DIR` (the download folder, empty afterwards), `MKC_RESTORE_CONTAINER` (passed to `restore_backup.sh`).
- Listing: `GET <link>` (query parameters allowed) returns `{"objects": [{"name": ...}]}`; a download is `GET <link><name>`; the latest is the greatest `nightly/mkc-<YYYYMMDD>T<HHMMSS>Z.sql.gz`, other names are ignored. This is an assumption about Oracle's pre-authenticated requests with object listing: check it against Oracle's docs and change the fake bucket if it differs. Checked (G10): it matches Oracle's docs; the fake is unchanged.
- Output: the object name and one line per checked table with its count; never a row value or the link.

##### Built (MKC-60, development agent)

- **No sub-issues:** the workflow, its script, the count check and the `check_workflows.py` rule are one feature tested together (the workflow runs the script; the check guards the workflow); none can ship or be reviewed alone. The PR body says so.
- **Counts (G1, G11):** `scripts/restore_minimums.txt` (`messkonzept` 19; `messkonzept_revision`, `gold_item`, `lbs_structure` 0: no production count recorded) and `scripts/check_restore_counts.py` (stdlib only; prints `<table>: <count> rows (minimum <m>) ok|LOW|MISSING` for the listed tables only, never an input line; exit 1 below or missing, 2 malformed; without an argument it checks only the repo's minimums file and reads no stdin, because CI's `docs` job runs every `scripts/check_*.py` that way).
- **Script (G1 to G3, G10, G12):** `scripts/restore_test.sh` checks `MKC_BACKUP_READ_URL` before anything else (no `docker` call without it), runs `scripts/fetch_latest_dump.py` (new, stdlib; reads the link only from the environment; lists `?prefix=nightly/&limit=1000` and follows `nextStartWith`; takes the greatest `nightly/mkc-<YYYYMMDD>T<HHMMSS>Z.sql.gz`, ignores and never prints any other name; errors name only the HTTP status or the error's type; a partial download is removed), then `restore_backup.sh` with its stderr in a temp file outside `MKC_RESTORE_DIR`: on failure only `psql ERROR (message hidden ...)`, `psql stopped in COPY <table>, line <n>` and the script's own notes are shown, never psql's message or context (they quote the row). The counts go to `check_restore_counts.py`. An `EXIT` trap removes every file in `MKC_RESTORE_DIR`. The python is probed as in `scripts/pre_pr.sh` (`python3`, else `$PYTHON` or `python`).
- **G10 (Oracle's docs):** "Pre-Authenticated Request Object URLs" (docs.oracle.com, `usingpreauthenticatedrequests_topic-Working_with_PreAuthenticated_Requests.htm`): `GET <PAR URL ending /o/>` returns `{"objects":[{"name":...}]}`; PARs take ListObjects' query parameters and pagination; an object is `GET <PAR URL><name>`. ListObjects: `nextStartWith`, passed as `start`; at most 1000 objects a page (the script asks `limit=1000`). The prefix page ("Creating a Pre-Authenticated Request for Objects with a Specific Prefix") gives the console labels for the runbook. The fake bucket matches; no change to it.
- **Workflow (G1, G3, G4, G13):** `.github/workflows/restore-test.yml`: `schedule` (`17 5 3 * *`, the 3rd at 05:17 UTC) and `workflow_dispatch`; top-level `contents: read`; `concurrency` without cancelling; one job `restore` with `if:` exactly the home guard, `environment: restore-test`, `timeout-minutes: 20`; pinned checkout (`persist-credentials: false`); the script step gets `${{ secrets.MKC_BACKUP_READ_URL }}` and `MKC_RESTORE_DIR` (`runner.temp`) in its own `env:`; the last step `if: always()` runs `rm -rf "$MKC_RESTORE_DIR"`. No write permission (G4): the failed run is the alert.
- **Check (G5, decision 229):** `check_workflows.restore_problems`: the file must exist; triggers exactly `schedule` (one cron line) and `workflow_dispatch`; every job's `if:` exactly the guard (bare or `${{ }}`); every line naming `secrets` must be `<KEY>: ${{ secrets.MKC_BACKUP_READ_URL }}` inside an `env:` block; a job that reads it has `environment: restore-test`; no `continue-on-error`; no upload-artifact, cache or upload-pages-artifact action; exactly one step runs the script, with no `if:` and no `||` or `; true` after it; that job's last step `if: always()` with `rm`. The general secret rule now exempts `cd.yml` and `restore-test.yml` by path only. Every `check_workflows` test file (12) passes.
- **Docker marker (G9, decision 230):** `backend/pyproject.toml` registers `docker` and deselects it next to `live` (`addopts = "-ra -m 'not live and not docker'"`); `-m docker` runs them (the local switch: a pytest flag, not an env variable, so a gate never selects them by accident). CI's `image` job gains, after its build, `astral-sh/setup-uv` (pinned as in `backend`) and `uv sync --locked && uv run pytest -v -m docker tests/test_restore_test_60.py`: two steps, not one, because the job had no uv (accepted, G14; the pytest flag instead of an env switch accepted, G15).
- **Test agent test changes (reasons for the PR body):** (1) `backend/tests/test_restore_test_60.py`: `needs_docker` now adds the `docker` marker to the old skip condition (kept: selected without a daemon they skip, except on CI), and the docstring says so; reason: ruling G9. (2) `backend/tests/models/test_guards.py::test_live_marker_is_registered_and_deselected_by_default` (not a test agent test of this ticket; MKC-13.6) asserted the substring `-m 'not live'`, which the combined expression no longer contains; it now asserts `not live` is a conjunct of the `-m` expression; reason: ruling G9 (pytest keeps only the last `-m`, so both markers need one expression).
- **Docs (G6, G11):** runbook: new section "Restore test (monthly, MKC-60)" after "Restore drill" (what runs, what the log shows, the alert, the minimums, the user's one-time read link: Oracle PAR `mkc-backup-read`, objects with prefix `nightly/`, object reads, object listing on, expiry one year; saved to a local file; the agent creates the environment `restore-test` (no reviewer, protected branches only) and runs `gh secret set MKC_BACKUP_READ_URL --env restore-test` from the file; renew by hand like the upload link); the inventory gains the read link (Oracle) and the environment and secret (GitHub). Design section 18 rows 228 (the test; amends 24; Oracle doc pages cited; known limit (7): a future-dated junk name is restored instead until the lifecycle rule deletes it), 229 (the check) and 230 (the marker); row 24, section 16's backup bullet and section 20 item 82 point to 228. ADR 003 gains an "Amended in MKC-60" line. The backlog's MKC-60 entry carries the amended issue's criteria and an "As built" line.
- **Checks, from `backend/`:** `uv run pytest tests/test_workflow_checks_60.py tests/test_restore_test_60.py -q -p no:cacheprovider`: `52 passed, 7 deselected in 9.61s`; with `-m docker` (Docker Desktop running): `7 passed, 52 deselected in 20.16s`; every `check_workflows` test file plus `tests/models/test_guards.py`, `tests/test_check_go_no_go.py`, `tests/test_vercel_production_only.py`: `358 passed in 15.09s`; `uv run mypy`: `Success: no issues found in 133 source files`; `uv run ruff check .`: `All checks passed!`; `uv run ruff format --check .`: `682 files already formatted`; ruff on the two new Python scripts passes. From the worktree root every `python scripts/check_*.py` exits 0; markdownlint on the four touched docs: `0 error(s)`.
- **Development agent's own tests (after the advisor's review; written after the code, so not test-first for the cases that were already green):** `backend/tests/test_restore_test_60_dev.py`: a malformed link (a space or a control character in the token, a bad host) never reaches the output and gives no traceback; a link without `/o/` is refused; the listing follows `nextStartWith` with `prefix=nightly/` on every page; the checker without an argument reads no stdin; a failed load (a docker stub playing psql's error) shows `psql ERROR` and `psql stopped in COPY messkonzept, line 3`, never the row; 12 `check_workflows` refusals the test agent's file does not reach (a secret in `run:`, in `with:` and in the workflow-level `env:`, a second cron, a second script step, `|| true`, `; true`, an `if:` on the script step, a last step without `always()` or without `rm`, `workflow_call`, an inline `on:`). Red run: `4 failed, 16 passed in 4.79s`: the three malformed links (tracebacks; the space and control-character ones quote the token in `http.client.InvalidURL`) and the secret in the workflow-level `env:` (passed: the environment rule read only job bodies).
- **Fixes for the red dev tests:** `fetch_latest_dump.main` catches any other exception and prints only its type (`reading the bucket failed: InvalidURL`); `check_workflows.restore_problems` refuses a secret outside the job bodies (the workflow's top-level `env:`), so the environment rule can't be passed by. The docstring now names both secret exceptions. Green: `72 passed, 7 deselected in 11.88s` (the three MKC-60 files); `-m docker`: `7 passed, 72 deselected in 17.68s`; the 13 `check_workflows` test files plus `test_guards.py`, `test_check_go_no_go.py`, `test_vercel_production_only.py`: `378 passed in 18.34s`; `-m docker` with `DATABASE_URL` unset (as in CI's `image` job): `7 passed, 17 deselected in 18.16s`; mypy, ruff and every `scripts/check_*.py` clean.
- **Docs after the review:** row 228 no longer claims ListObjects' default page size (it came from a search summary; the script asks `limit=1000`); row 229 names the top-level `env:` refusal; the runbook's inventory marks the read link, the environment `restore-test` and the secret as not created yet (06.12.2026).
- **Commits over 200 lines (for the PR body):** `1195e35` (the test agent's red tests, 909 insertions, 10 deletions) and `296b3f3c` (`test_restore_test_60_dev.py`'s red commit, 277 insertions, 1 deletion); any other the gate lists.
- **Gate, push, PR:** the docs-fresh pass (`67314fd`); the full gate `bash scripts/pre_pr.sh` on `67314fd`, exit 0: `=== 4303 passed, 5 skipped, 31 deselected, 7 warnings in 706.59s (0:11:46) ====`; commits over 200 lines `1195e35` (919 lines) and `296b3f3` (278 lines), disclosed in the PR body. The branch was pushed and the PR opened at 16:48 (GitHub `createdAt` 2026-12-06T15:48:01Z, head `67314fd`), assigned to `qamran`, `Closes #60`; #60 moved to `Testing`. This commit is the lane-file follow-up (a docs-only gate).

##### For the status doc (MKC-60)

- A monthly CI workflow, `restore-test`, restores the latest nightly dump into a throwaway Postgres and checks the row counts against `scripts/restore_minimums.txt` (`messkonzept` 19); a failed run is the alert (decision 228, amends 24). The log shows only the object name and the checked counts.
- `check_workflows.py` lets only `restore-test.yml` read the one secret `MKC_BACKUP_READ_URL`, in the environment `restore-test` (decision 229). Docker tests carry the `docker` marker and run in CI's `image` job (decision 230).
- **User task:** create the read-and-list link for `nightly/` (runbook "One-time setup: the read link"); until then every run fails, naming the secret.
- Decisions 228, 229 and 230 used. No sub-issues. LLM spend (MKC-60): EUR 0 (no model call).

##### Mutation pass (MKC-60, test agent, ruling G8)

Hand mutants on the build head `aaa52209`, one at a time: apply, run the three MKC-60 test files (default and `-m docker`), revert with the original bytes; no mutant was committed (`git status` clean after each run).

- **Tried 17, killed 15, survived 2** (before the gap tests). Two of the killed ones died only in the `docker` tests (CI's `image` job), not in the `backend` job or a local gate.
- Killed: M2 `max` -> `min` for the latest dump (dev pagination test; docker happy path); M4 pagination stops after the first page (dev `nextStartWith` test); M5 `count < minimum - 1` (below-minimum test); M7 a negative minimum accepted (malformed `negative`); M8 the link in the HTTP error text (failed-listing test); M9b the psql `ERROR` line printed as it is, M9c raw `CONTEXT` lines printed before the rewrite, M9d `restore_backup.sh`'s stderr teed to the log (dev failed-load test; docker broken-dump test); M10 no cleanup trap (download-removed tests, stub and docker); M11 any `secrets.X` as the env value (another-secret test); M12 any `environment:` name, `production` too (production-environment test); M13 the secret exemption for any file with `restore` in its name (read secret in another workflow); M14 no top-level `env:` refusal (dev `secret-in-workflow-env`).
- Killed in `docker` only: M3 a loose dump name pattern (`nightly/.*`: the junk `nightly/zz-junk.sql.gz` was taken); M6 a missing table counted as 0 rows (a missing table with minimum 0 passed).
- Survived: M1 (no `exit 1` after the missing-secret message in `restore_test.sh`): equivalent; `fetch_latest_dump.py` refuses the missing secret too, so the run still fails naming `MKC_BACKUP_READ_URL` and calls no `docker`. No gap test. M9 (raw `CONTEXT` lines printed after the `COPY` rewrite): the tests only had `COPY` contexts; a `CONTEXT` of another shape (it can quote a row) would have leaked. Gap test added.
- **Gap tests** (`backend/tests/test_restore_test_60_mutation.py`, green on the real code; each checked red on its mutant): the greatest dump name is downloaded and junk names are ignored and never printed (kills M3, also M2, without Docker); a missing table with minimum 0 fails `MISSING` (kills M6 without Docker); a psql `CONTEXT` line of another shape is hidden (kills M9).
- **Runs on the real code** from `backend/`: the four MKC-60 files: `75 passed, 7 deselected in 15.43s`; with `-m docker`: `7 passed, 75 deselected in 18.23s`; the gap file alone: `3 passed in 3.65s`; ruff check and format pass on it.
- **No bug found** in production code. No production file changed.

## MKC-497 history (wave 13; PR #504 merged 06.12.2026 10:49 as `211cbe2`)

The lane file's header while MKC-497 ran:

- **Tickets, in order:** `MKC-497` (#497, upgrade rule gaps from PR #496's review; wave 13, coordinator issue MKC-495 #495)
- **Branch and worktree:** `mkc-497-upgrade-rule-gaps` in `mkc-lanes/lane-g`, cut from `main` `b01c0d7`
- **Owns (ruling G4):** `scripts/check_containers.py` and its tests, the runbook bullet "When the scan fails on a package with a fix" (`docs/251120261645-runbook.md`), design section 18 (row 195's known limits, or rows from 213), the backlog's MKC-497 entry, this file
- **Decision numbers:** 213–215 (design section 18); unused ones are marked "not used"
- **Status doc:** never edited by a lane (decision 142); facts for the coordinator go in a section "For the status doc (MKC-497)" under MKC-497 (the development agent adds it)

### Coordinator rulings for MKC-497 (lane brief MKC-497, 06.12.2026)

Rules for all lanes (`AGENTS.md` wins on anything not said here):

1. Read `AGENTS.md`, this file, the ticket and the review comment it cites.
2. This file is the lane's only restart file. Its header names the current ticket. Update it in every commit; times from `date` just before the commit, numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc, another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency without asking the coordinator.
5. Commits: `MKC-<n>: <summary>`, short body, then `Refs: qamran/Messkonzept-Copilot#<n>` directly above the `Co-Authored-By:` and `Claude-Session:` lines. Check the owner is `qamran/`. Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install`. If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest <paths> -q -p no:cacheprovider`. Only the tests needed; the full suite runs in the gate.
8. Never run `bash scripts/pre_pr.sh` until the coordinator grants the gate slot (a docs-only gate needs no slot).
9. Board: each agent moves only its own ticket and sub-issues; everything assigned to `qamran`.
10. Questions go to the coordinator in the final report; never ask the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (this lane's block), the matching ADR if any, the runbook if the behaviour it describes changes, and the backlog's entry for the ticket.

Role order (decision 162): test agent (red tests), then the development agent (build, docs, "ready for gate"), no mutation pass (G5), then the development agent with the gate slot (docs-fresh pass, gate, PR).

Lane G rulings:

- **G1.** Item 1: refuse the listed false passes (`--no-act`, `--recon`, `-s`/`--simulate`/`--just-print`/`--dry-run`, `-o APT::Get::Simulate=true`, `apt-get install -y upgrade`); the rule passes only a real `apt-get upgrade`/`dist-upgrade`/`full-upgrade` run. Anything the check can't refuse cleanly goes in design row 195's known limits (or a new row from 213 that amends 195) with the reason.
- **G2.** Item 2: the check requires `runtime` to be the backend Dockerfile's last stage.
- **G3.** Item 3: the runbook bullet says what to do when the scan fails on a package with a fix (rebuild for a new base digest; the runtime stage's upgrade picks the fix up; a fix not yet in trixie-security waits; never lower `--fail-on`).
- **G4.** Grants: `scripts/check_containers.py` and its tests, `docs/251120261645-runbook.md` (that bullet), design section 18 (row 195's limits or rows from 213), the backlog's MKC-497 entry, this file.
- **G5.** No mutation pass (one check script, decision 162). After the build the development agent reports "ready for gate".
- **G6.** (The coordinator's answer to the test agent, 06.12.2026.) The reading is right: `dist-upgrade` and `full-upgrade` are real upgrade runs and must pass (G1); keep `test_dist_and_full_upgrade_pass`. The unpinned spellings (`-oAPT::Get::Simulate=true`, `--option ...`, `Simulate=1`/`yes`) are refused if the parser handles them cleanly; otherwise listed in the known limits with the reason. The red commit `767770a` (265 lines by the gate's count) is disclosed in the PR body.
- **G7.** (The coordinator, after PR review round 1 FAIL, comment 7454628236, 06.12.2026.) Fix red first: F1 `-o=<setting>` is read as `-o <setting>`; F2 the words are shell-unquoted before they are judged (quoted or escaped flags and `-o "KEY=VAL"` are judged like plain ones; a quoted value with spaces is no longer a limit); F3 long options match case-insensitively (also `--OPTION=` and the `-o` keys); F4 `$VAR` expansion and `; true` and other shell control forms beside `|| true` listed in row 213 (4); note 1 leading whitespace stripped when reading Dockerfile lines (an indented `FROM` counts); note 2 row 213 (4) says `-o` settings outside the listed keys are not judged; note 4 the coordinator's merge of `main` at `4fc9599` recorded. Row 213, the docstring, the backlog's "As built" line and "Known limits" in step. No mutation pass. No gate or push until the coordinator grants the slot; no new merge of `main`.

### MKC-497 state at the merge (review PASS; PR #504 merged 06.12.2026 10:49 as `211cbe2`)

- **Scope:** PR #496 review comment 7439369183, non-blocking notes 1, 3 and 5 (items 1–3 of the ticket).

#### Red tests (MKC-497, test agent)

- `backend/tests/test_check_containers_497.py`: 22 tests, `17 failed, 5 passed in 0.69s` on `b01c0d7`'s code.
- **Red commit:** `767770a` (the test file and this file; 253 insertions, 12 deletions, over 200 lines: disclose in the PR body).
- **Red (17):**
  - Item 1, simulated upgrades (6): `--no-act` and `--recon`, each after and before `upgrade`; `-o APT::Get::Simulate=true` before and after `upgrade`. Each fails with `'<form>' passed: []`.
  - Item 1, `upgrade` as a package name (3): `apt-get install -y upgrade`, `apt-get -y install upgrade`, `apt-get install upgrade -y`.
  - Item 1, `dist-upgrade`/`full-upgrade` pass (3): `apt-get dist-upgrade -y`, `apt-get -y dist-upgrade`, `apt-get full-upgrade -y` (refused today: no word `upgrade`). From G1's "passes only a real ... dist-upgrade/full-upgrade run"; a separate test so it can be struck alone.
  - Item 2 (3): a stage after `runtime` (`FROM runtime AS later`, `FROM runtime`, `FROM <the pinned base> AS later`, each with `USER 10001:10001`) gives `[]` today.
  - Item 3 (2): the runbook bullet "When the scan fails on a package with a fix" names `digest` and `trixie-security`.
- **Green guards (5):** `apt-get upgrade -y` and `apt-get -y upgrade` give `[]`; the head Dockerfile gives `[]`; a commented `# FROM runtime AS later` after the runtime stage gives `[]`; the runbook bullet keeps `--fail-on`.
- **Item 3 has no check script:** `scripts/check_runbook.py` is outside ruling G4's grants and has no pytest file, so the test reads the bullet straight from the runbook (from its bold lead to the next `- **` or heading).
- **Command:** from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g uv run pytest tests/test_check_containers_497.py -q -p no:cacheprovider`. `uv run ruff check` and `ruff format --check` on the file pass.
- **Existing tests:** `test_mutation_gaps_494.py::test_the_apt_run_in_a_stage_after_runtime_does_not_count` appends a stage after `runtime` and expects problems; item 2 keeps it green (it fails for one more reason). No existing test expects `[]` from a Dockerfile with a stage after `runtime`.

#### Built (MKC-497, development agent)

- **No sub-issues:** one check script and one runbook bullet; the three items are small and share `check_containers.py` and its tests (the PR body says so).
- **Item 1 (G1, G6):** `check_containers._is_upgrade` reads `apt-get`'s sub-command through the new `_apt_options`/`_apt_subcommand` (the first word that is not an option or the value of `-o`, `--option`, `-c`, `--config-file`, `-t`, `--target-release`, `--default-release`, `-a`, `--host-architecture`); it must be `upgrade`, `dist-upgrade` or `full-upgrade`, with `-y`. Refused: `--no-act`, `--recon`, `-d`, `--download-only`, `--print-uris` added to the simulate flags, and any `-o` setting (`-o X`, `-oX`, `--option X`, `--option=X`) of `APT::Get::Simulate` or `APT::Get::Download-Only`, case-insensitive, whatever its value. The development agent's own cases (G6's unpinned spellings, other `-o` options before the sub-command): `backend/tests/test_check_containers_497_dev.py`, red first: `13 failed, 6 passed in 0.25s`. Then `--assume-no`, `--no-download`, `--trivial-only` and the `-o` settings `APT::Get::Assume-No`, `Trivial-Only` and `Download` (any value) are refused too, as runs that can install nothing: red first, `6 failed, 19 passed in 0.21s`. After the advisor's review: a cluster of short flags beside a separate `-y` (`-y -qs`, `-qd`, `-sq`) passed; now any single-dash word of more than one letter other than an attached `-o` is refused (`_refused_flag`); flags are matched by the name before `=` (`--simulate=true`, `--dry-run=yes`, `-s=1`); `-h`, `--help`, `-v`, `--version` and the `-o` setting `APT::Get::Print-URIs` are refused; red first, `11 failed, 25 passed in 0.27s`.
- **Item 2 (G2):** `_stage_after_runtime` finds a `FROM` line after `FROM ... AS runtime` (comments stripped first, as before); `backend_problems` then gives `backend/Dockerfile: the runtime stage must be the last stage (the built image); a FROM follows 'AS runtime'`. No `target` is set in the build steps, so the last stage is the built image. The docstring names both MKC-497 rules.
- **Item 3 (G3):** the runbook bullet "When the scan fails on a package with a fix" (section "Image scan and security updates") keeps "never lower `--fail-on`" and lists the steps: read the package and fixed version; a fix in trixie-security: rerun the `image` job (the runtime stage's upgrade picks it up); a newer base digest with the fix: bump both stages' `@sha256:` digest in a ticket PR; neither: wait, the PR stays red. `python scripts/check_runbook.py` exits 0.
- **Review round 1 fix (G7):** `_is_upgrade` shell-unquotes the words first (`shlex.split`; an unbalanced quote fails), so `'-s'`, `"--simulate"`, `\-s` and `-o "APT::Get::Simulate=true"` are judged like plain words (F2); `_apt_options` reads `-o=X` as the setting `X` (F1) and lower-cases long options before matching (`--SIMULATE`, `--No-Act`, `--OPTION=`, F3); `_lines` strips leading whitespace, so an indented `FROM runtime AS later` fails (note 1). Red first on the old code: `18 failed, 41 passed in 0.52s` (two of the new refused cases, `"upgrade" -y "--no-act"` and `--OPTION APT::Get::Simulate=true`, were already refused for another reason: the sub-command was not `upgrade`).
- **Docs:** design section 18 rows 213 (item 1, amends 195 (2), with the known limits in (4)) and 214 (item 2, amends 195 (1)); 215 not used; row 195 points to both. The backlog's new `### MKC-497` entry before "Coverage check". The runbook bullet (item 3).
- **No test agent test changed.**
- **Checks, from `backend/`:** `uv run pytest tests/test_check_containers*.py tests/test_mutation_gaps_494.py -q -p no:cacheprovider`: `116 passed in 0.76s`; `tests/test_check_go_no_go.py tests/test_vercel_production_only.py` (read the backlog or runbook): `55 passed in 1.42s`; `uv run ruff check ../scripts/check_containers.py tests/test_check_containers_497_dev.py`: `All checks passed!`; `ruff format --check` on the two 497 test files: `2 files already formatted`. From the worktree root, `python scripts/check_containers.py` exits 0, and every `python scripts/check_*.py` exits 0.

#### Known limits (MKC-497, decision 213 (4))

- A `Simulate` (or kin) setting made in a `-c` config file, in `APT_CONFIG` or in `/etc/apt/apt.conf.d` is not read: the check reads only the `RUN` words.
- `-o` settings outside the listed keys are not judged (`-o Dir::Etc::sourcelist=/dev/null` passes).
- A flag from a variable (`apt-get upgrade -y $APT_FLAGS`) is not expanded: the check runs no shell.
- A quoted `-o` value with spaces is no longer a limit: the words are shell-unquoted (G7).
- Over-refusals: `--yes`/`--assume-yes` (only the word `-y` counts), harmless clusters (`-qq`) and attached values other than `-o` (`-tstable`, `-cfile`). `apt-get upgrade -y || true` and other shell control forms (`apt-get upgrade -y ; true`) still pass unseen (decision 195).
- `-o APT::Get::Simulate=false` is refused too (any value of the key): it refuses more, never passes falsely.

#### For the status doc (MKC-497)

- `check_containers.py`'s upgrade rule reads `apt-get`'s sub-command: only `upgrade`, `dist-upgrade` or `full-upgrade` with `-y` passes; simulate, download-only, stop, help and version flags, clusters of short flags and the matching `-o` settings fail; `apt-get install -y upgrade` fails (decision 213, known limits in (4)).
- The runtime stage must be the backend Dockerfile's last stage (decision 214).
- The runbook says what to do when the scan fails on a package with a fix (rerun, bump the base digest, or wait; never lower `--fail-on`).
- Decisions 213 and 214 used, 215 not used. No sub-issues; no mutation pass (G5). LLM spend (MKC-497): EUR 0 (no model call).

#### Pinned interfaces (MKC-497)

- `check_containers.backend_problems(root: Path) -> list[str]` (exists).
- Item 1: a refused upgrade gives a line containing `upgrade` (as in MKC-494); a valid form gives `[]`.
- Item 2: a stage after `runtime` gives a line containing both `runtime` and `last`; no existing message has `last`.
- Item 3: the bullet keeps `--fail-on` and names `digest` and `trixie-security`.
- **Not pinned (G1 lets the development agent refuse them or list them in row 195's limits):** `-oAPT::Get::Simulate=true` (attached), `--option APT::Get::Simulate=true`, `APT::Get::Simulate=1`/`yes`, other `-o` options before the sub-command (`-o Dpkg::Options::=--force-confold upgrade`).

## MKC-494 history (wave 13; PR #496 merged 05.12.2026 15:11 as `268e351`)

The lane file's header while MKC-494 ran:

- **Tickets, in order:** `MKC-494` (#494, image scan follow-ups from PR #493's review; wave 13, coordinator issue MKC-495 #495)
- **Branch and worktree:** `mkc-494-image-scan-followups` in `mkc-lanes/lane-g`, cut from `origin/main` `9019c1c`
- **Decision numbers:** 194–196 (design section 18), all three used

### MKC-494 state at the merge (review PASS on head `7073dae`)

- **Scope:** items 1–5 of PR #493's review notes (comments 7437797178 and 7437902923); coordinator rulings 1–10 in the lane brief.
- **No sub-issues** (ruling 9): one check per item, all small; the PR body says so.

#### Red tests (MKC-494)

- `backend/tests/test_check_containers_494.py` (item 2, ruling 3; item 3): 24 tests (15 red, 9 green). Red: the valid `apt-get -y upgrade`; the upgrade in its own later or earlier `RUN`; three `echo` forms; four simulated forms with the flag after `upgrade` (`--dry-run`, `-s`, `--simulate`, `--just-print`); no `AS runtime` marker; upgrade before `update`, after the install, after the `rm`; the docstring. Already green (9): the head Dockerfile (twice), its single-line form, upgrade only in the builder, no upgrade, and the four simulated forms with the flag before `upgrade` (the old literal is absent there); they guard against over-correction.
- `backend/tests/test_workflow_checks_494.py` (item 1, ruling 2): 13 tests (9 red, 4 green) on a baseline `ci.yml` with every `no-cache-filters` line removed. Red: the head's two backend build-push steps carry `no-cache-filters` naming `runtime` and keep `cache-from`; neither step has it (both jobs named); only one step has it (the other job named); `builder`, commented out, `runtimes`, empty; the text only in a neighbouring `run:` step. Already green (4): the head passes the check, both steps with the filter, `builder,runtime`, a step with no `cache-from`.
- **No red test for items 4 and 5** (ADR 002 sentence, the frontend image's finding): docs whose wording depends on the development agent's finding; checked by the docs-drift pass and the review.

#### Pinned interfaces (MKC-494)

- `check_containers.backend_problems(root: Path) -> list[str]` (exists): every failure of the MKC-492/494 rule gives a line containing `upgrade` (the missing-marker case may name `AS runtime` instead); a valid form gives `[]`. `check_containers.__doc__` names `MKC-492` and `upgrade`.
- `check_workflows.problems(root: Path) -> list[str]` (exists): a backend build-push step (`docker/build-push-action` with `context: backend`) with `cache-from` but no non-comment `no-cache-filters` naming `runtime` gives a line containing `no-cache-filters` and the job name in quotes (`'image'`, `'publish'`). The tests also use `check_workflows.job_text` and `check_workflows._steps` (exist).
- The tests encode ruling 2's primary choice; the fallback (scan the pushed image) changes them, with the reason in the PR body.

#### Built (MKC-494, development agent)

- **Item 1 (ruling 2, decision 194):** `no-cache-filters: runtime` on both backend `docker/build-push-action` steps in `.github/workflows/ci.yml` (the `image` job's multi-arch build and `publish`), `cache-from` kept. The input exists in the action's `action.yml` at the pinned `c3c9e26` ("Do not cache specified stages"), so ruling 2's primary choice holds; no fallback. `cd.yml` has no build-push step (it waits for `publish`'s image). `scripts/check_workflows.py` `build_cache_problems` checks every `ci.yml` job. The scanned `mkc-backend:smoke` is built by `compose_smoke.sh` (`up --build`) on a fresh runner with no cache settings in `compose.yaml`.
- **Items 2 and 3 (rulings 3 and 4, decision 195):** `scripts/check_containers.py`: `_runtime_stage`, `_join_continuations`, `_run_commands`, `_is_upgrade`, `_apt_run_ok`; the pg-client check reads the same stage; the docstring lists the rule. A `RUN` with a quote left open in an `&&` piece is not read as the apt `RUN` (the development agent's own cases: `backend/tests/test_check_containers_494_dev.py`, red first: `2 failed, 2 passed in 0.44s`).
- **Item 4 (ruling 5):** ADR 002's new section "Security updates in the backend image": the image is no longer a function of the Dockerfile and the base digests alone; what runs is fixed per commit by the SHA tag.
- **Item 5 (ruling 6, decision 196):** the frontend image (`frontend/Dockerfile`, `mkc-frontend`) is built only by `compose.yaml` (locally and in CI's Compose smoke test); it is never pushed (no build-push step, `publish` pushes only the backend), not in the Helm chart (`deploy/helm/mkc/templates` has no frontend), and production's frontend is Vercel's static build. Not scanned; why is in ADR 002 (also its line on the local stack) and the runbook's new section "Image scan and security updates". `npm audit` in `dependency-scan` covers its packages; its base images are not scanned.
- **Docs:** design section 18 rows 194–196 (all used); the backlog's new `### MKC-494` entry before "Coverage check"; ADR 002's `image` job line names the filter.
- **No test agent test changed.**
- **Checks, from `backend/`:** `uv run pytest tests/test_check_containers_494.py tests/test_workflow_checks_494.py -q`: `37 passed in 0.57s`; with the older workflow-check files (`test_workflow_checks_391_gaps.py`, `_439_dev.py`, `_439_gaps.py`, `_wave10_gaps.py`, `_wave10_gaps_dev.py`), `test_gitleaks_range.py`, `test_gitleaks_range_mutants.py`, `test_vercel_cli_retry.py` and `test_vercel_cli_retry_mutants.py`: `230 passed in 10.30s`; with the dev cases: `41 passed in 0.62s`; the doc-reading tests (`test_check_handoff.py`, `test_pr_docs_report.py`, `test_late_stamps_wiring.py` and 12 more): `217 passed in 85.49s (0:01:25)`; `uv run ruff check .`: `All checks passed!`; `uv run ruff format --check .`: `659 files already formatted` (660 after the dev cases); `uv run mypy`: `Success: no issues found in 133 source files`. Every `python scripts/check_*.py` from the repo root exits 0.

#### For the status doc (MKC-494)

- The published backend image is built without a cached apt layer: both backend build-push steps set `no-cache-filters: runtime` (decision 194), held by `check_workflows.py`. ADR 002 names the trade-off (the image depends on the build day; the SHA tag fixes what runs).
- `check_containers.py`'s MKC-492 rule reads the runtime stage's apt `RUN` (update, upgrade, install, lists removed, in order); the review's false passes now fail and `apt-get -y upgrade` passes (decision 195).
- The frontend image is not scanned: built only by Compose, never pushed or deployed (decision 196; ADR 002, runbook).
- Decisions 194–196 used. LLM spend (MKC-494): EUR 0 (no model call).

#### Known limits (MKC-494, for the mutation pass and the review)

- `check_containers.py`: `apt-get upgrade -y || true` passes (the `||` is not read); combined short flags (`apt-get -ys upgrade`) are refused (no `-y` word); `--yes` is refused (only `-y` counts); an apostrophe in any `&&` piece of the apt `RUN` makes that `RUN` unreadable (the quote rule).
- `check_workflows.py`: only the literal `context: backend` (quoted or not) marks a backend step; `context: ./backend` would not be checked. `no-cache-filters` given as a YAML list on several lines is not read (only the first line's value).
- The tests prove the YAML text, not that BuildKit honours the filter: the first evidence is the PR's `image` job log (the runtime stage's `apt-get` step must not read `CACHED` on either platform; `uv sync` may). The cost: the arm64 apt step runs under QEMU on every run.

#### Mutation pass (MKC-494)

Test agent, decision 162 and ruling 8. Each mutant applied to `scripts/check_containers.py` or `scripts/check_workflows.py`, run against `tests/test_check_containers_494.py`, `tests/test_workflow_checks_494.py`, `tests/test_check_containers_494_dev.py` (and, after it was written, `tests/test_mutation_gaps_494.py`), then reverted with `git checkout -- <file>`; none committed. The accepted known limits (`|| true`, `-ys`/`--yes`, `./backend` context, a multi-line YAML list) are not counted.

**Tried 20, killed 19 (12 by the red and dev tests, 7 by the new gap tests), survived 1 (equivalent).**

| Mutant | Result |
|---|---|
| C1 `RUNTIME_FROM` matches any `AS <name>` stage | killed: `test_head_dockerfile_passes` and 4 more |
| C2 the runtime stage read to the end of the file, not to the next `FROM` | killed by gap `test_the_apt_run_in_a_stage_after_runtime_does_not_count` |
| C3 the upgrade needs no `-y` | killed by gap `test_the_apt_run_needs_every_step[upgrade-without-y]` |
| C4 simulate flags ignored | killed: 8 `test_simulated_upgrade_fails` cases |
| C5 `--just-print` dropped from `SIMULATE_FLAGS` | killed: 2 `--just-print` cases |
| C6 `apt-get` as the first word not required | killed: `test_echo_of_the_upgrade_fails[echo apt-get upgrade -y]` |
| C7 the open-quote guard removed | killed: 2 `test_an_upgrade_inside_quotes_across_and_and_fails` cases (dev file) |
| C8 order ignored (each step anywhere in the RUN) | killed: 3 `test_wrong_order_or_missing_upgrade_fails` cases |
| C9 `rm -rf /var/lib/apt/lists/*` not required | killed by gap `test_the_apt_run_needs_every_step[no-rm]` |
| C10 backslash continuations not joined | killed: `test_head_dockerfile_passes` and 3 more |
| C11 the `apt-get update` step always true | killed by gap `test_the_apt_run_needs_every_step[no-update]` |
| C12 the install need not name `postgresql-client-17` | killed by gap `test_the_apt_run_needs_every_step[other-package]` |
| C13 every runtime RUN must be the apt RUN (`any` to `all`) | killed: `test_head_dockerfile_passes` and 4 more |
| W1 the `context: backend` condition dropped | killed by gap `test_a_cached_build_of_another_context_is_not_refused` |
| W2 the `cache-from` condition dropped | killed: `test_a_step_without_cache_from_needs_no_filter` |
| W3 `runtime` as a substring of the list | killed: `test_a_filter_that_does_not_name_runtime_fails[not-the-stage-name]` |
| W4 comments not stripped before the steps are read | survived, equivalent: `NO_CACHE_FILTERS` is anchored at `^\s*no-cache-filters:`, so a commented-out line never matches; a trailing comment (`# ...`) only makes an entry differ from `runtime`, which refuses more, never passes falsely |
| W5 the filter searched in the whole job, not the build step | killed by gap `test_a_filter_in_another_step_of_the_job_does_not_count` |
| W6 `build_cache_problems` not called from `problems` | killed: 9 tests |
| W7 only the first job checked | killed: 9 tests |

Gap tests: `backend/tests/test_mutation_gaps_494.py`, 7 tests, each red on its mutant and green on the head. Run on the head: `48 passed` across the four 494 files.

## MKC-492 history (wave 13; PR #493 merged 05.12.2026 13:23 as `918fa92`)

The lane file's header while MKC-492 ran:

- **Tickets, in order:** `MKC-492` (#492, the backend image takes Debian's security updates; built by the coordinator as this lane's development agent, no lanes running)
- **Branch and worktree:** `mkc-492-image-security-updates` in `mkc-lanes/lane-g`, cut from `main` `feab982`
- **Decision numbers:** none (a fix that keeps the scan's existing rule)

### State at the last push (MKC-492; `In progress` after review round 1 FAIL, then fixed and merged)

- **Why:** PR #491's `image` job (run 47500343816, 05.12.2026) failed `grype mkc-backend:smoke --only-fixed --fail-on high`: libssl3t64, openssl and openssl-provider-legacy 3.5.9-1~deb13u1 carry High CVEs (CVE-2026-124709, -107494, -95692, -107496, -121482, -84786, -95691, -88823 and -107493: nine) fixed in 3.5.10-1~deb13u1. The newest `python:3.12-slim-trixie` digest (`sha256:5b5fe805…`) still ships 3.5.9 (`dpkg -l libssl3t64` in it), while `apt-cache policy` there offers 3.5.10 from trixie-security; so a digest bump would not fix it.
- **Red (`436889e`):** `scripts/check_containers.py` refuses a backend runtime stage without `apt-get upgrade -y`; on the old Dockerfile: `backend/Dockerfile: the runtime stage must run 'apt-get upgrade -y' (Debian's security updates) before the image is scanned`, exit 1.
- **Green:** the runtime stage runs `apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends postgresql-client-17` in one layer; `python scripts/check_containers.py` exit 0; a local `docker build backend` exit 0, and in the image `dpkg -l` shows `libssl3t64:amd64 3.5.10-1~deb13u1` and `openssl 3.5.10-1~deb13u1`.
- **No mutation pass:** a Dockerfile line and one check script (decision 162).
- **No sub-issues:** one change and its check.

#### For the status doc (MKC-492)

- The backend image's runtime stage takes Debian's security updates (`apt-get upgrade -y`), so a pinned base image that lags a fix no longer fails the `image` job's scan; `check_containers.py` keeps the line. Found by PR #491's `image` job (OpenSSL 3.5.9, High CVEs fixed in 3.5.10).
- LLM spend (MKC-492): EUR 0 (no model call).

### Next steps at the time (MKC-492)

- MKC-492: after this fix, the docs-only gate, the PR body update, `#492` back to `Testing` and the review's re-check of F1; after the merge the coordinator reruns PR #491's `image` job.

## MKC-448 history (wave 12; PR #449 merged 04.12.2026 as `94c6898`)

The lane file's header while MKC-448 ran:

- **Tickets, in order:** `MKC-448` (#448, the heartbeat test's timer race and the other `threading.Timer` races in `backend/tests/worker/`; tests only)
- **Branch and worktree:** `mkc-448-heartbeat-timer-race` in `mkc-lanes/lane-g`, cut from `main` `8410f41`; lane DB `mkc_lane_g`; wave 12 coordinator issue MKC-442
- **Owns (the coordinator's grants):** `backend/tests/worker/test_heartbeat.py`, the timer races in the other `backend/tests/worker/` tests, the new `backend/tests/worker/test_timer_races.py`; design section 18 row 168, the backlog's MKC-448 entry, this file
- **Decision numbers:** 168 (not used: tests only)
- **Status doc:** never edited by a lane (decision 142); facts for the coordinator go in "For the status doc" below

### Coordinator rulings for MKC-448 (04.12.2026)

1. **Decision block 168 only** (mark it "not used" in design section 18 if no decision is needed).
2. **Tests only:** `backend/tests/worker/test_heartbeat.py` (the `_run_briefly` and `age_it` timers), and any other timer race in `backend/tests/worker/` (`test_worker.py`'s SIGTERM timer and watchdog, `test_outage.py:147`'s shutdown timer): fix each that can race, or name in the lane file and PR body why it cannot (e.g. a watchdog that only ends a hung test). Follow MKC-439's pattern (`Outage.restore_on_wait`: drive the step from the worker's own call, not wall-clock time). No change in `mkc/worker/` unless a test shows a real bug; then stop and tell the coordinator first.
3. **One agent for the whole ticket** (no production code): test agent and development agent at once. Red first: a test that reproduces the race (slow the worker's first poll or the heartbeat write so the old timer form fails, as `test_tracing_outage_race.py` does), committed before the fix, red on the old test and green after.
4. **Decision 162:** no mutation pass (tests only).
5. No sub-issues needed; the PR body says so. Lane file, backlog entry for MKC-448, docs-fresh pass, `bash scripts/pre_pr.sh` once, body check, push, PR, #448 to `Testing`. Never `HANDOFF.md` or the status doc.

### State at the push (MKC-448; PR #449 then merged 04.12.2026 12:53 as `94c6898`)

- `MKC-448` (`#448`, `Testing`): the PR is open. The three timer races are fixed in the tests (below); `mkc/worker/` unchanged (no test showed a bug); no sub-issues (ruling 5); no mutation pass (ruling 4); decision 168 not used. The full gate passed at `a9079a7` (`=== 3749 passed, 5 skipped, 24 deselected, 6 warnings in 647.12s (0:10:47) ====`; `pre-PR gate: all steps passed`); `pr_docs_report.py --body` and `--pr` exit 0.

### Red tests for MKC-448 (04.12.2026)

`backend/tests/worker/test_timer_races.py` slows one worker step by 1.0 s (longer than the old 0.2 s and 0.5 s timers) and runs the real test:

- `test_the_heartbeat_survives_a_slow_first_write`: a slow first `Executor._touch`; the old `threading.Timer(0.2, age_it)` ages a file not yet written (`FileNotFoundError` in the timer thread), so `assert aged.is_set()` fails, the line from MKC-402's gate at `2bb8d5c`.
- `test_sigterm_survives_a_slow_start`: a slow `mkc.worker.main.build_executor`; the old `threading.Timer(0.2, signal.raise_signal, ...)` raises SIGTERM before `run()` installs its handler. A recording handler stands in for pytest's default (which would end the test process); the watchdog then ends `run()` after 10 s.
- `test_the_shutdown_reaches_the_wait_after_a_slow_start`: a slow `Executor.__enter__`; the old `threading.Timer(0.5, worker.graceful_shutdown)` stops the worker before its first `run_once`, which returns at once, so the old test passed without reaching `_wait_for_database`. A slowdown cannot make the old test fail; the race shows as a pass that tests nothing, so the race test spies on `_wait_for_database` and asserts the wait was reached.
- Red run on the old tests, from `backend/`: `uv run pytest tests/worker/test_timer_races.py -q -p no:cacheprovider`: `>       assert aged.is_set()`; `AssertionError: run() did not stop on SIGTERM; the watchdog ended it`; `AssertionError: the worker stopped before it waited for the database`; `3 failed, 1 warning in 16.51s`.

### Timers in `backend/tests/worker/` (MKC-448, ruling 2)

Fixed (each driven by the worker's own call, as `Outage.restore_on_wait` is):

- `test_heartbeat.py::test_worker_refreshes_heartbeat_on_every_poll`: the `age_it` timer (0.2 s) and the 0.6 s stopper. Now `Executor._touch` is wrapped: the file is aged after the heartbeat thread's first write, and the worker stops after its next write. Not the main loop's `wait`: these tests point at a closed port, so on Windows the main thread can spend about 4 s in refused connects before its first wait; the heartbeat thread is the poll that writes the file.
- `test_worker.py::test_run_stops_on_sigterm`: the 0.2 s SIGTERM timer. Now the first `Executor.run_once` raises SIGTERM, after `run()` installed its handler (it asserts the handler is no longer the old one).
- `test_outage.py::test_shutdown_ends_the_wait_for_an_unreachable_database`: the 0.5 s `graceful_shutdown` timer. Now the worker's first `wait` calls `graceful_shutdown`; the test asserts one wait (`waited == [0.2]`), and its time bound starts inside the `with` block, so it covers `run_once` only.

Left, each because it can not race:

- `test_heartbeat.py::_run_briefly`'s stopper (used by `test_worker_writes_heartbeat_on_start`, 0.2 s, and `test_no_heartbeat_file_when_not_configured`, 0.15 s): `run()` always enters the executor, whose heartbeat thread writes once before `__exit__` can end it, so the file exists (or, unconfigured, nothing is written) however early or late the stop comes.
- The 10 s watchdogs (`test_worker.py::test_run_stops_on_sigterm`, and the new one in the heartbeat refresh test): each only ends a hung test and makes it fail with a message; the worker stops in about 4 s at most on Windows (two refused 2 s connects).
- `test_worker.py::test_worker_runs_the_executor`'s `stop_when_done` thread: not a timer; it polls the run's state and stops on `done`, bounded by 10 s.
- `test_worker.py::test_worker_process_exits_cleanly_on_sigterm`: sends SIGTERM only after the worker's "worker started" line, which comes after the handler install (skipped on Windows).

Green, from `backend/`: `uv run pytest tests/worker/test_timer_races.py -q -p no:cacheprovider`: `3 passed in 15.08s`; with `DATABASE_URL` on `mkc_lane_g`, `uv run pytest tests/worker -q -p no:cacheprovider`: `47 passed, 1 skipped in 56.78s`.

### For the status doc (MKC-448)

- MKC-448 changes tests only (`backend/tests/worker/`): the heartbeat refresh test, the SIGTERM test and the shutdown-during-an-outage test are driven by the worker's own calls (`_touch`, `run_once`, `wait`), not by timers; `test_timer_races.py` runs each under a slowed worker step (red on the timer forms, green after); the timers left can not race (reasons above). `mkc/worker/` unchanged; decision 168 not used; no sub-issues; no mutation pass (decision 162).
- No live calls; no spend.

### Follow-ups (MKC-448)

- Wall-clock sleeps (not timers, outside this ticket's criterion) that wait for a worker thread: `test_executor_errors.py:68` (`time.sleep(0.3)`, then `flaky.touches >= 3`: a slow heartbeat thread could write fewer than three times), `test_executor.py:105` (a slow model-call hook, `time.sleep(1.5)`, then the heartbeat's age and the lease are read), `test_executor.py:192` (`time.sleep(1.2)` in `hanging_renewal`, the stand-in for `renew_lease`: a database that hangs) and `test_executor.py:196` (a slow model-call hook, `time.sleep(1.0)`, then the heartbeat's age is read). Not seen failing; the coordinator keeps them as an open note in `HANDOFF.md` (no ticket).

### Next steps at the time (MKC-448)

1. MKC-448: the review agent's (Fable) verdict on the PR.

## MKC-402 history (wave 12; PR #447 merged 04.12.2026 12:08 as `8410f41`)

### Coordinator rulings for MKC-402 (04.12.2026)

1. **Decision block 167 only** (mark it "not used" in design section 18 if the ticket needs no decision).
2. **Tests only:** the ticket adds tests for `scripts/pre_pr.sh`'s docs-only gate (`tree_changes`, the change list, the git-failure path) in `backend/tests/test_pre_pr.py` or a new `backend/tests/test_pre_pr_402.py`. No change to `scripts/pre_pr.sh` unless a test shows a real bug; then stop and tell the coordinator first.
3. **One agent for the whole ticket:** since there is no production code, the lane's agent is test agent and development agent at once. "Red first" here means: each new test must fail on a hand mutant of the behaviour it pins (N10: drop `--no-renames` from `tree_changes` and from the `git diff` change list; N11: the deleted case must be a real deletion, so a mutant that ignores deletions fails it; N12: make a failing git call read as "no code changed", e.g. `|| return 1` → `|| return 0`). Run each mutant against the new tests, record each mutant, the failing test and the output line in the lane file and the PR body, revert each with `git checkout -- scripts/pre_pr.sh`, never commit one.
4. **Decision 162:** no separate mutation pass (the mutants above are the ticket's own evidence).
5. No sub-issues needed for a three-test ticket; if none are made, the PR body says so.
6. Then: lane file, backlog entry for MKC-402 (if missing), docs-fresh pass, `bash scripts/pre_pr.sh` once, body check, push, PR, #402 to `Testing`. Never `HANDOFF.md` or the status doc.

### State at the merge (MKC-402)

- `MKC-402` (`#402`, `Done`): PR #447 merged 04.12.2026 12:08 as `8410f41`. The tests are built in `backend/tests/test_pre_pr.py`; every mutant below is killed; no sub-issues (ruling 5); `scripts/pre_pr.sh` unchanged (no test showed a bug). The full gate passed at `d9f8cdc` (`pre-PR gate: all steps passed`; `3746 passed, 5 skipped, 24 deselected, 6 warnings in 644.66s (0:10:44)`); `pr_docs_report.py --body` and `--pr 447` exit 0.

### Tests for MKC-402 (04.12.2026)

New tests, in the section "MKC-402: PR #400 round 3 review notes N10 to N12":

- **N10:** `test_an_uncommitted_rename_of_code_to_markdown_runs_the_full_gate`: a staged `git mv scripts/tool.py scripts/tool.md`, no commit, after a green gate; the full gate must run. Outside `backend/` (a `.md` there is code anyway), staged (a plain `mv` shows a deletion and an untracked file); the test repo sets `diff.renames true`, so the test does not depend on the machine's git config.
- **N11:** `test_an_uncommitted_deletion_of_code_runs_the_full_gate[unstaged|staged]` (the head holds `backend/b.py`, the tree lacks it; the only commit since the marker is docs; the marker keeps its head) and `test_a_committed_deletion_of_code_runs_the_full_gate` (a commit deletes `backend/b.py`, the tree is clean). `backend/a.py` stays, because the gate's backend steps `cd backend`. The old `deleted` case of `test_a_committed_code_change_hidden_in_the_tree_runs_the_full_gate` is removed: it restored the file, so it ended in the same state as `restored`, and a deletion-ignoring mutant could not fail it (its commit already lists `backend/a.py`).
- **N12:** a `git` stub (`GIT_STUB`, written only by these tests: a call matching `GIT_FAIL` exits 1 with no output, every other call runs the real git from `REAL_GIT`). `test_a_failing_git_call_never_reads_as_docs_only[change list|tree diff|untracked list]`: after a green gate and a docs commit, each failing call gives the full gate. `test_a_failing_git_call_keeps_no_marker[diff --name-only --no-renames HEAD|ls-files --others]`: a full gate whose tree check fails writes no `green.json` (round 2 N9, `dirty_code`).
- Unmutated head, from `backend/`: `uv run pytest tests/test_pre_pr.py -q`: `44 passed in 116.30s (0:01:56)`.

### Mutants (MKC-402, ruling 3; each reverted with `git checkout -- scripts/pre_pr.sh`, none committed)

Each run, from `backend/`: `uv run pytest tests/test_pre_pr.py -q -k <rename|deletion|failing_git>`. 10 tried, 10 killed, 0 survived.

- **M1 (N10), `tree_changes` drops `--no-renames`:** `FAILED tests/test_pre_pr.py::test_an_uncommitted_rename_of_code_to_markdown_runs_the_full_gate`; `2 failed, 2 passed, 40 deselected in 14.07s`.
- **M2 (N10), the change list (`"$head" HEAD`) drops `--no-renames`:** `FAILED tests/test_pre_pr.py::test_a_rename_of_code_outside_backend_runs_the_full_gate` (MKC-396's test); `1 failed, 3 passed, 40 deselected in 13.35s`.
- **M3 (N10), both drop `--no-renames`:** `FAILED tests/test_pre_pr.py::test_a_rename_of_code_outside_backend_runs_the_full_gate` and `FAILED tests/test_pre_pr.py::test_an_uncommitted_rename_of_code_to_markdown_runs_the_full_gate`; `3 failed, 1 passed, 40 deselected in 12.92s`.
- **M4 (N11), the `tree_changes` diff with `--diff-filter=d`:** `FAILED tests/test_pre_pr.py::test_an_uncommitted_deletion_of_code_runs_the_full_gate[unstaged]` and `[staged]`; `2 failed, 1 passed, 41 deselected in 11.17s`.
- **M5 (N11), the change list with `--diff-filter=d`:** `FAILED tests/test_pre_pr.py::test_a_committed_deletion_of_code_runs_the_full_gate`; `1 failed, 2 passed, 41 deselected in 11.26s`.
- **M6 (N12), the `tree_changes` diff's `|| return 1` made `|| return 0`:** `FAILED tests/test_pre_pr.py::test_a_failing_git_call_never_reads_as_docs_only[tree diff]` and `FAILED tests/test_pre_pr.py::test_a_failing_git_call_keeps_no_marker[diff --name-only --no-renames HEAD]`; `2 failed, 3 passed, 39 deselected in 16.51s`.
- **M7 (N12), the `tree_changes` `ls-files` line's `|| return 1` made `|| return 0`:** `FAILED tests/test_pre_pr.py::test_a_failing_git_call_never_reads_as_docs_only[untracked list]` and `FAILED tests/test_pre_pr.py::test_a_failing_git_call_keeps_no_marker[ls-files --others]`; `2 failed, 3 passed, 39 deselected in 15.92s`.
- **M8 (N12), `docs_only_since` drops the `|| return 1` after the change list:** `FAILED tests/test_pre_pr.py::test_a_failing_git_call_never_reads_as_docs_only[change list]`; `1 failed, 4 passed, 39 deselected in 16.01s`.
- **M9 (N12), `docs_only_since` drops the `|| return 1` after `tree_changes`:** `FAILED tests/test_pre_pr.py::test_a_failing_git_call_never_reads_as_docs_only[tree diff]` and `[untracked list]`; `2 failed, 3 passed, 39 deselected in 15.53s`.
- **M10 (N12), `dirty_code`'s `|| return 0` made `|| return 1`:** `FAILED tests/test_pre_pr.py::test_a_failing_git_call_keeps_no_marker[diff --name-only --no-renames HEAD]` and `[ls-files --others]`; `2 failed, 3 passed, 39 deselected in 17.72s`.

Notes:

- `-k rename` also selects the `keep_no_marker` case whose id holds `--no-renames`; under M1 and M3 it fails only because its `GIT_FAIL` pattern no longer matches the mutated call. The kill that counts for M1 is the N10 test.
- Equivalent mutants, not run: `|| return 1` made `|| return 0` after the change list or `tree_changes` in `docs_only_since` (the gate reads `GREEN_HEAD` from stdout and both return before the `echo`, so the gate runs in full either way; M8 and M9 delete the `|| return 1` instead); deleting the `ls-files` line's `|| return 1` (it is the function's last command, so its status is returned anyway).

### For the status doc (MKC-402)

- MKC-402 adds tests only (`backend/tests/test_pre_pr.py`: N10 an uncommitted rename, N11 real deletions, N12 a failing git call through a `git` stub); `scripts/pre_pr.sh` unchanged; decision 167 not used; no sub-issues; 10 hand mutants tried, 10 killed (ruling 3; no separate mutation pass, decision 162).
- No live calls; no spend.

### Follow-ups (MKC-402)

- MKC-448 (`#448`, opened by the coordinator): `backend/tests/worker/test_heartbeat.py::test_worker_refreshes_heartbeat_on_every_poll` failed once in the gate at `2bb8d5c` (`assert aged.is_set()`: its `threading.Timer(0.2, ...)` had not fired within the worker's 0.6 s run); the file passed three times alone (`8 passed`). The same timer race as the outage tests MKC-439 fixed: drive the ageing from the worker's poll, not a timer. Not this ticket's file.

## MKC-439 history (wave 12; PR #446 merged 04.12.2026 10:46 as `28a2ca5`)

### Coordinator rulings for MKC-439 (04.12.2026)

1. **Decision block 164–166.** Mark unused numbers "not used" in design section 18.
2. **Grants (files you may change):**
   - item 1: `scripts/check_workflows.py` and its tests (`backend/tests/test_workflow_checks*.py`, new files welcome);
   - item 2: `backend/tests/worker/test_tracing.py` (and `tests/worker/test_outage.py` only if the event needs a hook there). Test-only: no production change unless the flake turns out to be a real bug in `mkc/worker/`; then stop and tell the coordinator first.
   - item 3: `deploy/vm/values-production.yaml` (empty `MKC_CORS_ORIGIN_REGEX`, or remove the key, your choice, keep a comment pointing to the new decision), the regex's comments in `.env.example` and `backend/src/mkc/config.py` (comments only; the setting stays a general mechanism, decision 163 (3)), `scripts/check_helm.py` and its tests if you pin the production value there; the runbook's "Deploy and rollback"/CORS lines that describe the preview pattern in production. The exact production origin is already set in `MKC_CORS_ORIGINS` and `MKC_CLERK_AUTHORIZED_PARTIES`; keep it. **The VM copy (`/etc/mkc/values.yaml`) is the coordinator's step after the merge**; write the runbook step, do not ssh.
   - item 4: ADR 002 (line 33 and the "Clerk instance" section): point to decision 163, past tense for previews.
   - item 5: `handoff/lane-b-next.md` (remove the 0x08 bytes). **Trap:** `scripts/pr_docs_report.py` treats every changed `handoff/lane-*.md` as a restart file: it must be updated after the branch's last code change, name `MKC-439`, and its `**Last updated:**` stamp must not be older than its last commit. So do item 5 in the branch's **last commit** (with your `lane-g.md` update), add one line to `lane-b-next.md` saying the bytes were removed in MKC-439, and bump its stamp from `date`.
   - item 6: a shared helper (e.g. `backend/tests/helpers/cli.py` or a fixture in `backend/tests/conftest.py`) that strips ANSI codes from CLI output, used by `backend/tests/eval/test_e4_cli.py` and `test_e7_cli.py` (lanes A and D files, granted for this change only) and any other test with the inline `re.sub`.
   - decisions: section 18 rows 164–166 (one should amend decision 45 and decision 163 (3): the look-alike-host risk closes once production's pattern is empty), ADR 002 and, if it names the pattern, ADR 004/005 not needed; the backlog's MKC-439 entry (add one if missing); `handoff/lane-g.md`.
3. **Red-first:** items 1, 2 and 6 get tests that fail before the fix (for 2: show the race, e.g. a test that pins the restore is driven by an event the worker's retry triggers, not a timer; or assert the old timer form is gone). Item 3 gets a check (Helm/values or a test reading `values-production.yaml`) that fails while the pattern is set.
4. **Decision 162:** no production logic changes (a check script, tests, config comments and values), so **no mutation pass**. The development agent gates and pushes after the build.
5. Do not touch `HANDOFF.md` or the status doc. No live calls.

Coordinator answers to the test agent's questions (04.12.2026, after red head `53ec920`):

6. `test_outage.py::test_database_unavailable_sets_waiting_and_resumes` has the same 1-second timer race: fix it in this ticket the same way (restore on the worker's wait after the cut, no timer). `tests/worker/test_outage.py` is granted for that.
7. `git init ... /tmp/rangetest > /dev/null` wrongly refused: fix it if it is a small change to the same rule and add a test; `set -o pipefail` before a piped install: your call (refusing the pipe either way is fine); say in the PR what you chose.
8. The new `check_helm.py` rule for the production pattern is accepted.
9. Items 4 and 5 have no red test; item 5 in the branch's last commit as ruled.

### State at the merge (MKC-439)

- `MKC-439` (`#439`, `Done`): PR #446 merged 04.12.2026 10:46 as `28a2ca5`. At the PR: opened 04.12.2026 10:19. Review round 1 (Fable, 04.12.2026 10:37): FAIL, one docs finding (F1: ADR 002's decision 45 paragraph read previews in the present tense), fixed with non-blocking note 1 (decision 165 (2) names the `GITLEAKS_GIT` limit); the review agent's round 2 gave PASS and merged. The test agent's red tests for items 1, 2, 3 and 6 are committed (below). The development agent's sub-issues, each assigned to `qamran`, on project 1, linked to `#439`, closed and `Done` after the merge: `MKC-439.1` (`#443`, item 1, workflow checks), `MKC-439.2` (`#444`, items 2 and 6, tests only), `MKC-439.3` (`#445`, items 3, 4 and 5, production CORS regex and docs). Items 1 to 6 are built; item 5 is in `8b39983`, after the branch's last code change. No test agent test was changed. The gate passed at `f8da2bd` (`pre-PR gate: all steps passed`; `3738 passed, 5 skipped, 24 deselected, 6 warnings`); the PR body carries its output.

### Red tests for MKC-439 (test agent, 04.12.2026)

Red run, from `backend/` with `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_g`:
`uv run pytest tests/test_workflow_checks_439_gaps.py tests/worker/test_tracing_outage_race.py tests/test_production_cors_regex.py tests/test_cli_output_helper.py -q`: `22 failed, 9 passed, 7 errors in 6.42s`. Per file:

- **Item 1, `backend/tests/test_workflow_checks_439_gaps.py`:** `13 failed, 7 passed in 0.75s`. Each case expects its own token, from the PR #424 review notes 1 to 3 and the known limits in "Mutation follow-up fixes" (MKC-391 history):
  - Piped install (note 1): `... vercel@65.14.0 | cat; then`, `2>&1 | tee /tmp/npm.log; then`, `|& cat; then` must give a Vercel CLI line containing `pipe` (the step runs `bash -e` without `pipefail`, so the `if` reads the pipe's last command). Red: no rule today.
  - Literal `gitleaks git` with one space (note 2): the scan step with `gitleaks  git` (two spaces), `gitleaks<TAB>git`, `gitleaks --no-banner git`, each with `--log-opts HEAD --log-opts --all`, and the range self-test with `gitleaks  git`, must give the line containing `--log-opts` and `repeated`. Red: today only "needs exactly one gitleaks scan step" (or nothing) reports them.
  - `git init` targets (note 3 and the limits): `git init -q -b main /tmp/gitleaks` in a copy of `ci.yml` (the binary, not a repo), and in the `_range_self_test_problems` fixture `git init -q . > /tmp/log`, `. 2> /tmp/log`, `. --template /tmp/t`, `--separate-git-dir /tmp/x` (no target), `. --separate-git-dir /tmp/x` must give a line containing `git init`. Red: the rule reads the command's last word.
  - Guards (green): the repository passes; the unpiped step has no `pipe` line; one `--log-opts` after `--no-banner git` is not `repeated`; `git init -q . >/tmp/log` is already named (its last word is `>/tmp/log`); `/tmp/rangetest`, `--template /tmp/t /tmp/rangetest` and `/tmp/other-throwaway` are accepted. The three older workflow-check files stay green: `62 passed in 1.11s`.
- **Item 2, `backend/tests/worker/test_tracing_outage_race.py`:** `2 failed in 4.02s`.
  - Root cause, from the CI log of run 47234111270 (job `backend`): `assert [] == [('database_unavailable', False)]` with the log line "run 1: database error OperationalError (the database is reachable)". The 1-second `threading.Timer` restored the database before the worker's first `_database_up()` probe, so `_database_error` took the "reachable" branch and wrote no outage row. Not a worker bug: a slow probe after a real outage is still an outage the worker would wait out.
  - `test_the_outage_row_survives_a_slow_first_probe`: monkeypatches `Executor._database_up` to sleep 1.5 s before the real probe, then calls `test_tracing.test_an_outage_the_worker_waits_out_leaves_a_row(engine, database_env)`. Red with CI's exact failure and log line (reproduced locally). Checked in a scratch edit (reverted, not committed): with the restore done in the worker's first `wait` after the cut, this test and `test_tracing.py` pass (`6 passed in 14.23s`).
  - `test_the_outage_test_has_no_timer`: the source of that test function holds no `Timer(`. Red: `threading.Timer(1.0, back).start()`.
- **Item 3, `backend/tests/test_production_cors_regex.py`:** `4 failed, 2 passed in 0.34s`.
  - Red: `env.MKC_CORS_ORIGIN_REGEX` in `deploy/vm/values-production.yaml` is `None` or `""` (both accepted: empty value or key removed); the file names `decision 164`, `165` or `166`; `check_helm.problems(tmp)` on a copy of `deploy/` with the old pattern set gives a line containing `MKC_CORS_ORIGIN_REGEX`; `.env.example` no longer says "e.g. Vercel previews" and `config.py` no longer says "for Vercel previews".
  - Guards (green): `MKC_CORS_ORIGINS` and `MKC_CLERK_AUTHORIZED_PARTIES` are exactly `https://messkonzept-copilot.vercel.app`; `check_helm.problems(ROOT) == []`.
- **Item 6, `backend/tests/test_cli_output_helper.py`:** `3 failed, 7 errors in 0.34s`. The 7 errors are the helper tests: the fixture imports `tests.helpers.cli` with `importlib` (`ModuleNotFoundError: No module named 'tests.helpers'`), so each fails on its own. The 3 failures: an inline `re.sub(r"\x1b...` is still in `eval/test_e4_cli.py` and `eval/test_e7_cli.py`, and neither names `strip_ansi`.

### Pinned interfaces (MKC-439)

- `check_workflows.problems(root)`: a piped Vercel CLI install gives a line with `vercel cli` and `pipe` (case-insensitive); a repeated `--log-opts` behind any spelling of `gitleaks ... git` gives a `gitleaks` line with `--log-opts` and `repeated`; a wrong `git init` target gives a `gitleaks` line with `git init`.
- `check_workflows._range_self_test_problems(code, flag)` (existing signature): the `git init` cases above, and the binary's path can be read from the scan lines in `code` (`/tmp/gitleaks git ...`).
- `tests.worker.test_tracing.test_an_outage_the_worker_waits_out_leaves_a_row(engine, database_env)` keeps its name and two arguments (the race test calls it).
- `check_helm.problems(root)`: a production values file with a non-empty `env.MKC_CORS_ORIGIN_REGEX` gives a line containing `MKC_CORS_ORIGIN_REGEX`.
- `tests.helpers.cli.strip_ansi(text: str) -> str` in `backend/tests/helpers/cli.py` (with `backend/tests/helpers/__init__.py`): removes every CSI escape (`ESC [` params, final letter: SGR `[0m`, `[1;36m`, `[38;5;208m`, and `[2K`, `[?25l`); plain text, also a bare `[1m`, unchanged. `test_e4_cli.py` and `test_e7_cli.py` use it; no test file other than the helper holds `re.sub(r"...\x1b...`.

### For the development agent (MKC-439)

- Item 1: one way is to split each step's script into simple commands (at `&&`, `;`, `||`, `|`, `|&`, line ends) and read `git init`'s operands: skip options and their values (`-b`, `--initial-branch`, `--template`, `--separate-git-dir`, `--object-format`, `--shared`), drop redirects (`>`, `2>`, `>>`, `&>`, with or without a space); exactly one operand, under `/tmp/`, not the binary's path; `--separate-git-dir` only with a `/tmp/` value (or refuse it). For the pipe: an install's `if` condition must hold no single `|` or `|&`. For `gitleaks ... git`: match `gitleaks\s+(?:-\S+\s+)*git\b`.
- Not pinned (open): `git init -q -b main /tmp/rangetest > /dev/null` is refused today (last word `/dev/null`) and stays unpinned; accepting it is fine. `set -o pipefail` before a piped install is unpinned too; refusing every pipe is the simple rule.
- Item 2: drive the restore by the worker, e.g. wrap `worker.wait` in the hook so the first wait after the cut restores (the probe that matters has run by then), or restore after the first failed `_database_up`. `test_outage.py::test_database_unavailable_sets_waiting_and_resumes` has the same 1-second timer race; it is not pinned (the grant allows `test_outage.py` only for a hook), the coordinator decides.
- Item 3: either `MKC_CORS_ORIGIN_REGEX: ""` with a comment naming the new decision, or remove the key and keep the comment. `check_helm._production_problems` is the natural place for the new rule.
- Item 6: create `backend/tests/helpers/__init__.py` and `cli.py`; replace the two inline `re.sub` lines (keep their comments' reason, point to the helper).
- Items 4 and 5 have no red test (docs). Item 5 goes in the branch's last commit (ruling 2, item 5).

### Built for MKC-439 (development agent, 04.12.2026)

- **Item 1 (`MKC-439.1`, `#443`):** `scripts/check_workflows.py`: `VERCEL_CLI_PIPE` refuses a pipe after an install (every pipe, also behind `set -o pipefail`; coordinator answer 7: one simple rule); `GITLEAKS_GIT` matches `gitleaks git` in any spelling for the repeated-`--log-opts` rule, the scan step and the self-test's scans; `_git_init_args` and `_git_init_ok` read the `git init` operands (value options and redirects skipped; one `/tmp/` target, not the binary's path; `--separate-git-dir` only under `/tmp/`), so `git init -q -b main /tmp/rangetest > /dev/null` is accepted (answer 7). Own cases: `backend/tests/test_workflow_checks_439_dev.py`.
- **Item 2 (`MKC-439.2`, `#444`):** `Outage.restore_on_wait(worker)` (`tests/worker/test_outage.py`) wraps the worker's `wait`: the first wait after the cut restores the database. Both outage tests use it (answer 6); a new `test_the_outage_is_seen_after_a_slow_first_probe` runs the `test_outage.py` one with a 1.5 s probe. Test-only; no change in `mkc/worker/`.
- **Item 3 (`MKC-439.3`, `#445`):** `MKC_CORS_ORIGIN_REGEX: ""` in `deploy/vm/values-production.yaml`; `check_helm.py` refuses a non-empty production value (`_env_value`); comments in `.env.example` and `config.py`. Own cases: `backend/tests/test_check_helm_cors_439.py`.
- **Item 4:** ADR 002 line 33, the decision 45 paragraph, "Clerk instance" and the "Production-only Vercel" decision 45 line.
- **Item 5:** the one 0x08 byte in `handoff/lane-b-next.md` (its 02.12.2026 09:33 entry, `/page 6\b/i`) is now the escape it meant; one log line there says so.
- **Item 6:** `backend/tests/helpers/cli.py` (`strip_ansi`) replaces the inline `re.sub` in `tests/eval/test_e4_cli.py` and `test_e7_cli.py`.
- **Docs:** decisions 164 and 165 (166 not used); design section 13's CORS line (not named in the grants; it said the pattern was still set); the runbook's VM step and Clerk "Allowed sites" line; the backlog's `### MKC-439` entry.

### For the status doc (MKC-439)

- Decisions 164 (production `MKC_CORS_ORIGIN_REGEX` empty; amends 45 and 163 (3)) and 165 (workflow-check gaps; amends 161 (1), (2) and (4)); 166 not used.
- Status-doc line 44 (`MKC_CORS_ORIGIN_REGEX`: the previews pass CORS and `azp`) and line 711 (decision 45's pattern stays set, a follow-up) are out of date once the VM copy is done: production's pattern is empty (decision 164).
- The VM copy of `deploy/vm/values-production.yaml` is the coordinator's step after the merge; decision 45's look-alike-host risk closes with it.
- No live calls; no spend.

### Follow-ups (MKC-439)

- None new. Known limits of the `git init` reader: `git -C <dir> init` and options with a value glued without `=` (such as `-bmain`) are not read; neither is used in `ci.yml`.

## MKC-431 history (wave 11; PR #434 merged 04.12.2026 01:15 as `f2c886d`)

### Coordinator rulings for MKC-431 (04.12.2026)

1. The user chose this on 04.12.2026: turn off every Vercel Git deployment; production deploys stay in `cd` via the Vercel CLI. It amends decision 18 ("preview per PR"). Lane G's decision block for this ticket: 163 only.
2. `scripts/check_vercel.py` must require every Git deployment off (today: `main` off, others on). Red acceptance tests for the offline criteria: `main` on fails, any branch on fails, all off passes (pin what Vercel documents and say which forms are accepted); plus the docs checks the criteria imply. No live call.
3. Decision 162 applies: a single check script ticket, so no mutation pass. The development agent runs next in the same worktree, then gates and pushes.
4. The coordinator runs MKC-32 in parallel in lane A; touch no lane A file.

### State at the PR (MKC-431)

- `MKC-431` (`#431`): sub-issues MKC-431.1 (#432, `vercel.json` and the check) and MKC-431.2 (#433, the docs), both built. MKC-431.1: `vercel.json` has `"deploymentEnabled": false`; `check_vercel.py` refuses any other value. MKC-431.2: decision 163, ADR 002, design section 13, the runbook and the backlog entry. The gate passed, the branch is pushed and the PR is open; `#431`, `#432` and `#433` are in `Testing`. Next: the review. No mutation pass (decision 162).

### Red tests for MKC-431 (test agent, 04.12.2026)

- How the check runs today: CI's `docs` job and `scripts/pre_pr.sh` (`docs_check_scripts`) both loop over `scripts/check_*.py`; `check_vercel.py` had no pytest. New file `backend/tests/test_vercel_production_only.py` imports it like `test_gitleaks_range.py` imports `check_workflows` (`sys.path` + `scripts/`) and calls `check_vercel.problems(root)` on a tmp `frontend/vercel.json`.
- Vercel's docs (<https://vercel.com/docs/project-configuration/git-configuration>, `git.deploymentEnabled`): type boolean or a branch map (minimatch globs); an unlisted branch defaults to `true`; a branch that matches several rules deploys if any is `true`; "Turning off all automatic deployments": `"deploymentEnabled": false`.
- Accepted form: only `"git": {"deploymentEnabled": false}` (the documented all-off form). A map is refused even with every value `false` (unlisted branches default on, and glob coverage of every branch name, `feature/x` included, can't be proven offline).
- Cases: all off passes (`== []`); a `deploymentEnabled` line for `{"main": true}`, `{"main": false}` (today's file), a feature branch or glob `true`, a map of listed branches all `false`, `{"main": false, "**": false}`, `true`, `"false"`, `0`, `null`, the key missing, `git` not an object, no `git` block. The old "previews stay on" line is gone. Guards: the SPA rewrite and env rules still report. Repo: `frontend/vercel.json` has `deploymentEnabled` `false` and the same rewrites; `problems(ROOT) == []`; the module docstring no longer says previews stay on and names `deploymentEnabled`. Docs: design section 18 has exactly one `| 163 |` row naming `MKC-431`, `deploymentEnabled` and decisions 18, 31 and 45 (word match); ADR 002 names `163` and `MKC-431`.
- Red run, `uv run pytest tests/test_vercel_production_only.py -q` (from `backend/`): `12 failed, 11 passed in 0.64s`. Each failure is the old rule (`{"main": false}` and the map forms pass or give only "only main may be turned off (previews stay on)"; `false` gives "git.deploymentEnabled.main must be false"), today's `vercel.json` (`{'main': False}`), the old docstring, or the missing decision 163 row and ADR 002 line. The 11 green: `main` on and the invalid values (already refused with a `deploymentEnabled` line), both env guards.

### Pinned interfaces (MKC-431)

- `check_vercel.problems(root: Path) -> list[str]` (unchanged signature); a Git deployment left on gives a line containing `deploymentEnabled`; `"deploymentEnabled": false` with the SPA rewrite and no env gives `[]`. All other wording is free.
- `frontend/vercel.json`: `"git": {"deploymentEnabled": false}`, rewrites unchanged.
- Docs: one `| 163 |` row in design section 18 with `MKC-431`, `deploymentEnabled`, and the numbers 18, 31, 45; ADR 002 with `163` and `MKC-431`.

### For the development agent (MKC-431)

- `check_vercel.py`: replace the `main`/previews branch with `enabled is not False` -> one problem line naming `git.deploymentEnabled` and `false` (e.g. "git.deploymentEnabled must be false (no Git deployments; cd deploys production)"). Update the docstring.
- `vercel.json`: `"deploymentEnabled": false`.
- Decision 163 (amends 18): say what happens to decision 45's `MKC_CORS_ORIGIN_REGEX` (no previews left to match; keep it empty or drop it, with the reason; `backend/tests/api/test_origins.py` tests the regex mechanism, not the value) and decision 31's Clerk preview check (keep or remove as unused, with the reason). ADR 002 lines 21, 28, 33, 34, 68, 86 and 174 mention previews; README and `docs/251120261645-runbook.md` mention previews too. The status doc mentions them but is the coordinator's.
- The third success criterion (no `Vercel` check on the next PR, `cd` deploys) is checked after merge by the coordinator; it has no offline test.

### Built for MKC-431 (development agent, 04.12.2026)

- MKC-431.1 (#432): `frontend/vercel.json` has `"git": {"deploymentEnabled": false}`; `check_vercel.py` gives "git.deploymentEnabled must be false (no Git deployments; cd deploys production)" for every other value; the "previews stay on" rule is gone; docstring updated.
- Changed test-agent test, with the reason (for the PR body): `test_decision_163_amends_18_and_handles_31_and_45` held two literal backspace bytes (0x08) in `rf"\b{number}\b"` where the word boundary `\b` was meant (the red notes say "word match"); as written no row could pass. Replaced each byte with `\b`; nothing else changed.
- MKC-431.2 (#433): decision 163 in design section 18 (after 161; no 162 row on this branch, so the coordinator's decision 162 row may meet it in a text conflict); design section 13's preview lines point to 163; ADR 002 "Production-only Vercel" section plus its preview lines; runbook lines (the server table, "Deploy and rollback", "Vercel previews", the Clerk "Allowed sites" row, the Vercel "Deploys from Git" row); backlog `### MKC-431`. README: no preview line found (`git grep -i preview README.md` is empty).
- Decision 45: `MKC_CORS_ORIGIN_REGEX` and its value in `deploy/vm/values-production.yaml` kept (removing it is a production change on the VM, outside this ticket); the look-alike-host risk stays open while it is set. Decision 31's Clerk preview check stands as history; decision 39 unchanged.
- Not changed (shared or not lane G's): `.env.example` and `config.py` comments ("e.g. Vercel previews"), the `values-production.yaml` comment, the status doc's preview lines.

### For the status doc (MKC-431; the coordinator writes it)

- MKC-431, decision 163 (amends 18): `frontend/vercel.json` sets `"git": {"deploymentEnabled": false}`; Vercel builds only production, from `cd`; no PR previews. `check_vercel.py` accepts only that form.
- Status-doc lines that now need a change: line 44 (`MKC_CORS_ORIGIN_REGEX`: the previews pass CORS and `azp`): the pattern matches no deployment now; line 272 (the Clerk preview check) stands as history.
- Spend: none (no live call).

### Follow-ups (MKC-431, for the coordinator)

1. Empty `MKC_CORS_ORIGIN_REGEX` on the VM (`/etc/mkc/values.yaml`) and in `deploy/vm/values-production.yaml`, to close decision 45's accepted look-alike-host risk now that no preview needs it.
2. Criterion 3 after the merge: a PR cut before the merge carries the old `vercel.json` and keeps building previews until it is updated from `main` (lane A's open PR is one). If a new PR still shows a `Vercel` check, switch off the project's `gitProviderOptions.createDeployments` (runbook "Deploy and rollback", "Vercel previews").
3. `handoff/lane-b-next.md` holds literal backspace bytes (0x08) too, the same escaping slip; lane B's to fix.

## MKC-391 history (wave 11)

### Coordinator rulings (03.12.2026)

1. Four cases, each its own red test and its own problem line: (1) the gitleaks `/tmp/\w+` rule is tied to the self-test's `git init` path, so `/tmp/gitleaks` or another unrelated `/tmp` path no longer satisfies it; (2) a scan line with a repeated `--log-opts` flag is refused (find what gitleaks does with a repeated flag from its docs or source; record it); (3) the `Vercel CLI (pinned)` step uses `timeout -k 10s 5m` and the shell test covers `-k`; (4) `check_workflows.py` refuses the Vercel CLI install step without its `if`.
2. Grants: `scripts/check_workflows.py` and its tests, the CI/CD workflow step lines the cases name, the shell test. Decision 161 if needed.
3. Keep it small.

### State at the PR

- `MKC-391` (`#391`): built (sub-issues MKC-391.1 to 391.3, #403–#405); decision 161; the PR is open, the test agent's mutation pass is done and its two follow-ups are fixed (below). Next: the review.

### Red tests for MKC-391 (test agent, 03.12.2026)

- New file `backend/tests/test_workflow_checks_wave10_gaps.py` (each case builds a variant in a tmp copy of `.github/` and expects its own problem line); shell test additions in `backend/tests/test_vercel_cli_retry_shell.py`.
- Finding for case 2 (from source, not guessed): gitleaks `cmd/git.go` declares `gitCmd.Flags().String("log-opts", "", "git log options")`; spf13/pflag's `stringValue.Set` overwrites, so with a repeated flag the LAST value wins. An earlier `--log-opts HEAD` would hide a later `--all` while the checker (first match) passes.
- Case 1: `git init` to `.`, `/home/runner/rangetest`, `$RUNNER_TEMP/rangetest` (other lines still name `/tmp/rangetest`, scans name `/tmp/gitleaks`) must give a problem line containing `git init`. A different path under `/tmp/` (`/tmp/other-throwaway`) must not.
- Case 2: four repeated spellings on the scan step, and one on the self-test's ranged scan, must give a line containing `--log-opts` and `repeated`. A single flag must not.
- Case 3: `timeout -k 10s 5m` accepted (the `VERCEL_CLI_TIMEOUT` regex must allow `-k <grace>`); `timeout 5m`, `timeout 300`, `timeout 300s` without `-k` give a Vercel CLI line containing `-k`; the real `cd.yml` step contains `timeout -k 10s 5m npm install`. Shell test: fake `npm` can now ignore SIGTERM (`DEAF_CALLS`); with the real step scaled to `timeout -k 1s 2s`, a deaf first attempt is killed and retried (2 calls, exit 0).
- Case 4: a bare install and an install outside the `if` condition give a Vercel CLI line matching `\bif\b`; the `if timeout ...; then` form gives none.
- Changed wave 10 tests (reason: the new rule makes `timeout -k` the required shape): in `test_vercel_cli_retry.py` the `INNER` regex allows `-k <grace>`, `GOOD_RUN` uses `timeout -k 10s 5m`, and two `CASES` replacements follow; in `test_vercel_cli_retry_shell.py` `INNER`/`_scaled` keep `-k 1s` when present. `test_a_good_step_is_accepted` is now red until the checker accepts `-k`.
- Red run, `uv run pytest tests/test_workflow_checks_wave10_gaps.py tests/test_vercel_cli_retry.py tests/test_vercel_cli_retry_shell.py tests/test_vercel_cli_retry_mutants.py tests/test_gitleaks_range.py tests/test_gitleaks_range_mutants.py -q`: `18 failed, 110 passed in 18.67s`. Each failure is a missing rule or a missing `-k` in `cd.yml`, not a broken fixture.

### Pinned interfaces

- Problem wording only: case 1 line contains `git init`; case 2 contains `--log-opts` and `repeated`; case 3 contains `-k`; case 4 matches `\bif\b`. All other wording, helper names and regexes are free.

### For the development agent

- Case 3 needs `VERCEL_CLI_TIMEOUT` to allow `(?:-k\s+\S+\s+)?`; also require `-k`. Update `cd.yml` to `timeout -k 10s 5m`.
- Case 4: require each `npm install` to sit inside an `if ...; then` condition.
- Case 1: take the `git init` path and require it to start with `/tmp/`, ideally the same path as `git -C` and the scan.
- Case 2: count `--log-opts` occurrences per `gitleaks git` line (also `=` form).
- Update the module docstring of `check_workflows.py`; decision 161 only if you think one is needed.

### Built for MKC-391 (development agent, 03.12.2026)

- Case 1: `_range_self_test_problems` takes the last word of each `git init` command (`GITLEAKS_INIT`; the command ends at `&&`, `;`, `||` or `|`) and requires `/tmp/<name>`; problem line "must 'git init' its throwaway repo at a path under /tmp/". The `GITHUB_WORKSPACE` rule keeps its own line. The rule does not ask the other lines to use the same path (a self-test that inits one repo and scans another fails in CI itself).
- Case 2: `gitleaks_problems` counts `--log-opts` per `gitleaks git` line of the whole job (a `\` line break is joined first); problem line "a 'gitleaks git' line has a repeated --log-opts (gitleaks keeps only the last one)".
- Case 3: `cd.yml` runs `timeout -k 10s 5m npm install ...`. `VERCEL_CLI_TIMEOUT` reads an optional `-k <n>[s|m|h]`; a timeout without it or with a grace of 0 gives `needs a kill grace above 0 ('timeout -k <grace> <n> npm install')` (`-k 0` turns the kill off in GNU `timeout`). The grace counts towards the attempt in the "above both attempts" rule (2 x 310 s is below the step's 12 minutes).
- Case 4: `VERCEL_CLI_IF` wants each install on an `if ...; then` line; else "must be the condition of an 'if ...; then'". An `a || b` retry is refused too. `VERCEL_CLI_NEGATED` refuses a `!` before the install in that condition: "must not be a negated condition ('if ! ...')".
- Own tests, `backend/tests/test_workflow_checks_wave10_gaps_dev.py` (26 cases; 15 of them from the mutation follow-ups): the grace in the step-limit rule, a grace that is no duration, a grace of 0 (3 spellings), `git init` with no path, with `/tmp/` alone, with two paths and with `/tmp/../x`, a repeated flag over a line break; a `/tmp/` path after the `git init` command (6 spellings), a `/tmp/` target before another command (5 controls), a negated install condition (4 spellings).
- Changed tests, with the reason (for the PR body):
  - Test agent, in its red commit: `test_vercel_cli_retry.py` (`INNER` allows `-k <grace>`, `GOOD_RUN` uses `timeout -k 10s 5m`, two `CASES` replacements follow) and `test_vercel_cli_retry_shell.py` (`INNER`/`_scaled` keep `-k 1s`). Reason: the new rule makes `timeout -k` the required shape.
  - Development agent: `test_vercel_cli_retry_mutants.py`, `GOOD` uses `timeout -k 10s {t}`. Reason: the same; without `-k` its control and limit cases (`== []`) would report the new `-k` line. Its step limits still hold with the 10 s grace.
- No live call, no migration, no new dependency, no runbook change (the runbook names the `gitleaks` job only as a required check and does not describe the install step).

### Mutation pass (MKC-391) (test agent, 03.12.2026)

- 20 hand mutants (the cap), one at a time, each reverted with `git checkout`: 19 on the new logic of `scripts/check_workflows.py`, 1 on the `cd.yml` step line. Killed = one of the seven test files (the two gaps files, the three Vercel CLI files, the two gitleaks files) or `python scripts/check_workflows.py` fails. Baseline on the real code: `139 passed`.
  - `git init` path (5): `all` to `any` over the init lines; the "no `git init`" half dropped; `fullmatch` to `match`; a path that may end in `/`; a path that may hold `/`.
  - Repeated `--log-opts` (5): `> 1` to `> 2`; the line-break join dropped; the space form only; only the scan of `.`; comments not stripped.
  - `-k` grace (6): a grace of 0 accepted; one grace enough for all installs; the grace not counted in the step limit; `max` to `min` of the graces; the grace's unit ignored; `<=` to `<` in the step-limit rule.
  - `if` rule (2): a `;` allowed between the install and `then`; one `if` enough for all installs.
  - Other (2): the `GITHUB_WORKSPACE` rule dropped (it was split from the old `/tmp` rule); `cd.yml` with `-k 20s`.
- Counts before the gap tests: 20 tried, 12 killed, 8 survived. All 8 are gaps (no E, no NE): every existing test has one `git init` line and one install line in a loop, so a rule over every line was proven for one line only.
  - `all` to `any` over the init lines; no `git init` at all; `fullmatch` to `match` (`/tmp/a/../../home/...` accepted); a repeated `--log-opts` in a comment reported; one grace enough; `min` of the graces; `if install; true; then` accepted; one `if` enough.
- Gap tests, `backend/tests/test_workflow_checks_391_gaps.py` (new file, 17 cases), red against the mutant and green on the real code: two `git init` lines with one outside `/tmp/` (both orders); a self-test with no `git init`; four paths that only start under `/tmp/`; a repeated flag in a comment line and in a trailing comment; a two-install step where the second has no grace or a grace of 0; two installs with graces `10s` and `60s` (or `1m`) against the step's 12 minutes; one bare install of two; an install that is not the last command of the `if` condition (`; true; then`, `; echo tried; then`); controls with no problem.
- Counts after: 20 tried, 20 killed, 0 survived. The 8 gap mutants re-run against the new file: 8 killed. `uv run pytest tests/test_workflow_checks_391_gaps.py -q`: `17 passed`. No production code changed.
- Follow-ups for the coordinator (weak spots of the production rules, found by a direct call, not mutants; not fixed in the mutation pass, both fixed by the development agent afterwards, see "Mutation follow-up fixes"):
  1. `GITLEAKS_INIT` reads the last word of the `git init` line, so `git init -q . && cd /tmp/rangetest` (or `git init -q .; mkdir /tmp/x`) gives no problem line.
  2. `VERCEL_CLI_IF` accepts a negated condition: `if ! timeout -k 10s 5m npm install ...; then exit 0` gives no problem line (the step would exit 0 on a failed install).

### Mutation follow-up fixes (development agent, 03.12.2026)

- Follow-up 1: `GITLEAKS_INIT` reads the `git init` command up to `&&`, `;`, `||` or `|`; the rule takes that command's last word. `git init -q . && cd /tmp/rangetest` and `git init -q .; mkdir /tmp/x` now give the `git init` line; `git init -q -b main /tmp/rangetest && cd /srv` gives none.
- Follow-up 2: `VERCEL_CLI_NEGATED` gives "a Vercel CLI install must not be a negated condition ('if ! ...')" for `if ! timeout -k 10s 5m npm install ...; then` (also `if true && ! timeout ...`).
- Red first: `14 failed, 12 passed in 0.40s` in the dev test file (4 of the 5 accepted-target controls were red too: the old rule read the line's last word). After the fix, the eight test files: `171 passed in 23.05s`; `python scripts/check_workflows.py` exit 0.
- Decision 161 (1) and (4) and the checker's docstring say so. No new test file, so the backlog's test line stands.
- Known limits, not fixed here (follow-ups for the coordinator; found by a direct call): the rule reads the last word of the `git init` command, which is not always its target, so `git init -q . > /tmp/log`, `git init -q . --template /tmp/t` and `git init --separate-git-dir /tmp/x` give no problem line. The negated rule is strict: any `!` word before the install in the `if` condition is refused, also `if [ ! -f x ] && timeout ... npm install ...; then`.

### For the status doc (the coordinator writes it)

- MKC-391, decision 161: `check_workflows.py` reads the range self-test's `git init` path (under `/tmp/`), refuses a repeated `--log-opts` (gitleaks keeps the last one; read from its source), requires `timeout -k <grace>` and an `if` (not negated) around each Vercel CLI install.
- `cd.yml`: the `Vercel CLI (pinned)` step's attempts run under `timeout -k 10s 5m` (the status doc's MKC-310 line still says `timeout 5m`).
- Spend: none (no live call).
- Follow-ups: the mutation pass's two are fixed in this ticket; one open (the `git init` rule's known limits, in "Mutation follow-up fixes").

## Done

- `MKC-391` (`#391`): PR #424 merged 03.12.2026 20:46 as `4f694bd`. Decision 161. Its rulings, tests and mutation pass are below.
- `MKC-310` (`#310`): PR #390 merged 03.12.2026 12:39 as `21ed5ea`; #310 and sub-issues #387–#389 closed and Done. Ruling: the retry sits inside the frontend job's `Vercel CLI (pinned)` step (a step `timeout-minutes` alone kills the step and retries nothing): each attempt under an inner `timeout`, one retry, a step `timeout-minutes` above both attempts; no new action; no change to the deploy steps. Decision 134.
- `MKC-360` (`#360`): PR #379 merged 03.12.2026 10:23 as `0d9902f`; #360 and sub-issues #370–#372 closed and Done. Ruling: scan `--log-opts HEAD` (the checked-out HEAD: on a PR the merge ref, so `main` plus the PR's commits; on a push `main`), a second self-test step, the first self-test and `fetch-depth: 0` unchanged.
- `MKC-334` (`#334`): PR #349 merged 03.12.2026 01:18 as `23c5079` after the review agent's round 2 PASS. The tests and mutation pass are in this file's git history at `23c5079`.

The MKC-310 and MKC-360 sections below are their history (wave 10).

### Tests for MKC-310 (test agent, 03.12.2026)

- `backend/tests/test_vercel_cli_retry.py`: pins the step of `cd.yml`'s `frontend` job whose name contains `Vercel CLI` (read with `check_workflows._steps` / `job_text`), and `check_workflows.problems()` on a tmp copy of `.github/` with that step replaced by a variant of a known-good step.
  - Install: `npm install --global --ignore-scripts vercel@65.14.0` stays (every install carries the pinned version).
  - Inner timeout: every install runs as `timeout <n>[s|m|h] npm install ...`, all with the same limit, between 60 s and 600 s.
  - Retry: exactly 2 attempts (a `for x in 1 2;` loop times the installs, or two install commands).
  - Step `timeout-minutes` (8-space indent): present, above attempts times inner timeout, and below the job's `timeout-minutes` (20) so the deploy has room.
  - Failure: no `|| true`, no `continue-on-error`, and an `exit 1` after the last attempt.
  - The set of `uses:` in `cd.yml` is exactly the two checkout and setup-node pins; the two deploy steps (names, run text, `VERCEL_TOKEN`, `VITE_COMMIT`), `needs: [backend]` and `environment: production` are unchanged.
  - `check_workflows.problems(ROOT) == []` and `bash scripts/test_cd_deploy.sh` exit 0 (both green guards; the second skips without bash).
  - `check_workflows.problems()` must return a line containing `Vercel CLI` (case-insensitive) for each of 14 cases: no inner timeout, inner timeout 30m, no retry, two retries, no step timeout, step timeout equal to / below both attempts, step timeout 20 (fills the job), no `--ignore-scripts`, `vercel@latest`, version 65.13.0, failure ignored (`exit 0`), `continue-on-error`, step removed. A good step (`GOOD_RUN` in the test: `for attempt in 1 2`, `timeout 5m`, step 12 min) must give no such line.
- Counts at the red commit, `uv run pytest tests/test_vercel_cli_retry.py -q`: `18 failed, 6 passed in 5.94s`. The 6 green guards: pinned version kept, no new action, deploy steps unchanged, the repository passes `check_workflows.problems()`, `test_cd_deploy.sh` passes, the good step is accepted. The 4 red real-file tests fail on an assertion (no inner `timeout`, one attempt, no step `timeout-minutes`, no `exit 1`); the 14 case tests fail because `check_workflows.py` reports nothing about the step.

### Mutation pass for MKC-310 (test agent, 03.12.2026)

- Capped at 20 hand mutants by the coordinator (token budget), on the riskiest logic, one at a time, each reverted with `git checkout`: 11 on the `Vercel CLI (pinned)` step in `cd.yml` (loop count, `exit 1` dropped, success `exit 1` or no `exit 0`, inner timeout `1m` and `300s`, step limit equal to the attempts total, no step limit, step limit at the job's 20, a bare call under `bash -e`, `exit 1` inside the loop) and 9 on `vercel_cli_problems` (one-limit rule, both bounds of the 1 to 10 minute rule, the range rule, attempts loosened to allow 3, `exit 1` searched from the last install, `|| true`, no job limit, a bare number read as minutes). Killed = `tests/test_vercel_cli_retry.py`, `tests/test_vercel_cli_retry_shell.py` or `python scripts/check_workflows.py` fails.
- Counts before the gap tests: 20 tried, 9 killed, 11 survived.
  - Not gaps: inner timeout `1m` (a valid value inside the 1 to 10 minute range, with the step limit still above both attempts: E); inner timeout `300s` (the same 5 minutes spelled in seconds: E).
  - Gaps (9): the checker's one-limit rule, both range bounds, the range rule, 3 attempts, `exit 1` only inside the loop, `|| true`, a job without `timeout-minutes`, and a bare number read as minutes. Each rule was only covered by a case that asks for any message, so a neighbouring rule hid a dropped one.
- Gap tests, `backend/tests/test_vercel_cli_retry_mutants.py` (new file, `0bc2087`, 18 cases), red against the mutant and green on the real code: each builds a frontend job around one step and expects the rule's own message (inclusive limits `60`, `60s`, `1m`, `600`, `600s`, `10m`; `59s`, `59`, `601`, `601s`, `30m` named; a bare number is seconds; different limits; 3 attempts; `exit 1` only inside the loop; `|| true` alone; no job limit).
- Counts after: 20 tried, 18 killed, 2 survived (both E). The nine gap mutants re-run against the new file: 9 killed. `uv run pytest tests/test_vercel_cli_retry_mutants.py -q`: `18 passed`. No production code changed.

### Tests for MKC-360 (test agent, 03.12.2026)

- `backend/tests/test_gitleaks_range.py`: pins the `gitleaks` job in `ci.yml` (job text via `check_workflows.job_text`) and `check_workflows.problems()` on a tmp copy of `.github/` with the job mutated. `check_workflows.py` had no pytest before; its rules were its own check.
  - The pinned range is `--log-opts HEAD` (also `--log-opts=HEAD`, quoted or not). No `--all`, no `..`, no `github.event`/`base_ref`/`head_ref` in the job, no `if:` on the job or the scan step.
  - The scan step is the one running `gitleaks git .`. The first self-test is the `Self-test...` step with `gitleaks dir` (its `/tmp/leaktest` command, `"ghp_" "$suffix"`, `-ne 1` check and message are pinned as they are). The second self-test is another step whose name starts `Self-test`, with `git init`, a side branch (`git checkout -b`, `git switch -c` or `git branch`), the key built as `"ghp_" "$suffix"`, a `git commit`, a `gitleaks git` scan carrying the scan step's exact range flag with an exit 0 check (`"$x" -ne 0`/`-eq 0`), and at least one `gitleaks git` scan without `--log-opts HEAD` with an exit 1 check (`"$x" -ne 1`/`-eq 1`). It works under `/tmp/<name>`, never `GITHUB_WORKSPACE`. Both self-tests come before the scan step.
  - `check_workflows.problems()` must return a line containing `gitleaks` when, in a copy: the range is removed, the range is `--all`, the scan step is gone, the first self-test is gone, the second self-test is gone, the second self-test has no positive control scan, or its range is `main` instead of `HEAD`. On the real repo `problems()` stays `[]`.
  - Not covered: running the self-test script (needs the binary, CI only; a skipping pytest would not be a pass). The development agent ran the new step's shell once locally with the Windows binary (see "Local run of the second self-test").
- Counts at the red commit, `uv run pytest tests/test_gitleaks_range.py -q`: `16 failed, 5 passed in 6.69s`. The 5 green guards: first self-test unchanged, no `if:` on the scan, `fetch-depth: 0`, no committed key shape, the repo passes `check_workflows.problems()`. Each red test fails on an assertion (no `--log-opts` on the scan step, one self-test instead of two, `problems()` empty for a broken copy, "the mutation changed nothing").

### Empirical check of `--log-opts` (gitleaks 8.30.1, windows_x64 zip, 03.12.2026)

- Zip sha256 `d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e` equals the release's `gitleaks_8.30.1_checksums.txt` line; `gitleaks version` prints `8.30.1` (the pinned linux_x64 checksum `551f6fc8...` is in the same file).
- Throwaway repo: commit `base` on `main`, branch `side` with one commit adding `leak.env` (`token = "ghp_<36 random>"`, built at runtime), back on `main`. `gitleaks git . --redact --no-banner <flags>`:

| flags | exit |
|---|---|
| (default) | 1 |
| `--log-opts=HEAD` (on `main`) | 0 |
| `--log-opts HEAD` (space form, on `main`) | 0 |
| `--log-opts=main` | 0 |
| `--log-opts=--all` | 1 |
| `--log-opts=side` | 1 |
| `--log-opts=HEAD` (on `side`) | 1 |
| `--log-opts="--first-parent HEAD"` (on `main`) | 0 |

- So `--log-opts` replaces the default `--all`; `HEAD` from `main` passes and the side branch is found only when it is the range or `HEAD`. The side-branch positive control can be a scan with the default range (exit 1) or `--log-opts=side`.

### Local run of the second self-test (development agent, 03.12.2026)

- The step's `run:` block, read from `ci.yml` with PyYAML, with only the binary path `/tmp/gitleaks` replaced by the Windows gitleaks 8.30.1 binary (`gitleaks version`: `8.30.1`), run in Git Bash as `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 bash -e <step>.sh` (no global git identity, no default branch setting, as on the runner):
  - range scan `gitleaks git /tmp/rangetest --redact --no-banner --log-opts HEAD`: `1 commits scanned`, `no leaks found`, exit 0
  - positive control `gitleaks git /tmp/rangetest --redact --no-banner`: `2 commits scanned`, `leaks found: 1`, exit 1
  - the step printed `Range scan passed (exit 0); the default scan caught the side branch (exit 1).` and exited 0
- The real scan in this worktree, `gitleaks git . --redact --no-banner --log-opts HEAD`: `1370 commits scanned`, `no leaks found`, exit 0 (`git rev-list --count HEAD`: 1474, `--all`: 1482; gitleaks' count leaves out merge commits).

### Mutation pass for MKC-360 (test agent, 03.12.2026)

- 72 hand mutants, one at a time, each reverted with `git checkout`: 41 on the `gitleaks` job in `ci.yml`, 31 on `gitleaks_problems` and its helpers in `scripts/check_workflows.py`. Killed = `tests/test_gitleaks_range.py` or `python scripts/check_workflows.py` fails.
  - Range flag (10): removed, `--all`, `main`, `HEAD~1`, `--first-parent HEAD`, `--log-opts=HEAD`, `origin/main..HEAD`, `HEAD --all`, `HEAD^`, `--branches`. All killed.
  - Second self-test (17): the ranged scan without the range or with `main`; each check inverted or dropped; the control checking the wrong variable; the control with the range; a repo in the checkout; the side branch renamed, never left, or never committed; `ranged=$?` or `control=$?` not captured; the `exit 1` of either error branch dropped; `set -e` not restored. Step order, `fetch-depth`, job and step `if:`, event-specific range, `|| true` on the scan, first self-test (inverted, dropped, no `exit 1`, other path) and the checksum check: the rest of the 41.
  - `gitleaks_problems` (31): each `if` rule dropped (event, job `if:`, `fetch-depth`, exactly one scan, no range, `--all`, `..`, scan-step `if:`, first self-test count, key, `-ne 1`, path, second self-test count, order both ways, `/tmp`, workspace, side branch, key, commit, exact range, `-ne 0`, positive control, `-ne 1` of the control); the range regex loosened (no lookahead) and tightened (space form only); comments not stripped; the self-test name prefix dropped; a range self-test repo outside `/tmp`.
- Counts before the gap tests: 72 tried, 33 killed, 39 survived. Survivors: 4 not gaps and 35 gaps.
  - Not gaps: `j5` (`--verbose` removed, cosmetic: E); `s13` (`set -e` not restored; both checks `exit 1` themselves: E); `s9` (side branch named `main2` instead of `side`: E); the `/tmp` rule of `_range_self_test_problems` (`/tmp/\w+` also matches the binary path `/tmp/gitleaks`, so a repo not under `/tmp` is not reported: NE, a weak check in production code that this pass does not change).
  - Gaps: 10 in the job's shell (`s7`, `s10`, `s11`, `s14`, `s15`, `s17`, `s18`, `j4`, `t4`, `t6`) and 25 single rules of the checker that no test reached.
- Gap tests, `backend/tests/test_gitleaks_range_mutants.py` (new file, `224cd13`), red against the mutant and green on the real code: 7 shell tests on `ci.yml` (no `|| true` or `continue-on-error`; every error branch of both self-tests has `::error::` and `exit 1`; `var=$?` right after each scan and each check reads the right variable; side branch, key, `add`, `commit`, return to `main`, then scan, in that order; first self-test captures its exit code; the checksum check), 25 cases that mutate the job and expect the rule's own message, 3 spellings of the range and a comment that names a forbidden word, both of which must be accepted.
- Counts after: 72 tried, 69 killed, 3 survived (`j5` E, `s13` E, the `/tmp` rule NE). `s9` is also killed mechanically, because the "no side branch" case looks for the text `checkout -b side`; it stays E. `uv run pytest tests/test_gitleaks_range.py tests/test_gitleaks_range_mutants.py -q`: `57 passed`.

## Recent log

- **07.12.2026 10:46** Development agent (MKC-507): pushed `2610d5ce`; PR #554 body updated (head, commit list, "Review round 3" section, the selected gate's output with the interim-rule note, the quoted `"&&"` line reworded; scrub `left: 0`). Next: review round 4.
- **07.12.2026 10:44** Development agent (MKC-507): selected gate (interim rule T-3) on `6d14b057`: backend `ruff check` `All checks passed!`, `ruff format --check` `797 files already formatted`, `mypy src` `Success: no issues found in 144 source files`; selected tests (every `test_check_containers_*.py` and `test_mutation_gaps_494.py`, the only modules that import `check_containers`) `435 passed in 10.69s`; every `scripts/check_*.py` exit 0; markdownlint on the branch's changed `.md` files `Summary: 0 error(s)`; commit check exit 0 (`33 commits`, `2887b01` and `96361f9` over 200 lines, disclosed); `pr_docs_report.py --base origin/main` exit 0. `main` unchanged (`26995043`). Next: push, PR body.
- **07.12.2026 10:42** Development agent (MKC-507): review round 3 (FAIL, R3-1): red tests `61575a62` (`14 failed, 16 passed in 2.14s`); G-24 built `759b1643` (`435 passed in 14.13s` on every container test file); docs for G-24 and G-25 (rows 253 (3) and 213 (4), the runbook line, the backlog line, this file). Next: selected gate, push.
- **07.12.2026 10:07** Development agent (MKC-507): docs-only gate on `1066f0e9` passed; pushed `1066f0e9`; PR body updated (review round 2 section, G-23 mutation result, both gates; scrub `left: 0`; `pr_docs_report.py --pr` exit 0); #507 and #552 in `Testing`. Next: review round 3.
- **07.12.2026 10:05** Development agent (MKC-507): full gate on `1ec65f4a`: `== 5449 passed, 10 skipped, 32 deselected, 7 warnings in 1485.36s (0:24:45) ===`, LangGraph tier B `38 passed in 61.50s (0:01:01)`, markdownlint `Summary: 0 error(s)`, `pre-PR gate: all steps passed`. Next: docs-only gate, push, PR body update.
- **07.12.2026 09:38** Development agent (MKC-507): lane G holds the gate slot; `main` unchanged (`26995043`). Full gate on `3f0d3dd1`: pytest `== 5449 passed, 10 skipped, 32 deselected, 7 warnings in 1102.90s (0:18:22) ===`, LangGraph tier B `38 passed in 55.84s`, but `pre-PR gate FAILED: docs: markdownlint` (MD038 on this file's G-23 mutation record, a code span with a trailing blank). Fixed here; docs-fresh pass: the backlog's round 2 sentence has the G-23 mutation result; row 253 (3) and the runbook line match the head. Next: the full gate again on this commit (code changed since the last fully passing gate).
- **07.12.2026 09:17** Test agent (MKC-507): mutation pass on G-23's placeholders (`03a889e9`): 10 tried, 4 killed, 5 equivalent (each separation is made twice), 1 survivor that does not matter (P10); no gap test. Container tests `405 passed`. No production change. Not pushed.
- **07.12.2026 09:10** Development agent (MKC-507): review round 2 docs: row 253 (3) and the runbook line say how operators are read (G-23); the backlog's "As built" line and this file's "Review round 2" section. Ready for the test agent's short mutation pass.
- **07.12.2026 09:10** Development agent (MKC-507): review round 2: G-23 built (`_shell_control` keeps a quote, a quoted character, a backslash and an escaped character as a plain `x` instead of dropping them, so operators are read as they stand: `&""&` is a single `&`); `test_check_containers_507_review2.py` `14 failed, 17 passed` before, `31 passed` after; every container test file `405 passed`.
- **07.12.2026 09:07** Test agent (MKC-507): red tests for G-23 (review round 2, FAIL at 09:03, R2-1) in `backend/tests/test_check_containers_507_review2.py`: `14 failed, 17 passed`, each failure an empty problem list. No production change. Not pushed.
- **07.12.2026 08:39** Development agent (MKC-507): docs-only gate on `3c9992f2` passed; pushed `3c9992f2`; PR body updated (review round 1 section, mutation summary, both gates; scrub `left: 0`; `pr_docs_report.py --pr` exit 0); #507, #550, #552 and #553 in `Testing`. Next: review round 2.
- **07.12.2026 08:37** Development agent (MKC-507): lane G holds the gate slot; `main` unchanged (`26995043`). Full gate on `8953edc1`: `== 5418 passed, 10 skipped, 32 deselected, 7 warnings in 1059.44s (0:17:39) ===`, LangGraph tier B `38 passed in 64.36s (0:01:04)`, `pre-PR gate: all steps passed`; the gate lists `96361f9` at 569 lines (disclosed in the PR). Docs-fresh pass: the backlog's round 1 sentence has the mutation summary; rows 252 to 254 and the runbook line match the head. Next: docs-only gate, push, PR body update.
- **07.12.2026 08:16** Test agent (MKC-507): mutation pass on the round 1 fixes (`b03616d2`): 22 tried, 18 killed, 4 survived (M1, M3, M4, M21 in `_shell_control`), each closed by a gap test in `backend/tests/test_check_containers_507_mutation.py`; every container test file `374 passed`. No production change. Not pushed.
- **07.12.2026 08:05** Development agent (MKC-507): review round 1 docs: rows 252 (G-19, G-20), 253 (3) (G-18, G-22), 254 (G-18 prefix, G-21), row 213 (4), the runbook line, the backlog's "As built" line and the module docstring; #507, #550, #552 and #553 set to `In progress`. Ready for the test agent's mutation pass.
- **07.12.2026 08:04** Development agent (MKC-507): review round 1: G-21 built (G-11's check reads the runtime stage after quote and backslash removal, so `APT_'CONFIG'` is the name); review file `152 passed`, every container test file `365 passed`.
- **07.12.2026 08:03** Development agent (MKC-507): review round 1: G-18 built (`_shell_control`: a RUN with unquoted `||`, `|`, `;`, a single `&`, `(`, `)`, a backtick or `$(` is not read as the apt RUN; a backtick or `$(` in double quotes counts, `2>&1` does not, `&>` does, G-22); review file `9 failed, 143 passed` (G-21 left), earlier container tests `213 passed in 1.66s`.
- **07.12.2026 08:02** Development agent (MKC-507): review round 1: G-19 and G-20 built (`_refused_flag`'s sense word may be empty; `--download`, `--fix-missing`, `-m`, `--ignore-missing` and `APT::Get::Fix-Missing` refused); the review file's G-19/G-20 tests pass, earlier container tests `213 passed in 1.58s`.
- **07.12.2026 07:31** Development agent (MKC-507): docs-only gate on `7e14dcaa` passed; pushed; the PR opened at 07:31 (assignee `qamran`); `pr_docs_report.py --pr` exit 0; #507 and #550 to #553 in `Testing`. Next: docs-only gate on this commit, push, body update.
- **07.12.2026 07:28** Development agent (MKC-507): lane G holds the gate slot; the coordinator merged `main` (`26995043`) as `6d80e7ed`. Full gate on `6d80e7ed`: `=== 5257 passed, 10 skipped, 32 deselected, 7 warnings in 844.51s (0:14:04) ===`. Docs-fresh pass: rows 253 and 254, the backlog line and the runbook line updated (gap file, mutation summary, G-11). Next: the docs-only gate, PR, `Testing`.
- **07.12.2026 06:35** Test agent (MKC-507): mutation pass on `dbbf4528`: 20 tried, 14 killed, 6 survived (M4, M8, M9, M13 closed by gap tests in `backend/tests/test_check_containers_507_mutation.py`; M15, M16 equivalent through G-11's `APT_CONFIG_LINE`); container tests with the gap file `213 passed in 1.42s`. No production change. Not pushed.
- **07.12.2026 06:29** Development agent (MKC-507): ruling G-11 built: any `ENV`, `ARG` or `RUN` of the runtime stage naming `APT_CONFIG` fails; red tests in `test_check_containers_507_g11.py` first (`13 failed, 3 passed`), then green; rows 213 (4) and 254 (2), the backlog line and this file updated. Container tests `207 passed in 1.51s`; the head Dockerfile passes. Not pushed; ready for mutation.
- **07.12.2026 06:26** Development agent (MKC-507): after a self-review: the sense prefix is any word before the first dash (`--true-simulate`, `--on-s` passed the six-word list); the shell-comment scan keeps an escaped blank inside a word; tests pin a blank continuation line and an escaped quote; row 213 (4) keeps `APT_CONFIG` set by `ENV` or `export` as a known limit. Container tests `191 passed in 1.12s`. Not pushed; ready for mutation.
- **07.12.2026 06:20** Development agent (MKC-507): sub-issues #550 to #553 created, linked to #507 and set to `In progress`; items 1–4 built test-first (`_lines`/`_join_continuations` Docker-style join, `_without_shell_comment`, the sense-prefix branch of `_refused_flag`, `_without_env_prefix`); own tests in `test_check_containers_507_dev.py`; rows 252–254, the row 213 (4) and 214 amendments, the runbook line and the backlog entry written. Container tests `182 passed in 1.20s`. Not pushed.
- **07.12.2026 06:06** Test agent (MKC-507): header switched to MKC-507 (branch `mkc-507-upgrade-rule-gaps` from `main` `c059dea`, decisions 252–254); MKC-520 moved to its history (PR #539 merged 05:59 as `c059dea`). Red tests `backend/tests/test_check_containers_507.py` (items 1–4, G-3): `13 failed, 10 passed in 0.37s`; the existing container tests `116 passed in 0.94s`. Not pushed.
- **07.12.2026 05:46** Development agent (MKC-520): the full gate on `0b192569` passed: `=== 4986 passed, 10 skipped, 32 deselected, 7 warnings in 857.72s (0:14:17) ===`, `pre-PR gate: all steps passed`; commits over 200 lines: `3705193` 372 lines (disclosed). Next: the docs-only gate on this commit, push, the PR #539 body ("Review round 2"), `--pr 539`, #520 to `Testing`.
- **07.12.2026 05:29** Development agent (MKC-520): lane G holds the gate slot; `main` unchanged (`cfcc1bf`), no merge. Docs-fresh pass: rows 249 and 250 now name the round 2 test files (`test_workflow_checks_520_r2.py`, `test_workflow_checks_520_r2_mutation.py`), and row 249 (5) loses a code span with a trailing space (markdownlint MD038); markdownlint fix in the round 2 mutation record (a code span with a trailing space); the rest matches the head. Next: the full gate.
- **07.12.2026 05:15** Test agent (MKC-520): mutation pass on the G-17 rule (`bc7f4809`): 7 tried, 5 killed, 2 survived (R3, R4), both closed by gap tests in `backend/tests/test_workflow_checks_520_r2_mutation.py`; `307 passed in 14.77s`. Not pushed.
- **07.12.2026 05:10** Development agent (MKC-520): G-17 built (`scripts/check_workflows.py`: `QUOTED_KEY` now also after `{` or `,` and after a `?` key, `COMPLEX_KEY`, `ANCHOR_OR_ALIAS`, in `_unread_yaml_problems`, run on the whole of `restore-test.yml` and of `ci.yml` (named under the gate job); the job-level quoted-key check folded into it); `python scripts/check_workflows.py` exits 0 on the real files; `tests/test_workflow_checks_*.py`, `tests/test_restore_test_60*.py`, `tests/test_docs_520.py`: `325 passed, 7 deselected in 27.13s`. Rows 249 and 250, the backlog's rulings line, "For the status doc" and "Next steps" updated; the 01:32 log entry moved to its place (notes 1 and 2). Not pushed; ready for the test agent's short mutation pass.
- **07.12.2026 05:06** Development agent (MKC-520): review round 2 FAIL (comment 7471393017): F1–F4 closed, one new finding R2-1 (quoted keys after `{` or `,`, `?` complex keys and anchors/aliases hide `shell:`/`needs:`/`defaults:`). Ruling G-17 copied. Red tests `backend/tests/test_workflow_checks_520_r2.py` from the reviewer's probes: `15 failed, 3 passed in 1.58s` (the 3 passing are guards: shell text and a quoted value with a colon are not refused). Not pushed.
- **07.12.2026 05:05** Review round 2 (Fable): FAIL, comment 7471393017 (04:05:00Z): F1–F4 closed; R2-1 open.
- **07.12.2026 04:51** Development agent (MKC-520): after the docs-only gate on `e0069dbb` (exit 0): pushed (CI's `ci` run on `e0069dbb` created 03:51:17Z); the PR #539 body updated (head, 24 commits, the merge `13ba83aa`, the gate output); `pr_docs_report.py --pr 539` exit 0; #520 in `Testing`; GitHub: `MERGEABLE`.
- **07.12.2026 04:50** Development agent (MKC-520): the full gate on `89facdd0` passed: `=== 4966 passed, 10 skipped, 32 deselected, 7 warnings in 834.57s (0:13:54) ===`, `pre-PR gate: all steps passed`; commits over 200 lines: `3705193` 372 lines (disclosed). Next: the docs-only gate on this commit, push, the PR #539 body, `--pr 539`.
- **07.12.2026 04:34** Development agent (MKC-520): the coordinator merged `main` (PR #540) as `13ba83aa` (04:33:56); section 18's new rows conflicted and were kept in number order (246–248, then 249–251). Checked: rows 221, 228, 229, 249, 250 and 251 byte-equal to `5b148940`, every row 243–251 has its four cell bars, no conflict marker. A full gate runs again (other lanes' code came in). Not pushed.
- **07.12.2026 04:32** Development agent (MKC-520): the full gate on `0ecd57ee` passed: `=== 4943 passed, 7 skipped, 32 deselected, 7 warnings in 836.03s (0:13:56) ====`, `pre-PR gate: all steps passed`; commits over 200 lines: `3705193` 372 lines (disclosed). Next: the docs-only gate on this commit, push, the PR #539 body ("Review round 1" section), `--pr 539`, #520 to `Testing`.
- **07.12.2026 04:16** Development agent (MKC-520): the coordinator merged `main` (PR #532) as `ec83edd9` (04:16:15), no conflicts. Docs-fresh pass on the round 1 lines: rows 249 and 250 now name the round 1 gap file `test_workflow_checks_520_r1_mutation.py`; the rest (rows 221, 228, 229, 249–251, the runbook section, the backlog entry, this file) matches the head; markdownlint on this file: 0 errors. Not pushed.
- **07.12.2026 04:09** Test agent (MKC-520): mutation pass on the round 1 fixes (`7a19fe48`): 14 tried, 3 killed, 11 survived (8 closed by gap tests in `backend/tests/test_workflow_checks_520_r1_mutation.py`, 3 equivalent); `287 passed in 15.06s`. Not pushed.
- **07.12.2026 03:57** Development agent (MKC-520): round 1 docs: rows 249 and 250 rewritten (titles no longer claim "no known false pass"; exact gate command, fail-closed reading, regex not PyYAML with the reason, known limits), row 221's amendment names the exact command and G-12, the backlog's MKC-520 rulings line names G-13 to G-15, "For the status doc" and "Next steps" updated, this log brought up to date (G-16). Not pushed.
- **07.12.2026 03:56** Development agent (MKC-520): `7a19fe48` (03:56:43): `GATE_COMMAND` (G-13), `_layout_problems` (G-14), the cron continuation (G-15); the test agent's `test_errexit_left_on_passes` now `test_any_set_line_before_the_gate_is_refused` (reason: G-13). `299 passed, 7 deselected in 24.39s`. Not pushed.
- **07.12.2026 03:52** Development agent (MKC-520): `67f22669` (03:52:33): round 1 red tests `backend/tests/test_workflow_checks_520_r1.py`, `17 failed, 2 passed in 1.99s`; rulings G-13 to G-16 copied. Not pushed.
- **07.12.2026 03:49** Review round 1 (Fable): FAIL, comment 7470197169 (02:49:53Z): F1 to F4, notes 1 to 4; #520 back to `In progress` (the coordinator).
- **07.12.2026 03:33** Development agent (MKC-520): the full gate on `08256564`: `=== 4889 passed, 7 skipped, 32 deselected, 7 warnings in 808.01s (0:13:28) ====`; `8d139864` (03:33:50) records it; the docs-only gate on it exit 0; pushed; the PR #539 body updated; `pr_docs_report.py --pr 539` exit 0.
- **07.12.2026 03:19** Development agent (MKC-520): `08256564` (03:19:11): the merge `d4400447` logged; rows 221, 228, 229, 249–251 byte-equal to `49b7bf28` after it.
- **07.12.2026 03:07** The coordinator merged `main` (PR #533) as `d4400447` (03:07:39); section 18's new rows conflicted, both kept in number order.
- **07.12.2026 03:01** Development agent (MKC-520): PR #539 opened (`createdAt` 02:01:12Z), `Closes #520`, assignee `qamran`; #520 to `Testing`; `49b7bf28` (03:01:42) records it; the docs-only gate exit 0; pushed; body updated; `--pr 539` exit 0.
- **07.12.2026 02:59** Development agent (MKC-520): the full gate on `20310927`: `=== 4853 passed, 7 skipped, 32 deselected, 7 warnings in 822.70s (0:13:42) ====`; `5253c2af` (02:59:55) records it; the docs-only gate on it exit 0.
- **07.12.2026 02:44** Development agent (MKC-520): `20310927` (02:44:52): docs-fresh pass (the backlog names G-9 to G-12, rows 249 and 250 the gap file), markdownlint fixes in this file.
- **07.12.2026 02:43** The coordinator merged `main` (PR #534) as `9b414a13` (02:43:42), no conflicts.
- **07.12.2026 01:32** Test agent (MKC-520): mutation pass on `88339953`: 20 tried, 17 killed, 3 survived (M3, M13c, M18); gap tests in `backend/tests/test_workflow_checks_520_mutation.py`; `260 passed in 12.56s`. Not pushed.
- **07.12.2026 01:24** Development agent (MKC-520): `88339953` (01:24:53): G-12 (`set +e`, `set +o errexit` in the gate step) red then green; rulings G-9 to G-12 copied; `270 passed, 7 deselected in 22.76s`.
- **07.12.2026 01:21** Development agent (MKC-520): `41a0cb9d` (01:19:11) a red test for a cron in non-ASCII digits, `3d2ac664` (01:21:51) the fix (`[0-9]`) and row 229 naming decision 249; `473 passed, 7 deselected in 129.81s` on every test file that reads the edited docs.
- **07.12.2026 01:16** Development agent (MKC-520): `062dbcd8` (01:11:29) red tests for G-6, G-8 and continuation lines (`19 failed, 4 passed in 1.31s`), `eab850e7` (01:13:59) the check rules (items 1, 2, 4), `f07830c1` (01:16:21) the runbook (items 3, 5), rows 249–251 and the backlog; the three MKC-520 files `65 passed in 3.49s`.
- **07.12.2026 01:06** Test agent (MKC-520): red head `37051936` (01:06:34); the red run on it: `36 failed, 6 passed in 2.33s`. Not pushed.
- **07.12.2026 01:06** Test agent (MKC-520): this file's header switched to MKC-520 (MKC-60 moved to history: PR #517 merged 06.12.2026 17:03 as `77b7d25`), the lane brief's rules and rulings G-1 to G-5 copied; red tests written: `backend/tests/test_workflow_checks_520.py` (items 1, 2, 4) and `backend/tests/test_docs_520.py` (items 3, 5), `36 failed, 6 passed in 2.14s`. Not pushed.
- **06.12.2026 15:25** Test agent (MKC-60): red head `9e14f522` (15:24:55); the red run on it: `51 failed, 3 passed, 5 errors in 2.48s`. Not pushed.
- **06.12.2026 15:24** Test agent (MKC-60): gap tests after the advisor's review: a failed restore fails the job (no `continue-on-error`, no `if:` or `||` on the script step, the job's `if:` exactly the home guard), `MKC_RESTORE_DIR` holds the dump while `docker` runs, the failed listing and download tests prove the requests, only the latest dump is downloaded; `${{ always() }}` accepted. Red run: `51 failed, 3 passed, 5 errors in 1.70s`. Not pushed.
- **06.12.2026 15:21** Test agent (MKC-60): red commit `1195e35` (15:21:25); the red run on it: `48 failed, 3 passed, 5 errors in 1.84s`. Not pushed.
- **06.12.2026 15:20** Test agent (MKC-60): red tests written: `backend/tests/test_workflow_checks_60.py` and `backend/tests/test_restore_test_60.py`, `48 failed, 3 passed, 5 errors in 5.30s`, every failure a missing file; this file's header switched to MKC-60 with the brief's rules and rulings G1–G8; MKC-497's state moved to its history section below.
- **06.12.2026 10:34** Development agent (MKC-497): the full gate on `a714a23` passed (`=== 4148 passed, 5 skipped, 24 deselected, 7 warnings in 660.70s (0:11:00) ====`; `pre-PR gate: all steps passed`); `pr_docs_report.py --body` exit 0; `a714a23` pushed; the PR body updated (head, commits with both coordinator merges, "Review round 1 fixes" with the refused forms and the listed limits, the gate output); `pr_docs_report.py --pr 504` exit 0; `#497` set to `Testing`.
- **06.12.2026 10:21** Development agent (MKC-497): the coordinator granted the gate slot; docs-fresh pass over the fix's doc lines (row 213, row 214, the docstring, the backlog's "As built" line, this file) against the head: nothing drifted. The full gate runs on this commit.
- **06.12.2026 10:21** Coordinator (MKC-497): merged `main` (PR #505, MKC-490) into the branch on top of `1ac3571` as `dc5b0c4` (10:21:14); conflicts only in design section 18 (rows 210–212 before 213–215) and the backlog (MKC-490 before MKC-497).
- **06.12.2026 09:51** Development agent (MKC-497): G7's docs: row 213 ((0) unquoting and case, (3) `-o=X`, (4) `-o` settings outside the listed keys, `$VAR` and `; true` added; the quoted-value limit dropped), row 214 (indented `FROM`), the module docstring, the backlog's "As built" line and this file's "Known limits". Fix ready; no gate, no push.
- **06.12.2026 09:49** Development agent (MKC-497): the review round 1 fix (G7) built red first: F1 `-o=X`, F2 shell-unquoting, F3 case-insensitive long options, note 1 indented `FROM`; `116 passed`. Docs next; no gate, no push until the slot is granted.
- **06.12.2026 09:15** Coordinator (MKC-497): merged `main` (PR #503) into the branch as `4fc9599` (09:15:04). Review round 1 on `4fc9599`: FAIL (comment 7454628236: F1–F4 on item 1; items 2 and 3 met); `#497` back to `In progress`.
- **06.12.2026 09:10** Development agent (MKC-497): docs-fresh pass over every touched doc line, this file and the PR body draft against `5a5c095`: nothing drifted. The full gate on `5a5c095` passed (`=== 4079 passed, 5 skipped, 24 deselected, 7 warnings in 737.54s (0:12:17) ====`; `pre-PR gate: all steps passed`); `pr_docs_report.py --body` exit 0; `5a5c095` pushed; the PR opened (GitHub `createdAt` 08:10:16Z, 09:10:16 CET), assigned to `qamran`; `#497` set to `Testing`.
- **06.12.2026 08:42** Development agent (MKC-497): the advisor's review found a false pass left (`apt-get -y -qs upgrade`); clusters of short flags, `=value` flags, help/version and `Print-URIs` now refused (red first); decision 213 and the backlog's entry updated; the runbook's section heading restored (ruling G4 grants only the bullet). Note for the PR body: `a647e94` (a docs commit) also carries a one-line E501 wrap of a message in `scripts/check_containers.py`. `93 passed` across the check_containers test files.
- **06.12.2026 08:39** Development agent (MKC-497): built test-first: the upgrade rule reads `apt-get`'s sub-command and refuses the simulate, download-only and stop forms (decision 213), the runtime stage must be the last stage (decision 214), the runbook bullet says what to do; design rows 213 and 214 (215 not used), the backlog's entry. `82 passed` across the check_containers test files. Ready for the gate; no gate run, no push.
- **05.12.2026 14:59** Development agent (MKC-494): the full gate on `e31ef8b` passed (`=== 4005 passed, 5 skipped, 24 deselected, 7 warnings in 681.31s (0:11:21) ====`; `pre-PR gate: all steps passed`); `e31ef8b` pushed; PR #496 opened (GitHub `createdAt` 13:56:07Z, 14:56:07 CET); `pr_docs_report.py --body` and `--pr 496` exit 0; `#494` set to `Testing`. The coordinator's docs-drift pass found the 14:43 entry calling that gate "docs only"; it was a full gate, fixed in this commit.
- **05.12.2026 14:43** Development agent (MKC-494): the full gate on `290fc71` failed only `docs: markdownlint` (`handoff/lane-g.md:79:188 MD038/no-space-in-code`, the mutation table's W4 row; `4005 passed, 5 skipped, 24 deselected, 7 warnings in 669.67s (0:11:09)`); the code span fixed, the gate runs again on this head (a full gate: the failed gate left no green marker). The PR is opened after it and `#494` set to `Testing`.
- **05.12.2026 14:31** Development agent (MKC-494): docs-fresh pass over every touched doc line, this file and the PR body draft against the head: the backlog's `Test:` line now names the dev cases and the gap tests; nothing else drifted. This commit is the head the gate runs on and the one pushed; the PR is opened after it and `#494` set to `Testing`.
- **05.12.2026 14:30** Test agent (MKC-494): mutation pass on `5aec613`: 20 mutants tried, 19 killed (12 by the red and dev tests, 7 by the new gap tests in `backend/tests/test_mutation_gaps_494.py`), 1 survived (W4, equivalent); each reverted, none committed. The four 494 files: `48 passed`.
- **05.12.2026 14:24** Development agent (MKC-494): a `RUN` with a quote left open in an `&&` piece (`echo "x && apt-get upgrade -y && y"`) no longer passes (own red cases first); the runbook's unrun `apt-cache policy` step removed; ADR 002 no longer says `publish` pushes once per commit; design row 195 names the known limits; this file's header, numbers and known limits.
- **05.12.2026 14:19** Development agent (MKC-494): ADR 002 (item 4 trade-off; item 5 frontend image not scanned), the runbook's "Image scan and security updates", design section 18 rows 194–196, the backlog's `### MKC-494` entry; code complete, the mutation pass next (no gate, no push yet).
- **05.12.2026 14:17** Development agent (MKC-494): `no-cache-filters: runtime` on the `image` job's multi-arch build and the `publish` job's build in `ci.yml` (ruling 2; the input is in `docker/build-push-action`'s `action.yml` at the pinned `c3c9e26`: "Do not cache specified stages"); `cd.yml` has no build-push step. `scripts/check_workflows.py` (`build_cache_problems`) refuses a backend build-push step with `cache-from` and no `no-cache-filters` naming `runtime`. `tests/test_workflow_checks_494.py` green with the older workflow-check files: `230 passed in 10.30s`.
- **05.12.2026 14:17** Development agent (MKC-494): `scripts/check_containers.py` reads the runtime stage (`FROM ... AS runtime` to the next `FROM`) and needs one `RUN` with update, upgrade (`apt-get` with `upgrade` and `-y`, no simulate flag), the `postgresql-client-17` install and the lists' removal, in order (ruling 3); a missing marker is named; the docstring lists the rule (ruling 4). `tests/test_check_containers_494.py`: `24 passed in 0.23s`.
- **05.12.2026 14:11** Test agent (MKC-494): branch `mkc-494-image-scan-followups` cut from `origin/main` `9019c1c`; the MKC-492 block moved to its history section; red tests `backend/tests/test_check_containers_494.py` and `backend/tests/test_workflow_checks_494.py`: `uv run pytest tests/test_check_containers_494.py tests/test_workflow_checks_494.py -q` gives `24 failed, 13 passed` (15 and 9 red; 9 and 4 green guards). No red test for items 4 and 5 (docs).
- **05.12.2026 13:15** Coordinator (MKC-492): review round 1 FAIL (F1: this file did not record the PR or the move to `Testing`); `#492` back to `In progress`. Non-blocking notes 1–5 (ADR 002 sentence, scanned vs published image drift, the check's false passes, the docstring, the unscanned frontend image) go to the coordinator's follow-ups.
- **05.12.2026 13:03** Coordinator (MKC-492): `4beeb92` pushed (13:03:29); CI on it green, `image`'s grype step passed; review started.
- **05.12.2026 13:01** Coordinator (MKC-492): `d4dae65` pushed (13:00:59); the PR opened (GitHub `createdAt` 13:01:01); `pr_docs_report.py --pr` exit 0; `#492` to `Testing` (13:01:20).
- **05.12.2026 13:02** Coordinator (MKC-492): the docs-drift pass on `d4dae65` found three lines: the CVE count (nine, not seven, in run 47500343816's `image` log), "State at the merge (MKC-448)" holding the state at the push, and the MKC-448 header lines lost in the restructure; all fixed. Issue #492's body lists the nine CVEs too.
- **05.12.2026 12:48** Coordinator (MKC-492): the first gate failed `check_handoff.py` (`handoff/lane-g.md: missing section '## In progress'`; 5 failed, 3952 passed); this file keeps its `## In progress`, `## Next steps` and `## Recent log` sections again.
- **05.12.2026 10:00** Coordinator (as lane G's development agent): MKC-492 opened, branch cut from `feab982`; red check `436889e`; the Dockerfile fix, the backlog entry and this file. Next: the gate, the PR.
- **04.12.2026 12:36** Lane agent (MKC-448): `02861a0`, the lane state at the push: `#448` in `Testing`, the PR open; the full gate at `a9079a7` passed (`=== 3749 passed, 5 skipped, 24 deselected, 6 warnings in 647.12s (0:10:47) ====`; `pre-PR gate: all steps passed`); the gate on `02861a0` took the docs-only path. Then the coordinator's docs-drift pass (FOUND): the `test_executor.py:192` follow-up and this log, fixed in the next commit.
- **04.12.2026 12:32** Lane agent (MKC-448): PR #449 opened (GitHub `createdAt` 12:32:39, head `a9079a7`); `pr_docs_report.py --body` and `--pr 449` exit 0; `#448` set to `Testing`.
- **04.12.2026 12:19** Lane agent (MKC-448): `a9079a7`, design section 18 row 168 "not used", the backlog's `### MKC-448` entry, the timer list with reasons; the full gate ran on this head.
- **04.12.2026 12:17** Lane agent (MKC-448): `e076ee1` (SIGTERM from the first `run_once`) and `8268c0a` (the outage test's shutdown on the first wait).
- **04.12.2026 12:16** Lane agent (MKC-448): `44b8cfc`, the heartbeat test's ageing driven by the heartbeat thread's writes.
- **04.12.2026 12:15** Lane agent (MKC-448, test and development agent, ruling 3): `f2c83d2`, the red race tests (`3 failed, 1 warning in 16.51s` on the timer forms).
- **04.12.2026 12:08** PR #447 (MKC-402) merged as `8410f41`; MKC-448's branch is cut from it.
- **04.12.2026 11:50** Lane agent (MKC-402): the coordinator's docs-drift pass on head `0da4a1f` (FOUND): "In progress" now gives MKC-402 as `Testing` with PR #447 open; "State at the merge (MKC-439)" no longer names the round 1 re-check or the sub-issues as `Testing` (#443 to #445 are closed and `Done`); the heartbeat follow-up names MKC-448 (`#448`).
- **04.12.2026 11:46** Lane agent (MKC-402): the gate at `d9f8cdc` passed (`pre-PR gate: all steps passed`; `3746 passed, 5 skipped, 24 deselected, 6 warnings in 644.66s (0:10:44)`); the PR body check exits 0. This commit (only this file) goes with the push, the PR and `#402` to `Testing`.
- **04.12.2026 11:34** Lane agent (MKC-402): the gate at `2bb8d5c` failed only on `backend: pytest` (`1 failed, 3745 passed, 5 skipped, 24 deselected, 7 warnings in 625.22s (0:10:25)`): `tests/worker/test_heartbeat.py::test_worker_refreshes_heartbeat_on_every_poll`, a timer race, not this branch's change; alone it gave `8 passed` three times. Follow-up listed above; the gate runs again on this head.
- **04.12.2026 11:22** Lane agent (MKC-402): design section 18 row 167 "not used" (tests only); the backlog's new `### MKC-402` entry. Next: the docs-fresh pass, the gate on this head, the body check, the push and the PR.
- **04.12.2026 11:21** Lane agent (MKC-402, test and development agent, ruling 3): tests for N10 (an uncommitted rename), N11 (real deletions, uncommitted and committed; the old `deleted` case removed) and N12 (a failing git call, a `git` stub) in `backend/tests/test_pre_pr.py`; 10 hand mutants of `scripts/pre_pr.sh` tried, 10 killed, each reverted; `44 passed` on the unmutated head. PR #446 (MKC-439) merged 04.12.2026 10:46 as `28a2ca5`; its sections are history below.
- **04.12.2026 10:39** Development agent: review round 1 (Fable, 10:37) FAIL, F1: ADR 002 line 70, the decision 45 paragraph's opening, now says the pattern added the previews until decision 163 and production's value is empty since decision 164. The rest of ADR 002 and the runbook re-read: the other preview lines are history or describe the still-set preview environment variables (decision 163 (5)). Note 1: decision 165 (2) names the limit that `GITLEAKS_GIT` skips only flags without a separate value (`gitleaks --config x.toml git .` is not matched; on a copy of `ci.yml` the checker still gives "needs exactly one gitleaks scan step"). `#439` back to `Testing` after the push.
- **04.12.2026 10:23** Development agent: the gate at `f8da2bd` passed (`pre-PR gate: all steps passed`; `3738 passed, 5 skipped, 24 deselected, 6 warnings in 786.70s (0:13:06)`); branch pushed, PR #446 opened 04.12.2026 10:19, `#439` and `#443` to `#445` set to `Testing`; `pr_docs_report.py --body` and `--pr 446` exit 0. Docs-drift fixes (the coordinator's pass on `f8da2bd`): this file's state and next steps; decision 165 (2) names `GITLEAKS_GIT` as the regex, not as a spelling.
- **04.12.2026 10:04** Development agent: the gate at `d6fd9c7` failed only on markdownlint (`Summary: 1 error(s)`, MD038 in the 09:50 entry below, which quoted the bad code span itself); the entry now describes it in words. `git ls-files -z '*.md' | xargs -0 npx --yes markdownlint-cli2@0.18.1` is run before the next gate.
- **04.12.2026 09:50** Development agent: the gate at `8b39983` failed only on markdownlint (`Summary: 2 error(s)`, MD038 on a code span of `gitleaks git` with a trailing space inside it, in decision 165 and in the red-test notes above); both now say "`gitleaks git` with one space". `npx --yes markdownlint-cli2@0.18.1` on the six changed docs: `Summary: 0 error(s)`. Next: the gate on this head.
- **04.12.2026 09:35** Development agent: MKC-439 item 5 (the branch's last commit, ruling 2): the 0x08 byte in `handoff/lane-b-next.md` is the escape it meant, with one log line there and its stamp bumped. "Built for MKC-439", "For the status doc" and "Follow-ups" written; items 1 to 6 built, no test agent test changed. Next: the gate on this head, the push and the PR.
- **04.12.2026 09:34** Development agent: MKC-439.3 docs: decisions 164 (production `MKC_CORS_ORIGIN_REGEX` empty; amends 45 and 163 (3)) and 165 (the workflow-check gaps; amends 161 (1), (2) and (4)) in design section 18, 166 "not used"; decisions 45, 161 and 163 name their amendment; design section 13's CORS line; ADR 002 line 33, the decision 45 paragraph, "Clerk instance" and the "Production-only Vercel" decision 45 line in the past tense for previews (item 4); the runbook's "Change a setting or a secret" gets the VM step for `/etc/mkc/values.yaml` (the coordinator's, after the merge) and the Clerk "Allowed sites" line; the backlog's new `### MKC-439` entry.
- **04.12.2026 09:31** Development agent: MKC-439.1 item 1 in `scripts/check_workflows.py`: a pipe after a Vercel CLI install (`| cat`, `2>&1 | tee`, `|& cat`) is refused, every pipe even behind `set -o pipefail` (coordinator answer 7: one simple rule); `gitleaks git` is matched in any spelling (`GITLEAKS_GIT`) for the repeated `--log-opts` rule, the scan step and the self-test's scans; the `git init` rule reads the command's operands (`_git_init_args`: value options and redirects skipped, the command ends at `;`, `&&`, `||`, `|`, `&`): one target under `/tmp/`, not the gitleaks binary's path, a `--separate-git-dir` only under `/tmp/`, so `git init -q -b main /tmp/rangetest > /dev/null` is accepted (answer 7). New `backend/tests/test_workflow_checks_439_dev.py` (12 cases). The eight files that import `check_workflows`: `181 passed in 9.29s`; `test_workflow_checks_439_dev.py`: `12 passed in 0.10s`; `python scripts/check_workflows.py` exit 0.
- **04.12.2026 09:29** Development agent: MKC-439.3 item 3: `deploy/vm/values-production.yaml` sets `MKC_CORS_ORIGIN_REGEX: ""` with a comment naming decisions 163 and 164; `scripts/check_helm.py` refuses a non-empty production pattern (`_env_value` reads the `env:` value, quotes and a trailing comment stripped); the regex comments in `.env.example` and `config.py` no longer name previews. New `backend/tests/test_check_helm_cors_439.py` pins the value reader. `uv run pytest tests/test_check_helm_cors_439.py tests/test_production_cors_regex.py -q`: `15 passed in 0.32s`; `python scripts/check_helm.py` exit 0.
- **04.12.2026 09:27** Development agent: MKC-439.2 item 2: `Outage.restore_on_wait(worker)` in `tests/worker/test_outage.py` restores the database on the worker's first wait after the cut (its probe has failed by then); `test_tracing.py::test_an_outage_the_worker_waits_out_leaves_a_row` and `test_outage.py::test_database_unavailable_sets_waiting_and_resumes` use it, no timer (coordinator answer 6). New `test_the_outage_is_seen_after_a_slow_first_probe` in `test_outage.py` runs the outage test with a 1.5 s first probe. `uv run pytest tests/worker/test_outage.py tests/worker/test_tracing_outage_race.py tests/worker/test_tracing.py -q`: `9 passed in 22.06s`.
- **04.12.2026 09:24** Development agent: MKC-439 sub-issues `MKC-439.1` (`#443`), `MKC-439.2` (`#444`), `MKC-439.3` (`#445`) created (assigned, project 1, parent `#439`, `In progress`); coordinator answers 6 to 9 copied into the rulings. MKC-439.2 item 6: `backend/tests/helpers/cli.py` (`strip_ansi`, any CSI escape) replaces the inline `re.sub` in `tests/eval/test_e4_cli.py` and `test_e7_cli.py`. `uv run pytest tests/test_cli_output_helper.py tests/eval/test_e4_cli.py tests/eval/test_e7_cli.py -q`: `20 passed in 34.93s`.
- **04.12.2026 09:18** Test agent: MKC-439 item 6 red tests in `backend/tests/test_cli_output_helper.py`: `3 failed, 7 errors in 0.34s` (no `tests.helpers.cli`; the inline `re.sub` in `test_e4_cli.py` and `test_e7_cli.py`). All four files: `22 failed, 9 passed, 7 errors in 6.42s`. Red tests done; next the development agent.
- **04.12.2026 09:18** Test agent: MKC-439 item 3 red tests in `backend/tests/test_production_cors_regex.py`: `4 failed, 2 passed in 0.34s` (the production pattern is set; no decision 164 to 166 in the values file; `check_helm.py` has no rule; the old preview phrases in `.env.example` and `config.py`).
- **04.12.2026 09:18** Test agent: MKC-439 item 2 red tests in `backend/tests/worker/test_tracing_outage_race.py` (lane DB `mkc_lane_g`): `2 failed in 4.02s`, CI's failure of run 47234111270 reproduced with a slow first probe. The 09:18 entry below first read 08:18 (a `date` in UTC); fixed here.
- **04.12.2026 09:18** Test agent: MKC-439 started on `mkc-439-ci-followups` (from `main` `1a6a223`); header rewritten with the coordinator's rulings, MKC-431 (PR #434 merged 04.12.2026 01:15 as `f2c886d`) moved to history. Item 1 red tests in `backend/tests/test_workflow_checks_439_gaps.py`: `13 failed, 7 passed in 0.75s`; the three older workflow-check files: `62 passed in 1.11s`.
- **04.12.2026 00:56** Development agent: MKC-431 docs-drift fixes (the coordinator's pass on `7df69e4`): ADR 002's decision 45 sign-in rule and decision 46 version-warning line, design section 13's Clerk line, the `VersionWarning.tsx` comment and its test's name no longer speak of previews as current (behaviour unchanged). `npm run lint` and `npm run typecheck` exit 0; `npx vitest run src/components/VersionWarning.test.tsx`: `Tests  5 passed (5)`.
- **04.12.2026 00:52** Development agent: MKC-431: the gate at `2ebaac6` exited 0 (`3551 passed, 5 skipped, 24 deselected, 6 warnings in 518.78s (0:08:38)`); branch pushed, PR opened, `#431`, `#432`, `#433` set to `Testing`. Docs-fresh fix: ADR 002's CD "Frontend:" paragraph put the per-PR previews in the past tense; this file's state and next steps say the PR is open.
- **04.12.2026 00:39** Development agent: MKC-431 docs-fresh pass: decision 163 named the runbook's "Server setup" for the project's `createDeployments` switch; the line is in "Deploy and rollback" ("Vercel previews"); fixed in the decision row and this file.
- **04.12.2026 00:39** Development agent: MKC-431.2 docs: decision 163 (amends 18; decision 45's `MKC_CORS_ORIGIN_REGEX` kept with the reason, decision 31's Clerk preview check stands as history), ADR 002 "Production-only Vercel", design section 13, the runbook's preview lines, the backlog entry; "For the status doc" and three follow-ups in this file. `uv run pytest tests/test_vercel_production_only.py -q`: `23 passed in 0.18s`.
- **04.12.2026 00:38** Development agent: MKC-431.2: the test agent's decision-163 test held two literal backspace bytes where `\b` was meant; each is now the escape (reason in "Built for MKC-431"). The same bytes in this file's MKC-391 history are fixed too.
- **04.12.2026 00:36** Development agent: sub-issues MKC-431.1 (#432) and MKC-431.2 (#433) created (board, parent #431, assigned, `In progress`). MKC-431.1: `vercel.json` sets `"deploymentEnabled": false`; `check_vercel.py` refuses any other value; `21 passed`, 2 failed (the docs tests, for MKC-431.2).
- **04.12.2026 00:32** Test agent: MKC-431 started on `mkc-431-vercel-production-only` (from `main` `7e9c0db`); header rewritten, MKC-391 (PR #424 merged 03.12.2026 20:46 as `4f694bd`) moved to history; red tests in `backend/tests/test_vercel_production_only.py`: `12 failed, 11 passed in 0.64s`.
- **03.12.2026 20:30** Development agent: docs-drift fix: MKC-310 and MKC-360 moved from "In progress" to "Done" (PR #390 merged 03.12.2026 12:39 as `21ed5ea`, #310 and #387–#389 closed; PR #379 merged 03.12.2026 10:23 as `0d9902f`, #360 and #370–#372 closed, times from `gh`); their wave 10 sections stay below "Done" as history. Only MKC-391 is in progress.
- **03.12.2026 20:15** Development agent: MKC-391 docs-fresh pass: "Mutation follow-up fixes" lists the known limits of the `git init` rule (a redirect, `--template`, `--separate-git-dir`) as a follow-up; markdownlint on this file and the design doc: `Summary: 0 error(s)`.
- **03.12.2026 20:12** Development agent: MKC-391 mutation follow-ups fixed: `GITLEAKS_INIT` reads the `git init` command's own target (it stops at `&&`, `;`, `||`, `|`), and `VERCEL_CLI_NEGATED` refuses a negated install condition (`if !`) with its own problem line. The eight test files (the three gaps files, the three Vercel CLI files, the two gitleaks files): `171 passed in 23.05s`; `python scripts/check_workflows.py` exit 0. Decision 161 (1) and (4) updated.
- **03.12.2026 20:11** Development agent: MKC-391 mutation follow-ups, red tests in `backend/tests/test_workflow_checks_wave10_gaps_dev.py`: a `/tmp/` path after the `git init` command (`&&`, `;`, `||`, `|`) must not count, a `/tmp/` target before another command must be accepted, and a negated install condition (`if !`) must give a line containing `negated` and `if !`. `uv run pytest tests/test_workflow_checks_wave10_gaps_dev.py -q`: `14 failed, 12 passed in 0.40s`.
- **03.12.2026 20:08** Test agent: MKC-391 docs-fresh pass: the backlog's `### MKC-391` test line names the gap-test file `test_workflow_checks_391_gaps.py`. The gate on the gap-test commit exited 0 (`3196 passed, 5 skipped, 24 deselected, 6 warnings in 510.84s (0:08:30)`).
- **03.12.2026 19:57** Test agent: mutation pass for MKC-391 (capped at 20 mutants): 20 tried, 12 killed, 8 survived (all gaps); gap tests `backend/tests/test_workflow_checks_391_gaps.py` (17 cases) leave 20 killed, 0 survived. No production code changed. Two follow-ups listed in "Mutation pass (MKC-391)".
- **03.12.2026 19:37** Development agent: MKC-391.2: a grace of 0 is refused too. GNU `timeout` reads `-k 0` as no kill (`timeout -k 0 1s` on a shell that ignores SIGTERM and sleeps 4 s: exit 124 after 4 s, Git Bash), so `-k 0`, `0s` and `00m` give the `-k` line. Red first (`3 failed, 8 passed` in the dev test file); the seven files now: `139 passed`. Decision 161 (3) says so.
- **03.12.2026 19:34** Development agent: MKC-391.1 fix: the line-break join in `gitleaks_problems` and its test both held a backslash and the letter n, not a line break (an escaping slip in the first commit), so the test passed without proving the rule. Now the join is a regex on a backslash and a real line break, and the test (a real line break in the job text) is red against the old line (`1 failed, 7 passed`) and green now (`8 passed`).
- **03.12.2026 19:33** Development agent: MKC-391.3: decision 161 in the design doc section 18 (rows 133 and 134 point to it); the backlog section `### MKC-391`; this file ("Built for MKC-391", "For the status doc"). The status doc is left to the coordinator.
- **03.12.2026 19:32** Development agent: MKC-391.2: `cd.yml`'s `Vercel CLI (pinned)` step runs each attempt as `timeout -k 10s 5m npm install ...`. `vercel_cli_problems` requires `-k <grace>` on every inner timeout, counts the grace towards the attempt when it compares both attempts with the step's `timeout-minutes`, and requires each install to be the condition of an `if ...; then`. `python scripts/check_workflows.py` exit 0; the two gaps files, the three Vercel CLI files and the two gitleaks files: `136 passed`. Changed test: `GOOD` in `test_vercel_cli_retry_mutants.py` uses `timeout -k 10s {t}` (reason below).
- **03.12.2026 19:32** Development agent: sub-issues MKC-391.1 to 391.3 (#403–#405) created (board, parent #391, assigned, `In progress`). MKC-391.1: `gitleaks_problems` refuses a `gitleaks git` line with a repeated `--log-opts` (also over a `\` line break); `_range_self_test_problems` reads the path from the `git init` line (its last word must be `/tmp/<name>`), so `/tmp/gitleaks` no longer satisfies the rule. Cases 1 and 2 green; cases 3 and 4 wait for MKC-391.2 (`7 failed, 75 passed` on the two gaps files and the two gitleaks files).
- **03.12.2026 19:26** Test agent: MKC-391 started on `mkc-391-workflow-checks` (from `main` `1371dae`); red tests for the four cases in `tests/test_workflow_checks_wave10_gaps.py` and the shell test; `18 failed, 110 passed`.
- **03.12.2026 11:41** Test agent: docs-drift fix: the 10:33 entry said decision row 134 was already on `main`; only the status doc's number row was, the design doc row is added in this branch.
- **03.12.2026 11:31** Test agent: the gate at `32aa967` failed only ruff on the new gap-test file (an unused `noqa`, formatting); fixed in the next commit.
- **03.12.2026 11:24** Test agent: mutation pass on PR #390 (capped at 20 mutants): 20 tried, 9 killed, 11 survived (2 E, 9 gaps); gap tests `0bc2087` (`backend/tests/test_vercel_cli_retry_mutants.py`, 18 cases) leave 18 killed, 2 survived (both E). No production code changed.
- **03.12.2026 10:49** Development agent: PR #390 opened (assigned to `qamran`); #310 and sub-issues #387–#389 set to `Testing`. The gate at `495e7de` exited 0 (`2985 passed, 5 skipped, 24 deselected, 6 warnings in 365.44s (0:06:05)`); `pr_docs_report.py --body` exit 0 (one warning: the backlog has no MKC-310 section). The first gate run failed one test on a Windows socket error (`tests/rag/test_retriever.py::test_k_below_one_is_refused[0]`, port 5433 `Address already in use (0x00002740/10048)`), `2984 passed, 5 skipped, 24 deselected, 6 warnings, 1 error`; the rerun passed. This commit names the PR.
- **03.12.2026 10:33** Development agent: MKC-310.3: decision 134 in the design doc section 18; the status doc section `## Vercel CLI install (MKC-310)` and its stamp (decision 134 is added to the design doc's section 18 in this branch; the status doc's decision-number row 134 was already on `main`, from the coordinator's wave 10 rows). The runbook's "Deploy and rollback" lists the frontend job's pull, build and deploy, not the install, so it needs no change; the backlog has no MKC-310 section (not this lane's file).
- **03.12.2026 10:33** Development agent: MKC-310.2: `check_workflows.vercel_cli_problems` (called from `cd_problems` on the frontend job) reports, each line naming "Vercel CLI": no or two install steps, no install, an install that is not the pinned `npm install --global --ignore-scripts vercel@65.14.0`, an install without its own inner `timeout`, attempts with different limits or a limit outside 1 to 10 min, other than 2 attempts, no `exit 1` after the last attempt (after the loop's `done`), `|| true` or `continue-on-error`, no step `timeout-minutes`, one at or below both attempts, or one not below the job's. `check_workflows.py` exit 0; the two MKC-310 files and the two gitleaks files: `89 passed in 14.38s`.
- **03.12.2026 10:31** Development agent: MKC-310.1: `cd.yml`'s `Vercel CLI (pinned)` step is a `for attempt in 1 2;` loop, each attempt `timeout 5m npm install --global --ignore-scripts vercel@65.14.0`, `exit 0` on success, `exit 1` after the second failure, step `timeout-minutes: 12` (job 20). The two test files: `14 failed, 18 passed in 12.98s` (the 8 shell tests and the 10 real-file tests green; the 14 checker cases wait for MKC-310.2).
- **03.12.2026 10:31** Development agent: sub-issues MKC-310.1 to 310.3 (#387–#389) created (board, parent #310, assigned, `In progress`). Red shell test `backend/tests/test_vercel_cli_retry_shell.py` (coordinator's addition): it runs the step's `run` script from `cd.yml` with bash and a fake `npm` (fails or hangs on chosen calls, counter file), the inner `timeout` scaled to `2s`. Against the one-line step: `4 failed, 4 passed in 0.89s` (red: no retry after a failed first call; the two-failures case makes 1 call, not 2; no inner timeout, twice).
- **03.12.2026 10:26** Test agent: MKC-310 started on `mkc-310-vercel-cli-retry` (from `main` `0d9902f`); header rewritten; red tests in `backend/tests/test_vercel_cli_retry.py`: `18 failed, 6 passed in 5.94s`. MKC-360's sections stay below as done (PR #379 merged).
- **03.12.2026 10:05** Test agent: mutation pass on PR #379: 72 tried, 33 killed, 39 survived (3 E, 1 NE, 35 gaps); gap tests `224cd13` (`backend/tests/test_gitleaks_range_mutants.py`) leave 69 killed, 3 survived (2 E, 1 NE). The two test files: `57 passed`. No production code changed.
- **03.12.2026, 09:42** Development agent: PR #379 opened (assigned to `qamran`); #360 and sub-issues #370–#372 set to `Testing`. The gate at `6302386` exited 0 (`2917 passed, 5 skipped, 24 deselected, 6 warnings in 554.61s (0:09:14)`); `pr_docs_report.py --body` exit 0 (one warning: the backlog has no MKC-360 section). This commit names the PR.
- **03.12.2026, 09:31** Development agent: the gate at `7a6f2c2` failed only markdownlint (MD038 in this file, a code span ending in a space), `2917 passed, 5 skipped, 24 deselected, 6 warnings in 479.43s (0:07:59)`; fixed here.
- **03.12.2026, 09:20** Development agent: MKC-360.3: decision 133 in the design doc section 18; the status doc section `## gitleaks range (MKC-360)`, the decision rows of wave 10 (the coordinator's text from `b9fb804`, so the merge is clean) and its stamp. ADR 005, the design doc's CI notes and the runbook name the `gitleaks` job only as a required check, so they need no change; the status doc's MKC-6 line ("full history") records MKC-6 and stays.
- **03.12.2026, 09:19** Development agent: MKC-360.1 and 360.2: `check_workflows.gitleaks_problems` reports, each with "gitleaks" in the line: a scan without `--log-opts HEAD` or with `--all` or a `..` range, no or two scan steps, an event-specific range, an `if:`, no `fetch-depth: 0`, a missing or changed first self-test, a missing range self-test, one without the side branch, the runtime key, the scan step's exact range with exit 0 or the positive control with exit 1, and a self-test after the scan. `tests/test_gitleaks_range.py`: `21 passed in 0.43s`; `check_workflows.py` exit 0.
- **03.12.2026, 09:18** Development agent: MKC-360.2: the second self-test step (`Self-test, the scan range leaves out a side branch`) before the scan: a throwaway repo in `/tmp/rangetest` (`git init -b main`, its own user name and email), the key built at runtime on branch `side`, back on `main`; the scan with `--log-opts HEAD` must exit 0, the default scan (the positive control) must exit 1. Local run with the Windows binary: see "Local run of the second self-test".
- **03.12.2026 09:18** Development agent: sub-issues MKC-360.1 to 360.3 (#370–#372) created (board, parent #360, assigned, `In progress`). MKC-360.1: the scan step runs `gitleaks git .` with `--log-opts HEAD`; the workflow comment says what HEAD is on a PR and on a push.
- **03.12.2026 09:13** Test agent: MKC-360 started on `mkc-360-gitleaks-pr-range`; red tests in `tests/test_gitleaks_range.py`: `16 failed, 5 passed in 6.69s`. Empirical `--log-opts` check with gitleaks 8.30.1 recorded above; header rewritten for wave 10.
- **03.12.2026 02:41** Test agent: mutation pass on PR #366: 37 tried, 22 killed, 15 survived; 9 gaps closed by 6 new tests (8 cases), so 31 killed, 6 survived (4 E, 2 NE). The new tests: `8 passed`.
- **03.12.2026 01:59** Development agent: PR #366 opened (assigned to `qamran`); #305 and sub-issues #361–#364 set to `Testing`. The gate at `e070abe` exited 0 (`2690 passed, 5 skipped, 24 deselected, 6 warnings in 313.69s (0:05:13)`); `pr_docs_report.py --body` exit 0. This commit names the PR.
- **03.12.2026 01:52** Development agent: the gate at `299850a` exited 0 (`2690 passed, 5 skipped, 24 deselected, 6 warnings in 310.46s (0:05:10)`). Docs-fresh pass: the test section names the red state at `dc2cd3d`; decisions 114 and 131 point to decision 132.
- **03.12.2026 01:46** Development agent: MKC-305.4: decision 132 (the rulings 1 to 4) in the design doc, the ADR 005 amendment, the status doc (MKC-305 line in wave 9, block 132 in the table, stamp), the backlog section. markdownlint: `0 error(s)`.
- **03.12.2026 01:44** Development agent: MKC-305.3: AGENTS.md "Restart files" names `scripts/pr_docs_report.py` and the "later than" rule (fix in a new commit); `check_agents.py` fails the paragraph without either. `test_check_handoff.py` reads the template stamp from `handoff/TEMPLATE.md`. The four test files: `111 passed`.
- **03.12.2026 01:43** Development agent: MKC-305.2: CI `docs` job checks out with `fetch-depth: 0` and runs `python3 scripts/pr_docs_report.py --base origin/main`; `pre_pr.sh` runs that line as its last step (`docs: PR docs report, as CI runs it`); `check_pre_pr.py` needed no change (its whole-line rule covers the new command). `test_pre_pr.py` changed: two report calls now (reason in the PR body). `check_pre_pr.py` and `check_workflows.py` exit 0; `tests/test_pre_pr.py`: `18 passed`.
- **03.12.2026 01:40** Development agent: MKC-305.1: `late_problems` in `pr_docs_report.py`, beside the stale side (`stamp_problems` calls it): `git blame --line-porcelain base..HEAD` of the logged files the branch changed; a stamp or log entry later than its commit minute fails with `path:line`. `tests/test_pr_docs_report.py`: `67 passed`. The report on this branch finds no late line.
- **03.12.2026 01:38** Development agent: sub-issues #361–#364 created (board, parent #305, assigned, `In progress`). Coordinator rulings: (1) a late line a later commit corrects clears (`git blame` at the head, only lines whose commit is in `base..HEAD`); (2) CI `docs` job gets `fetch-depth: 0` and a literal report step; (3) `handoff/TEMPLATE.md` is not covered; (4) the pinned interface stands. Red correction-case test: `1 failed`.
- **03.12.2026 01:32** Test agent: red commits `71c832f` and `dc2cd3d` pushed to `origin/mkc-305-late-stamps`; at `dc2cd3d`: `18 failed, 66 passed in 72.66s (0:01:12)`. MKC-334: PR #349 merged 03.12.2026 01:18 as `23c5079`.
- **03.12.2026 01:29** Test agent: red wiring tests in `tests/test_late_stamps_wiring.py` (gate, CI `docs` job, AGENTS.md, the template stamp); `18 failed, 66 passed in 62.43s (0:01:02)` on the three test files.
- **03.12.2026 01:28** Test agent: MKC-305 started on `mkc-305-late-stamps` (from `main` `23c5079`); header updated (decision block 132). Red report tests in `tests/test_pr_docs_report.py`.
- **03.12.2026 00:58** Development agent: review round 1 fixes pushed (head `3d0adb8`, gate exit 0: `2569 passed, 5 skipped, 24 deselected, 6 warnings`); PR #349's body updated (red count, Review round 1 fixes) and `--pr 349` exit 0; #334 back to `Testing`.
- **03.12.2026 00:50** Development agent: `handoff/TEMPLATE.md` left unchanged. An edit to it must bump its "Last updated" line (the report checks it), but `test_check_handoff.py::test_a_lane_file_without_a_part_fails` pins the template's stamp `27.11.2026, 19:20`: the gate on a commit that bumped it gave `1 failed, 2568 passed, 5 skipped, 24 deselected, 6 warnings`, so that unpushed commit was dropped. Whoever edits the template next changes that test to read the stamp from the file.
- **03.12.2026 00:44** Development agent: review round 1 fix 1: one narrow hook rule (never `pre-commit install --hook-type commit-msg`, a plain install writes only `.git/hooks/pre-commit`) in AGENTS.md, README.md, `.pre-commit-config.yaml`, `commit_msg_hook.py`, the status doc (MKC-6 and MKC-334 lines), decision 131 (5), ADR 005 and the backlog; `check_agents.py` fails an unwarned `--hook-type commit-msg` install in any of them. Note 3: AGENTS.md "Parallel lanes" keeps the later "Last updated" stamp on a merge conflict and a re-chain commit touches only migrations and `uv.lock`; decision 131 (8). `tests/test_agents_hook_and_pr_step.py`: `26 passed`.
- **03.12.2026 00:42** Development agent: review round 1 FAIL (comment 7362294975): README.md and the status doc still say `uvx pre-commit install`; the body's red count at `4e5ba0a` was wrong. The coordinator's ruling: the narrow rule (never an install that writes the `commit-msg` hook; the config has no `default_install_hook_types`). #334 back to `In progress`. Red tests: 6 failed, 20 passed in `tests/test_agents_hook_and_pr_step.py`.
- **03.12.2026 00:02** Test agent: mutation pass on PR #349: 49 tried, 41 killed, 8 survived (1 E, 7 NE); gap tests `154491c` and `f8acd0f`.
- **02.12.2026 23:21** Development agent: PR #349 opened (assigned to `qamran`); the ticket and sub-issues #338–#341 set to `Testing`. The gate at `543d2b8` exited 0 (`2544 passed, 5 skipped, 24 deselected, 6 warnings`); `pr_docs_report.py --body` exit 0. This commit names the PR.
- **02.12.2026 23:12** Development agent: MKC-334.4: decision 131 (amends 114) in the design doc, the ADR 005 amendment, the status doc's MKC-309 line and a MKC-334 line, the backlog section; the report's docstring states the all-or-nothing exemption.
- **02.12.2026 23:11** Development agent: MKC-334.4: AGENTS.md names the shell hook and warns against `pre-commit install` (also `commit_msg_hook.py` and `.pre-commit-config.yaml`); ticket-flow step 4 names the PR-naming step; `check_agents.py` holds both. `tests/test_agents_hook_and_pr_step.py`: `9 passed`.
- **02.12.2026 23:10** Development agent: MKC-334.3: `stamp_problems`: every Markdown file the branch changed with a `**Last updated:**` line carries a time no older than the last branch commit that changed it (its own wall-clock time), less 10 minutes; on every branch. `tests/test_pr_docs_report.py`: `40 passed`.
- **02.12.2026 23:09** Development agent: MKC-334.2: one whole-word matcher (`names`) for the ticket key in the restart file, the status doc and the backlog warning, and for `PR #<n>`; the key and PR tests pass.
- **02.12.2026 23:08** Development agent: MKC-334.1: with `--pr N`, a body `gh` can't read (missing, non-zero exit, timeout, no JSON body) is a `FAILED:` line; the restart checks still run. The two `gh` tests pass.
- **02.12.2026 23:07** Development agent: sub-issues #338–#341 created; red tests for rulings 1, 2 and 5 (`test_a_sub_issue_key_names_the_ticket` is a green guard, the other two red).
- **02.12.2026 23:01** Test agent: `0aef77e` keeps `git` on the PATH in the no-`gh` test; `17 failed, 47 passed in 48.07s`.
- **02.12.2026 22:57** Test agent: tests committed in `270c916` and `73aba8f`; `17 failed, 47 passed in 52.41s` on the three test files.
