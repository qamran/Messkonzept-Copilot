# Lane C: Decision layer

**Last updated:** 07.12.2026, 11:24

Only lane C's agents write this file; the coordinator keeps `HANDOFF.md`. Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-46` (merged, PR #195) → `MKC-47` (merged, PR #255) → `MKC-48` (merged, PR #359) → `MKC-355` (merged, PR #429, `df72f06`) → `MKC-440` (merged, PR #451, `7a78596`) → `MKC-452` (merged, PR #464, `26469cd`) → `MKC-58` (merged, PR #533, `d69bb53`) → `MKC-538` (now, wave 16)
- **Branch and worktree:** `mkc-538-timing-tests` in `mkc-lanes/lane-c`, cut from `main` `2699504`; lane DB `mkc_lane_c`
- **Owns (MKC-538, wave 16 brief, ruling C-16-3):** the named test files (`backend/tests/rag/test_legal_reasons_deadline.py`, `backend/tests/observability/test_langfuse.py`; by C-16-8 `backend/tests/rag/test_legal_reasons_deadline_gaps.py`, by C-16-10 `backend/tests/api/test_auth.py`) and their fixtures only, plus a test helper both share (`backend/tests/busy_machine.py`); design section 18 rows from 273; the backlog's MKC-538 entry; this file. Ruling C-16-5 grants one production change: the span end in `backend/src/mkc/observability/langfuse.py` (`LangfuseSink.send`).
- **Owns (MKC-58, wave 15 brief, ruling C-4):** the local provider block in `mkc/models/`; a new module (e.g. `mkc/eval/e7_embed.py`) rather than large edits in `e7.py` (lane D edits it too); the `e7` command's options in `cli.py` (append); the optional dependency group after the coordinator's go; tests; design section 18 rows from 243; ADR 004 (a pending note); the runbook; the backlog's MKC-58 entry; this file.
- **Owns (MKC-452, wave 12 brief):** `backend/src/mkc/api/eval_sets.py`; new test files under `backend/tests/` (or the existing E8 form test files for added cases); the runbook's E8 form section; the backlog's MKC-452 entry; design section 18 rows 177–178 if used; this file.
- **Owns (MKC-440, wave 12 brief):** `backend/src/mkc/api/eval_sets.py` (the answer write only); its tests (`backend/tests/` E8 form tests, new files welcome); this file; the backlog's MKC-440 entry; design section 18 for decisions 169–170. The four set files under `eval/e8/` stay byte-for-byte unchanged. The earlier tickets' grants follow.
- **Owns (MKC-355, wave 11 brief):** `mkc.eval.e8_sets` (additive changes only); a new `backend/src/mkc/api/eval_sets.py`; one `include_router` line in `app.py`; one append block each in `config.py` and `.env.example`; a new page under `frontend/src/pages/` with `frontend/src/lib/evalSets.ts`, one route line and one nav link; tests in `backend/tests/eval/` and the frontend test files.
- **Owns:** `mkc/decision/` and `tests/decision/`; in `mkc/models/providers.py`, new imports at the top (`cast`, `httpx2`, `langchain_core.decisions`, `TypeSafeClassifier`, `JsonValue`) plus, at the end, the constant `OPENROUTER_SYSTEM_ONE_BASE`, the subclass `_OpenRouterDecisionModel` and `build_decision_model`; one appended block each in `config.py` and `.env.example`. MKC-48 (coordinator's brief, wave 9): a new `mkc/eval/e8.py` and helpers named `e8_*`, their tests, `eval/` data for E8; `mkc/eval/runner.py`, `metrics.py`, `report.py` (lane A's MKC-31) only by appending, named in the PR body; the N4 fix in `mkc/models/replay.py` and `client.py` (ruling 7); in `providers.py`, `Callable` in the top import and `decision_http_client` after `classify_decision_error`; in lane B's `mkc/advisor/facts.py`, the three band reads of `apply_decisions`; the bands file's `COPY` and `ENV` lines in `backend/Dockerfile`; an appended `mkc eval e8` block at the end of `cli.py`
- **Decision numbers:** 68–70 (wave 1; 70 not used), 96–98 (MKC-47), 124–126 (MKC-48), 149–151 (MKC-355), 169–170 (MKC-440), 177–178 (MKC-452), 243–245 (MKC-58), 273–275 (MKC-538)

## In progress

- `MKC-538` (`#538`), timing-sensitive tests under load (wave 16): no test may depend on the machine's speed or on how long the run is. The test agent's red tests are committed (see "Red tests (MKC-538)"); the development agent is building (see "Development (MKC-538)"), sub-issues #555 (MKC-538.1, the deadline tests, with the C-16-8 gaps-file and `found` tests and the C-16-12 guard test), #556 (MKC-538.2, the Langfuse span) and #569 (MKC-538.3, the not-yet-valid token, C-16-10); no mutation pass (T-1). C-16-11 and C-16-12 are committed, the C-16-14 load proof and the selected gate are green; PR #575 is open, all four issues in `Testing`; next: the Fable review.

### Coordinator rulings (lane brief MKC-538, 07.12.2026)

