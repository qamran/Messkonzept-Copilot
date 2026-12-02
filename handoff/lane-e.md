# Lane E: confirm before resuming a run (MKC-333)

**Last updated:** 02.12.2026, 23:17

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md` (decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-40` (PR #331, merged), `MKC-333` (#333, current)
- **Branch and worktree:** `mkc-333-confirm-resume` (cut from `main` `0ebb9e3`); the MKC-40 sections below are history
- **Owns:** `backend/src/mkc/api/runs.py` (lane A's file, granted for MKC-40), new modules under `backend/src/mkc/api/`, `backend/src/mkc/harness/start.py` and the `run start` body in `cli.py` (coordinator ruling 1), one `include_router` line in `app.py`, `frontend/src/pages/RunsPage*`, `frontend/src/pages/RunTrace*`, `frontend/src/components/runs/`, `frontend/src/lib/runs*`, one route and one nav link (`App.tsx`, `AppShell.tsx`), one append block in `config.py` and `.env.example`, new backend tests under `backend/tests/api/` and `backend/tests/runs/`
- **Decision numbers:** MKC-333: 130 (one number; mark it "Not used" if no decision is made). MKC-40: 115–117 (115 and 116 used, 117 not used)

## MKC-333 (#333): red tests (test agent)

- `frontend/src/pages/RunsPage.resume.test.tsx` (5 tests): Resume on a stopped run opens a dialog naming the run's operator, the live model calls and the cost limit from `GET /api/runs/limits`; "unknown" (no EUR figure) when the limit can't be read; cancel posts nothing; confirm posts `POST /api/runs/{id}/resume` once; a 409's `detail` still shows after confirm.
- Pinned as in the start dialog tests: `role="dialog"`, a button named /confirm/ and one named /cancel/.
- Note for the development agent: the MKC-40 tests `posts the resume and reloads the list` and `shows the reason of a refused resume` in `RunsPage.test.tsx` click Resume and expect a post. They pass today and will fail once the dialog exists; they must confirm first (change them with a reason in the PR body, as MKC-40 did for the start test).

Red run (red commit `59728ec`):

```text
$ cd frontend && npx vitest run src/pages/RunsPage.resume.test.tsx
 Test Files  1 failed (1)
      Tests  5 failed (5)
```

All five fail with `TestingLibraryElementError: Unable to find role="dialog"` (the Resume button is found and clicked; no dialog opens).

## MKC-333: development (development agent)

- Sub-issue MKC-333.1 (#336): Resume opens the start dialog (`StartDialog` takes `action`, `RunsPage` opens it with the run's operator and `GET /api/runs/limits`).
- Changed tests: `RunsPage.test.tsx` `posts the resume and reloads the list` and `shows the reason of a refused resume` now confirm in the dialog first (reason: Resume is confirmed since MKC-333; same as MKC-40 did for the start test). The test agent's `RunsPage.resume.test.tsx` is unchanged.
- PR #337 opened 02.12.2026 23:05; #333 and #336 are `Testing`.
- Decision 130: not used (decision 116 applies unchanged). Docs: status doc (MKC-333 line, Resume note, decision table), design log row 130, backlog line under MKC-40.
- CI's frontend commands: lint and typecheck clean, 67 files and 342 tests passed, build ok.

## MKC-333: mutation pass (test agent)

Mutated by hand, one at a time, reverted after each (`git checkout --`): `StartDialog.tsx` (`action` prop) and `RunsPage.tsx` (resume flow, Start disabled). Run: `npx vitest run src/pages/RunsPage src/components/runs`.

- Tried 18, killed by the existing tests 10, survived 8, all 8 real gaps, all killed now.
- Killed at once: the operator label shown as the id; no cost limit load on open; the confirm keeps the dialog open; the confirm resumes the first run; the confirm posts nothing; the cancel keeps the dialog open; the row lookup takes the first run; no dialog opens; a fixed cost limit; the start dialog confirming a resume.
- Survivors (gap): the title always "Start a run", the button always "Confirm start", the default action turned to resume, the title condition inverted, the action prop not passed (five mutants, one wording gap); a null operator not named "an unknown operator"; the previous limit still shown when the dialog opens again; Start run not disabled while the resume dialog is open (unlike F22, a Start click would then open a second dialog, so a gap, not NE).
- New tests: `frontend/src/pages/RunsPage.resume.mutants.test.tsx` (6 tests, green on the real code, each red on its mutant when re-run; Refs #336).

## In progress

- `MKC-40` (`#40`), Runs page and trace view: the test agent's red tests are committed (`eee549b`..`73ffd1a`). The development agent built it in sub-issues MKC-40.1 (#326, one start function), 40.2 (#327, the runs API), 40.3 (#328, the page) and 40.4 (#329, docs); the red tests are green; one changed: the start test confirms in the dialog first (the user's decision). Decisions 115 and 116 (the start confirmation, the user's decision of 02.12.2026); 117 not used.

### Red tests (MKC-40)

Backend, `backend/tests/runs/` (all admin only: 401 without a token, 403 without the admin role):

- `conftest.py`: the migrated test database, every table these tests read emptied (blob too); `no_model` fails the test if the API process builds a model client (`mkc.cli.make_client`, `ModelClient.from_settings`) or an executor (`build_executor`).
- `desk.py`: the client (`create_app` with Clerk faked; `langfuse=True` sets both Langfuse keys and `langfuse_base_url = https://langfuse.example`, `False` sets both keys empty), `add_run`, `run_list` (a list body or `{"runs": [...]}`).
- `test_runs_list.py` (5 tests): `GET /api/runs` newest first (by id); each run has `id`, `operator` (the items' `task.operator_id`, null without items), `mode`, `state`, `stop_reason`, `cost_eur` and `steps` (the stored turns, `run_usage`), `items` (every item state, 0 too), `started_at`, `updated_at`, `trace_id`; counts never mix runs.
- `test_runs_resume.py` (5 tests): `POST /api/runs/{id}/resume`: `stopped` → 200 `{"state": "running"}`, stop reason and `started_at` cleared, items unchanged; `done` and `awaiting_approval` → 409 whose `detail` names the state; unknown → 404 whose `detail` names the id. `running` and `waiting_for_database` are not pinned.
- `test_runs_start.py` (9 tests): `POST /api/runs` with exactly one of `operator` and `items` (the `--items` entries), optional `mode`: 200 or 201 with `id`; the run is `running`, not leased, its items `queued`, no turns; the API and `mkc run start --items` give the same run and items field for field; `operator` goes through `mkc.cli.make_documents` (faked) to one item per concept; a refused fetch is a 4xx/5xx (not 500) whose `detail` names `fetch_document`, and no run; `{}`, both sources, or an unknown mode → 422, no run.
- `test_run_trace.py` (7 tests): `GET /api/runs/{id}/trace` → `run_id`, `trace_id`, `langfuse_url`, `events`: one per `run_log` row of the run in id order, each with `kind`, `name`, `ok`, `cost_eur` (null where unknown) and `at` (ISO time); the run's stored turns of the same calls add no second event; another run's rows never show; 404 for an unknown id. `langfuse_url` (here and in each `GET /api/runs` entry) starts with the configured host plus `/` and contains the trace id when both Langfuse keys are set and the run has a trace id; null otherwise.
- `test_usage.py` (4 tests): `GET /api/admin/usage` → `database_bytes` (`pg_database_size(current_database())`, within 1 MiB) and `storage_bytes` (sum of `blob.size`; 0 with no blobs).

Frontend, `frontend/src/pages/`:

- `RunsPage.test.tsx` (15 tests): `RunsPage` from `@/pages/RunsPage`, props `{ operators }` as AdvisorPage; a level-1 heading "Runs"; one table row (or list item) per run, newest first, with state, stop reason, cost, steps; state badges with a distinct class per state; a row link "Langfuse" to `langfuse_url`, none when null; backup status ("stale" when stale); database and storage usage in MB or MiB; "unknown" for a null value or a failed request, never "0 MB"; a "Resume" button only on a stopped run, which POSTs `/api/runs/{id}/resume` and reloads the list, and shows a 409's `detail`; an "Operator" select and a "Start run" button that POSTs `/api/runs` `{operator}` and reloads; a "Trace" button per run that loads `/api/runs/{id}/trace` and shows the events in order (`li` or `tr` with kind, name, cost) and a "Langfuse" link only when the trace has one.
- `RunsPage.route.test.tsx` (3 tests; the mock answers `/api/runs`, backup-status and usage in their own shapes): `/runs` shows the page to admins only (behind `RequireAdmin`, no `/api/runs` call for others); the nav has a link "Runs" to `/runs`.

The test agent checked the 15 page tests against a throwaway sketch page (15 passed, then deleted, never committed).

Red run (02.12.2026, 18:59, the tree of `73ffd1a`):

```text
$ cd backend && uv run pytest tests/runs -q
30 failed in 5.27s
```

The failure reasons (`--tb=line`, same tree): `{"detail":"Not Found"}` or `assert 404 == 200` for every route; `assert 404 == 401` in `test_resume_is_admin_only` and `test_start_is_admin_only`; `assert 404 == 422` for the three bad bodies; `assert 'fetch_document' in 'Not Found'` in `test_a_failed_fetch_creates_no_run`.

```text
$ cd frontend && npx vitest run src/pages/RunsPage.test.tsx src/pages/RunsPage.route.test.tsx
 FAIL  src/pages/RunsPage.test.tsx [ src/pages/RunsPage.test.tsx ]
Error: Failed to resolve import "@/pages/RunsPage" from "src/pages/RunsPage.test.tsx". Does the file exist?
 FAIL  src/pages/RunsPage.route.test.tsx > the /runs route (MKC-40) > shows the runs page to an admin
TestingLibraryElementError: Unable to find role="heading" and name `/runs/i`
 FAIL  src/pages/RunsPage.route.test.tsx > the /runs route (MKC-40) > blocks a signed-in user without the admin role
TestingLibraryElementError: Unable to find role="heading" and name "Admin role required"
 FAIL  src/pages/RunsPage.route.test.tsx > the /runs route (MKC-40) > has a navigation link to the runs page
TestingLibraryElementError: Unable to find an accessible element with the role "link" and name `/^runs$/i`
 Test Files  2 failed (2)
      Tests  3 failed (3)
```

(Lines filtered from the vitest output with `grep -E "FAIL|Error:|Test Files|Tests "`.)

### Open points of the test agent: the coordinator's rulings (02.12.2026) and how they are built

1. Start logic: extracted to `mkc.harness.start.start_run`; `mkc run start` and `POST /api/runs` call it; the API looks up `mkc.cli.make_documents` per request.
2. Operator from the items' `task.operator_id`: built.
3. Cost from the run report's source (`run_usage`): built for full mode. Coordinator ruling on PR #331: a 0 the source didn't count is a fake number, so a baseline run's cost and steps come from its `run_log` model rows (`test_runs_baseline_limits.py`).
4. Storage = summed `blob.size`, labelled "Stored blobs" on the page.
5. `GET /api/admin/usage`: built.
6. Langfuse configured = both keys set; the link is `<host>/trace/<trace id>` (Langfuse's redirect route), no project id setting.
7. Timeline = one event per `run_log` row: built.
8. No `started_at`: "created" with the created time, else "not started"; `created_at` added to the list.

### Development agent's tests (MKC-40)

- `backend/tests/runs/test_runs_extra.py`: `created_at`, the Langfuse link form (red first, `0012f49`), a 422 for an operation that refuses its arguments and null usage on a failed query (written after the code; each fails when its branch is mutated).
- `backend/tests/runs/test_runs_baseline_limits.py`: a baseline run's cost and steps from `run_log`, and `GET /api/runs/limits` (red first, `38066c1`).
- `frontend/src/pages/RunsPage.confirm.test.tsx`: the start dialog (operator, live calls, cost limit or "unknown"), cancel posts nothing, confirm posts once (red first, `af5bda0`). The test agent's start test in `RunsPage.test.tsx` now clicks "Confirm start" first (the user's decision).
- `frontend/src/pages/RunsPage.labels.test.tsx`: the created and stored-blobs labels (red first, `1f091f5`), and no href for a non-http(s) link (written after the code; fails when `linkTarget` is mutated).

### Mutation pass (MKC-40, test agent)

Run on PR #331's head `b883bc5`, one mutant at a time with a throwaway script outside the repo; each file restored with `git checkout` and `git status` checked clean before each mutant. Backend mutants run `uv run pytest tests/runs tests/test_cli.py tests/extraction/test_run_operations.py -q -x`; frontend ones run `npx vitest run src/pages/RunsPage`.

76 tried, 64 killed, 12 survived. After the new tests, 8 of the 12 are killed. 4 remain: 3 equivalent or near-equivalent (B18, B23, F22), and 1 real gap left open (S11).

| File | Tried | Killed | Survived |
| --- | --- | --- | --- |
| `backend/src/mkc/api/runs_page.py` | 27 | 23 | B2, B18, B21, B23 |
| `backend/src/mkc/harness/start.py` | 14 | 10 | S1, S8, S11, S14 |
| `backend/src/mkc/cli.py` (`run start`) | 5 | 5 | none |
| `frontend/src/lib/runs.ts` | 7 | 7 | none |
| `frontend/src/components/runs/RunTable.tsx` | 7 | 6 | F2 |
| `frontend/src/components/runs/TraceView.tsx` | 4 | 2 | F4, F27 |
| `frontend/src/components/runs/StatusPanel.tsx` | 2 | 2 | none |
| `frontend/src/components/runs/StartDialog.tsx` | 2 | 2 | none |
| `frontend/src/pages/RunsPage.tsx` | 6 | 5 | F22 |
| `frontend/src/App.tsx` (route) | 1 | 1 | none |
| `frontend/src/components/AppShell.tsx` (nav) | 1 | 1 | none |

The mutants killed include: no admin check on any of the six routes, oldest first, the Langfuse checks dropped one at a time, the trace reversed or showing other runs' rows, "unknown" turned into 0 (backend and UI), the resumable states widened, 409 turned into 400, cancel in the dialog still posting, confirm posting nothing, no dialog at all, the cost limit as a fixed value, and the route without `RequireAdmin`.

Survivors:

- **B2** (Langfuse `and` turned into `or`): real gap; killed by `test_one_langfuse_key_alone_gives_no_link`.
- **B18** (a null query value turned into 0): E. Both queries always return a value (`coalesce`, `pg_database_size` of the current database).
- **B21** (unknown start fields ignored): real gap; killed by `test_an_unknown_start_field_is_422_and_creates_nothing`.
- **B23** (operator `min` turned into `max`): NE. A run's items all carry the same operator.
- **S1** (`start_run`'s own source check dropped): NE, because both callers already check; killed anyway by `test_start_run_refuses_neither_or_both_sources`.
- **S8** (`waiting_for_database` no longer resumable): real gap; killed by `test_resuming_a_live_run_changes_nothing`.
- **S11** (concept key without its `page-N` fallback): a real gap left open. The code moved unchanged from `cli.py` (MKC-21), and killing it needs a synthetic PDF region with no number hint.
- **S14** (the resume answer's `was`): real gap; killed by `test_the_resume_answer_names_the_state_before_and_the_reason`.
- **F2** and **F4** (a Langfuse anchor without an href): real gap. It is no link, but it still shows the word. Killed by `RunsPage.mutants.test.tsx`.
- **F22** (Start not disabled while the dialog is open): NE. A second click reopens the same dialog, and nothing is posted.
- **F27** (a failed call not marked): real gap; killed by `RunsPage.mutants.test.tsx`.

New tests (green on the real code, each red on its mutant when re-run):

- `b314bda` `backend/tests/runs/test_runs_mutants.py` (8 tests; Refs #327). The S1 and S8 tests cover `start.py`, which is sub-issue #326, but the commit names only #327.
- `cce01d3` `frontend/src/pages/RunsPage.mutants.test.tsx` (2 tests; Refs #328)

## Next steps

1. Review: PR #331 (`mkc-40-runs-page`), opened 02.12.2026 19:27; starts once `gh pr checks` is green.
2. Test agent: mutation pass done (see above). S11: the coordinator's ruling (02.12.2026) accepts it as a follow-up, since the code moved unchanged from MKC-21 (`cli.py`): a test with a synthetic PDF region without a number hint, so the `page-N` concept key is pinned.
3. Update from `main` (coordinator): `main` `c779de7` (PR #330, MKC-41) merged into this branch at `cad429f`; conflicts resolved by the coordinator in `app.py` (both routers), the status doc (wave 9, both sections) and the design log (rows 113, 115, 116, 118, 119). A review re-checks that merge.
4. Possible follow-up (coordinator ruling on PR #331: leave it for now): `mkc run resume` could call `resume_run`.

## Recent log

- **02.12.2026 20:48** Development agent: after the coordinator's merge of `main` (`cad429f`, MKC-41): CI's frontend commands exit 0 (66 files, 337 tests, both nav links and routes); S11 recorded as a follow-up (coordinator ruling); gate next.
- **02.12.2026 20:36** Test agent: mutation pass on `b883bc5`: 76 tried, 64 killed, 12 survived. Killing tests committed (`b314bda`, `cce01d3`): 8 of the survivors are now killed; B18, B23 and F22 are equivalent or near-equivalent; S11 is open.
- **02.12.2026 20:01** Development agent: docs for the rulings on PR #331 (decision 116, decision 115's baseline clause, status doc, backlog, lane file); gate next.
- **02.12.2026 20:00** Development agent: the start confirmation dialog (`StartDialog`, `loadCostLimit`); `npx vitest run src/pages/RunsPage`: 25 passed.
- **02.12.2026 19:59** Development agent: baseline cost and steps from `run_log`, `GET /api/runs/limits`; `uv run pytest -q tests/runs`: 36 passed.
- **02.12.2026 19:58** Development agent: coordinator rulings on PR #331: red tests for baseline cost and steps from `run_log` and `GET /api/runs/limits` (2 failed), and for the start confirmation dialog (5 failed, including the test agent's start test, now confirming first).
- **02.12.2026 19:39** Development agent: the status doc names PR #331; final gate next.
- **02.12.2026 19:39** Development agent: tests for the 422 path, null usage and the http(s) link guard (each fails when its branch is mutated); lane file: the test agent's open points now carry the rulings.
- **02.12.2026 19:28** Development agent: PR #331 opened (gate exit 0 at `a401394`); the first body came from a stale local file and was replaced at once (it named closed issues #8, #92–#96).
- **02.12.2026 19:21** Development agent: gate run 2: backend green, markdownlint flagged `<time>` in decision 115; fixed.
- **02.12.2026 19:17** Development agent: the Owns line names `mkc/harness/start.py` and the `run start` body (ruling 1); gate run 2 next.
- **02.12.2026 19:17** Development agent: gate run 1 failed (`test_state_guard` flagged `CannotResume.state`; markdownlint on decision 115's pipe and the lane file's fences); fixed.
- **02.12.2026 19:11** Development agent: docs (decision 115, status doc line and section "Runs page (MKC-40)", backlog "As built") (MKC-40.4).
- **02.12.2026 19:11** Development agent: the runs page on `/runs` behind `RequireAdmin`, nav link "Runs"; CI frontend job: lint and typecheck clean, 60 files and 314 tests passed, build ok (MKC-40.3).
- **02.12.2026 19:11** Development agent: the run table, the trace view and the status panel (`frontend/src/components/runs/`).
- **02.12.2026 19:11** Development agent: the runs page's API calls (`frontend/src/lib/runs.ts`).
- **02.12.2026 19:08** Development agent: red vitest for the created label and the stored-blobs label (`RunsPage.labels.test.tsx`; fails on the missing page).
- **02.12.2026 19:08** Development agent: the runs API (`mkc.api.runs_page`, one `include_router` line); `uv run pytest -q tests/runs`: 32 passed (MKC-40.2).
- **02.12.2026 19:07** Development agent: red tests for `created_at` and the Langfuse link form (`tests/runs/test_runs_extra.py`, 2 failed).
- **02.12.2026 19:06** Development agent: sub-issues MKC-40.1 to 40.4 (#326–#329); the start logic moves to `mkc.harness.start`, `mkc run start` calls it (MKC-40.1).
- **02.12.2026 19:00** Test agent: the trace test seeds the stored turns (`d4a7372`), the route test serves each endpoint's shape (`73ffd1a`); red run again: backend 30 failed, frontend 3 failed plus one file that fails on the missing page.
- **02.12.2026 18:55** Test agent: red tests committed (`eee549b`..`ac00cee`, 7 commits).