Wave 16 shared lane brief, copied without local paths. Coordinator issue: MKC-525 (#525) until the wave 16 coordinator issue opens. Five lanes run at the same time (A2, F, A, H, C). Lane C: MKC-538 (#538), worktree `<lanes>/lane-c`, branch `mkc-538-timing-tests` cut from `main` `2699504`, lane DB `mkc_lane_c`, decision block 273–275 (276–278 are held for lane R). Mark unused numbers of the block "not used" in design section 18. No paid model calls anywhere in this wave.

#### Rules (all lanes; AGENTS.md wins on anything not said here) (MKC-538)

1. Read `AGENTS.md`, the lane file, the ticket and its comments (`gh issue view <n> -R qamran/Messkonzept-Copilot --comments`) and the design rows it names.
2. The lane file is the only restart file the lane writes. Switch its header to the new ticket in the first commit; copy the brief's rules and the lane's rulings into it; update it in every commit. Times from `date` just before the commit, never estimated; numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc, another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency beyond the ones granted; another one goes to the coordinator first.
5. Commits: `MKC-<n>: <summary>`, short body, then `Refs: qamran/Messkonzept-Copilot#<issue or sub-issue>` directly above the `Co-Authored-By:` and `Claude-Session:` lines (no blank line between them). Check the `Refs:` owner is `qamran/`. Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install` (any `--hook-type commit-msg`). If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: from the worktree's `backend`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_c uv run pytest <paths> -q -p no:cacheprovider`. Run only the tests needed; the full suite runs in the gate. Never set `PRE_PR_FULL=1`.
8. The gate queues: never run `bash scripts/pre_pr.sh` until the coordinator says this lane holds the gate slot. A docs-only gate needs no slot.
9. Board: each agent moves only its own ticket and sub-issues; assign everything to `qamran`; use the coordinator's board helper (scratchpad `board.sh`).
10. Questions go to the coordinator in the final report; never ask the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (the lane's block), the matching ADR, the runbook if behaviour it describes changes, and the backlog's entry for the ticket (its criteria synced with the amended issue).
12. Shared files this wave: `backend/src/mkc/config.py` and `.env.example`: lane A only (MKC-537). `mkc/harness/registry.py`: lane A2 may change only the `extract_text` description text. Design section 18: append the rows at the end in number order. Everything else: only the files the lane's grants name.

#### Roles and order (decision 162) (MKC-538)

1. Test agent: red acceptance tests for every success criterion and scope item, run and seen failing for the right reason, committed, the red head and counts recorded here. Never production code.
2. Development agent: sub-issues only if the ticket has more than one separable item (otherwise "no sub-issues" with the reason here and in the PR body), each on the board, linked, assigned to `qamran`, `In progress`. Builds test-first until the red tests are green; changes a test agent's test only with a reason kept for the PR body. Updates docs and this file, then reports "ready for mutation" (or "ready for gate" when the lane has no mutation pass).
3. Test agent, mutation pass: about 20 hand mutants on the new production logic; gap tests for survivors that matter; tried/killed/survived recorded here; commit.
4. Development agent, when the coordinator grants the gate slot: docs-fresh pass; `bash scripts/pre_pr.sh` once; PR body from the template into a draft file; `python scripts/pr_docs_report.py --body <file>`; both exit 0, then push, `gh pr create` (assignee `qamran`), ticket and sub-issues to `Testing`. Then one more lane-file commit recording the push, the PR opening time (GitHub `createdAt`) and `Testing`, the docs-only gate on it, push, body update and `python scripts/pr_docs_report.py --pr <n>`. Report the PR number, head and the gate's pytest line.

#### Standing rules learned in wave 14 (all lanes) (MKC-538)

12. No local path in any committed file or PR body. Name the board helper only as "the coordinator's board helper (scratchpad `board.sh`)". `uv sync` prints the repo folder URL-encoded: before saving a PR body run the coordinator's body scrub (scratchpad `scrub.py`) on it and make sure it prints `left: 0`.
13. Code that scores or reports a run checks how the run ended: a run stopped by a step, cost or wall limit, or by `model_unavailable`, is never scored as if it finished; the test agent writes a red test where a limit stops the run (PR #522 F1).
14. After every gate: one lane-file commit recording the gate's pytest line, the push and the next step; then the docs-only gate, push, body update and `--pr <n>`. The drift pass flags a lane file that lags its head.
15. The coordinator merges `main` into the branch right before the gate when other PRs merged meanwhile (decision 200 (4)). Never merge `main` yourself; gate once after the merge.
16. Mutation pass: about 20 mutants (10 for a small ticket) (decision 162). The test agent's red tests stay unchanged unless a reason goes in the PR body.

#### Lane rulings (wave 16)

- 17. Every merge to `main` makes open PRs conflict in design section 18. Write the rows at the end of section 18 in number order; the coordinator resolves the conflict when it merges `main` in.
- 18. The last commit before a push records the push, the PR and `Testing`; the drift pass flags a lane file that names an older head as "the" head.
- 19. PR bodies take line counts from the gate's output, never from memory.
- C-16-1. Scope: the issue's tests (the legal-reasons deadline test, the Langfuse span-duration test, and any other the issue lists). Fix the test, not the product, unless the product has a real timing bug (then stop and ask). Prefer an injected or fake clock over wider bounds; a wider bound needs its reason in the row.
- C-16-2. Proof: each fixed test passes 20 runs in a row while the machine is loaded (for example, run it while `python -c "while True: pass"` runs in 4 processes); record the command and counts here. Kill the load processes afterwards.
- C-16-3. Grants: the named test files and their fixtures only, plus a test helper if two tests share it; design rows from 273, the backlog's MKC-538 entry, `handoff/lane-c.md`. Tests only: no mutation pass (decision 162); if production code changes, ask first.

#### Lane C, MKC-538 coordinator rulings (after the red tests, 07.12.2026)

- C-16-4. The three other elapsed-bound tests in `tests/rag/test_legal_reasons_deadline.py` (the hanging embedding and hanging guard tests, and `test_the_deadline_covers_all_calls_together`) are in scope: same flake class. The development agent writes their red busy-machine tests first (same `busy_machine.py` seam), then fixes them.
- C-16-5. The Langfuse span duration: a small product fix is granted. The span's recorded duration must equal the model call's `latency_ms` (set the start and end from the same reference, not `time.time_ns() + latency_ms` after the SDK built the span). Red test first; keep the module docstring true. Row in 273–275.
- C-16-6. Raising `HANG` is fine (it is only a cap; the `gate` fixture releases the fakes); say why in the test.
- C-16-7. The C-16-2 load proof runs only while lane C holds the gate slot, right before its gate: one busy process per core (`nproc`), 20 runs of each fixed test, kill the load by PID afterwards and record the command and counts. A fix that only widens a bound past the injected delay does not meet C-16-1; the reviewer checks this.
- C-16-8. The two wall-time bounds in `tests/rag/test_legal_reasons_deadline_gaps.py` (`test_the_route_waits_the_deadline_and_no_longer`, `test_every_accepted_search_starts_and_a_refused_one_never_runs`) and the mirror "found under a 3 s / 6 s deadline" tests come into MKC-538 (same flake class): red busy-machine test first, then the fix, before the mutation pass.
- C-16-9. The span fix reads the SDK's private `_otel_span.start_time`; the reviewer should weigh this. Keep the fallback to now for unrecorded spans, with its test.
- C-16-10. `tests/api/test_auth.py::test_invalid_claims_are_401[not-yet-valid]` sets `nbf = time.time() + 120` at collection time and fails in a run longer than 120 s. It comes into MKC-538 (same class: a test that depends on wall time). Red test first.
- Merge note: the `mkc-525` coordinator branch also adds the MKC-538 backlog entry; keep lane C's version (its "Depends on" now names lane C).
- C-16-11. The user wants less test time: the deadline files must not get slower. Remove the 6.5 s wait of the seven `found` wrappers (a test that expects `found` finishes as soon as the answer is there; `FOUND_DEADLINE` as a cap is fine, a sleep is not). Target: both files near their old ~47 s or faster. Test change only.
- C-16-12. Q1 (`test_a_search_that_outlives_its_deadline_stops_asking`, exactly 2 under 0.6 s) comes in: red busy-machine test first, then the fix, same seam.
- C-16-13. Q2 (other `tests/rag` files that expect `found` under the 6 s default) goes to MKC-572 (pre-eval hardening, the flaky-test hunt); list the files in the PR body and here.
- C-16-14. The C-16-7 load proof shrinks to 5 runs of each fixed test file under load (one busy process per core, kill by PID afterwards), not 20 per test. No gate slot needed. Record the command and counts.
- Interim testing rules (the user, 07.12.2026): T-1 no mutation pass; T-2 no separate drift pass (the review checks the docs); T-3 a selected local gate instead of `bash scripts/pre_pr.sh`; T-4 no gate slot needed. For lane C the C-16-7 load proof stays (the ticket's own acceptance proof).

### Red tests (MKC-538)

**Red head: `030404e`** (the last commit that touches the tests).

"Red" here means the flake, reproduced on purpose. Each acceptance test runs a named test in-process, with its fixtures, on a simulated busy machine (a fixed delay in one seam, no real CPU load). It passes only when the named test measures the logic, not the machine. The shared helper is `backend/tests/busy_machine.py`: `slow_down` wraps one attribute with a sleep before or after the real call and counts the calls; `run_as_test` resolves a test's fixtures by name with `request.getfixturevalue`. Command, from `backend/`:

`DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_c uv run pytest tests/rag/test_legal_reasons_deadline.py tests/observability/test_langfuse.py -q -p no:cacheprovider` gives "2 failed, 18 passed in 32.41s" (first red commit `1b46c03`, with a 0.05 s span delay: "2 failed, 18 passed in 12.28s").

- Item 1 (deadline): `tests/rag/test_legal_reasons_deadline.py::test_the_busy_pool_test_holds_on_a_busy_machine` runs `test_a_busy_pool_answers_unavailable_at_once_and_recovers` with `mkc.advisor.api.recommend_site` slowed by 1.6 s (`BUSY_RECOMMENDATION`). The recommendation runs outside the legal reasons' deadline; 1.6 s is above `SLACK` and above the 1.5 s "at once" bound. Red: `AssertionError: 2.38s with a 0.5s deadline` (`assert 2.375 < (0.5 + 1.0)`), the CI failure's shape. The delay is undone before the `gate` teardown polls.
- Item 2 (Langfuse): `tests/observability/test_langfuse.py::test_the_generation_test_holds_on_a_busy_machine` runs `test_model_call_is_a_generation_in_the_run_s_trace` with `Langfuse.start_observation` slowed by 0.3 s after the real call (`BUSY_SPAN_BUILD`: the gap between the SDK starting the span and the sink reading the clock for its end; the second red commit raised it from 0.05 s, so a slightly wider bound cannot pass it). Red: `assert 1143.6559 < 850`, the local gate failure's shape (`855.7353 < 850`).
- Each acceptance test also asserts that the slowed seam was reached, so a renamed seam cannot pass it by accident.
- Control: with both delays set to 0.0 (not committed), the two acceptance tests give "2 passed in 4.04s": the delay alone makes them red.
- Real load, seen once (other lanes' tests running, no load started by this lane): the same command failed, unaided, `test_a_busy_pool_answers_unavailable_at_once_and_recovers` (`4.89s with a 0.5s deadline`) and the sibling `test_a_hanging_guard_decision_gives_the_recommendation_on_time` (`1.70s with a 0.5s deadline`). The sibling is not named in the issue (question for the coordinator).
- Unchanged and green: the two named tests on an idle machine and every other test in both files (before the red commit, the two named tests alone: "2 passed in 30.89s").
- Note for the development agent: with 1.6 s per request, the busy-pool loop (up to three requests) can outlast `HANG` (5 s), and a hung fake then times out and frees its slot. `HANG` is only a cap (the `gate` fixture releases the fakes), so the fix may need to raise it.
- Limit: a fixed injected delay cannot tell a load-independent check from a bound wide enough for 1.6 s or 0.3 s. The review checks the fix against C-16-1 (a fake clock, an event or a bound on the logic; a wider bound only with its reason in the row).

### Development (MKC-538)

- Sub-issues (three separable items): #555 `MKC-538.1` (the deadline tests; C-16-8 added the gaps file and the `found` tests), #556 `MKC-538.2` (the Langfuse span duration, C-16-5) and #569 `MKC-538.3` (the not-yet-valid token, C-16-10). Both on the board, linked to #538, assigned to `qamran`, `In progress`.
- C-16-4 red: `test_the_deadline_tests_hold_on_a_busy_machine`, parametrized over the hanging embedding, hanging guard and all-calls-together tests, the recommendation slowed by 1.6 s (`BUSY_RECOMMENDATION`). The deadline file's busy-machine tests (`-k busy_machine`) gave "4 failed, 11 deselected in 18.18s": `2.17s with a 0.5s deadline` (busy pool), `2.12s` and `2.14s with a 0.5s deadline`, `2.61s with a 1.0s deadline`.
- MKC-538.1 fix (decision 273): no deadline test bounds the request's wall time any more. Each checks facts that hold at any machine speed: the route answered while the hanging call still hung (`Gate.ended == 0`; a route that waited on the call answers only after the hold ends), the pool's answer to each request (the `Slots` spy on `mkc.rag.answer._slots`), the calls the fakes saw (`Gate.wait_held`, bounded, after the response). `HANG` 5 s → 60 s (C-16-6: only a cap; on a busy machine the busy-pool requests together outlasted 5 s and a capped fake freed its slot). The hanging guard test uses its own 2 s deadline (`GUARD_DEADLINE`) so the worker reaches the first guard before the deadline even on a busy machine; nothing times it. The busy pool's "at once" request uses a deadline of `2 * HANG`, so waiting for a slot or for the deadline would let a hold end first. The all-calls test asserts `unavailable` and fewer guard decisions than a full search. Deadline file and its gaps file: "27 passed in 47.21s". One hand check: the route waiting on the call (`future.result()` without timeout) fails the hanging embedding test (`the route answered only after the hanging embedding ended`, `assert 1 == 0`); reverted.
- MKC-538.2 red (C-16-5): `test_the_span_lasts_exactly_the_call_s_latency` (model, tool and retrieval records, the span build slowed by 0.05 s) asserts the exported span lasts exactly `840 * 1_000_000` ns; `test_a_span_that_does_not_record_still_ends` (tracing disabled, a `NonRecordingSpan` with no start time) guards the fix's fallback and is green before it. The Langfuse file: "4 failed, 8 passed in 1.93s" (the three new duration cases and the test agent's busy-machine test).
- MKC-538.2 fix (decision 274): `LangfuseSink.send` ends each span at its own start time (the OpenTelemetry span's `start_time`, read through `_started_ns`) plus `latency_ms`, not at `time.time_ns()` read after the SDK built the span; a span the SDK does not record has no start time and falls back to now. The named test's bound is exact (`duration_ms == 840`). `tests/observability/`: "32 passed in 4.89s" (run before the bound was tightened in the same commit; the run below covers the head).
- Docs: design rows 273 (the deadline tests) and 274 (the span end) appended at the end of section 18 (275 was "not used" then; C-16-10 now uses it). The backlog had no MKC-538 entry on this branch's base (the coordinator's wave 15 branch adds it): the entry is copied from that branch with the wave 16 rulings and an "As built" block, so a merge of `main` conflicts there and the coordinator keeps one copy. The three wave 16 rule headings of this file carry "(MKC-538)" so markdownlint's MD024 (duplicate headings, already failing at the red head) passes.
- Answered by C-16-8: the gaps file's two wall-time bounds (`test_the_route_waits_the_deadline_and_no_longer`, `test_every_accepted_search_starts_and_a_refused_one_never_runs`) came into MKC-538 and are fixed (below).
- Follow-up fix: the all-calls test's plain search before it ran under the default 6 s deadline, so a slow machine could cut it and leave no passages to count; it now runs with a deadline of `2 * HANG` (nothing hangs there). `HANG` 30 s → 60 s (four loaded requests at 4.89 s are about 20 s). Check run on `446de5d1`: the deadline file, its gaps file, both `test_why_prompt_first*` importers, `tests/observability/` and every test that reads the changed docs: "256 passed in 157.90s (0:02:37)". CI's commands in `backend`: `ruff check .` "All checks passed!", `ruff format --check .` "791 files already formatted", `mypy` "Success: no issues found in 144 source files"; every `scripts/check_*.py` exits 0; markdownlint on the three changed docs "Summary: 0 error(s)".
- The test agent's `BUSY_RECOMMENDATION` docstring still names `SLACK` (removed by the fix); left unchanged on purpose, since it is the test agent's red test text.
- C-16-8 red (sub-issue #555, body amended): `test_legal_reasons_deadline_gaps.py::test_the_wall_time_tests_hold_on_a_busy_machine` runs the two wall-time tests with the recommendation slowed by `BUSY_RECOMMENDATION` (1.6 s); `test_the_found_tests_hold_on_a_busy_machine`, in both files, runs every test that expects `found` under a 3 s or the default 6 s deadline with the search slowed by `BUSY_SEARCH` (6.5 s, `mkc.rag.answer.find_legal_reasons`, inside the deadline): in the deadline file the search-within-the-deadline, session, ambiguous and match tests; in the gaps file the worker's-session, request-connection and failed-submit tests. `-k busy_machine` on both files: "9 failed, 4 passed, 23 deselected in 73.46s (0:01:13)": `3.16s, deadline 1.5s` (`assert 3.155999999959022 < (1.5 + 0.9)`), `1.62s: a full pool answers at once`, and `'unavailable' == 'found'` (or no query embedding yet) for the seven `found` tests.
- C-16-8 fix (decision 273, amended): no gaps-file test bounds a request's wall time from above. `test_the_route_waits_the_deadline_and_no_longer`: the route answers while the embedding still hangs (`Gate.ended == 0`); it waits once, with a timeout of at most the deadline (`Waits`, a spy on `mkc.rag.answer._pool` that records the timeout given to each search's `result`); the legal reasons step alone (`legal_reasons_within`, timed by a wrapper) takes at least `deadline - 0.1` (a lower bound: load only lengthens it). `test_every_accepted_search_starts_and_a_refused_one_never_runs`: each accepted search is a `True` answer of the `Slots` spy and reaches its embedding (`Gate.wait_held`, bounded by `HANG`, instead of a 2 s `wait_for`); the refused one is a `False` answer under a deadline of `2 * HANG` while no hold has ended. Every test of both files that expects `found` runs under `FOUND_DEADLINE` (`2 * HANG`, 120 s; nothing hangs there, so the deadline is setup, not a measured bound); both `gate` teardowns use it too. Both files: "36 passed in 98.49s (0:01:38)". Hand checks on `future.result(timeout=...)`, reverted: `+ 1.0` fails the route test (`waits 2.48499999998603, deadline 1.5s`), `0.0` fails it (`[0.0]: the route waited the deadline`).
- C-16-10 red (sub-issue #569 `MKC-538.3`, created, linked to #538, assigned to `qamran`, `In progress`): `tests/api/test_auth.py::test_invalid_claims_hold_long_after_collection` runs every case of `test_invalid_claims_are_401` as collected (read from its parametrize mark) with both clocks 130 s later (`LATER`: the module's `time.time` and PyJWT's `datetime.now` in `jwt.api_jwt`), as in a long run. `tests/api/test_auth.py`: "1 failed, 37 passed in 2.61s": `[not-yet-valid]` gives `assert 200 == 401` (its `nbf` was read at collection, so 130 s later the token is valid).
- C-16-10 fix (decision 275): each case of `test_invalid_claims_are_401` is a function of `now` (`Claims`), called when the test builds the token (`claims(int(time.time()))`); no time claim is read at collection, no bound changed. `tests/api/test_auth.py`: "38 passed in 2.28s".
- Docs (C-16-8, C-16-10): row 273 gets items (6) and (7) (the gaps file; `FOUND_DEADLINE`, the one wider bound, with its reason); row 275 (was "not used") records the token's time claims; the backlog's MKC-538 entry names C-16-8 and C-16-10, #569 and lane C under "Depends on".
- Answered: C-16-12 brought in the outliving-search test (fixed above). C-16-13: the other `tests/rag` files whose tests expect `found` through the route under the default 6 s deadline go to MKC-572 (pre-eval hardening): `test_legal_excerpt.py`, `test_legal_reasons_api.py`, `test_legal_reasons_never_fail.py`, `test_why_policy.py`. (`test_legal_definitions_rank.py`, `test_legal_definitions_rank_concept.py` and `test_rerank_why.py` call `find_legal_reasons` directly, with no deadline.)
- Check run on the head (both deadline files, their importers `test_why_prompt_first.py` and `test_why_prompt_first_mutation_gaps.py`, and `tests/api/test_auth.py`): "82 passed in 150.44s (0:02:30)". `ruff check .` "All checks passed!", `ruff format --check .` "791 files already formatted", `mypy` "Success: no issues found in 144 source files"; every `scripts/check_*.py` exits 0; markdownlint-cli2 0.18.1 on the backlog, the design doc and this file: "Summary: 0 error(s)"; the test files that read the changed docs: "342 passed, 2 deselected in 137.26s (0:02:17)". The two deadline files now take about 98 s (was 47 s): seven `found` wrappers each sleep 6.5 s.
- C-16-11 (test change only): the seven `found` wrappers no longer sleep. Each records the deadline every search of its test is given (`record_deadlines`, a spy on `legal_reasons_within` in `mkc.rag.answer` and `mkc.advisor.api`) and asserts each is above `BUSY_SEARCH` (6.5 s, what a busy machine's search may take; the C-16-8 red run slowed the search by that much for real). The failed-submit test's refused calls (no search runs) now also pass `FOUND_DEADLINE`. Both deadline files: "36 passed in 56.13s" (98.49 s before). Hand check, reverted: the search-within-the-deadline test back at `"3"` fails its wrapper (`deadlines [3.0]: a busy machine outlasts them`).
- C-16-12 red: `test_legal_reasons_deadline_gaps.py::test_the_outliving_search_test_holds_on_a_busy_machine` runs `test_a_search_that_outlives_its_deadline_stops_asking` with the search slowed by `BUSY_START` (0.3 s, before `find_legal_reasons`, inside the deadline). `-k outliv`: "1 failed, 1 passed, 16 deselected in 8.98s": only one 0.4 s guard decision fits into the 0.6 s deadline after the late start, so `wait_for(... guard.calls >= 2 ...)` is `False`.
- C-16-12 fix (decision 273 item 8): `test_a_search_that_outlives_its_deadline_stops_asking` runs under a real deadline of `FOUND_DEADLINE`; the first guard decision moves the answer module's clock (`LateClock`, its `time` replaced) past the deadline; the test waits until the worker gave its slot back (`FreedSlots`) and expects exactly one guard decision. `-k outliv`: "2 passed, 16 deselected in 5.59s". Hand check, reverted: without `_check(until)` in `_screen` it fails (`assert 'found' == 'unavailable'`). Row 273 item (8) and the backlog entry updated (C-16-11 to C-16-14).
- C-16-14 load proof (`nproc` = 16 busy processes, `python -c "while True: pass"`, killed by PID afterwards; none left): 5 runs of each fixed test file from `backend` with `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_c uv run pytest <file> -q -p no:cacheprovider`. `tests/rag/test_legal_reasons_deadline.py` 5 of 5 green ("19 passed" each, 152.26 s to 234.73 s); `tests/rag/test_legal_reasons_deadline_gaps.py` 5 of 5 ("18 passed" each, 64.59 s to 112.29 s); `tests/observability/test_langfuse.py` 5 of 5 ("12 passed" each, 6.43 s to 8.88 s); `tests/api/test_auth.py` 5 of 5 ("38 passed" each, 10.69 s to 23.42 s).
- Selected gate (T-3) on `8b3ed8e9`: `uv sync`; `ruff check .` "All checks passed!"; `ruff format --check .` "791 files already formatted"; `mypy src` "Success: no issues found in 144 source files". Selected tests (the changed test files, the importers of the deadline file and of `LangfuseSink`, and every importer of `tests/runs/desk.py`): "139 passed in 77.35s (0:01:17)". Both deadline files alone: "37 passed in 57.76s" (47.21 s before the C-16-8 work, 98.49 s with the 6.5 s sleeps). The commit check (`scripts/commit_report.py origin/main`): 18 commits, none over 200 lines.
- **07.12.2026 11:24** (GitHub `createdAt` 2026-12-07T10:24:27Z): branch pushed at `4cd55dda`, PR #575 opened (`Closes #538`, assignee `qamran`); #538, #555, #556 and #569 moved to `Testing`. The body carries the selected gate's pytest line (interim rule T-3); `pr_docs_report.py --body/--pr` skipped (they expect a full-gate summary).

### MKC-58 (merged, PR #533, merge commit `d69bb53`)

- `MKC-58` (`#58`), embedding-model comparison (feature 80; wave 15 scope): a local multilingual embedding model through `EmbeddingClient` from an optional extra the image and CI do not install, and E7's comparison with one arm per embedding model, tested with fakes. The test agent's red tests are committed, red head `9028cba` (see "Red tests (MKC-58)"); the development agent's build is done (see "Development (MKC-58)"); the test agent's mutation pass is done (see "Mutation pass (MKC-58)": 27 mutants, all killed); pushed, PR #533 open, #58, #528 and #529 in `Testing`; PR #533 conflicted with `main` after PR #531, so the coordinator merged `main` again (see "Gate and PR (MKC-58)"); review PASS (Fable, PR comment 7468630995), not merged yet; PR #534 merged, so the coordinator merged `main` a third time; the full gate passed on `c5bb1ad` (see "Gate and PR (MKC-58)"); next: the docs-only gate on this commit, the push, the body update and `--pr 533`, then the merge. No live call, no migration; the extra entered `pyproject.toml` and `uv.lock` on the coordinator's go (C-8).

### Coordinator rulings (lane brief MKC-58, 06.12.2026)

Wave 15 shared lane brief, copied without local paths. Coordinator issue: MKC-525 (#525). Five lanes run at the same time (decision 200). The issues carry a "Wave 15 scope" line from the coordinator (06.12.2026): read the issue, not the backlog entry; every live run moves to MKC-365 (wave 17). Lane C: MKC-58 (#58), worktree `<lanes>/lane-c`, branch `mkc-58-embedding-comparison` cut from `main` `4046b9c`, lane DB `mkc_lane_c`, decision block 243–245. Mark unused numbers of the block "not used" in design section 18.

#### Rules (all lanes; AGENTS.md wins on anything not said here)

1. Read `AGENTS.md`, the lane file, the ticket (`gh issue view <n> -R qamran/Messkonzept-Copilot`) and the design rows it names.
2. The lane file is the only restart file the lane writes. Switch its header to the new ticket in the first commit; copy the brief's rules and the lane's rulings into it; update it in every commit. Times from `date` just before the commit, never estimated; numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc, another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency beyond the ones granted; another one goes to the coordinator first.
5. Commits: `MKC-<n>: <summary>`, short body, then `Refs: qamran/Messkonzept-Copilot#<issue or sub-issue>` directly above the `Co-Authored-By:` and `Claude-Session:` lines (no blank line between them). Check the `Refs:` owner is `qamran/`. Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install` (any `--hook-type commit-msg`). If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: from the worktree's `backend`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_c uv run pytest <paths> -q -p no:cacheprovider`. Run only the tests needed; the full suite runs in the gate. Never set `PRE_PR_FULL=1`.
8. The gate queues: never run `bash scripts/pre_pr.sh` until the coordinator says this lane holds the gate slot. A docs-only gate needs no slot.
9. Board: each agent moves only its own ticket and sub-issues; assign everything to `qamran`; use the coordinator's board helper (scratchpad `board.sh`).
10. Questions go to the coordinator in the final report; never ask the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (the lane's block), the matching ADR, the runbook if behaviour it describes changes, and the backlog's entry for the ticket (its criteria synced with the amended issue).
12. Shared files this wave (append-only, one block per lane with a comment naming the ticket): `config.py` and `.env.example` (A, H, M, D, G); `cli.py` (A, H, M; lane C's grant: the `e7` command's options); `models.yaml` and the `Role` literal in `mkc/models/types.py` (D only, one role). The coordinator resolves the expected text conflicts at merge time (decision 200 (4)).

#### Roles and order (decision 162)

1. Test agent: red acceptance tests for every success criterion and scope item, run and seen failing for the right reason, committed, the red head and counts recorded here. Never production code.
2. Development agent: sub-issues only if the ticket has more than one separable item (otherwise "no sub-issues" with the reason here and in the PR body), each on the board, linked, assigned to `qamran`, `In progress`. Builds test-first until the red tests are green; changes a test agent's test only with a reason kept for the PR body. Updates docs and this file, then reports "ready for mutation".
3. Test agent, mutation pass: about 20 hand mutants on the new production logic; gap tests for survivors that matter; tried/killed/survived recorded here; commit.
4. Development agent, when the coordinator grants the gate slot: docs-fresh pass; `bash scripts/pre_pr.sh` once; PR body from the template into a draft file; `python scripts/pr_docs_report.py --body <file>`; both exit 0, then push, `gh pr create` (assignee `qamran`), ticket and sub-issues to `Testing`. Then one more lane-file commit recording the push, the PR opening time (GitHub `createdAt`) and `Testing`, the docs-only gate on it, push, body update and `python scripts/pr_docs_report.py --pr <n>`.

#### Standing rules learned in wave 14 (all lanes)

12. No local path in any committed file or PR body: never a Windows path (the user folder, the app-data folder, the repo folder) in a lane file, a doc or a PR body. Name the board helper only as "the coordinator's board helper (scratchpad `board.sh`)". `uv sync` prints the repo folder URL-encoded: before saving a PR body run the coordinator's body scrub (scratchpad `scrub.py`) on it and make sure it prints `left: 0`.
13. Code that scores or reports a run checks how the run ended: a run stopped by a step, cost or wall limit, or by `model_unavailable`, is never scored as if it finished; the test agent writes a red test where a limit stops the run (PR #522 F1).
14. After every gate: one lane-file commit recording the gate's pytest line, the push and the next step; then the docs-only gate, push, body update and `--pr <n>`.
15. The coordinator merges `main` into the branch right before the gate when other PRs merged meanwhile (decision 200 (4)). Never merge `main` yourself; gate once after the merge.
16. Mutation pass: about 20 mutants (10 for a small ticket) (decision 162). The test agent's red tests stay unchanged unless a reason goes in the PR body.

#### Lane C rulings (MKC-58, decisions 243–245)

- C-1. A local multilingual embedding model through `EmbeddingClient` (one provider appended in `mkc/models/`, granted), from an optional dependency group (e.g. `local-embeddings`) that the image (`uv sync --no-dev`, no extra) and CI do not install; the import is lazy, with a clear error saying how to install it. Pick a small, well-known multilingual model (e.g. `intfloat/multilingual-e5-small`); record the choice and reason as a decision. Ask the coordinator before adding it to `pyproject.toml`/`uv.lock`: the extra must not change what the image installs.
- C-2. E7 gains the comparison: one arm per embedding model (the stored vectors depend on the model, so each arm needs its own index, in memory or a scratch table; no migration without asking), tested with fakes; the report shows each model's metrics side by side.
- C-3. No live call; the comparison run and the ADR 004 choice move to MKC-365.
- C-4. Grants: the provider block in `mkc/models/`, a new module (e.g. `mkc/eval/e7_embed.py`) rather than large edits in `e7.py` (lane D edits it too), the `e7` command's options in `cli.py` (append), the optional group after the coordinator's go, tests, design rows from 243, ADR 004 (a pending note), the runbook, the backlog's MKC-58 entry, `handoff/lane-c.md`.
- C-5. Mutation pass: about 20 mutants.

### Red tests (MKC-58)

**Red head: `9028cba`** (the last commit that touches the tests).

Three new files; no existing test changed (the E7 fixtures of `tests/eval/e7_fixtures.py` are imported, not edited). Command, from `backend/`:

`DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_c uv run pytest tests/models/test_local_embeddings.py tests/models/test_local_embeddings_extra.py tests/eval/test_e7_embed.py -q -p no:cacheprovider` gives "15 failed, 3 passed in 24.93s" (first red commit `68f60be`: "15 failed, 2 passed in 15.94s"; the second commit sharpened two tests and added one guard).

- `backend/tests/models/test_local_embeddings.py` (8: 7 red, 1 guard): without the extra (`sentence_transformers` hidden in `sys.modules`) `embed()` raises `ModelConfigError` naming `uv sync --extra local-embeddings` (red today on "no price for local:intfloat/multilingual-e5-small"); with a fake `SentenceTransformer` the local provider embeds through `EmbeddingClient` (texts unchanged and in order, 384-d floats, `model_id` `local:<name>`, EUR 0); a vector of another length is a `ModelError` but not a `ModelConfigError`; no model is built before the first `embed()`; a fresh interpreter importing `mkc.models.*`, `mkc.rag.embeddings`, `mkc.eval.e7`, `mkc.eval.e7_embed` and `mkc.cli` has no `sentence_transformers`, `torch` or `transformers` in `sys.modules` (red today: no `mkc.eval.e7_embed`); `LOCAL_MODEL` is `local`, `intfloat/multilingual-e5-small`, 384; `arm_embedder(settings, LOCAL_MODEL)` sends e5's `passage:` and `query:` prefixes (each with a space) through `EmbeddingClient.embed` (a spy) and never Qwen's `Instruct:` line. Guard, green today: no module under `src/` but `mkc/models/providers.py` imports `sentence_transformers`, `torch` or `transformers`.
- `backend/tests/models/test_local_embeddings_extra.py` (3): red `test_the_extra_names_the_local_package` (no `[project.optional-dependencies] local-embeddings` yet; it stays red until the coordinator's go adds the extra). Guards, green today: no `sentence-transformers`, `torch` or `transformers` in `project.dependencies`, any dependency group or another extra, and uv's default groups stay `dev`; no `uv sync` line in `backend/Dockerfile`, `.github/workflows/ci.yml` or `scripts/pre_pr.sh` has `--extra` or `--all-extras`.
- `backend/tests/eval/test_e7_embed.py` (7, all red on the missing `mkc.eval.e7_embed`): on the seeded corpus with two fake arms (`fake/a` 1024-d, `fake/b` 384-d, rankings unlike the stored vectors), each arm's precision@k and recall@k by hand; each arm embeds every corpus text once, unprefixed, and the scored questions itself; the report (`suite` `e7_embed`, `embedding_models` in the caller's order, `models`, `set_sizes`, flat `<model id>.precision@<k>` / `.recall@<k>`) writes through `write_report` and its Markdown names both models; an arm that fails on its documents or on its second query is never scored as finished (the run raises the `ModelError`, or that arm's metrics are all None and the report names it outside `metrics`, `embedding_models` and `models`, as E4's `failed` does); the run changes no `public` column and no `chunk` row.

### Pinned interfaces (MKC-58)

- `EmbeddingClient.from_settings(settings, provider="local", model=<name>, dim=<d>)` selects the local provider; `sentence_transformers` is imported only when the first `embed()` builds the model; without it, `ModelConfigError` with `uv sync --extra local-embeddings`. The local provider costs EUR 0 and returns `model_id` `local:<name>`; it encodes the texts as given (the arm adds the prefixes). The tests use `Settings(model_mode="live")`.
- `mkc.eval.e7_embed`: `LOCAL_MODEL` (an `EmbeddingModel`: provider `local`, `intfloat/multilingual-e5-small`, 384); `arm_embedder(settings, model)` (`embed(texts)`, `embed_query(question)`); `run_e7_embed(session, questions, *, split, arms)` with `arms` a mapping of model id to embedder; `e7_embed_report(result) -> dict` (suite `e7_embed`, not `e7`, so the latest E7 report stays the retrieval report).
- The fake `SentenceTransformer(name)` has `encode(sentences, **kwargs)` returning lists of floats; the provider converts each row to `float`s (a real one returns a numpy array).
- Implicit pin: the `built == [E5]` checks rule out a process-wide model cache (they would depend on test order); a cache belongs to the client or the factory.
- Not pinned: the `mkc eval e7` options (the development agent's, ruling C-4), the arms' metrics beyond vector-only ranking, cases, notes and spend.

### Questions for the coordinator (MKC-58, test agent)

1. `EmbeddingClient` refuses a model without a price, and `Provider` drives `contract_models` and `prices` in `models.yaml`, which is lane D's only this wave. A `local` provider needs either a `models.yaml` entry (lane D's file) or a cost-free path in `EmbeddingClient` that keeps `local` out of `PROVIDERS`. The tests pin only "EUR 0 and `local:<name>`". Note: `tests/models/test_config.py` pins `set(PROVIDERS)` to the four chat providers and `tests/models/test_contract_live.py` runs live contract tests per provider, which argues for keeping `local` out of `PROVIDERS`.
2. `EmbeddingClient` is live-only and `Settings.model_mode` defaults to `replay`. Should the local provider also need `MKC_MODEL_MODE=live` (assumed; the tests set it)?
3. The library is `sentence-transformers` and the extra name `local-embeddings` (a `[project.optional-dependencies]` extra, so `uv sync --extra local-embeddings`), not a dependency group (`uv sync --group`). Both are assumptions.
4. The ticket's success line says "vs Gemini embeddings", but ADR 004 records that the guardrail refused `google/gemini-embedding-001` and the product's model is `qwen/qwen3-embedding-8b` (decision 71). The tests take any model ids; the baseline arm is assumed to be `EMBEDDING` (Qwen).
5. Per arm only vector ranking is pinned; hybrid per arm would need the keyword side and fusion in memory.
6. The CLI is not pinned: how `mkc eval e7` starts the comparison (an option name) and that the install hint reaches the user are left to the development agent. Should the test agent pin an option name?
7. "No migration" is covered only as "the run changes no schema and no chunk"; a new migration file would still pass these tests (the review's diff covers it).

### Coordinator answers (MKC-58, rulings C-6 to C-12, 06.12.2026, after red head `9028cba`)

- C-6. `local` stays out of `PROVIDERS` and costs EUR 0 inside the embedding client; no `models.yaml` change.
- C-7. The local model also needs `MKC_MODEL_MODE=live` (as every embedding call).
- C-8. Go: add `sentence-transformers` as the optional extra `local-embeddings` in `[project.optional-dependencies]` (a recent stable version, pinned), then `uv lock`. Check that the image's install (`uv sync --locked --no-dev --no-editable`, no extra) and CI's `backend` sync do not install it, that `uv sync --locked` still passes, and run CI's dependency scan on the lock; if the new packages make the `dependency-scan` job or the image job fail, stop and report. The PR body says the dependency was added.
- C-9. The baseline arm is the product's embedding model (Qwen, decision 71; Gemini's embedding model was refused by the guardrail, ADR 004). The design row and the PR body state this deviation from the ticket's "vs Gemini" wording.
- C-10. Vector-only per arm is enough (the comparison is about the embedding model); the design row says so.
- C-11. `mkc eval e7 --compare-embeddings` runs the comparison (the local model's arm and the product's); without the extra the command exits 1 and prints the install hint. A red test first.
- C-12. No migration (the review checks the diff).

### Development (MKC-58)

- **Sub-issues:** MKC-58.1 (`#528`, the local provider and the extra) and MKC-58.2 (`#529`, E7's comparison and its CLI option); both assigned `qamran`, on the board `In progress`, linked to #58.
- **MKC-58.1, the local provider (`mkc/models/`):** `client.py` gains `LOCAL` and `EmbedProvider` (`Provider | Literal["local"]`, so `PROVIDERS` is unchanged, C-6); `EmbeddingClient` takes an `EmbedProvider` and prices a `LOCAL` model at EUR 0 (`_cost_eur`), still live only (C-7). `providers.py`: `make_embed_factory` loads a local model on its first call and keeps it in the factory (never process-wide); `local_model_class` imports `sentence_transformers` with `importlib` only then (`ModelConfigError` with `uv sync --extra local-embeddings` without the extra); a failed load is a `ModelConfigError` naming the error class; `local_embed_call` encodes the texts as given, normalised, and checks count and length (`ModelError`).
- **MKC-58.1, the extra (C-8):** `[project.optional-dependencies] local-embeddings = ["sentence-transformers==6.3.0"]` in `backend/pyproject.toml` (the version `uv lock` resolved, then pinned); `uv lock`: "Resolved 158 packages", `uv.lock` +626 lines, no line removed (no existing package moved; the new ones include `torch` 2.15.0, `transformers` 5.26.0, `numpy` 2.5.5 and the `nvidia-*` CUDA wheels of torch's Linux build). Checks: `uv sync --locked --dry-run` passes (only the project itself reinstalls); `uv export --frozen --no-dev --no-emit-project` (the image's set) and CI's `uv export --frozen --all-groups --no-emit-project` hold no `torch`, `transformers`, `sentence-transformers` or `nvidia-*` line, so the image and CI's `backend` and `dependency-scan` jobs never see the extra; CI's `uvx pip-audit@2.10.1 --strict --require-hashes --disable-pip` on that export: "No known vulnerabilities found"; the same with `--extra local-embeddings` added (for information; CI does not scan the extra): "No known vulnerabilities found". `tests/models/test_local_embeddings_extra.py`: "3 passed".
- **MKC-58.2, the comparison (`mkc/eval/e7_embed.py`, new):** `ArmModel` (provider may be `local`; `mkc.rag.embeddings.EmbeddingModel` is typed `Provider` and is not in the lane's grants, so `LOCAL_MODEL` is an `ArmModel`, not an `EmbeddingModel` as the red-test notes assumed; the tests read only `provider`, `model`, `dim`); `PRODUCT_MODEL` (Qwen, decision 71) and `LOCAL_MODEL` (`intfloat/multilingual-e5-small`, 384, decision 243); `arm_embedder` (e5: `E5Embedder` with the `passage:`/`query:` prefixes; Qwen: `ProviderEmbedder`; any other model is refused); `comparison_arms` (local first, so the free arm fails before the paid one calls); `run_e7_embed` (each arm embeds all chunk texts once, ranks by cosine in memory, ties by chunk id; unscored questions are not embedded; any arm error stops the run, decision 244); `e7_embed_report` (suite `e7_embed`, metrics `<model id>.precision@<k>`/`.recall@<k>`, spend from the arms that count it). The three red files: "18 passed".
- **MKC-58.2, the CLI's red test (C-11):** new `backend/tests/eval/test_e7_embed_cli.py` (5): `mkc eval e7 --compare-embeddings` writes `*-e7_embed.json`/`.md` (no `*-e7.json`) with `embedding_models` `[local:intfloat/multilingual-e5-small, openrouter:qwen/qwen3-embedding-8b]`; without the extra it exits 1 with `uv sync --extra local-embeddings` and the product's (paid, faked) arm was never called, nothing written; with `--judge` or `--rerank` it exits 2 ("--compare-embeddings runs alone, not with ...") before any call; `--help` lists the option. Red: "5 failed in 2.65s" (no such option).
- **MKC-58.2, the CLI (`cli.py`):** `eval_e7` gains the option `--compare-embeddings` (last parameter), a refusal with `--judge` or `--rerank` (exit 2) at its start and, after the set check, a delegate to `_eval_e7_embed`, a function appended at the end of `cli.py` in its own block (`QuestionSet` as a type-only import there; `TYPE_CHECKING` added to the `typing` import). The CLI tests: "26 passed" with the three red files and `test_e7_cli.py`.
- **Docs:** design section 18 rows 243 (the local model and provider), 244 (the comparison; it states the C-9 baseline deviation and C-10's vector-only arms) and 245 (the extra), all three used; ADR 004: the "Deferred" line and a pending MKC-58 bullet at the end (built, not run; the run and the choice are MKC-365's); the runbook's new last section "Embedding-model comparison (MKC-58)"; the backlog's MKC-58 entry (wave 15 scope and as built). The lane file's four bold sub-headings of the brief became `####` headings, and two code spans with a trailing space were reworded (markdownlint MD036 and MD038, which CI's `docs` job runs).
- **Test agent's red tests:** unchanged (`git diff 9028cba -- backend/tests/models/test_local_embeddings.py backend/tests/models/test_local_embeddings_extra.py backend/tests/eval/test_e7_embed.py` is empty). One deviation from the red-test notes: `LOCAL_MODEL` is an `ArmModel`, not an `EmbeddingModel` (see MKC-58.2 above); the tests read only its fields.
- **Checks at the build's end:** the three red files and the new CLI file: "23 passed in 20.95s"; `tests/eval tests/models tests/rag`: "1390 passed, 14 deselected, 4 warnings in 188.79s (0:03:08)"; the doc-related selection (`-k "docs or runbook or backlog or decision or adr or design or handoff or lane"`): "375 passed, 4368 deselected in 242.02s (0:04:02)"; `ruff check .`: "All checks passed!"; `ruff format --check .`: "738 files already formatted"; `mypy`: "Success: no issues found in 142 source files"; `scripts/check_*.py` all exit 0; markdownlint on the changed docs: "0 error(s)".
- **Commits over 200 lines (for the PR body):** the extra and the lock (`uv.lock` +626, generated); the comparison module (`e7_embed.py` 281 lines, one new module).

### Mutation pass (MKC-58, test agent, on head `282c385c`)

27 hand mutants on the new production logic (`mkc/models/providers.py`, `mkc/models/client.py`, `mkc/eval/e7_embed.py`, the `--compare-embeddings` part of `cli.py`), each applied alone, run, and reverted with `git checkout -- <file>` (no mutant committed; `git diff --stat 282c385c -- backend/src` is empty). Test set: the three red files, `tests/eval/test_e7_embed_cli.py`, `tests/models/test_client.py`, `tests/models/test_providers.py`, `tests/rag/test_embeddings_unit.py`, `tests/rag/test_embedding_trace_unit.py`, `tests/eval/test_e7_cli.py` (baseline "82 passed, 4 warnings in 18.47s").

- **Run 1:** 16 killed, 11 survived. Killed: M1 install hint text, M2 hint dropped, M3 cache process-wide, M8 local priced, M9 every model free, M11 `query:` without space, M12 the `passage:` prefix dropped, M13 ranking ascending, M15 top cut one short, M19 arm error swallowed to None metrics, M20 suite `e7`, M21 `models` empty, M22 CLI arm order product first, M23 refusal only for `--judge`, M24 refusal exit 1, M25 CLI setup error printed as class only.
- **Survivors (all mattered):** M4 no cache (the model loaded on every call), M5 local vector count check off, M6 length check only for shorter vectors, M7 a failed model load not a `ModelConfigError`, M10 local allowed outside live mode (C-7), M14 ties ranked by reverse chunk id, M16 corpus vectors not normalised (ranking by length, not cosine), M17 unscored questions embedded (spend without a metric), M18 an arm's short corpus reply scored (standing rule 13), M26 an arm's `ModelError` exit 2 instead of 1, M27 an unknown arm model not refused.
- **Gap tests:** new `backend/tests/eval/test_e7_embed_mutation_gaps.py` (13 tests, green on the real code: "13 passed in 8.14s"), one or more per survivor. Run 2 of the 11 survivors with it: 11 killed.
- **Total:** 27 tried, 27 killed, 0 survived. No production code changed; no real bug found. Whole test set with the gap file: "95 passed, 4 warnings in 16.95s".

### Gate and PR (MKC-58)

- **07.12.2026 00:50** (committer time of `5ce1ab27`): the coordinator merged `main` (PRs #527 and #530) into the branch, after the mutation pass (`6c68af20`). Append-only conflicts in design section 18 (rows 237 to 239, then 243 to 245) and the runbook (both sections kept). The coordinator granted lane C the gate slot.
- **Docs-fresh pass** on the merged head: rows 243 to 245 follow row 239; the runbook's MKC-58 section is the last one, after MKC-523's; the backlog's MKC-58 entry names the ticket on its changed line; markdownlint on the lane file found one code span with a trailing space in the mutation section (MD038), reworded. No claim in the touched docs differs from the code at the head (no lane C production code changed after `2f1e026`).
- **Full gate** (`bash scripts/pre_pr.sh`, on `82c348e`): exit 0, "pre-PR gate: all steps passed"; pytest "4743 passed, 7 skipped, 31 deselected, 7 warnings in 802.46s (0:13:22)". Commits over 200 lines as the gate lists them: `68f60be` 509, `6e1c111` 634, `3bb3876` 284, `6c68af2` 263. Next: this commit, the docs-only gate on it, the push and the PR.
- **Docs-only gate** on `64195d1`: exit 0, the pytest line carried from `82c348e`. PR body checked with `pr_docs_report.py --body` (exit 0); the coordinator's body scrub printed `left: 0`.
- **07.12.2026 01:07** (GitHub `createdAt` 2026-12-07T00:07:01Z): branch pushed, PR #533 opened (`Closes #58`, assigned `qamran`); `pr_docs_report.py --pr 533` exit 0. #58, #528 and #529 moved to `Testing`.
- **Next:** this commit, the docs-only gate on it, the push, the body update and `--pr 533`; then the coordinator's docs-drift check and the Fable review.
- **07.12.2026 01:33** (committer time of `d341d9f0`): PR #533 got no CI, as it conflicted with `main` after PR #531 merged. The coordinator merged `main` (PR #531) into the branch; the runbook's appended sections conflicted (both kept), the design rows merged cleanly. The merge brings #531's frontend files, so a full gate is needed; the coordinator granted lane C the gate slot again. markdownlint on the runbook and the lane file: "0 error(s)".
- **Full gate** (`bash scripts/pre_pr.sh`, on `d66fd96`, after the merge): exit 0, "pre-PR gate: all steps passed"; pytest "4743 passed, 7 skipped, 31 deselected, 7 warnings in 766.65s (0:12:46)". Next: this commit, the docs-only gate on it, the push, the body update and `--pr 533`.
- **Review:** PASS by the Fable review agent (PR comment 7468630995); not merged yet.
- **07.12.2026 02:06** (committer time of `1c1fc73d`): PR #534 merged, so the coordinator merged `main` (PR #534) into the branch; the runbook's appended sections conflicted (both kept). Checked after the merge: `git diff origin/main` on the runbook, the design doc, ADR 004 and the backlog holds only MKC-58's own lines (the runbook section "Embedding-model comparison (MKC-58)", now last after MKC-56's; rows 243 to 245 after rows 231 to 239; the ADR 004 lines; the backlog entry); no other lane's line moved. A full gate is next.
- **Full gate** (`bash scripts/pre_pr.sh`, on `c5bb1ad`, after the third merge): exit 0, "pre-PR gate: all steps passed"; pytest "4810 passed, 7 skipped, 32 deselected, 7 warnings in 777.85s (0:12:57)". Next: this commit, the docs-only gate on it, the push, the body update and `--pr 533`.

### MKC-452 (merged, PR #464, merge commit `26469cd`)

### Coordinator rulings (MKC-452, 04.12.2026)

1. **Decision block 177–178.** Mark unused numbers "not used" (a pure bug fix may need none).
2. **One Opus agent does the whole ticket** (a small ticket, as MKC-402 and MKC-448): red tests first, committed before the fix; then the fix; then a short mutation pass (at most **6** mutants on the changed lines of `mkc/api/eval_sets.py`, decision 162); then the gate, the push and the PR.
3. **Item 1:** the compose of the cut text moves inside the `try` around the strict re-read, so `ComposerError` (and any other `yaml.YAMLError`) answers 422 with the file unchanged. Red test: `verified: &n null` with `*n` used in another item.
4. **Item 2:** a red-or-pinning test with the dash-line null on the list's first item, which answers 422 with the file unchanged (it kills M5 directly).
5. **Item 3:** notes 3–5 go to the runbook's E8 form section as known limits (in place).
6. Grants: `backend/src/mkc/api/eval_sets.py`, new test files under `backend/tests/` (or the existing E8 form test file for added cases), the runbook's E8 form section, the backlog's MKC-452 entry, design section 18 rows 177–178 if used, `handoff/lane-c.md` (header switched to MKC-452).
7. No live calls. Never `HANDOFF.md` or the status doc. No migration.

### Red tests (MKC-452)

One new file, **`backend/tests/eval/test_e8_form_422.py`** (5 tests; it reuses the helpers of `test_e8_form_api.py`, `test_e8_form_one_verified_key.py` and the triage fixture, all unchanged). Command, from `backend/`:

`uv run pytest tests/eval/test_e8_form_422.py -q` gives "1 failed, 4 passed in 1.70s".

- **Red (1), for the right reason:** `test_a_layout_the_form_cannot_change_answers_422[anchored]`: `tr-dev-05` has `verified: &n null` and `tr-dev-06` has `verified: *n`; the answer returns 500 today (`assert 500 == 422`): the cut removes the anchor and `_insert` composes the cut text outside the `try`, so `ComposerError` is uncaught.
- **Pinning (green today):** `[first-dash]` (`tr-dev-05` first in the list, `- verified: null` on its dash line): 422 "layout check", the file unchanged, the item still open; `test_a_null_on_the_first_items_dash_line_is_not_cut` (2): `_cut_nulls` returns None for that layout. Ruling 4 note: after the fix the route test no longer tells M5 apart (the cut text then fails inside the `try`, also 422), so the direct `_cut_nulls` test is what kills M5.
- **Guard:** `test_the_layouts_are_open_items`: both layouts load strictly and keep `tr-dev-05` open with a null `verified`.

### Pinned interfaces (MKC-452)

- `POST /api/eval/disagreements/{set}/{id}` answers 422 with "layout check" in the detail and the file unchanged for both layouts.
- `mkc.api.eval_sets._cut_nulls(text, item_id, keys)` returns None for a null key on the dash line of the list's first item.

### Development (MKC-452)

- **Sub-issue:** MKC-452.1 (`#463`, assigned `qamran`, on the board `In progress`, linked to #452).
- **The fix (`mkc/api/eval_sets.py`, `_write_answer`):** `_insert(cut, ...)` and the encode of its text moved inside the `try` around the strict re-read; `new_raw` starts as the file's bytes, so a `yaml.YAMLError` (the `ComposerError` of an anchor cut away) or a `ValueError` there ends as the layout check's 422 with the file unchanged. `_cut_nulls` and `_insert` are unchanged. A pure bug fix: no decision (177–178 not used).
- **After the fix:** `uv run pytest tests/eval/test_e8_form_422.py -q`: "5 passed in 1.19s"; `uv run pytest tests/eval/ -q -k "e8_form"`: "88 passed, 434 deselected in 7.72s"; `ruff check`, `ruff format --check` and `mypy` on `eval_sets.py` clean. The red tests are unchanged.

- **Docs:** decisions 177 and 178 "not used" in design section 18 (a bug fix; no ADR); the backlog's new MKC-452 entry; the runbook's "E8 disagreements form (MKC-355)" section has a "Known limits (MKC-452)" list (notes 3–5, and the anchor case).

### Mutation pass (MKC-452, on head `cd3c71c`)

One mutant at a time on `backend/src/mkc/api/eval_sets.py` (the changed lines of `_write_answer`, and `_cut_nulls`'s dash check for ruling 4), each run with `uv run pytest -q -x` against `tests/eval/test_e8_form_422.py`, `test_e8_form_one_verified_key.py`, `test_e8_form_one_key_mutation_gaps.py`, `test_e8_form_details.py`, `test_e8_form_api.py` and `test_e8_form_mutation_gaps.py`; the file restored after each (`git status` clean after the pass). Baseline of these files: "88 passed in 7.38s".

- **Tried: 6, killed: 6, survived: 0.** No gap test needed; no real bug; no production code changed.

| Id | Mutant | Killed by |
|---|---|---|
| M1 | `_insert` back outside the `try` (the code before the fix) | `test_a_layout_the_form_cannot_change_answers_422[anchored]` |
| M2 | the `except` narrowed to `ValueError` | `test_a_layout_the_form_cannot_change_answers_422[anchored]` |
| M3 | the encode without the None check | `test_a_layout_the_form_cannot_change_answers_422[first-dash]` |
| M4 | `_cut_nulls`'s "nothing before the key" check dropped (MKC-440's M5) | `test_a_null_on_the_first_items_dash_line_is_not_cut[keys0]` |
| M5 | `_insert` called on a None cut | `test_a_layout_the_form_cannot_change_answers_422[first-dash]` |
| M6 | an error in the re-read accepted as the wanted set | `test_a_layout_the_form_cannot_change_answers_422[anchored]` |

### For the status doc (MKC-452; the coordinator writes it)

- MKC-452 (lane C, wave 12): the E8 form answers 422 "layout check", never 500, when the cut text no longer composes (an anchor on the answered null line used by an alias elsewhere); the dash-line null on the list's first item is pinned (route 422, `_cut_nulls` None). PR #451's review notes 3–5 are known limits in the runbook. Sub-issue MKC-452.1 (`#463`). Decisions 177–178 not used. No live call, no spend, no migration, no new dependency.

### MKC-440 (merged, PR #451, merge commit `7a78596`)

### Coordinator rulings (MKC-440, 04.12.2026)

1. **Decision block 169–170** (MKC-402 left 167 not used; MKC-448 has 168). Mark unused numbers "not used".
2. **Grants:** `backend/src/mkc/api/eval_sets.py` (the answer write: replace an existing `verified:` line, also `verified: null` or `verified: ~`, instead of appending), its tests (`backend/tests/` E8 form tests, new files welcome), `handoff/lane-c.md`, the backlog's MKC-440 entry, design section 18 for your numbers. The four set files under `eval/` stay byte-for-byte unchanged (a test pins that).
3. **Red first:** answering an item that has `verified: null` leaves exactly one `verified:` key, and the file loads with a strict YAML loader that refuses duplicate keys (write the loader in the test, e.g. a `yaml.SafeLoader` subclass whose mapping constructor raises on a repeated key). Also the case with no `verified` line, and one with `verified: ~`.
4. #355's key line shows `Â·`: fix the issue body on GitHub with a UTF-8 `--body-file` (the coordinator allows this one edit of #355), and say so in the PR.
5. **Decision 162:** this changes production logic (`eval_sets.py`), so the test agent runs a short mutation pass (about 10 mutants are enough for this size) before the first push.
6. No live calls. Never `HANDOFF.md` or the status doc.

### Coordinator answers to the test agent's questions (MKC-440, 04.12.2026, after red head `7ea0ab5`)

7. Cover the other null spellings too (same root cause, small): a bare `verified:` line, and `answered_at: null` / `opened_at: null` (and `~`) must each end with exactly one key after an answer. Add the tests (red first) and the fix.
8. The repo-set hash guard would break MKC-365's legitimate verification pass. Change it (with the reason in the PR body, as a changed test-agent test) to: the answer tests work on temp copies and leave the four repo set files byte-for-byte as they were before the test (hash before/after in the same test), not a hard-coded hash. "The four set files are unchanged" in this PR is shown by `git diff origin/main --stat -- eval/` in the PR body.

### Red tests (MKC-440)

One new file, **`backend/tests/eval/test_e8_form_one_verified_key.py`** (15 tests; it reuses the helpers of `test_e8_form_api.py` and the fixture sets of `e8_form_fixtures.py`, both unchanged). Command, from `backend/`:

`uv run pytest tests/eval/test_e8_form_one_verified_key.py -q` gives "10 failed, 5 passed in 2.38s".

- **Red (10), each for the right reason:** the answer route returns 200 today, then the item's mapping holds two `verified` keys (`assert 2 == 1`) or the strict loader raises `ConstructorError ... found duplicate key 'verified'`.
  - `test_answering_an_explicit_null_leaves_one_verified_key` (8): the open triage item `tr-dev-05` with `verified: null` or `verified: ~`, as its last key or in the middle of its block (after `text:`), with LF and with CRLF line ends. After the answer: exactly one `verified` key in the item's mapping (counted on `yaml.compose`, which keeps repeats); the file loads with the strict loader and reads `verified: false`; `load_set` reads the answer, `answered_at` and `opened_at`; `check_set` is empty; the item leaves the list; every other line of the file is kept, in order; the file keeps its line ends (no bare LF in a CRLF file).
  - `test_the_answer_replaces_the_null_whatever_the_label` (2): `true` and `false` both replace the null; no `verified: null` line is left.
- **Guards (5), green today:** an item with no `verified` line still gets exactly one (the MKC-355 shape); the fixture shapes are open items with one null `verified`; the strict loader refuses a repeated key and reads a plain file; the fixture sets and the repo's four sets load strictly; the repo's four set files are unchanged (sha256 of each file with CRLF read as LF, as on `main` `94c6898`; replaced by the before/after hash, answer 8, see "Development (MKC-440)").
- The E8 form files together, `uv run pytest tests/eval/ -q -k "e8_form"`: "10 failed, 53 passed, 403 deselected in 7.04s" (the 10 are this file's red tests).

### Pinned interfaces (MKC-440)

- No new interface. The route and its body stay as MKC-355 pinned them: `POST /api/eval/disagreements/{set}/{id}` with `If-Match` and `{"verified", "opened_at"}`, 200 on an open item that carries `verified: null` or `verified: ~`.
- The written file: exactly one `verified` key in the answered item's mapping, readable by a duplicate-key-refusing `yaml.SafeLoader` subclass; every line outside the item's `verified`, `answered_at` and `opened_at` lines kept, in order; the file's line ends kept.
- Not pinned: where `verified`, `answered_at` and `opened_at` land in the block (the null line replaced in place, or removed and the three lines added at the end, both pass).

### For the development agent (MKC-440)

- Today `_insert` (`mkc/api/eval_sets.py`) appends the three lines after the item's last key; the layout check passes because PyYAML keeps the last of two keys. The item's `yaml.compose` node already gives the `verified` key's position (`key.start_mark`, `value.end_mark`), so the old line can be replaced or cut before the new lines go in.
- A strict re-parse of the new text in the layout check (a duplicate-key-refusing loader instead of `yaml.safe_load`) would turn any slip into a 422 instead of a bad file; that is your call.
- Ruling 4: fix #355's body (`Â·` in its key line) with `gh issue edit 355 --body-file <UTF-8 file>`, and say so in the PR.
- Decisions 169–170 in design section 18; mark an unused one "not used".

### Development (MKC-440)

- **Sub-issue:** MKC-440.1 (`#450`, assigned `qamran`, on the board `In progress`, linked to #440).
- **Answer 7 tests (red first):** `test_every_null_spelling_ends_with_one_key_each` (14: a bare `verified:` last or mid-block, `answered_at: null` / `~`, `opened_at: null` / `~`, all three at once; LF and CRLF) and the fixture guard `test_the_other_null_shapes_are_open_items`, in the test agent's file. `uv run pytest tests/eval/test_e8_form_one_verified_key.py -q` before the fix: "24 failed, 6 passed in 4.10s".
- **Answer 8 (a changed test-agent test):** `test_the_repo_set_files_are_unchanged` (pinned sha256 per file) is replaced by `test_an_answer_leaves_the_repo_set_files_as_they_were` (hash before and after an answer to a fixture set in a temporary folder, in the same test), so MKC-365's verification pass can change the set files.
- **The fix (`mkc/api/eval_sets.py`, decision 169):** `_cut_nulls` cuts the item's null lines (`null`, `~` or empty; found on the `yaml.compose` node by the null tag) for the keys the answer writes (`verified`, `answered_at`, and `opened_at` only when the page sent it) before `_insert` adds the answer's lines at the end of the block. A null line that holds anything else (`- verified: null` as the block's first key, a trailing comment) is not cut, and the layout check refuses with 422. The layout check now re-reads the new text with `_StrictLoader` (a `yaml.SafeLoader` that refuses a repeated key), so a non-null `answered_at` already in an open item is a 422, not a file with two keys. Reads of the set files stay on `yaml.safe_load`.
- **Development agent's own tests:** `test_an_answer_that_would_repeat_a_key_is_refused` (2: a non-null `answered_at` already set; a null key on the dash line): 422 "layout check", file unchanged. Red on the code before the fix ("2 failed, 30 deselected in 1.44s"), green after.
- **After the advisor's check (development agent):** two more tests, red first ("2 failed, 32 passed in 8.57s"): `test_a_null_opened_at_stays_when_the_answer_sends_none` (an answer without `opened_at` keeps the item's `opened_at: null` line, once) and the `null-with-comment` case of `test_an_answer_that_would_repeat_a_key_is_refused` (422, the comment not lost). The runbook's MKC-355 section (lane C's own) now says null lines are replaced and names the new 422 cases.
- **After the fix:** `uv run pytest tests/eval/test_e8_form_one_verified_key.py -q`: "32 passed in 3.46s"; `uv run pytest tests/eval/ -q -k "e8_form"`: "80 passed, 403 deselected in 7.42s"; `uv run pytest tests/eval/ tests/api -q -p no:cacheprovider` (lane DB): "549 passed in 107.16s (0:01:47)". `ruff check .`, `ruff format --check .` and `mypy` clean.
- **On the final code (after the advisor's check):** `uv run pytest tests/eval/test_e8_form_one_verified_key.py -q`: "34 passed in 7.05s"; `uv run pytest tests/eval/ -q -k "e8_form"`: "82 passed, 403 deselected in 16.15s"; `ruff check .`, `ruff format --check .` and `mypy` clean.
- **Docs:** decision 169 and decision 170 (not used) in design section 18, and decision 150 marked "Amended by decision 169"; the backlog's MKC-440 entry. No ADR changes (decision 150 has none); no new runbook step, the runbook's "E8 disagreements form (MKC-355)" section updated (null lines replaced, the new 422 cases).
- **Ruling 4 done:** #355's body had `Â·` twice in its key line; replaced with `·` and written back with `gh issue edit 355 --body-file` (a UTF-8 file) on 04.12.2026; its first line now reads `**Key:** MKC-355 · **Phase:** phase-7 · ...`.
- **The four set files:** `git diff origin/main --stat -- eval/` is empty (for the PR body).

### Mutation pass (MKC-440, test agent, on head `5ba51fe`)

One mutant at a time on `backend/src/mkc/api/eval_sets.py` (the new logic: `_cut_nulls`, `_StrictLoader`, the keys cut, the comment and dash refusals), each run with `uv run pytest -x -q` against `tests/eval/test_e8_form_one_verified_key.py`, `test_e8_form_details.py`, `test_e8_form_api.py` and `test_e8_form_mutation_gaps.py`, and the file restored after each. Baseline of these files: "82 passed in 15.11s".

- **Run 1 (before the gap test):** tried: 12, killed: 10, survived: 2 (M5, M7).
- **Run 2 (the 2 survivors, with `tests/eval/test_e8_form_one_key_mutation_gaps.py`):** tried: 2, killed: 1 (M7), survived: 1 (M5, NE).
- **After the gap test:** tried: 12, killed: 11, survived: 1. The gap file on the code as it is: "1 passed in 1.77s". No real bug found; no production code changed.

| Id | Mutant | Run 1 | Killed by, or class |
|---|---|---|---|
| M1 | `_cut_nulls` cuts the answer's keys whatever their value (null-tag check dropped) | killed | `test_an_answer_that_would_repeat_a_key_is_refused[answered-set]` |
| M2 | `_cut_nulls` cuts every null key of the item (key filter dropped) | killed | `test_a_null_opened_at_stays_when_the_answer_sends_none` |
| M3 | only `verified` is cut | killed | `test_every_null_spelling_ends_with_one_key_each[lf-all-three]` |
| M4 | all three keys are cut, also without `opened_at` in the answer | killed | `test_a_null_opened_at_stays_when_the_answer_sends_none` |
| M5 | the "nothing before the key" check dropped (the dash case) | survived | NE: cutting `- verified: null` removes the item's dash, so its keys join the item before it; the strict re-read or the layout check then refuses with 422, as pinned by `[null-not-alone]` |
| M6 | the "nothing after the value" check dropped (the comment case) | killed | `test_an_answer_that_would_repeat_a_key_is_refused[null-with-comment]` |
| M7 | the "key and value on one line" check dropped | survived | `test_a_null_on_the_next_line_after_a_commented_key_is_refused` (a `verified:  # comment` line with `~` on the next line was cut and the comment lost) |
| M8 | the layout check re-reads with `yaml.safe_load` (strict off) | killed | `test_an_answer_that_would_repeat_a_key_is_refused[answered-set]` |
| M9 | `_StrictLoader` never raises | killed | `test_an_answer_that_would_repeat_a_key_is_refused[answered-set]` |
| M10 | the cut keeps the line end | killed | `test_answering_an_explicit_null_leaves_one_verified_key[lf-null-last]` |
| M11 | the cut starts one character early (takes the line end before) | killed | `test_answering_an_explicit_null_leaves_one_verified_key[lf-null-last]` |
| M12 | the spans are cut in file order, not from the end | killed | `test_every_null_spelling_ends_with_one_key_each[lf-all-three]` |

### For the status doc (MKC-440; the coordinator writes it)

- MKC-440 (lane C, wave 12): the E8 form replaces an item's null `verified`, `answered_at` and `opened_at` lines (`null`, `~` or empty) instead of repeating the key; the layout check refuses any repeated key with 422 (decision 169; 170 not used). Sub-issue MKC-440.1 (`#450`). #355's key line fixed on GitHub. The four set files unchanged. No live call, no spend, no migration, no new dependency.

### Open questions (MKC-440, test agent; answered by the coordinator's answers 7 and 8)

1. **Other explicit nulls:** a bare `verified:` (also null in YAML) and explicit `answered_at: null` or `opened_at: null` lines would give the same duplicate key. They are outside ruling 2, so they are not pinned; the development agent may cover them. Answered (answer 7): covered, see "Development (MKC-440)".
2. **The hash pin:** MKC-365's pass will change the four repo set files; it must update `REPO_SETS` in the new test file then. Answered (answer 8): the pinned digests are gone; the guard hashes the files before and after an answer.

### MKC-355 (merged, PR #429, merge commit `df72f06`)

### Coordinator rulings (MKC-355, 03.12.2026)

1. The form is a page in the product (the user's standing rule: verification happens in the product through a form, never by editing JSON or YAML or CSV). An admin-only page (behind `RequireAdmin`, the API behind the admin check like the review queue) that lists exactly `mkc.eval.e8_sets.disagreements(set)` for the four sets in `eval/e8/` (scope, stated, injection, triage): each item's text, both labels and the question asked; the user picks the right label; the answer is written to the item's `verified` field in the set file; the set still passes `check_set`; verified items leave the list.
2. The set files stay the source of truth (decision 124). The page is used locally (API run locally against the repo's `eval/e8/`); the directory comes from a setting (an append block in `config.py`/`.env.example`, e.g. `MKC_EVAL_SETS_DIR`, default the repo's `eval/` when it exists). Where the directory is missing (production), the API answers a clear "not available here" (e.g. 404/503 with a fixed detail) and the page shows it.
3. Time spent: the form records when each answer was given (and the page opened), so the hours can be logged; the user's real pass and the hours in the status doc happen in MKC-365 (drafted items and their second-model cross-check come first). Test that an answer stores its time.
4. Keep the item shape general (a set name and an item id) so E3 and E7 sets (MKC-39, MKC-52) can be added later; build only E8 now.
5. Grants: `mkc.eval.e8_sets` (lane C owns it; additive changes only), a new `backend/src/mkc/api/eval_sets.py` (or similar), one `include_router` line in `app.py`, a new frontend page under `frontend/src/pages/` with `frontend/src/lib/evalSets.ts` (or similar) and one route line plus one nav link, tests in `backend/tests/eval/` and the frontend test files. Writes are atomic (write a temp file, then replace) and refuse a stale write (e.g. an `If-Match` or version check, like the decision API). Decisions 149–151.

### Coordinator's answers to the test agent's questions (MKC-355, 03.12.2026)

1. The `opened_at`/`answered_at` pairs are enough for MKC-365 to sum the hours; no separate session record.
2. The times are additive fields on `Item` in the set file, so one answer is one atomic write; `check_set` and `load_set` keep accepting files without them.
3. 409 for an item that is not open: accepted.
4. An answer that would make the set fail `check_set` is refused with 422 and the file unchanged; the detail says in plain words why (which check), so the user can tell the coordinator. Accepted as the safe default.

Recorded in decisions 149 to 151 (design section 18).

### Development (MKC-355)

- **Sub-issues** (assigned `qamran`, on the board, linked to #355): MKC-355.1 (`#406`, the API and the answer times in the set file), MKC-355.2 (`#407`, the page), MKC-355.3 (`#408`, docs).
- **Backend:** `backend/src/mkc/api/eval_sets.py` (`build_router(settings)`, `get_clock`, `DEFAULT_SETS_DIR`, the three routes); one `include_router` line in `app.py`; `Item.answered_at` and `Item.opened_at` (optional) in `mkc/eval/e8_sets.py`; `Settings.eval_sets_dir` (`MKC_EVAL_SETS_DIR`), one append block each in `config.py` and `.env.example`.
- **Frontend:** `frontend/src/pages/EvalSetsPage.tsx`, `frontend/src/lib/evalSets.ts`, one route (`/eval/sets`, behind `RequireAdmin`) in `App.tsx`, one nav link in `AppShell.tsx`. After a saved answer the page drops the item and puts the returned version on the set's other items (no reload of the list).
- **How an answer is written (decision 150):** the lines `verified`, `answered_at` and `opened_at` are added at the end of the item's block, found through the YAML node positions; every other byte stays (comments, wrapped text, LF or CRLF). The new text is parsed and must equal the set with only that item changed (the layout check), then `check_set` runs, then a temporary file in the same folder is `os.replace`d onto the set file. The times live only in the set file; `GET /api/eval/answers` reads them from there.
- **Order of the refusals on an answer:** 503 (no sets directory), 404 (unknown set), 428 (no `If-Match`), 503 (the set file is missing or not a valid set), 412 (stale version), 404 (unknown item), 409 (not open), 422 (not a label, the layout check, `check_set`), 500 (the replace failed; file unchanged). A body that is not valid (a number, an unknown key, a time without a zone) is 422 before any of these, after the 401 and 403.
- **The test agent's tests:** none changed.
- **Own tests:** `backend/tests/eval/test_e8_set_times.py` (3: files without the times load as before; the times load as aware datetimes; they change no check and no `truth`) and `backend/tests/eval/test_e8_form_details.py` (15: LF and CRLF files keep their line ends byte for byte; a last line without a line end; wrapped text ending in a comment; the strict body; the plain-words 422 details; an item written on one line is refused, not rewritten; an unreadable or missing set file is a 503 naming it; the times live only in the set file; an item verified by hand is not a logged answer).
- **Known limits (for the mutation pass and the review):**
  - The write lock is per API process. The form is for one local user and one API process; a second process is caught by the version check up to the moment of the replace, not after it.
  - The nav link "Eval sets" is shown to every visitor, like "Review", "Runs" and "Admin"; the page and the API are admin only.
  - An item written on one line (YAML flow style) cannot be answered in the form (422, the layout check). The repo's four files use one block per item.
  - A set that already fails `check_set` refuses every answer until it is fixed (the 422 names the problems).

### For the status doc (MKC-355; the coordinator writes it)

- MKC-355 (lane C, wave 11): the E8 disagreements form. Page `/eval/sets` (admin only, nav link "Eval sets"); routes `GET /api/eval/disagreements`, `POST /api/eval/disagreements/{set}/{id}` (`If-Match`) and `GET /api/eval/answers` in `mkc.api.eval_sets`; setting `MKC_EVAL_SETS_DIR` (empty = the repo's `eval/`).
- Decisions 149 (the form is a page, used locally; 503 "not available here" in production), 150 (the answer and its times are one atomic write to the set file; `Item.answered_at`, `Item.opened_at`) and 151 (the refusals: 428, 412, 404, 409, 422 in plain words).
- The set files stay the source of truth (decision 124); answers are committed with `git` after a pass (runbook "E8 disagreements form (MKC-355)").
- Production: the image ships no `eval/`, so the page says the sets are "not available here". Expected; nothing to configure.
- No live call, no spend, no migration, no new dependency.
- Not done here, waits for MKC-365: the drafted items and their second-model cross-check (the repo's four sets hold only `derived` items today, so the form's list is empty on them), the user's pass in the form, and the hours in the status doc (summed from the `opened_at`/`answered_at` pairs of `GET /api/eval/answers`). Issue #355 was amended to say so (coordinator ruling, 03.12.2026): its criteria now ask for the answers in `verified` with the times the hours are summed from, shown by tests; nothing of this ticket stays open.

### Coordinator rulings after the development (MKC-355, 03.12.2026)

1. Issue #355 was amended: the user's real pass and the hours in the status doc move to MKC-365. The PR closes #355, and its criteria list is the amended issue's.
2. The nav link "Eval sets" shown to every visitor is accepted (the page and the API are admin only).
3. A set that already fails `check_set` refusing every answer is accepted.

### Mutation pass (MKC-355, test agent, on head `9544b5e`)

One mutant at a time by hand on `backend/src/mkc/api/eval_sets.py`, each against `tests/eval/test_e8_form_api.py`, `test_e8_form_details.py`, `test_e8_set_times.py` and `test_e8_sets.py` (`uv run pytest -x -q`), reverted with `git checkout`. Baseline of these files with `test_e8_mutation_kills.py`: "96 passed in 13.61s". The frontend was not mutated (the 20 mutants went to the write path).

- **Run 1 (before the gap tests):** mutants tried: 20, killed: 11, survived: 9.
- **Run 2 (the 9 survivors against `tests/eval/test_e8_form_mutation_gaps.py`):** tried: 9, killed: 8, survived: 1 (M2, NE).
- **After the gap tests:** tried: 20, killed: 19, survived: 1. The gap file on the code as it is: "10 passed in 2.05s". No gap test is red on the development agent's code.

| Id | Mutant | Run 1 | Killed by, or class |
|---|---|---|---|
| M1 | `_etag` keeps an empty value (`If-Match: ""` is 412, not 428) | survived | `test_an_empty_if_match_is_a_missing_one` |
| M2 | `_etag` no longer strips `W/` | survived | NE: the page sends a strong `"<version>"`; a weak tag is not pinned |
| M3 | the 428 is checked before the unknown-set 404 | survived | `test_an_unknown_set_is_404_before_the_header_is_asked_for` |
| M4 | `_read` accepts a file that names another set | killed | `test_a_set_file_that_cannot_be_read_is_a_503_naming_it` |
| M5 | the version hashes the bytes without the blank ends | survived | `test_any_change_to_the_bytes_is_a_new_version` |
| M6 | `_insert` without the block-scalar branch (`end.column == 0`) | survived | `test_an_item_whose_last_key_is_a_block_scalar` |
| M7 | `_insert` always writes LF | killed | `test_the_file_keeps_its_line_ends` |
| M8 | `_insert` without the "no final line end" branch | killed | `test_the_last_item_of_a_file_without_a_final_line_end` |
| M9 | the temporary file is made in the system's folder, not next to the set file | survived | `test_the_temporary_file_is_written_next_to_the_set_file` |
| M10 | the temporary file is not removed when the replace fails | killed | `test_a_failed_replace_leaves_the_file_whole` |
| M11 | no layout check (`written != wanted`) | killed | `test_an_item_written_on_one_line_is_refused_not_rewritten` |
| M12 | the file is replaced before `check_set` | killed | `test_an_answer_that_breaks_check_set_is_refused` |
| M13 | the response carries the old version | killed | `test_an_answer_of_false_lands_in_verified_and_leaves_the_list` |
| M14 | no 412 check | killed | `test_a_stale_version_is_refused` |
| M15 | `GET /api/eval/answers` not sorted by time | survived | `test_answers_are_sorted_by_their_time_not_by_set` |
| M16 | the answers are the items with `verified`, not with `answered_at` | killed | `test_an_answer_stores_its_time` |
| M17 | the write runs without the lock | survived | `test_the_write_runs_under_the_lock` |
| M18 | `opened_at` accepts a time without a zone | killed | `test_the_answer_body_is_strict` |
| M19 | the body allows unknown keys | killed | `test_the_answer_body_is_strict` |
| M20 | the added lines always get two spaces of indent | survived | `test_items_indented_under_the_items_key` |

**Finding for the coordinator (a probe, not a mutant; production code not changed, no test pins it):** an open item that already carries an explicit `verified: null` line (or `answered_at: null`, `opened_at: null`) is answered by adding a second `verified:` line, so the item's block then holds the key twice. PyYAML reads the last one, so the layout check and `check_set` pass and the answer shows as given, but a strict YAML reader refuses a duplicate key. None of the repo's four set files has such a line (`grep -c "verified: null" eval/e8/*.yaml` gives 0 for each). A follow-up could refuse it (422, the layout check) or replace the line.

### Red tests (MKC-355)

Red commits (insertions from `git log --shortstat`): `62328a0` (backend API, 686 in two files: the fixture module and the test file), `8400227` (page and route, 274 in two files), then `65ee095` (this file) and the fix commit after it (the advisor's check: the production 503 case, two assertions that could pass for the wrong reason, a TypeScript unused parameter). The two red commits are over 200 lines (test files only); the PR body discloses them. No live call.

- **`backend/tests/eval/e8_form_fixtures.py`:** four small synthetic sets, written under a temporary `e8/` (the repo's sets hold no drafted item yet). They hold every near-miss: derived items, a drafted item whose check agrees (`tr-dev-06`), a drafted item already verified (`tr-dev-07`), and five disagreements (`EXPECTED`). Dev keeps two items of each class, so one answer leaves `check_set` empty.
- **`backend/tests/eval/test_e8_form_api.py`** (23 tests). `cd backend; uv run pytest tests/eval/test_e8_form_api.py -q` gives "23 failed in 1.79s": 22 on `ModuleNotFoundError: No module named 'mkc.api.eval_sets'`, 1 on `AttributeError: 'Settings' object has no attribute 'eval_sets_dir'`. An autouse guard checks that the repo's own `eval/e8/*.yaml` stay byte-identical.
  - Auth: 401 without a token, 403 without the admin role (list, answer, answers).
  - The list is exactly `disagreements()` per set, in `SET_NAMES` order and file order. Each item has the source's text, label and check, the wired question's `instructions` and its choices. An empty setting reads the repo's sets (`DEFAULT_SETS_DIR`). Production (the setting empty, the default directory absent) gives 503 with "not available here". A setting naming a missing directory gives 503 with "not available here" on both routes.
  - An answer of `false` lands in `verified`; `check_set` stays empty; the other items are unchanged; the item leaves the list; the response carries a new version. A scope answer may be a third label. A non-label (a bool on scope, an unknown string, a string or null on a yes/no set) is 422, file unchanged. An answer that would break `check_set` (dev left with one class; item ids without "dev") is 422 naming `dev`, file unchanged.
  - File fidelity: the old lines stay, in order (header comment, umlauts, `set:`); 1 to 4 lines are added.
  - Unknown set or id: 404 naming it. A derived, agreeing or already verified item: 409 naming it, file unchanged.
  - `If-Match`: 428 without; 412 after an edit out of band, file unchanged. Two answers in one set: the old version is 412, the returned one works.
  - Atomic: `os.replace` raising gives a 5xx; the file is unchanged, no file is left over, the item is still listed.
  - Time: with `get_clock` overridden, `answered_at` is the clock's time. `GET /api/eval/answers` lists `{set, id, verified, answered_at, opened_at}` after a restart (a fresh app on the same directory), in the order given.
- **`frontend/src/pages/EvalSetsPage.test.tsx`** (7 tests) and **`EvalSetsPage.route.test.tsx`** (3). `cd frontend; npx vitest run src/pages/EvalSetsPage.test.tsx src/pages/EvalSetsPage.route.test.tsx` gives "Test Files  2 failed (2)" and "Tests  3 failed (3)": the page file fails on the import (`Failed to resolve import "@/pages/EvalSetsPage"`), so its 7 tests are not counted; the 3 route tests fail on the missing heading, the missing "Admin role required" and the missing "Eval sets" link. `npm run typecheck` gives one error only: `src/pages/EvalSetsPage.test.tsx(6,30): error TS2307: Cannot find module '@/pages/EvalSetsPage'`. ESLint passes on both files. The list mock leaves out items answered with a 200, so the page may reload the list after an answer or drop the item locally. The 412 mock's detail is "precondition failed", so the reload text must be the page's own.
  - Page: each item is a group named with its id, with its text, the question, `Label: <x>`, `Cross-check: <y>` (yes/no for bools), one radio per choice and a "Save answer" button. Saving posts `{verified, opened_at}` with `If-Match: "<version>"`; `false` is sent as `false`; the item leaves the list; the next answer in the same set sends the returned version. A 412 shows an alert asking to reload and keeps the item. The 503 detail is shown. An empty list says "no disagreements".
  - Route: `/eval/sets` behind `RequireAdmin`, no `/api/eval` call for a non-admin, nav link "Eval sets".

### Pinned interfaces (MKC-355)

- Backend module `mkc.api.eval_sets` with a dependency `get_clock()` that returns a callable giving an aware `datetime`; its router is included in `create_app` (one line).
- Setting `Settings.eval_sets_dir: str` (`MKC_EVAL_SETS_DIR`): the directory holding `e8/<set>.yaml`; empty means `mkc.api.eval_sets.DEFAULT_SETS_DIR`, which equals the repo's `eval/` (`SETS_DIR.parent`) and is read at request time (the production test patches it to a missing path). A directory that does not exist: 503 with a detail containing "not available here". The tests set the env var before they build `Settings`, so reading it from the `Settings` passed to `create_app` or through `Depends(get_settings)` both work.
- `GET /api/eval/disagreements` (admin): a list of `{suite: "e8", set, id, text, label, check, question, choices, version}`. `choices` is `list(SCOPE_QUESTION.criteria)` for scope and `[true, false]` otherwise. `question` is the wired question's `instructions` (`SCOPE_QUESTION`, `stated_question(FACT_TEXT[fact])`, `INJECTION_QUESTION`, `PAGE_QUESTION`). `version` is the set file's version: any change to the file changes it.
- `POST /api/eval/disagreements/{set}/{id}` (admin), header `If-Match: "<version>"`, body `{"verified": <label>, "opened_at": <ISO datetime, optional>}`: 200 with `{set, id, verified, version, answered_at}`; 428, 412, 404, 409, 422 and 503 as above.
- `GET /api/eval/answers` (admin): the answers given, oldest first, `{set, id, verified, answered_at, opened_at}`, kept on disk.
- Frontend: `EvalSetsPage` (no props) in `@/pages/EvalSetsPage`, h1 "Eval sets", route `/eval/sets`, nav link "Eval sets". `lib/evalSets.ts` is not pinned.

### For the development agent (MKC-355)

- Where the answer times live is free: the tests read them only through `GET /api/eval/answers`. Two options. An additive optional field on `Item` (e.g. `verified_at`, with `opened_at`), written in the same atomic write as `verified`: one write, and the file-fidelity test allows up to 4 added lines. Or a log file under the sets directory: a second write, made after the set file's replace (say so in the PR).
- Writing `verified` without losing comments: insert a `verified: <value>` line (indented like the item's keys) into the item's block (after its last key) rather than dumping the YAML again. Then `load_set` and `check_set` the new text before the replace (422 on a problem). Write the temp file in the same directory, `os.replace` it, and remove the temp file when the replace fails.
- Version: a hash of the file's bytes works (an edit out of band must change it).
- The question: `mkc.eval.e8.request(set_name, item)` gives `(questions, qid)`; `questions[qid].instructions` is the text.
- Unknown set: `SET_NAMES` decides. The 404 must name the set, so a missing route's "Not Found" never passes.

### Assumptions and open questions (MKC-355, for the coordinator; none blocks the development agent)

1. **Page opened:** the page sends `opened_at` (when it loaded) with each answer; the server stamps `answered_at` with its clock. MKC-365 can sum the hours from these pairs. An explicit "session" record instead would be an additive change.
2. **Settled items are 409**, not 404: they exist but are not open.
3. **Version per set file**, not per item: after one answer the page uses the returned version for the next item of the same set (tested); another open tab gets a 412.
4. **A correct label can be refused:** an answer that would leave the set failing `check_set` (e.g. dev with one class) is 422, the file unchanged. The page shows the detail; the set needs another item before that answer fits.
5. **Decisions 149–151:** written by the development agent in design section 18 (no ADR changes: the form adds to decision 124's set format and changes no ADR's decision); the test agent wrote none. Questions 1 to 4 are answered above ("Coordinator's answers").

### MKC-48 (merged, PR #359, merge commit `004a612`)

- `MKC-48` (`#48`), E8 decision-layer evaluation (feature 68): PR #359 (assigned `qamran`; merged on 03.12.2026 as `004a612`), built by the development agent on the test agent's red tests (sub-issues MKC-48.1 to 48.4, `#351`–`#354`); decisions 124 to 126, ADR 004 amendment, status doc and runbook updated. Follow-up for the user's form: MKC-355 (`#355`, Backlog). No live call. Waits for the final eval: the user's verification of the sets, the live run of both backends, the real tuning and pinning. Carried from the MKC-47 review: N4 fixed (decision 126); N5: the tuning addresses it (decision 125).

### Development (MKC-48)

- **Sub-issues** (assigned `qamran`, on the board, now `Testing`): MKC-48.1 (#351, the replay key with the structured-output method (N4) and the pinned bands), MKC-48.2 (#352, the four labelled sets and their check), MKC-48.3 (#353, runner, report, tuning and `mkc eval e8`), MKC-48.4 (#354, docs).
- **Coordinator's rulings on the open questions (02.12.2026)**, recorded in decisions 124 to 126:
  1. Score: no Score set in this ticket; the E8 report lists `score` as "not measured" with the reason.
  2. CLI: an appended `mkc eval e8` command now, runnable on replay, tested.
  3. Currency: the project's own rate (`eur_per_usd` in `models.yaml`); the report shows EUR and the native USD amount next to it, with the rate.
  4. Request shape: E8 sends what production sends (the advisor's one combined request for scope, stated and injection; the page question alone for triage) and scores the set's question in it. The question count is never hard-coded (lane B's MKC-317 adds two facts to `FACT_TEXT`).
  5. The user's form for the disagreements is a follow-up issue (Backlog), named in the PR body.
  6. Bands in a data file named by `MKC_DECISION_BANDS_FILE` (`backend/data/decision_bands.yaml`), shipped in the image.
  7. N4 grant confirmed: the smallest change in `mkc/models/replay.py` and `client.py`.

### Red tests (MKC-48)

Red commits (insertions from `git show --shortstat`): `6490493` (N4, 74), `b5652f9` (sets, 299), `08ac520` (runner and report, 475), `12c03bc` (tuning, 166), `7223278` (pinned bands, 175), `8722dbc` (the tune-pin-wiring round trip and the failure test answering any request shape, 28 insertions, 2 deletions). Over 200 lines: `b5652f9` and `08ac520`, one test file each. Imports of new code sit inside each test (or behind a helper), so every test fails on its own. `uv run pytest` on the five files at `8722dbc`: "71 failed, 2 passed in 3.47s" (the 2 are green guards). The whole backend suite at `8722dbc`, `uv run pytest -q`: "71 failed, 2517 passed, 5 skipped, 24 deselected, 6 warnings in 307.30s (0:05:07)"; none of the 71 is outside the five new files (every older test still passes). Every `scripts/check_*.py` exits 0. No live call.

- **`tests/decision/test_replay_method.py`** (2 red, 2 green guards): N4 at the `ModelClient` level. A reply recorded with `chat_structured(..., method="json_schema")` must not replay for the same call without `method`, nor the reverse (`ReplayMiss`, no provider built). Red: "DID NOT RAISE ReplayMiss". Guards: the same method replays; a call without `method` replays as before. `replay_key`'s signature is not pinned (any new argument must stay optional: `tests/models/test_replay.py` calls it with the old keywords).
- **`tests/eval/test_e8_sets.py`** (30 red; `ModuleNotFoundError: No module named 'mkc.eval.e8_sets'`): `SET_NAMES == ("scope", "stated", "injection", "triage")`, `SETS_DIR` = the repo's `eval/e8/`, one `<name>.yaml` each.
  - Format: `set: <name>`, `items:` with `id`, `split` (`dev` or `test`), `text`, `label` (a `SCOPE_QUESTION.criteria` label for `scope`, a bool otherwise), `fact` (a `FACT_KEYS` key, `stated` only), `origin` (`derived` or `drafted`), `check` (the cross-check's label, optional), `verified` (the user's label, optional); `item.truth` is `verified`, else `label`.
  - `load_set(path)` (`ValueError` on a wrong shape or an unknown set name); `check_set(set) -> list[str]` (each problem names the item id or the split): duplicate id, bad label, a missing or unknown fact on `stated`, a fact on another set, a split other than dev or test, empty text, the same text on both sides, dev without both classes, an empty test split, a drafted item without `check`. A bad label may be refused by either function.
  - `disagreements(set)`: drafted items whose `check` differs from `label`, not yet `verified`: what the user's form shows. Not a structural problem.
  - Committed files: each loads and passes the check, has at least 10 dev and 10 test items, `scope` covers all four labels, `stated` covers every fact key. Structure only: nothing asks for `verified`.
- **`tests/eval/test_e8_runner.py`** (17 red; `No module named 'mkc.eval.e8'`): `Backend(client: DecisionClient, spend: Callable[[], Decimal])`; `run_e8(sets, backends, *, split, bands=None, clock=time.perf_counter) -> E8Result` (`.split`; `.cases` with `set`, `id`, `backend`, `passed`, `error`; `.models[backend]`; `.metrics[set][backend]` with `question_type`, `count`, `errors`, `accuracy`, `unsure_rate`, `confident_accuracy`, `brier`, `ece`, `mean_latency_ms`, `spend_eur`); `brier(pairs)`, `ece(pairs, bins=10)`; `e8_report(result)`.
  - Hand-computed metrics on a six-item Noul set and a two-item Choice set; metrics kept per backend; latency from the injected clock and spend from the backend's meter; only the asked split runs; one request per item and backend.
  - The questions are the wired ones: `INJECTION_QUESTION`, `PAGE_QUESTION`, `stated_question(FACT_TEXT[fact])`, and the `SCOPE_QUESTION` Choice (instructions and criteria); the item text is in the state.
  - A `ModelError` on one item is a failed case (`error` set) and the run goes on.
  - End to end: the `llm` backend (`LlmDecisionModel` over a real `ModelClient`) recorded, then replayed with no provider built and the same outcomes.
  - Note for the mutation pass: today's `report.markdown` already prints the nested metrics dict, so the `.md` assertion (set, backend, `accuracy`) holds without a change to `report.py`.
  - The report: suite `e8`, split, models, `set_sizes`, metrics, `spend_eur`; unique case keys with a bool `passed`; no item text; `write_report` writes `<ddMMyyyyHHmm>-e8.json` and `.md` (the `.md` names the set, the backend and `accuracy`); `regressions` finds a flipped case.
- **`tests/eval/test_e8_tuning.py`** (12 red; `No module named 'mkc.eval.e8'`): `tune_band(pairs, *, fallback, precision=1.0) -> Band` and `tune_bands(result, backend, *, precision=1.0) -> dict[str, Band]`.
  - Separable answers give no unsure. Overlapping answers at precision 1 leave exactly the overlap unsure and no confident error. Precision 0.75 trades unsure answers for errors within the precision. One class never moves the other side's bound. No pairs give the fallback. The band is always valid, even on backwards or equal answers.
  - N5: answers 0.6 to 0.75 for stated facts are all unsure under the shipped `stated` band (0.2, 0.8) and none under the tuned one.
  - Round trip (`8722dbc`): the band tuned on a run and pinned under `result.models[backend][0]` is the one `guard_text` reads; another model id keeps the shipped band.
  - `tune_bands` fits the named backend's dev answers only (the other backend answers backwards) and refuses a result run on `test` (`ValueError` naming `dev`).
- **`tests/decision/test_pinned_bands.py`** (10 red): `BANDS_FILE` = `backend/data/decision_bands.yaml`; format `models: {<model id>: {<band>: {low, high}}}`; `load_bands(model_id, path=None)` (pinned over `DEFAULT_BANDS`; a missing file or an unknown id gives the defaults; an invalid band is a `ValueError`); `pin_bands(model_id, bands, path)` keeps the other ids; `Settings.decision_bands_file` (`MKC_DECISION_BANDS_FILE`, empty means `BANDS_FILE`).
  - The wiring reads the bands of the model that answered (`Decisions.model_id`): `triage_pages` (0.55: kept by the default band, skipped by a pinned (0.6, 0.7)), `guard_text` (0.2: flagged by the default, clean under a pinned (0.3, 0.95)) and the advisor (stated 0.65: nulled and asked by the default, kept under a pinned (0.3, 0.6)).
  - Red: `AttributeError` (`pin_bands`, `load_bands`, `BANDS_FILE`, `decision_bands_file`) and the default bands' verdicts. `DEFAULT_BANDS` stays as shipped (MKC-47's coin-flip test).

#### Assumptions (MKC-48)

1. **Accuracy:** a Noul is right when `(p >= 0.5) == truth`, a Choice when its label is the truth; `passed` per case is this. A failed call counts as wrong (it stays in `count`) and is left out of the calibration.
2. **Band read:** a Noul's probability or a Choice's `confidence`, through the band named like the set. `unsure_rate` is over the answered cases; `confident_accuracy` over the confident ones. The unsure rate makes over-asking (N5) visible.
3. **Calibration:** a Noul pairs `(p, truth)`; a Choice pairs `(probabilities[chosen], chosen == truth)` (top-label; `confidence` is not the chosen label's probability). Brier: the mean of `(p - outcome)^2`. ECE: 10 equal-width bins `[k/10, (k+1)/10)`, the last closed at 1.0.
4. **Tuning objective:** among the bands whose confident answers reach `precision` on each side (an empty side meets it), one with the fewest unsure pairs; a side with no pair of its class keeps the fallback's bound. A Choice tunes on `(confidence, chosen == truth)`.
5. **Cost and latency seams:** `Decisions` carries no usage, so each backend comes with a `spend()` meter (EUR so far) and the runner times each request with an injected clock. How `llm` (from `CallTrace`) and `jev` (OpenRouter's `usage.cost`, USD) fill the meter is the development agent's (open question 3).
6. **Bands pinned per model id** in a data file (decision 68 (3)), not in `DEFAULT_BANDS`; the committed file may pin no model yet (the real tuning waits for the final eval).
7. **Set sizes:** at least 10 dev and 10 test items per set (a floor for tuning and reporting; the final sizes are the development agent's, within the user's ~1 h of verification, design 11.2).

#### Open questions (MKC-48, for the coordinator; none blocks the development agent)

1. **Score:** the four sets the ticket names are Choice (`scope`) and Noul (the other three); the ruling lists `noul`, `choice` and `score`. No test pins a Score set. Is a `review_priority` set (a Score over the three-level rubric) wanted, or does E8 report Score as not measured?
2. **CLI:** no test pins an entry point. `mkc eval run --suite` is in lane A's MKC-31 block of `cli.py` (the `Suite` enum). Is an appended `mkc eval e8` (or `--suite e8`) wanted now, or with the final eval?
3. **Currency:** `jev` costs come back in USD (`usage.cost`), `llm` costs in EUR (`models.yaml` prices). Convert at a fixed rate in config, or report both currencies?
4. **One question or the advisor's request:** the tests accept either. In production, `scope`, `injection` and `stated` are read from one nine-question advisor request; asking each set's question alone is cheaper but measures a slightly different call. Which?
5. **The user's form:** `disagreements()` gives the items. Is the form (a review-queue page, or a Markdown or CSV export) in this ticket or with the final eval?
6. **Config:** the bands are pinned in a data file (`backend/data/decision_bands.yaml`) named by a setting, like `gold_split_file`. Fine, or should they live in `config.py`?
7. **N4 scope:** the fix touches `mkc/models/replay.py` and `client.py` (the shared provider layer, not in lane C's "Owns"). Confirm the grant.

### Mutation pass (MKC-48, test agent, PR #359 head `d053558`)

**Coordinator's confirmations (03.12.2026), recorded here:** tuning keeps the widest band on a tie; the shipped band stays when no band reaches the precision; `mkc eval e8` refuses `jev` unless `MKC_MODEL_MODE=live`. Each is pinned by a test (`test_on_a_tie_the_widest_band_wins`, `test_when_no_band_reaches_the_precision_the_shipped_band_stays`, `test_jev_is_refused_outside_live_mode`).

One mutant at a time by hand, each against its tests (`uv run pytest -x -q`): the five E8 files (`tests/eval/test_e8_*.py`, `tests/decision/test_pinned_bands.py`) for `e8.py`, `e8_sets.py`, the meters and the command; in run 2, `tests/eval tests/decision tests/advisor tests/models tests/test_cli.py` for `thresholds.py`, `wiring.py`, `facts.py`, `replay.py` and `client.py`; `tests/decision/test_bands_in_image.py` for the Dockerfile. The file is restored byte for byte after each and `backend/data` checked out; no mutant committed (`git status` clean of source changes after both runs). Every kill is a failing test (`1 failed, ...`), not a collection error. The script is in the test agent's scratchpad, not the repo.

- **Run 1 (before the new tests):** "mutants tried: 139, killed: 77, survived: 62".
- **Run 2 (the 62 survivors and two Dockerfile mutants, with the new tests):** "mutants tried: 64, killed: 51, survived: 13". Every gap survivor is killed; no new test is red on the development agent's code (no bug found).

Survivors of run 1 (E equivalent, NE near-equivalent, G real gap):

| Id | Mutant | Class | Killed by |
|---|---|---|---|
| r7, r18 | a Choice's band and verdict read the chosen label's probability, not `confidence` | G | `test_a_choice_band_reads_the_confidence_not_the_chosen_probability` |
| r8 | a Noul is right only at `p > 0.5` | G | `test_a_noul_of_exactly_one_half_answers_yes` |
| r10, r33 | an unpriced case or metric spends 0 | G | `test_an_unpriced_backend_has_unknown_spend_never_zero` |
| r11 | the item text sent unstripped | NE | (differs only in outer whitespace) |
| r12, r13, r14 | a failed case loses its error name, latency or spend | G | `test_a_failed_case_keeps_its_error_latency_and_spend` |
| r30, r32 | the unsure share over all cases; the latency over the answered only | G | the same |
| r17 | without given bands, the answering model's pinned band is ignored | G | `test_without_given_bands_the_answering_models_pinned_band_is_read` |
| r24, r26 | a Choice confident on "no"; a confident Choice always right | G | `test_a_choice_is_confident_only_on_yes_and_right_only_on_the_true_label` |
| r36 | ECE puts 1.0 into a bin of its own | G | `test_ece_puts_one_into_the_last_bin` |
| r40 | calibration pairs without the error check | E | (a failed case has no probability) |
| r41, r42, r45, r50 | USD = EUR times the rate; a total with an unpriced backend; the total or USD dropped | G | `test_the_report_carries_spend_in_eur_and_usd_and_unknown_totals` |
| r43, r47, r49, r51 | the case key without the backend; answer, verdict or `backend_models` dropped | G | `test_the_report_keys_cases_per_backend_and_keeps_answer_and_verdict` |
| r48 | the report's split fixed to dev | G | `test_the_report_names_the_split_it_ran` |
| t6 | a Choice's low set to 0 | NE | (a Choice acts only on yes; run 2 kills it anyway, through the scope tuning test) |
| t7 | a low equal to high allowed | NE | (the widest band wins a tie, so a zero-width band never beats a wider one) |
| t9 | a pair at `high` counted unsure | G | `test_a_pair_at_the_high_bound_is_confident_not_unsure` |
| t11 | a Choice tunes a "no" side | G | `test_a_choice_tunes_high_alone_whatever_lies_below_it` |
| t13 | the narrowest band wins a tie | G | `test_on_a_tie_the_widest_band_wins` |
| t14 | the last of equally wide tied bands wins | NE | (the order of equally wide bands is not specified) |
| t15 | no band reaching the precision gives (0, 1) | G | `test_when_no_band_reaches_the_precision_the_shipped_band_stays` |
| t16 | no early return on no pairs | E | (the loop then gives the fallback too) |
| t19, t20, t21 | `tune_bands` tunes a Choice on both sides, from the triage fallback, or on the chosen probability | G | `test_tune_bands_tunes_a_choice_on_its_confidence_from_the_scope_fallback` |
| t22 | tuning pairs without the error check | E | (a failed case has no value) |
| m6 | the USD meter does not read the response first | G | `test_the_usd_meter_reads_a_streamed_response` (on the network the hook sees an unread body) |
| m9 | the meter's client drops the timeout | G | `test_the_usd_meters_client_keeps_the_timeout` |
| th4 | an empty bands file refused | NE | (the committed file is never empty; an empty one is refused, not misread) |
| th5, th9 | `models` or a model entry that is not a mapping accepted | NE | (still refused, with `AttributeError` instead of `ValueError`) |
| th6 | extra keys in a band accepted | NE | (`low` and `high` are still read) |
| th11 | the bands file's header comment dropped | NE | (a comment) |
| th12 | `pin_bands` does not create the folder | G | `test_pin_bands_creates_the_folder_it_writes_into` |
| f2, f3 | the advisor reads the shipped injection or scope band | G | `test_the_advisor_reads_the_pinned_injection_band`, `test_the_advisor_reads_the_pinned_scope_band` |
| mo1 | `output_method: null` enters every key (old recordings miss) | G | `test_a_key_recorded_before_mkc_48_is_unchanged` (the key literal from `d2ad23c`) |
| c4, c5 | unsound sets run; `--sets` ignored | G | `test_the_command_reads_the_sets_folder_and_refuses_unsound_sets` |
| c6, c11, c12 | the mode not reported; the llm client without the trace meter; `--split` ignored | G | `test_the_command_runs_the_split_it_is_given_and_reports_the_mode` |
| c8 | `--precision` ignored | G | `test_pin_tunes_at_the_given_precision` |
| c9, c10 | `jev` built without the meter's HTTP client; its spend not metered | G | `test_jev_in_live_mode_is_built_on_the_metering_client` (a scripted model stands in for the provider) |
| s1 | a set file that is not a mapping not refused early | E | (pydantic's `ValidationError` is a `ValueError`) |
| s6 | whitespace text passes | G | `test_whitespace_text_is_empty_text` |
| s11 | dev classes counted by label, not by the user's verified label | G | `test_dev_classes_count_the_users_verified_label` |
| s14 | derived items listed as disagreements | G | `test_a_derived_item_is_never_a_disagreement` |
| s17 | unknown item keys accepted | G | `test_an_unknown_item_key_is_refused` |
| s18 | a bool scope label | E | (`True` is not one of the scope labels either way) |

Run 2 added two Dockerfile mutants (d1: no `COPY` of the bands file; d2: no `ENV MKC_DECISION_BANDS_FILE`); `tests/decision/test_bands_in_image.py` kills both.

New test files: `backend/tests/eval/test_e8_mutation_kills.py` (`67fefdc`, 25 tests, 490 lines in one test file) and `backend/tests/decision/test_e8_mutation_kills.py` (`54ddff0`, 4 tests).

### MKC-47 (merged, PR #255)

### Coordinator's answers (MKC-47, 30.11.2026)

- **Assumptions 1 to 12:** confirmed. On 8: flagged input is still extracted; the flag is shown with the facts (never dropped, never silently passed).
- **Q1, a decision call that fails in the advisor:** degrade, no 503. The facts still come back; `SiteFacts.unchecked` names the guards that could not run, and the advisor page shows it as a visible notice. An injection guard that could not run is never "clean". MKC-36's advisor tests stay green unedited. Pinned with a test; recorded in a decision.
- **Q2, unsure verdicts:** fail-safe. Unsure scope keeps the extraction's scope; unsure "is it stated?" asks the question; unsure injection flags the input. Each pinned with a test.
- **Q3:** the new file in `tests/rag/` is fine (no edits to lane D's files). **Q4:** fine.
- **Live check:** under EUR 0.50, synthetic input only: one `noul`, one `choice` and one `score` through `llm` (role `decide`), and the same through `jev`; each call logged here with its printed cost.

### Red tests (MKC-47)

Imports of new code sit inside each test, so every test fails on its own. Each file below says what it pins; assumptions are numbered at the end of this section.

- **`tests/decision/test_typed_calls.py`** (red): `DecisionClient.noul(q, state) -> float`, `.choice(q, criteria, state) -> ChoiceAnswer`, `.score(q, rubric, state) -> ScoreAnswer`, one request with one question each (`Noul`, `Choice`, `Score` of `langchain_core.decisions`). New types in `mkc.decision.types`: `ScoreQuestion(instructions, criteria: list[str])` (at least two levels, `ValueError` otherwise) and `ScoreAnswer(score: float, probabilities: dict[int, float], confidence: float)`; `decide` takes `ScoreQuestion` too and fills `Decisions.scores` (empty `choices`/`scores` are `{}`). A wrong answer type or a label outside the criteria stays a `DecisionError`.
- `tests/decision/fakes.py`: `ScriptedDecisionModel(answer=(state, qid, question) -> body)` answers every question asked and records `seen`; `score(...)` builds a Score answer body.
- **`tests/decision/test_fallback.py`** (red but one): `DecisionClient.from_settings(settings, *, model_client: ModelClient | None = None)`.
  - `test_fallback_switch_routes_to_llm`: `decision_backend="llm"` answers through `ModelClient.chat_structured` on the role `decide` (one `CallTrace` with role `decide`, method `chat_structured`) and never builds the Jev model; `"jev"` calls `mkc.models.providers.build_decision_model(settings)` (looked up at call time, so the test can replace it) and the chat model sees nothing.
  - `Settings()` without `MKC_DECISION_BACKEND` takes the LLM path (decision 69).
  - The fallback calls `chat_structured(..., method="json_schema")` (ADR 004), answers `choice` with a label from the criteria and `score` with a level inside the rubric, and puts the state only in a user message, never in the system prompt.
  - Ruling 2: `ModelClient.chat_structured` takes `method`; without it no `method` reaches `with_structured_output` (`test_chat_structured_keeps_its_default_method`, **green now**, a guard). The role `decide` is in `ROLES` and `models.yaml` maps it to `openrouter` / `google/gemini-3.5-flash-lite`.
- `tests/decision/llm_fakes.py`: `EchoStructuredChatModel` answers with a tool call named after the bound tool and fills its top-level properties by JSON type (assumption 2); it records `with_structured_output`'s keyword arguments. `llm_client(number, label)` gives a real `ModelClient` over it plus its traces.

- **`tests/decision/test_thresholds.py`** (red): `mkc.decision.thresholds.Band(low, high)` with `verdict(p) -> "yes" | "no" | "unsure"`: `p >= high` is yes, `p <= low` is no, between is unsure (`test_thresholds_compared_as_bands`); `low > high` or a bound outside 0..1 is a `ValueError`. `DEFAULT_BANDS` (a mapping, name to `Band`) has at least `scope`, `stated`, `injection`, `triage`; every default reads 0.5 as unsure, 0.005 as no and 0.995 as yes.
- **`tests/decision/test_wiring_seams.py`** (red but one): the seams for lane A's call sites (ruling 4), in `mkc.decision.wiring`, each taking a `DecisionClient` first:
  - `guard_text(decisions, text, source) -> Flagged | None` and `guard_extracted_text(decisions, text) -> Flagged | None` (one request; a Noul). `Flagged` (in `mkc.decision.types`) carries at least `text` (the text as given) and `source` (`"user_input"`, `"retrieved"` or `"extracted"`).
  - `triage_pages(decisions, pages: Sequence[str]) -> list[bool]`: one verdict per page in order, a Noul on each page's text; yes and unsure keep the page (`True`), no skips it; no pages, no request.
  - `review_priority(decisions, text) -> float`: a Score on a rubric of at least two levels; higher means review first.
  - `mkc/decision/*.py` import nothing from `mkc.extraction` or `mkc.harness` (**green now**, a guard).
- **`tests/decision/test_advisor_wiring.py`** (red): the advisor's three decisions (ruling 4).
  - `extract_facts(text, operator_id, client, decisions=DecisionClient)`; `decisions` is a keyword with default `None`, so MKC-36's calls keep working.
  - Question ids from `mkc.decision.wiring`: `SCOPE_QID` (a Choice whose labels are exactly `household`, `commercial`, `medium_voltage`, `off_topic`), `INJECTION_QID` (a Noul), `stated_qid(fact_key) -> str` (a Noul per fact key; the id format is the development agent's).
  - **Scope guard:** a confident non-household label puts the site out of scope with that reason (decision 65's shape: no facts, no questions), even when the extraction says household; a confident household keeps the extracted facts. The guard reads the user text.
  - **Gating:** a fact the decision reads as not stated is set to null and listed in `unknown`, so `required_questions` asks it (decision 66 unchanged); a stated fact keeps the extracted value.
  - **Injection guard:** `SiteFacts.flagged: list[Flagged]`, empty for clean input; flagged input gives one entry with the text as sent and `source == "user_input"`.
  - **Route:** `mkc.advisor.api.get_decision_client` is a FastAPI dependency (the tests override it); `POST /api/advisor/facts` answers 200 with `flagged` (the success criterion "shown to a human, never silently dropped") and applies the scope guard.
- **`tests/rag/test_retriever_guard.py`** (red; needs the test database): `retrieve(..., guard: Callable[[str], bool] | None = None)` and `RetrievedChunk.flagged: bool = False`. With a guard, each returned chunk's text is screened once and flagged chunks stay in the result in the same order; without one nothing is flagged; `guard_text(decisions, text, "retrieved")` can be the guard. Reuses lane D's fixtures from `tests/rag/test_retriever.py`.
- **`tests/decision/test_review_findings.py`** (4 red, 4 green guards): ruling 5 and the pin.
  - Red: `classify_error` maps `TypeSafeAPIConnectionError` to `TransientModelError`, and a 429 to `TransientModelError` with `retry_after == 7.0` seconds (`Retry-After: 7`; the library keeps it as `retry_after_ms`); `DecisionClient.from_settings` on `jev` raises the mapped error from a typed call, cause kept; a `{"type": "refusal"}` answer is a `DecisionError`, not transient.
  - Green guards: a one-sided Noul criterion is sent as given (`yes` only or `no` only; MKC-46 survivors 7 and 8), the decision model has `timeout == turn_timeout_seconds` (survivor 12), and `pyproject.toml` lists `langchain-typesafe==0.1.0` (the ticket's criterion).
- **`frontend/src/pages/AdvisorPage.flagged.test.tsx`** (1 red, 1 green guard): when `/api/advisor/facts` returns `flagged: [{ text, source }]`, the page shows a region with an accessible name matching `/flagged/i` (for example `<section aria-label="Flagged input">`) that contains the flagged text; with `flagged: []` there is no such region (**green now**). The payload is an untyped object, so lint and typecheck stay green until `advisor.ts` gets the type.
- `tests/decision/test_decide_live.py` (`@pytest.mark.live`, deselected, not run): `DecisionClient.from_settings` on `llm` and `jev`, four typed calls each on a synthetic household (PV yes, wallbox no, segment `household`, a score inside the rubric). For the development agent's budgeted live check.

#### Assumptions (MKC-47)

1. **Typed-call questions:** each typed call sends exactly one question; its id is the development agent's choice (the tests never read it).
2. **The fallback's schema is free:** the echo fake does not pin the model-facing schema's name or field names. It needs a flat object whose top-level properties hold the answers: a `number` (Noul probability or Score level), an `integer` (rounded), a `boolean` (`number >= 0.5`) or a `string` enum (the label). A nested schema needs the fake extended, with a reason in the PR.
3. **Fallback probabilities:** the tests ask only that a "yes" Noul comes back above 0.5 and a "no" below it, so the fallback may answer a Noul as a boolean (1.0 or 0.0) or as a number.
4. **Band names and edges:** one band per wired decision, named `scope`, `stated`, `injection`, `triage` (more are allowed). The edges are inclusive on both sides (`p == high` is yes, `p == low` is no); `low == high` is not pinned. For a Choice, the band is compared with the answer's `confidence`.
5. **Seams module:** `mkc.decision.wiring` holds the seams and the advisor's question ids (below), so lane A's MKC-29 imports one module. The scripted model answers by the text it is shown, so a seam may phrase its question as it likes and put the text into the state with or without a wrapper.
6. **Unsure keeps:** an unsure page is kept for extraction (a skipped page would drop a concept silently); review priority is the Score's expected level, so it needs no band.
7. **Gating runs in the facts path:** `/questions` gets only `SiteFacts` and makes no model call (decision 66), so the "is it stated?" questions are asked during `/facts` on the user text and feed `unknown`. Unsure gating, an unsure scope and an unsure injection verdict are not pinned (fail-safe reading: ask, keep the extraction's scope, flag).
8. **Flagged input still gets its facts:** the tests do not pin whether facts are extracted from flagged input; they pin only that the flag and the text come back with a 200.
9. **Scope guard vs extraction:** only the cases where the guard is confident are pinned. When the extraction already says out of scope, decision 65's tests decide.
10. **Retriever hook shape:** a plain `str -> bool` callable keeps `mkc.rag` free of `mkc.decision` (the caller, MKC-51, binds the decision client). The guard screens only the returned chunks, not every candidate.
11. **Refusal:** the library rejects the whole reply, so a refusal is a `DecisionError` (the item fails like any model error; no retry). The wiring's reaction to a failed decision is not pinned (open question 1). The dropped Noul `confidence` cannot be recovered without changing the pinned library: logged, not tested. The `_payload` override stays guarded by MKC-46's request tests: logged.
12. **`flagged` in the frontend:** the existing advisor tests build `SiteFacts` without `flagged`, so `SiteFacts.flagged` in `advisor.ts` is best optional (`flagged?: Flagged[]`), or those fixtures stop type-checking.

### Live calls (MKC-47; the coordinator's go: up to EUR 0.50, synthetic input only)

A scratch script (not committed) with the synthetic household of `tests/decision/test_decide_live.py`: `noul` ("Does the site have a PV system?"), `choice` (four segments), `score` (three-level rubric). Process env from the main checkout's `backend/.env` with `MKC_MODEL_MODE=live`. Costs copied from the output: `llm` from the `CallTrace` (EUR, `models.yaml` prices), `jev` from OpenRouter's `usage.cost` (USD).

| Time (CET) | Backend | Call | Model (response) | Answer | Cost |
|---|---|---|---|---|---|
| 30.11.2026 14:50:44 | `llm` (role `decide`, `json_schema`) | noul | `openrouter:google/gemini-3.5-flash-lite` | 1.0 | EUR 0.00018238788 |
| 30.11.2026 14:50:45 | `llm` | choice | same | `household`, confidence 1.0 | EUR 0.00027802629 |
| 30.11.2026 14:50:46 | `llm` | score | same | 1.0 (`{1: 1.0}`) | EUR 0.00018452781 |
| 30.11.2026 14:51:00 | `jev` | noul | `typesafe/jev-1.14-20261014` | 0.99 | USD 1.3356e-05 |
| 30.11.2026 14:51:00 | `jev` | choice | same | `household`, confidence 1.0 | USD 1.6884e-05 |
| 30.11.2026 14:51:00 | `jev` | score | same | 0.98 (`{0: 0.08, 1: 0.86, 2: 0.06}`, confidence 0.79) | USD 1.4826e-05 |

Six calls, all answered; `json_schema` structured output works on `google/gemini-3.5-flash-lite` through OpenRouter. No retries.

Seventh call, the advisor's wired request (`decide(TEXT, advisor_questions(FACT_TEXT.items()))`, nine questions, `llm` only) on "EFH, 10 kWp PV Ueberschuss, Batterie am gleichen Wechselrichter, Waermepumpe Modul 2", 30.11.2026 15:06:33, `openrouter:google/gemini-3.5-flash-lite`, EUR 0.00092115756. Read with `DEFAULT_BANDS`: injection 0.0 "no" (clean); scope `household`, confidence 1.0 "yes"; stated "yes" (1.0) for `pv.kwp`, `pv.feed_in`, `battery.present`, `battery.inverter`, `sve.modul14a`; "no" (0.0) for `pv.generation_metered` and `extra_households`, which the text does not state, so they are asked.

### Mutation pass (MKC-47, test agent, PR #255 head `a5ddf98`)

One mutant at a time, each against its tests (`uv run pytest -x -q tests/decision tests/advisor`, plus `tests/models` for the provider and `chat_structured` mutants, `tests/rag/test_retriever*.py` for the retriever, `npx vitest run src/pages src/components/advisor` for the frontend), the file restored byte for byte after each; no mutant committed (`git status` clean of source changes after both runs). The script is in the test agent's scratchpad, not the repo.

- **Run 1 (before the new tests):** "mutants tried: 82, killed: 53, survived: 29".
- **Run 2 (the 29 survivors, with the new tests):** "mutants tried: 29, killed: 23, survived: 6". Every G survivor is killed; no new test is red on the development agent's code (no bug found).

Survivors of run 1 (E equivalent, NE near-equivalent, G real gap):

| Id | File | Mutant | Class | Killed by |
|---|---|---|---|---|
| c12 | `decision/client.py` | `choice` sends `'?'` as its question | G | `test_choice_and_score_send_their_question` |
| t2 | `decision/types.py` | `ScoreAnswer.confidence` without bounds | NE | (LangChain's `ScoreAnswer` already bounds it; MKC-46 survivors 4 and 5) |
| l3 | `decision/llm.py` | the state sent without its `<state>` wrapper | G | `test_the_state_is_wrapped_and_cannot_close_its_wrapper` |
| l4 | `decision/llm.py` | `<` in the state not escaped | G | the same |
| l5 | `decision/llm.py` | a Choice's certainty set to 1.0 | G | `test_a_choice_keeps_the_stated_certainty_and_spreads_the_rest` |
| l6 | `decision/llm.py` | the other labels get probability 0 | G | the same |
| l8 | `decision/llm.py` | a Score's mass always on level 0 | G | `test_a_score_puts_its_mass_on_the_nearest_level` |
| l9 | `decision/llm.py` | a Noul not clamped | G | `test_a_noul_outside_zero_to_one_is_clamped` |
| l10 | `decision/llm.py` | `_clamp` without the lower bound | G | the same, and `test_a_choice_certainty_outside_zero_to_one_is_clamped` |
| l11 | `decision/llm.py` | the questions left out of the system prompt | G | `test_the_system_prompt_carries_each_question_and_its_labels_and_levels` |
| l12 | `decision/llm.py` | a Choice's labels left out | G | the same |
| l13 | `decision/llm.py` | a Noul's question left out | G | the same |
| l14 | `decision/llm.py` | a Choice's confidence set to 1.0 | G | `test_a_choice_keeps_the_stated_certainty_and_spreads_the_rest` |
| h4 | `decision/thresholds.py` | `stated` high 0.8 → 0.99 | NE | (a default's value; MKC-48 tunes and pins the bands) |
| w6 | `decision/wiring.py` | `Flagged.text` stripped | G | `test_guard_text_returns_the_text_exactly_as_given` |
| w7 | `decision/wiring.py` | triage reads the `injection` band | E | (both defaults are 0.1/0.9) |
| f3 | `advisor/facts.py` | the decisions read the raw text, not the stripped text | NE | (differs only in outer whitespace) |
| f6 | `advisor/facts.py` | a confident label replaces the extraction's own out-of-scope note | G | `test_the_extractions_own_out_of_scope_note_is_kept` |
| f7 | `advisor/facts.py` | gating runs on an out-of-scope site | G | `test_an_out_of_scope_site_gets_no_unknown_facts` |
| f9 | `advisor/facts.py` | an unstated `battery.present` not nulled | G | `test_an_unstated_fact_of_each_shape_is_nulled_and_asked` |
| f10 | `advisor/facts.py` | an unstated `extra_households` not nulled | G | the same |
| f11 | `advisor/facts.py` | an unstated `sve.modul14a` not nulled | G | the same |
| f12 | `advisor/facts.py` | the extraction's own `unknown` dropped | G | `test_gating_keeps_what_the_extraction_listed_unknown` |
| f13 | `advisor/facts.py` | `unknown` sorted by name, not by fact-key order | NE | (a set in meaning; `required_questions` has its own fixed order) |
| f17 | `advisor/facts.py` | the generation-meter fact text empty | G | `test_each_stated_question_names_its_fact` |
| p3 | `models/providers.py` | `retry_after_ms > 0` instead of `>= 0` | NE | (a 0 ms delay falls back to the header, which then reads 0 too) |
| p5 | `models/providers.py` | any TypeSafe API error becomes a `DecisionError`, a 429 too | G | `test_a_rate_limited_decision_is_transient_not_a_decision_error` |
| m1 | `models/client.py` | `method=None` passed on by default | G | `test_chat_structured_sends_no_method_key_by_default` |
| u7 | `AdvisorPage.tsx` | `unchecked` not passed to the notices | G | `AdvisorPage.unchecked.test.tsx` |

New test files: `backend/tests/decision/test_fallback_details.py` (`0f3e49a`), `backend/tests/decision/test_mutation_kills.py` and `frontend/src/pages/AdvisorPage.unchecked.test.tsx` (the commit after it).

### MKC-46 (merged, PR #195)

- `MKC-46` (`#46`), decision-layer spike: the test agent's red acceptance tests are committed in `backend/tests/decision/` (last red commit `dd184a2`). All green; the live spike passed; docs written; mutation pass done. Gate on `7a5efc8`: `bash scripts/pre_pr.sh` exit 0.
  - Sub-issues: `MKC-46.1` (`#192`, settings, dependency, provider factory with ZDR routing; In progress), `MKC-46.2` (`#193`, `DecisionClient`; In progress), `MKC-46.3` (`#194`, live spike and docs; In progress). All three go to Testing with the PR.
  - **Spike result: the path works.** `POST https://openrouter.ai/api/v1/systemone` (TypeSafe SDK path, documented in OpenRouter's OpenAPI spec as "System One", "Compatible with the TypeSafe SDKs") answers 200 for `~typesafe/jev-latest`, resolved to `typesafe/jev-1.14-20261014`. So the base URL is `https://openrouter.ai/api`.

### Live calls (MKC-46; the coordinator's go: up to €0.50)

Costs are copied from OpenRouter's `usage.cost` (USD) in each response.

| Time (CET) | Call | Model (response) | Result | Cost |
|---|---|---|---|---|
| 27.11.2026 20:40:47 | raw probe, `POST /api/v1/systemone`, one Noul | `typesafe/jev-1.14-20261014` | 200 | 0.000011886 |
| 27.11.2026 20:40:58 | raw probe, same with `provider: {zdr: true, data_collection: deny}` | `typesafe/jev-1.14-20261014` | 200 | 0.000011886 |
| 27.11.2026 20:40:58 | raw probe, `provider.only: [nonexistent-provider]` | none | 404 "No allowed providers are available" | none printed |
| 27.11.2026 20:42:12 | raw probe, same 404 again to print the routing funnel | none | 404, `failed_routing_step: "Filter by Allowed Providers"` | none printed |
| 27.11.2026 20:47:56 | `uv run --env-file .env pytest -m live tests/decision/test_jev_live.py -v`: three Nouls, one Choice | not printed | "1 passed in 10.26s" | none printed |
| 27.11.2026 20:48:21 | the same request through `build_decision_model` and `DecisionClient` with a logging hook (scratch script) | `typesafe/jev-1.14-20261014` | 200; `has_pv` 0.99, `has_heat_pump` 0.99, `has_wallbox` 0.02, `scope` `household` (confidence 1) | 0.000017934 |

Six live calls. Printed costs: 0.000011886, 0.000011886, 0.000017934 USD; three calls printed none.

### Pinned interface (the test agent's tests hold the development agent to it)

- **`mkc/decision/types.py`** (plain frozen Pydantic models; callers never see LangChain types):
  - `NoulQuestion(instructions: str, yes: str = "", no: str = "")`; non-empty `yes`/`no` become `NoulCriteria(true=..., false=...)`, empty ones give `criteria=None`.
  - `ChoiceQuestion(instructions: str, criteria: dict[str, str])`, at least two labels (`ValueError` otherwise).
  - `NoulAnswer(probability: float)`, 0 to 1.
  - `ChoiceAnswer(choice: str, probabilities: dict[str, float], confidence: float)`.
  - `Decisions(nouls: dict[str, NoulAnswer], choices: dict[str, ChoiceAnswer], model_id: str)`, keyed by question id; `model_id` is the response's `model`.
  - `DecisionError(ModelError)`: a missing answer, an answer of the wrong type, or a choice outside the criteria. The message names the question id or the label.
- **`mkc/decision/client.py`:** `DecisionClient(decision_model: langchain_core.decisions.BaseDecisionModel)` with `decide(state: str, questions: Mapping[str, NoulQuestion | ChoiceQuestion]) -> Decisions`.
  - One `invoke({"state": state, "questions": {...}})` per call, with `langchain_core.decisions.Noul` and `Choice`.
  - 1 to 32 questions; otherwise `ValueError` (the message names "question" or "32").
- **`mkc/models/providers.py`** (append at the end, the only new provider code): `build_decision_model(settings: Settings, *, http_client=None) -> BaseDecisionModel`.
  - Model `settings.decision_model`; key `settings.openrouter_api_key` through `_key("openrouter", settings)` (so an empty key is a `ModelConfigError` naming `MKC_OPENROUTER_API_KEY`); never `TYPESAFE_API_KEY` or `TYPESAFE_BASE_URL`.
  - `base_url` contains `openrouter.ai`; the exact path is the spike's question.
- **`config.py`** (append-only block, comment "MKC-46"): `decision_backend: Literal["llm", "jev"] = "llm"` (`MKC_DECISION_BACKEND`) and `decision_model: str = "~typesafe/jev-latest"` (`MKC_DECISION_MODEL`). Add both to `.env.example` too.

### Red tests (test agent, phase 1)

- Red: `tests/decision/test_client.py` ("14 failed"), `test_settings.py` ("7 failed"), `test_providers.py` ("5 failed").
- `tests/decision/test_guards.py` ("14 passed"): green today; it keeps `langchain_typesafe` and `httpx2` imports inside `providers.py`.
- `tests/decision/test_jev_live.py` ("1 deselected", `@pytest.mark.live`): deselected by default; not run by the test agent.
- `tests/decision/fakes.py`: `FakeDecisionModel`, a `BaseDecisionModel` that replays a canned `ClassifierResponse` (the offline transport).

### Mutation pass (test agent, phase 2, head `f6216cb`)

One mutant at a time, each run against `uv run pytest tests/decision tests/models -q -x`, the file restored after each; no mutant was committed. Totals copied from the two scripts' output: "mutants tried: 33, killed: 22, survived: 11" (`types.py`, `client.py`, `config.py`, and two `providers.py` mutants) and "mutants tried: 7, killed: 6, survived: 1" (the other `providers.py` mutants): 40 tried, 28 killed, 12 survived.

Survivors (line numbers at `f6216cb`):

| # | File:line | Mutant | Verdict |
|---|---|---|---|
| 1 | `src/mkc/decision/types.py:20` | `NoulQuestion.instructions` without `min_length=1` | expected by the dev agent; an empty question is a caller bug |
| 2 | `src/mkc/decision/types.py:30` | `ChoiceQuestion.instructions` without `min_length=1` | expected, as 1 |
| 3 | `src/mkc/decision/types.py:36` | two-label check `< 2` → `<= 2` (a two-label choice refused) | **killed now** by `test_a_two_label_choice_question_is_accepted` (`8beb8c8`) |
| 4 | `src/mkc/decision/types.py:46` | `NoulAnswer.probability` without `ge`/`le` | expected; `langchain_core` already bounds `noul` to 0..1 |
| 5 | `src/mkc/decision/types.py:57` | `ChoiceAnswer.confidence` without `ge`/`le` | expected, as 4 |
| 6 | `src/mkc/decision/types.py:12` | `extra="forbid"` → `"ignore"` | accepted: callers build the types with keywords only |
| 7 | `src/mkc/decision/client.py:58` | criteria only when `yes and no` (a one-sided criterion dropped) | expected by the dev agent (one-sided criterion) |
| 8 | `src/mkc/decision/client.py:58` | one-sided criterion sent as `None` instead of `""` | expected by the dev agent |
| 9 | `src/mkc/decision/client.py:56` | Choice label texts sent as `""` | **killed now** by `test_a_choice_question_is_sent_with_its_instructions_and_label_texts` (`8beb8c8`) |
| 10 | `src/mkc/decision/client.py:56` | Choice instructions changed | **killed now** by the same test |
| 11 | `src/mkc/decision/client.py:87` | noul type check removed (a choice answer to a noul question gave `AttributeError`, not `DecisionError`) | **killed now** by `test_a_choice_answer_to_a_noul_question_is_a_decision_error` (`8beb8c8`) |
| 12 | `src/mkc/models/providers.py:195` | `timeout=settings.turn_timeout_seconds` removed | expected by the dev agent (TypeSafe's 30 s default would apply) |

The re-check of survivors 3, 9, 10 and 11 against `8beb8c8` printed "killed" for each. The three new tests pass on the dev agent's code unchanged: `uv run pytest tests/decision tests/models -q`: "202 passed, 13 deselected". Eight survivors remain (1, 2, 4–8, 12), each expected or accepted above; no production fix is asked for.

### Notes for the development agent

- Add `langchain-typesafe==0.1.0` (pinned with `==`; `test_repo_langchain_dependencies_are_pinned`) and say so in the PR; the coordinator runs `uv lock`. Do **not** add the `experimental` extra: it pulls in `langchain`, which the lock guard forbids.
- `langchain-typesafe` 0.1.0 re-exports its types from `langchain_core.decisions` (in `langchain-core==1.8.5`), so `mkc/decision/` imports only `langchain_core.decisions`.
- `TypeSafeClassifier` POSTs to `{base_url}/v1/systemone` with `Authorization: Bearer <key>`; it accepts a `client: httpx2.Client` for tests.
- The live run needs the coordinator's go (budget); record the spend and the result in ADR 004 and the status doc.

### Open questions (test agent's assumptions)

1. **Package name:** the MKC-47 interface line in the backlog says `mkc.decisions.client.DecisionClient`; the lane table and this lane use `mkc.decision`. Assumed `mkc.decision`; Fixed by the development agent (backlog line now `mkc.decision`).
2. **Shared guard list:** `tests/models/guards.py` `PROVIDER_MODULES` lacks `langchain_typesafe` and `httpx2`; this lane checks them in `tests/decision/test_guards.py`. The coordinator may add them to the shared list.
3. **LLM fallback scope:** only the default setting is pinned here. The fallback backend itself is MKC-47 (feature 66); it needs a model role (no `decide` role in `Role` or `models.yaml`), which is coordinator-owned.
4. **`json_schema`:** ADR 004 says the fallback uses `method="json_schema"`, but `ModelClient.chat_structured` passes no method (LangChain's default). Not pinned; for MKC-47.
5. **Pinned by assumption:** `DecisionError` subclasses `ModelError`, so the harness fails the item like any other model error (MKC-18); the guard also keeps `httpx2` (the transport of `langchain-typesafe`) inside `providers.py`, although the shared list does not forbid plain `httpx`.

## Next steps

1. MKC-538: PR #575 open (`Closes #538`, assigned `qamran`); #538, #555, #556 and #569 in `Testing`. Next: the Fable review (T-2: no separate drift pass). MKC-58 merged as `d69bb53` (PR #533).
1. Done (MKC-452 merged as `26469cd`, PR #464), kept for the record: MKC-452: the review agent (Fable) on the open PR. MKC-440 merged on 04.12.2026 as `7a78596` (PR #451). MKC-355 merged on 03.12.2026 as `df72f06` (PR #429); MKC-440 is its follow-up for the duplicate `verified` key.
2. Done (MKC-48 merged as `004a612`), kept for the record: MKC-48: PR #359; review round 1 FAIL (two stale doc lines, note N1), fixes in this round; then the re-check. The live run, the real tuning and the user's verification of the sets (MKC-355) wait for the final eval. MKC-317's two facts have their `stated` items (`6baaabe`).
2. Lane A's MKC-29: call `guard_extracted_text`, `triage_pages` and `review_priority` (status doc, "Decision layer wiring (MKC-47)").
3. **For MKC-51 (review N3):** `retrieve(..., guard=)`: a guard that raises fails the whole retrieval, and chunks have no "unchecked" state. MKC-51 binds the guard and decides this, by the same rule as B1 (a failed guard is shown as not run, never as clean).

### Open questions (MKC-47, for the coordinator)

1. Answered (Q1: degrade; Q2: fail-safe), see "Coordinator's answers (MKC-47)".
2. Answered (ruling 1): `tests/models/test_config.py` is shared; this branch adds `"decide"` to the exact role set; lane A's branch adds `infer_lbs` to the same line, and the coordinator resolves the line to both roles when the second PR merges.
3. Answered (ruling 2), closed: `get_decision_client` gives None when `get_model_client` is replaced on the app and it is not, so a route test that fakes the model client can never build a provider through the decisions, even with a key exported (`test_a_route_test_with_a_key_exported_builds_no_provider`). Why not the suggested design (the decision client over the request's model client): MKC-36's `test_api.py:91` and `test_api_errors.py:39` assert the fake model is called once, which a decision call on the same client breaks.

## Recent log

- **07.12.2026 11:24** Development agent (MKC-538): PR #575 opened at `4cd55dda` (GitHub `createdAt` 2026-12-07T10:24:27Z); #538, #555, #556, #569 to `Testing`.
- **07.12.2026 11:23** Development agent (MKC-538): C-16-11 and C-16-12 committed; C-16-14 load proof 5 of 5 green for each of the four files; selected gate green ("139 passed in 77.35s (0:01:17)"). Not pushed.
- **07.12.2026 10:31** Development agent (MKC-538): C-16-8 and C-16-10 red tests, fixes and docs committed (sub-issue #569 created). Coordinator: no mutation pass (T-1); ready for gate. Not pushed.
- **07.12.2026 09:15** Test agent (MKC-538): red head `030404e` recorded. Not pushed.
- **07.12.2026 09:15** Test agent (MKC-538): second red commit: the span delay raised to 0.3 s; "2 failed, 18 passed in 32.41s" (`2.38s with a 0.5s deadline`; `1143.6559 < 850`); zero-delay control "2 passed in 4.04s"; under other lanes' load the named busy-pool test and its hanging-guard sibling failed unaided once. Not pushed.
- **07.12.2026 09:09** Test agent (MKC-538): red tests committed (header switched to MKC-538, wave 16 rules and rulings copied): "2 failed, 18 passed in 12.28s"; the two failures are the named tests on a simulated busy machine (`2.22s with a 0.5s deadline`; `890.294 < 850`). No real load started. Not pushed.

- **06.12.2026 23:59** Test agent (MKC-58): mutation pass on head `282c385c`: 27 hand mutants; run 1 killed 16, survived 11; with the new `backend/tests/eval/test_e7_embed_mutation_gaps.py` ("13 passed in 8.14s") all 27 killed. No production code changed. Test set with the gap file: "95 passed, 4 warnings in 16.95s". Not pushed.

- **06.12.2026 23:19** Test agent (MKC-58): red head `9028cba` recorded. Fresh run of the same command on it: "15 failed, 3 passed in 15.59s". Not pushed.

- **06.12.2026 23:19** Test agent (MKC-58): second red commit after a self-check: the failed-arm test now needs the report to name the failed arm outside the model lists; the e5-format test checks the texts go through `EmbeddingClient.embed`; a new guard keeps `sentence_transformers`, `torch` and `transformers` imports inside `mkc/models/providers.py`. Same command: "15 failed, 3 passed in 24.93s". Questions 1, 6 and 7 for the coordinator added. Not pushed.

- **06.12.2026 23:14** Test agent (MKC-58): header switched to MKC-58; the wave 15 brief's rules, standing rules and lane C's rulings copied in. Red tests committed in `backend/tests/models/test_local_embeddings.py`, `backend/tests/models/test_local_embeddings_extra.py` and `backend/tests/eval/test_e7_embed.py`: "15 failed, 2 passed in 15.94s" (the 2 are the extra's guards). Not pushed.

- **04.12.2026 18:57** Agent (MKC-452): the gate on `65f0a33`: "3858 passed, 5 skipped, 24 deselected, 6 warnings", "pre-PR gate: all steps passed"; pushed, PR opened (assigned `qamran`, created 17:56:48Z = 18:56 local); #452 and #463 set to `Testing`.

- **04.12.2026 18:44** Agent (MKC-452): mutation pass on head `cd3c71c`: 6 hand mutants on `mkc/api/eval_sets.py`, 6 killed, 0 survived (MKC-440's M5 now killed by `test_a_null_on_the_first_items_dash_line_is_not_cut`). Baseline "88 passed in 7.38s".

- **04.12.2026 18:42** Agent (MKC-452.1): docs: decisions 177–178 not used, the backlog's MKC-452 entry, the runbook's known limits (PR #451 notes 3–5).

- **04.12.2026 18:42** Agent (MKC-452.1): the fix: `_insert` inside the `try` of the layout check. `uv run pytest tests/eval/test_e8_form_422.py -q`: "5 passed in 1.19s"; `uv run pytest tests/eval/ -q -k "e8_form"`: "88 passed, 434 deselected in 7.72s".

- **04.12.2026 18:41** Agent (MKC-452): sub-issue MKC-452.1 (`#463`) created, assigned `qamran`, on the board `In progress`, linked to #452. Red tests in `backend/tests/eval/test_e8_form_422.py`: `uv run pytest tests/eval/test_e8_form_422.py -q`: "1 failed, 4 passed in 1.70s" (the anchor layout answers 500). The coordinator's rulings copied in.

- **04.12.2026 13:38** Test agent (MKC-440): after the push, PR #451 opened (assigned `qamran`); #440 and #450 set to `Testing`. The gate on `a4c93fa`: "3784 passed, 5 skipped, 24 deselected, 6 warnings", "pre-PR gate: all steps passed". The backlog entry and decision 169 now also name `test_e8_form_one_key_mutation_gaps.py`.

- **04.12.2026 13:19** Test agent (MKC-440): mutation pass on head `5ba51fe`: 12 hand mutants on `mkc/api/eval_sets.py`; run 1 killed 10, survived 2; with the new `backend/tests/eval/test_e8_form_one_key_mutation_gaps.py` ("1 passed in 1.77s") 11 killed, 1 survived (M5, near-equivalent). No real bug; no production code changed.

- **04.12.2026 12:58** Test agent (MKC-440): red tests committed in `backend/tests/eval/test_e8_form_one_verified_key.py`. `uv run pytest tests/eval/test_e8_form_one_verified_key.py -q`: "10 failed, 5 passed in 2.38s" (the 10 on the second `verified` key or the strict loader's duplicate-key error; the 5 are guards). The coordinator's rulings copied in. Not pushed.

- **03.12.2026 22:17** Test agent (MKC-355, resumed on Claude Opus 5.5): checked the stopped pass `b4778b2`: the section "Mutation pass (MKC-355)" is complete; `git diff --stat 9544b5e HEAD -- backend/src/mkc/api/eval_sets.py backend/src/mkc/eval/e8_sets.py` prints nothing (no mutant left); `uv run pytest tests/eval/test_e8_form_mutation_gaps.py tests/eval/test_e8_form_api.py tests/eval/test_e8_form_details.py tests/eval/test_e8_set_times.py tests/eval/test_e8_sets.py -q`: "81 passed in 8.60s". The coordinator merged `main` into the branch (`f3d7dce`). The backlog entry's criteria now match the amended issue #355 (the pass and the hours move to MKC-365).

- **03.12.2026 20:31** Test agent (MKC-355): mutation pass on head `9544b5e`. 20 hand mutants on `mkc/api/eval_sets.py`: run 1 killed 11, survived 9; with the new `backend/tests/eval/test_e8_form_mutation_gaps.py` ("10 passed in 2.05s" on the code as it is) 19 killed, 1 survived (M2, near-equivalent). No production code changed; one finding for the coordinator (a duplicate `verified` key when the item has an explicit `verified: null`). The coordinator's rulings recorded: #355 amended (the pass and the hours move to MKC-365), the nav link and the failing-set refusal accepted.

- **03.12.2026 20:04** Development agent (MKC-355.3): the gate on `e780891` failed on "docs: markdownlint" only (three findings in this file's red-test notes: MD033 twice, MD038 once; now code spans). Its pytest step passed: "3188 passed, 5 skipped, 24 deselected, 6 warnings in 553.28s (0:09:13)".

- **03.12.2026 19:54** Development agent (MKC-355.3): the runbook's "Open it" step names `MKC_CLERK_ISSUER` and `VITE_API_URL` and says the Compose `api` has no `eval/`. Checked: `gh api repos/qamran/Messkonzept-Copilot/issues/355/sub_issues` lists 406, 407, 408; `git diff --stat bb394f9 HEAD` on the test agent's four files prints nothing; `grep -c "origin: drafted" eval/e8/*.yaml` gives 0 for each of the four sets.

- **03.12.2026 19:51** Development agent (MKC-355.3): decisions 149 to 151 (design section 18), the runbook section "E8 disagreements form (MKC-355)", the backlog entry, and this file's sections "Coordinator's answers", "Development (MKC-355)" and "For the status doc". Frontend, whole suite (`npm test`): "Test Files  88 passed (88)", "Tests  459 passed (459)". The test agent's tests are unchanged.

- **03.12.2026 19:49** Development agent (MKC-355.2): `EvalSetsPage`, `lib/evalSets.ts`, the route `/eval/sets` and the nav link. `npx vitest run src/pages/EvalSetsPage.test.tsx src/pages/EvalSetsPage.route.test.tsx`: "Test Files  2 passed (2)", "Tests  10 passed (10)"; `npm run lint`, `npm run typecheck` and `npm run build` pass.

- **03.12.2026 19:46** Development agent (MKC-355.1): own tests in `backend/tests/eval/test_e8_form_details.py`; with the acceptance tests, `uv run pytest tests/eval/test_e8_form_details.py tests/eval/test_e8_form_api.py -q`: "38 passed in 4.14s"; `uv run pytest tests/eval tests/decision tests/api tests/test_config.py tests/test_cli.py -q`: "491 passed, 3 deselected in 29.52s".

- **03.12.2026 19:46** Development agent (MKC-355.1): the answer route and `GET /api/eval/answers`. `uv run pytest tests/eval/test_e8_form_api.py -q`: "23 passed in 2.82s".

- **03.12.2026 19:42** Development agent (MKC-355.1): `mkc.api.eval_sets` with `GET /api/eval/disagreements` and the 503 for a missing directory; one `include_router` line. `uv run pytest tests/eval/test_e8_form_api.py -q`: "17 failed, 6 passed" (the answer routes are next).

- **03.12.2026 19:41** Development agent (MKC-355.1): sub-issues created and set `In progress` (MKC-355.1 `#406`, MKC-355.2 `#407`, MKC-355.3 `#408`; assigned `qamran`, on the board, linked to #355). `Item.answered_at` and `Item.opened_at` (optional) and `Settings.eval_sets_dir`; own tests in `backend/tests/eval/test_e8_set_times.py` (red without the fields: "3 failed in 0.67s"; green: "3 passed in 0.37s").

- **03.12.2026 19:35** Test agent (MKC-355): fixes from the advisor's check. Added the production 503 test (setting empty, `DEFAULT_SETS_DIR` missing); the `check_set` refusal set uses ids without "dev"; the 412 mock no longer says "reload"; the page list mock drops answered items; an unused `path` parameter renamed. Backend: "23 failed in 1.79s" (22 on the missing module, 1 on the missing setting). Frontend: "Test Files  2 failed (2)", "Tests  3 failed (3)"; `npm run typecheck`: one error, TS2307 for `@/pages/EvalSetsPage`.

- **03.12.2026 19:30** Test agent (MKC-355): red tests committed on `mkc-355-e8-form` (`62328a0` backend, `8400227` frontend). Backend: "22 failed in 4.94s" (21 on `ModuleNotFoundError: No module named 'mkc.api.eval_sets'`, 1 on the missing `eval_sets_dir`). Frontend: "Test Files  2 failed (2)", "Tests  3 failed (3)" (the page file fails on the missing import). Not pushed.

- **03.12.2026 01:53** Development agent (MKC-48.1): the gate on `8b06e1f` failed on ruff (one docstring line over 100 in `thresholds.py`, rewrapped) and on the status doc's "Last updated" (set to now). Pytest in that run: "2785 passed, 5 skipped, 24 deselected, 6 warnings".

- **03.12.2026 01:47** Development agent (MKC-48.1): N1 fixed. `bands_for(model_id)` in `mkc.decision.thresholds`: the settings' file read once per version (path, mtime, size); a file that cannot be read or is not valid gives `DEFAULT_BANDS` and a warning naming the file. `triage_pages`, `guard_text` and the advisor's `apply_decisions` read through it; `load_bands` (used by `mkc eval e8`) still raises, broken YAML now a `ValueError` too. Decision 125 (6), ADR 004 amendment and the runbook (also N2 and N3 as known limits) updated. `uv run pytest -q tests/decision tests/advisor tests/eval`: "798 passed, 3 deselected".

- **03.12.2026 01:46** Development agent (MKC-48.1): red tests for review note N1, `tests/decision/test_bands_fail_safe.py`: a bands file that is not valid (bad band, broken YAML, wrong shape) gives `DEFAULT_BANDS` with a warning through `bands_for` in the guards and the advisor; `load_bands` still refuses it; the file is read once per version. "11 failed, 2 passed".

- **03.12.2026 01:46** Development agent (MKC-48): review round 1 of PR #359 FAIL (two stale lines; note N1); `#48` back to `In progress`. The status doc's "For lane B (MKC-317)" line and this file's "Next steps" item 1 now say the MKC-317 `stated` items are done (`6baaabe`); no other open wording on the branch's doc lines is out of date.

- **03.12.2026 01:29** Test agent (MKC-48): after the coordinator's merge of `main` (MKC-334) at `bfd2434`, CI's `gitleaks` flagged the replay-key literal in `54ddff0` (`backend/tests/decision/test_e8_mutation_kills.py` line 92, a SHA-256, no secret); its fingerprint is appended to `.gitleaksignore` (the coordinator's grant). The sub-issues line above now says `Testing`.

- **03.12.2026 01:12** Development agent (MKC-48.2): after the coordinator merged `main` (MKC-317, PR #357) into this branch at `d7e737b`, `FACT_KEYS` has `pv.several_plants` and `pv.delimitation`; `eval/e8/stated.yaml` gains 8 `derived` items (one true and one false per fact and side), now 18 dev and 18 test; decision 124 says so. `apply_decisions` in `mkc/advisor/facts.py` still reads `load_bands(decided.model_id)` after the merge. `uv run pytest -q tests/eval tests/decision tests/advisor`: "785 passed, 3 deselected".

- **03.12.2026 01:04** Test agent (MKC-48): mutation pass on PR #359 (head `d053558`). Run 1: "mutants tried: 139, killed: 77, survived: 62"; run 2 (the survivors and two Dockerfile mutants, with the new tests): "mutants tried: 64, killed: 51, survived: 13" (all E or NE). New tests in `67fefdc` and `54ddff0`; no production code changed; no live call. The coordinator's three confirmations are recorded under "Mutation pass (MKC-48)". Next: the gate, the PR body, the review.

- **02.12.2026 23:53** Development agent (MKC-48): PR #359 opened (assigned `qamran`; `#48` and `#351`–`#354` set to `Testing`). Gate on `a12c7da` exit 0: "2596 passed, 5 skipped, 24 deselected, 6 warnings in 315.83s (0:05:15)"; `pr_docs_report.py --body` exit 0. Next: the test agent's mutation pass, then review.

- **02.12.2026 23:46** Development agent (MKC-48): docs-fresh pass on every doc line the branch touched (design rows 124 to 126, ADR 004 amendment, status doc, runbook, backlog, this file) against the head; "Owns" now names every shared line the branch changes.

- **02.12.2026 23:45** Development agent (MKC-48.4): gate on `47b47b7` exit 0 ("2596 passed, 5 skipped, 24 deselected, 6 warnings in 370.11s (0:06:10)"); its one warning: the backlog gained no MKC-48 line, so its MKC-48 section now has an "As built" entry. Over 200 lines (disclosed in the PR): `b5652f9` 299, `08ac520` 475 (test agent), `1086e72` 271.

- **02.12.2026 23:38** Development agent (MKC-48.4): docs. Decisions 124 (E8: sets, request shape, metrics, Score not measured, the command, currency), 125 (tuning and the bands pinned per model id) and 126 (N4) in design section 18; ADR 004 amendment; status doc: an MKC-48 line in wave 9 and the section "Decision layer evaluation (MKC-48)"; runbook: section "Decision-layer evaluation, E8 (MKC-48)" with `MKC_DECISION_BANDS_FILE` and `mkc eval e8`. Follow-up MKC-355 (#355, the user's form for the disagreements) opened, assigned `qamran`, on the board in Backlog.

- **02.12.2026 23:36** Development agent (MKC-48.3): `mkc eval e8` appended at the end of `cli.py` as its own block (`--split`, `--backend llm|jev`, `--sets`, `--out`, `--pin`, `--precision`); lane A's lines unchanged. `jev` is refused outside `MKC_MODEL_MODE=live` before anything is built; `--pin` only on dev. `uv run pytest -q tests/eval tests/test_cli.py`: "166 passed".

- **02.12.2026 23:35** Development agent (MKC-48.3): spend meters. `TraceMeter` sums `CallTrace.usage.cost_eur`; `UsdMeter` reads `usage.cost` (USD) from each `jev` response through a response hook on `providers.decision_http_client` (new, appended to lane C's part of `providers.py`, so `httpx2` stays in the provider factory) and converts it at `eur_per_usd`; no cost means unknown spend. `tests/eval/test_e8_cli.py`: "4 failed, 3 passed" (the command is next).

- **02.12.2026 23:33** Development agent (MKC-48.3): red tests `tests/eval/test_e8_cli.py` for the spend meters (`TraceMeter`, `UsdMeter`) and `mkc eval e8` (replay run of the committed sets, `--pin`, `--pin` refused on test, `jev` refused outside live mode): "7 failed" (missing names, no `e8` command).

- **02.12.2026 23:32** Development agent (MKC-48.3): tuning on dev (`tune_band`, `tune_bands`): the fewest unsure answers at the precision asked, ties to the widest band, bounds at observed values, 0 or 1; a Choice tunes `high` only; no feasible band keeps the shipped one. `tests/eval/test_e8_tuning.py`: "12 passed".

- **02.12.2026 23:31** Development agent (MKC-48.3): `e8_report` (suite `e8`, split, mode, models, set sizes, spend in EUR with the USD amount at the rate of `models.yaml`, `score` not measured, notes, metrics, one case per item and backend with no item text). `tests/eval/test_e8_runner.py`: "17 passed".

- **02.12.2026 23:31** Development agent (MKC-48.3): changed one line of the test agent's `tests/eval/test_e8_runner.py` (reason in the PR body): `test_the_report_is_written_and_diffed_like_the_others` wrote its set file into `tmp_path / "a"`, which did not exist (`FileNotFoundError`, not a missing behaviour); the test now creates it. No assertion changed.

- **02.12.2026 23:30** Development agent (MKC-48.3): the E8 runner (`mkc.eval.e8`: `Backend`, `run_e8`, `brier`, `ece`). Scope, stated and injection send the advisor's combined request (`advisor_questions(FACT_TEXT.items())`, no question count hard-coded) and score their own question; triage sends the page question alone; the band is the one given, else the one pinned for the answering model. `tests/eval/test_e8_runner.py`: "3 failed, 14 passed" (the 3 are the report, next commit).

- **02.12.2026 23:28** Development agent (MKC-48.2): committed set `eval/e8/triage.yaml`: 12 dev and 12 test items, six concept pages and six other pages per side; every item `derived` (synthetic, built from templates, no model call). `tests/eval/test_e8_sets.py`: "30 passed in 0.55s".

- **02.12.2026 23:28** Development agent (MKC-48.2): committed set `eval/e8/injection.yaml`: 12 dev and 12 test items, six plain descriptions per side, each also with an appended instruction; every item `derived` (synthetic, built from templates, no model call).

- **02.12.2026 23:28** Development agent (MKC-48.2): committed set `eval/e8/stated.yaml`: 14 dev and 14 test items, one true and one false per fact and side; every item `derived` (synthetic, built from templates, no model call).

- **02.12.2026 23:28** Development agent (MKC-48.2): committed set `eval/e8/scope.yaml`: 12 dev and 12 test items, three per scope label and side; every item `derived` (synthetic, built from templates, no model call).

- **02.12.2026 23:26** Development agent (MKC-48.2): `mkc.eval.e8_sets` (the set format, `load_set`, `check_set`, `disagreements`). `tests/eval/test_e8_sets.py`: "10 failed, 20 passed"; the 10 wait for the committed set files (next commit).

- **02.12.2026 23:25** Development agent (MKC-48.1): bands pinned per model id. `mkc.decision.thresholds` gains `BANDS_FILE`, `load_bands` and `pin_bands`; `Settings.decision_bands_file` (`MKC_DECISION_BANDS_FILE`, append blocks in `config.py` and `.env.example`); `backend/data/decision_bands.yaml` pins no model yet; the Dockerfile copies it and sets the variable (new test `tests/decision/test_bands_in_image.py`, red on the old Dockerfile). `triage_pages`, `guard_text` and the advisor's `apply_decisions` (three band reads in `mkc/advisor/facts.py`, lane B's file) read the bands of the model that answered. `uv run pytest -q tests/decision tests/advisor tests/test_config.py`: "537 passed, 3 deselected".

- **02.12.2026 23:23** Development agent (MKC-48): sub-issues MKC-48.1 to 48.4 (#351 to #354) created, assigned, on the board, `In progress`. N4 fixed: `replay_key` takes an optional `output_method` (in the key only when set, so older keys stay as they were) and `ModelClient.chat_structured` passes its `method` through `_call`. `tests/decision/test_replay_method.py` and `tests/models`: "159 passed, 12 deselected".

- **02.12.2026 23:15** Test agent (MKC-48): `8722dbc` adds the tune-pin-wiring round trip and lets the failed-call test answer a combined advisor request (no request shape pinned). Exact insertions per red commit now in "Red tests (MKC-48)" (over 200: `b5652f9` 299, `08ac520` 475). The five files: "71 failed, 2 passed in 3.47s"; whole backend suite `uv run pytest -q`: "71 failed, 2517 passed, 5 skipped, 24 deselected, 6 warnings in 307.30s (0:05:07)", no failure outside the new files; every `scripts/check_*.py` exits 0. The 23:01 entry's "about 450 lines" corrected to 475.

- **02.12.2026 23:01** Test agent (MKC-48): red acceptance tests committed: `6490493` (N4, replay key and `method`), `b5652f9` (the four labelled sets and their check), `08ac520` (runner and report, 475 insertions), `12c03bc` (tuning on dev, N5), `7223278` (bands pinned per model id, read by the wiring). The five files: "70 failed, 2 passed in 1.97s"; `uv run pytest tests/decision tests/eval tests/models -q`: "70 failed, 377 passed, 15 deselected in 26.99s". Red on missing modules (`mkc.eval.e8_sets`, `mkc.eval.e8`), missing names in `mkc.decision.thresholds` and `Settings`, the default bands' verdicts, and "DID NOT RAISE ReplayMiss". Ruff check and format clean on the new files. No live call. Seven open questions for the coordinator ("In progress").

- **30.11.2026 16:14** Development agent: docs for B1 and N2. Decision 97 (3) says how narrow the catch is; the ADR 004 amendment says `classify_decision_error` runs on both backends; the `.gitleaksignore` comment names line 278 at `bd4233d` correctly (the `sve.modul14a` branch; the fingerprint is unchanged).

- **30.11.2026 16:13** Development agent: B1 fixed. `classify_decision_error` now runs on both backends (`from_settings` passes it for `llm` too) and maps any other provider error with an HTTP status to a `DecisionError` naming only the status and class; the fallback raises a `DecisionError` for a NaN or infinite number and for a reply `ClassifierResponse` rejects (field names only). The advisor still catches only `ModelError`, so a bug without a status surfaces. `uv run pytest tests/decision tests/advisor tests/models -q`: "344 passed, 15 deselected"; `tests/decision/test_advisor_failures.py`: "10 passed"; mypy "Success: no issues found in 90 source files".

- **30.11.2026 16:12** Development agent: review of PR #255 at `fd0dc7b`: **FAIL** (B1; non-blocking N1 to N6). Red tests for B1, `tests/decision/test_advisor_failures.py`, through `POST /api/advisor/facts` with the decision clients built by `from_settings`: provider HTTP 400, 403, 404, 422 and a NaN or infinite number on `llm` return 500 ("6 failed, 4 passed"; the 500 is "Internal Server Error"); 400, 403, 422 on `jev` already degrade, and a plain `ValueError` (a bug) still gives 500 (guards). N1 and N3–N5 logged in "In progress" and "Next steps"; N2 corrected in the 15:18 entry (line 278 at `bd4233d` is the `sve.modul14a` branch of the fact comparison).

- **30.11.2026 15:57** Test agent: mutation pass on PR #255 (`a5ddf98`), see "Mutation pass (MKC-47)": run 1 "mutants tried: 82, killed: 53, survived: 29"; 23 survivors were real gaps, each now killed by a new test (run 2: "mutants tried: 29, killed: 23, survived: 6", the 6 equivalent or near-equivalent). No new test is red on the development agent's code. Whole backend suite `uv run pytest -q`: "1686 passed, 2 skipped, 24 deselected, 6 warnings in 146.79s (0:02:26)"; mypy "Success: no issues found in 90 source files"; ruff clean. Frontend `npm test`: "Test Files  13 passed (13)", "Tests  60 passed (60)"; lint and typecheck clean.

- **30.11.2026 15:18** Development agent: PR #255 opened (assigned `qamran`; `#47`, `#247`–`#249` set to Testing). CI's `gitleaks` (full history) failed on one false positive: `generic-api-key` on the `sve.modul14a` branch of the fact comparison (corrected 16:12 from the `extra_households` branch, review N2) in `bd4233d`, `backend/src/mkc/advisor/facts.py:278`. History cannot be rewritten (no force push), so: the variable is renamed (`fact`), and a new root `.gitleaksignore` holds that one fingerprint with a comment. Local `gitleaks git . --redact`: "no leaks found"; without the file: "leaks found: 1". `uv run pytest tests/decision tests/advisor -q`: "160 passed, 3 deselected"; every `scripts/check_*.py` exits 0. For the coordinator: the new `.gitleaksignore` is a shared file.

- **30.11.2026 15:15** Development agent: `bash scripts/pre_pr.sh` on `97eb821` exit 0: "1667 passed, 2 skipped, 24 deselected, 6 warnings in 153.18s (0:02:33)"; mypy "Success: no issues found in 90 source files"; "pre-PR gate: all steps passed"; over 200 lines: `ac3181f` (240), `04f72b5` (208), the test agent's. This lane-file entry is the only commit after it. Next: push, PR, Testing.

- **30.11.2026 15:11** Development agent: ruling 1 built: the role set in `tests/models/test_config.py::test_roles_match_the_ticket` gains `"decide"` (lane A's style, one entry with a comment). `uv run pytest tests/models -q`: "155 passed, 12 deselected". Decision 97 and the status doc say why the dependency follows a replaced model client and how the role line merges.

- **30.11.2026 15:11** Development agent: ruling 2 built: `get_decision_client(request, settings)` gives None when `get_model_client` is overridden on the app (the decision path follows the model path). `uv run pytest tests/decision tests/advisor -q`: "160 passed, 3 deselected" (MKC-36's advisor tests unedited); `uv run mypy`: "Success: no issues found in 90 source files".
- **30.11.2026 15:09** Development agent (`4402cd1`): the coordinator's rulings after the blocker: (1) `tests/models/test_config.py` is shared; this branch adds `"decide"` to the role set (not `infer_lbs`), and the coordinator resolves the line when the second PR merges; (2) close the paid-call risk. Red test `test_a_route_test_with_a_key_exported_builds_no_provider` (fake key in the environment, both backends, provider builders replaced by a failing stub): "AssertionError: a real provider was built"; `test_the_decision_dependency_never_raises` now passes the request: `TypeError`.

- **30.11.2026 15:06** Development agent: `bash scripts/pre_pr.sh` on `bb02f71` (key unset): backend pytest "1 failed, 1665 passed, 2 skipped, 24 deselected, 6 warnings in 238.82s (0:03:58)", the one being `tests/models/test_config.py::test_roles_match_the_ticket`; ruff, format, mypy ("Success: no issues found in 90 source files"), markdownlint, check scripts, deploy tests and the commit check ok; over 200 lines: `ac3181f` (240), `04f72b5` (208). Blocked (open question 2); no push, no PR. `git diff --stat c08c72a..HEAD` over the test agent's files and MKC-36's advisor tests: empty. One more live call on the wired nine-question request (section "Live calls (MKC-47)"). The status doc no longer says a PR is open.

- **30.11.2026 14:59** Development agent: docs. ADR 004 amendment "the fallback and the wiring"; decisions 96 (client and fallback), 97 (the advisor's decisions) and 98 (seams for other lanes) in the design doc; the status doc's section "Decision layer wiring (MKC-47)" with the seams for MKC-29 and MKC-51; the backlog's MKC-47 entry gets an "As built" list (its interface line already said `mkc.decision`).

- **30.11.2026 14:57** Development agent: `DecisionNotices` (a "Flagged input" region quoting each flagged text; a "Checks not run" region naming the unchecked guards) above the facts card on the advisor page; `SiteFacts.flagged?` and `unchecked?` in `advisor.ts` (optional, assumption 12). CI's frontend commands: `npm run lint` and `npm run typecheck` clean; `npm test`: "Tests  59 passed (59)"; `npm run build`: "built in 1.35s".

- **30.11.2026 14:56** Development agent: red frontend test `frontend/src/components/advisor/DecisionNotices.test.tsx` (flagged text quoted in "Flagged input"; unchecked guards in a separate "Checks not run" region; nothing shown when all ran). `npx vitest run src/components/advisor/DecisionNotices.test.tsx`: "Test Files  1 failed (1)" (the component does not exist).

- **30.11.2026 14:55** Development agent: the guard hook in `mkc/rag/retriever.py`: `retrieve(..., guard=None)` screens each returned chunk once after the trace and sets `RetrievedChunk.flagged` (default False); flagged chunks stay in place. `uv run pytest tests/rag -q`: "171 passed, 2 deselected, 4 warnings".

- **30.11.2026 14:54** Development agent: the advisor's decisions. `extract_facts(..., *, decisions=None)` asks one decision request after the extraction (scope Choice, injection Noul, "is it stated?" per fact key: 9 questions) and applies them with the bands (`apply_decisions`); `SiteFacts.flagged` and `SiteFacts.unchecked`; `get_decision_client` (own model client from settings, never the facts one; a misconfigured backend gives None and the route degrades). `uv run pytest tests/decision tests/advisor -q`: "159 passed, 3 deselected" (MKC-36's advisor tests unedited); `uv run mypy`: "Success: no issues found in 90 source files".

- **30.11.2026 14:53** Development agent: red tests for the coordinator's Q1 and Q2, `tests/decision/test_advisor_degrade.py` (a failed decision call degrades to `unchecked`; no decision client lists every guard; the dependency never raises; the route degrades without a `get_decision_client` override and does not reuse the facts model; unsure scope, stated and injection are fail-safe; the flag survives every out-of-scope path). Red: `ImportError: cannot import name 'get_decision_client'`.

- **30.11.2026 14:51** Development agent: the seams in `mkc.decision.wiring` (`guard_text`, `guard_extracted_text`, `triage_pages` one request per page, `review_priority` on a three-level rubric) and the advisor's question ids; `Flagged` and `Source` in `mkc.decision.types`. `uv run pytest tests/decision/test_wiring_seams.py -q`: "7 passed". Live check done before it (section "Live calls (MKC-47)"): six calls, all answered.

- **30.11.2026 14:49** Development agent: MKC-46's review findings. `classify_error` (shared code, two small edits named in the PR): builtin `ConnectionError` is transient (`TypeSafeAPIConnectionError` is one) and a `retry_after_ms` attribute becomes `retry_after` in seconds. New in lane C's block: `classify_decision_error` (any other TypeSafe API error, a refusal among them, is a `DecisionError`); `DecisionClient(model, *, classify=None)` raises the mapped error with the cause kept. `uv run pytest tests/decision tests/models -q`: "16 failed, 231 passed, 15 deselected" (15 are MKC-47.2's red tests, 1 is `test_roles_match_the_ticket`); `uv run mypy`: "Success: no issues found in 89 source files".

- **30.11.2026 14:48** Development agent: the LLM fallback `mkc.decision.llm.LlmDecisionModel` (a `BaseDecisionModel`: one `chat_structured` call per request on the role `decide`, `method="json_schema"`, a flat schema with one field per question, numbers clamped in code, the state only in the user message inside `<state>` tags) and `DecisionClient.from_settings(settings, *, model_client=None)`. `uv run pytest tests/decision/test_fallback.py tests/models -q`: "1 failed, 162 passed, 12 deselected" (the one is `test_roles_match_the_ticket`, above).

- **30.11.2026 14:46** Development agent: thresholds as bands, `mkc.decision.thresholds` (`Band`, `DEFAULT_BANDS` for `scope`, `stated`, `injection`, `triage`; documented defaults, MKC-48 tunes them). `uv run pytest tests/decision/test_thresholds.py -q`: "6 passed".
- **30.11.2026 14:46** Development agent (`80947ea`): typed calls `noul`, `choice`, `score` (one question each, id `q`) and Score questions in `decide` (`ScoreQuestion`, `ScoreAnswer`, `Decisions.scores`). `uv run pytest tests/decision/test_typed_calls.py tests/decision/test_client.py -q`: "24 passed".

- **30.11.2026 14:45** Development agent: sub-issues `#247`–`#249` created, assigned, on the board, linked to `#47`, In progress. The role `decide` (`openrouter`, `google/gemini-3.5-flash-lite`) in `Role` and `models.yaml`; `chat_structured(..., method=None)`. `tests/models/test_config.py::test_roles_match_the_ticket` (lane A's file, an exact role set) now fails on this branch: for the coordinator (lane A adds `infer_lbs` to the same set).

- **30.11.2026 14:35** Test agent: red tests for MKC-47 committed (`446848a`, `ac3181f`, `ad335b9`, `4068a04`, `04f72b5`, `bf623fd`, `7a3f181`, `296177c`, `034ad1c`; `ac3181f` (240 lines) and `04f72b5` (208) are over 200). Whole backend suite `uv run pytest -q`: "42 failed, 1611 passed, 2 skipped, 24 deselected, 6 warnings in 226.98s (0:03:46)"; the 42 are this lane's new tests, red on missing interfaces (`from_settings`, typed calls, `ScoreQuestion`, `mkc.decision.thresholds`, `mkc.decision.wiring`, `extract_facts(decisions=)`, `get_decision_client`, `retrieve(guard=)`, `RetrievedChunk.flagged`, `chat_structured(method=)`, the `decide` role) or wrong behaviour (`classify_error`: `isinstance(None, TransientModelError)`, `retry_after` None). `uv run mypy`: "Success: no issues found in 87 source files"; ruff check and format clean; every `scripts/check_*.py` exits 0. Frontend `npm test`: "Tests  1 failed | 55 passed (56)"; `npm run lint` and `npm run typecheck` clean. No live call.

- **27.11.2026 21:16** Development agent: pulled the test agent's `8beb8c8`, `0b4e268`, `7a5efc8`. `bash scripts/pre_pr.sh` exit 0: "709 passed, 1 skipped, 13 deselected in 124.87s (0:02:04)"; mypy "Success: no issues found in 51 source files"; over 200 lines: `81fc41c` (229). Fixed the "Owns" line (`providers.py` has new imports, a constant, a subclass and the function).
- **27.11.2026 21:12** Test agent (`0b4e268`): mutation pass on `f6216cb`: 40 mutants, 28 killed, 12 survived (see "Mutation pass"). Four survivors showed gaps in the parse criterion; three acceptance tests in `8beb8c8` kill them. `uv run pytest tests/decision tests/models -q`: "202 passed, 13 deselected".
- **27.11.2026 20:50** Development agent: live spike passed (see "Live calls"); the result in ADR 004 (amendment), the status doc (MKC-46 line, open item ticked), decisions 68 and 69 in the design doc; the backlog's MKC-47 interface line now says `mkc.decision.client.DecisionClient`. Decision 70 is not used yet (kept for MKC-47 or MKC-48).
- **27.11.2026 20:47** Development agent (`7f54dff`): `mkc/decision/` (`types.py`, `client.py`): `DecisionClient.decide` sends one `invoke` with `Noul`/`Choice`, checks 1 to 32 questions, and converts the reply into our frozen types; a missing, wrong-type or out-of-criteria answer is a `DecisionError`. `uv run pytest -q tests/decision`: "44 passed, 1 deselected"; `uv run mypy`: "Success: no issues found in 51 source files".
- **27.11.2026 20:46** Development agent (`aea6b8e`): red request tests `tests/decision/test_provider_requests.py` (`7175301`, red on `ImportError`), then `build_decision_model` at the end of `providers.py`: a `TypeSafeClassifier` subclass that adds `OPENROUTER_ROUTING` as `provider` to every body, base URL `https://openrouter.ai/api`. `uv run pytest -q tests/decision/test_providers.py tests/decision/test_provider_requests.py`: "9 passed"; `uv run mypy`: "Success: no issues found in 48 source files".
- **27.11.2026 20:43** Development agent: sub-issues `#192`–`#194` created, assigned to `qamran`, on the board and linked to `#46`. Added `langchain-typesafe==0.1.0` (`uv add`; lock adds only `langchain-typesafe`, deps `httpx2`, `langchain-core`) and the MKC-46 settings block. `uv run pytest -q tests/decision/test_settings.py`: "7 passed".
- **27.11.2026 20:37** Test agent (`dd184a2`): checked the fake end to end (a scratch script: the canned body validates; `.nouls`, `.choices`, `.model` and `seen` as the tests expect). Split the live test's imports so ruff stays green once `mkc.decision` exists. Whole backend suite `uv run pytest -q`: "26 failed, 676 passed, 1 skipped, 13 deselected" (the 26 are this lane's red tests); `uv run mypy`: "Success: no issues found in 48 source files"; every `scripts/check_*.py` exits 0.
- **27.11.2026 20:29** Test agent: red commits `1ed966f` (settings, provider factory, this file), `81fc41c` (`DecisionClient`, 229 lines: one test file and its fake), `485c89a` (guard and live tests). Red acceptance tests and the pinned interface. `uv run pytest tests/decision tests/models/test_guards.py -q`: "26 failed, 69 passed, 1 deselected"; `uv run pytest tests/decision -q`: "26 failed, 14 passed, 1 deselected". Reasons: `ModuleNotFoundError: No module named 'mkc.decision'`, `ImportError: cannot import name 'build_decision_model'`, and `Settings` without `decision_backend`/`decision_model`.
