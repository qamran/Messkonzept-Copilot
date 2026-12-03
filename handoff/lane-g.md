# Lane G: pr_docs_report.py hardening and written times

**Last updated:** 03.12.2026, 02:41

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md` (decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-334` (done) → `MKC-305` (written times are never later than their commits)
- **Branch and worktree:** `mkc-305-late-stamps` in `mkc-lanes/mkc-334`, cut from `main` `23c5079` (MKC-334 merged)
- **Owns:** `scripts/pr_docs_report.py` (MKC-334's stamp code, extended so one place checks both sides of a stamp), `scripts/pre_pr.sh`, `scripts/check_pre_pr.py` and CI's `docs` job where the check must run, `backend/tests/test_check_handoff.py`, `handoff/TEMPLATE.md`, their tests, and the AGENTS.md "Restart files" line that names the check
- **Decision numbers:** 132

## In progress

- `MKC-305` (`#305`): PR #366 open (assigned to `qamran`; the ticket and sub-issues #361–#364 in `Testing`); red tests committed (`71c832f`, `dc2cd3d`); the development agent built sub-issues #361 (the late check), #362 (gate and CI), #363 (AGENTS.md, the template stamp) and #364 (decision 132, ADR 005, status doc, backlog). The check covers `**Last updated:**` lines and `- **dd.MM.yyyy HH:MM**` log entries in `HANDOFF.md`, `handoff/lane-*.md` and the status doc; each line, as it stands at the head, must be no later than the committer time of the branch commit that last wrote it (`git blame`, the commit's own offset, minute precision); lines from `main` and merge commits are skipped; a correcting commit clears a late line.
- The coordinator's rulings on the test agent's questions (03.12.2026, decision 132): (1) a late line that a later commit corrects clears (blame at the head, only lines whose commit is a non-merge commit of `base..HEAD`); (2) CI's `docs` job gets `fetch-depth: 0` and a literal `python3 scripts/pr_docs_report.py --base origin/main` step; (3) `handoff/TEMPLATE.md` is not covered; (4) the pinned interface (`path:line`, the literal CI command) stands.
- The coordinator's answer to the development agent's question 1 (03.12.2026): CI's `docs` step keeps the full report (`python3 scripts/pr_docs_report.py --base origin/main`: restart file, "Last updated" lines and written times), not only the late check.
- Changed tests of earlier tickets (reasons in the PR body): `test_pre_pr.py` (the gate now runs the report twice: its own call, then CI's line), `test_check_handoff.py` (the template stamp read from the file, criterion 3).

### Tests (test agent, 03.12.2026)

- `backend/tests/test_pr_docs_report.py` (`71c832f`), docs-only throwaway repos with `+01:00` commit dates:
  - red: a `**Last updated:**` line (`<file>:3`) or a new log entry (`<file>:9`) one minute after its commit (11:01 at 11:00:30), in the lane file, `HANDOFF.md` and the status doc; the message names `file:line`, the written time and the commit time. The commit that wrote the line counts, not the file's last commit (an 11:01 entry from an 11:00:30 commit still fails after a valid 12:00:30 commit). Committer time, not author time (authored 11:05, committed 11:00:30, stamp 11:03 fails). The next day (stamp `04.12.2026, 00:00` at 23:59:30) fails.
  - controls, green on arrival (the red ones above are green at the development agent's head): 11:00 and 10:59 at 11:00:59 pass (three files); an 11:05 entry already on `main` that the branch did not add passes; a merge of `main` (its own commit late, merged at 11:02:00, `--base main`) passes; `handoff/TEMPLATE.md` edited with its stamp bumped to the commit minute passes.
- `backend/tests/test_late_stamps_wiring.py` (`dc2cd3d`), all red at `dc2cd3d`, all green at the development agent's head:
  - criterion 1: CI's `docs` job has a run command naming `pr_docs_report.py`, and `fetch-depth: 0` (or a `git fetch`); `pre_pr.sh` has the same line; `check_pre_pr.py` reports it missing from a copied `pre_pr.sh`; that command, run as CI runs it (HEAD detached on a merge of the branch into `main`, `origin/main` set), fails a late lane-file stamp and passes a current one.
  - criterion 2: AGENTS.md "**Restart files.**" names `pr_docs_report.py` and says "later than"; `check_agents.py` fails without the name.
  - criterion 3: a copy of `test_check_handoff.py` with the template's stamp bumped passes (at `dc2cd3d`, `assert drop in text` failed: the stamp `27.11.2026, 19:20` was hard-coded). The development agent changed that test to read the stamp from `handoff/TEMPLATE.md` (`0d50fea`).
- Counts at `dc2cd3d`, `uv run pytest tests/test_late_stamps_wiring.py tests/test_pr_docs_report.py tests/test_check_handoff.py -q`: `18 failed, 66 passed in 72.66s (0:01:12)`. Both red commits are over 200 lines (`commit_report.py`: `71c832f` 216, `dc2cd3d` 210); the PR body discloses them. Each red test fails on its assertion (exit 0 where 1 is wanted, no report command in the `docs` job, AGENTS.md without the name, the hard-coded template stamp), none on an import or a typo.

### Mutation pass (test agent, 03.12.2026)

Hand mutants on the development agent's code at `c607011`, one at a time, each reverted with `git checkout`; killed when `test_pr_docs_report.py`, `test_late_stamps_wiring.py`, `test_agents_hook_and_pr_step.py` or `test_pre_pr.py` (by file), or `check_agents.py` / `check_pre_pr.py` / `check_workflows.py`, fails.

- **37 tried, 22 killed, 15 survived** before the gap tests; with them **31 killed, 6 survived (4 E, 2 NE)**.
- Killed on arrival: dropping `late_problems` from `stamp_problems`; `STATUS` or `HANDOFF.md` out of `is_logged`; the blame parser not resetting `sha`; only `STAMP` or only `LOG_ENTRY`; `>` to `>=`; `%cI` to `%aI`; the comma format swapped; no `:line` in the message; the HEAD time instead of the line's commit; `%M:%H`; short SHAs in `branch`; `check_agents` without `restart_files_problems`, reading the whole file, the `in` test inverted, or only "later than"; the gate without CI's step or with `--base "$BASE"`; CI without `fetch-depth: 0`, without the step, or with `--base main`.
- Gaps (9), each killed by a new test:
  - template or another doc covered (`is_logged` with `handoff/[\w-]+\.md`, `is_logged` always true, no `is_logged` filter on `paths`): `test_a_late_stamp_outside_the_logged_files_is_not_checked` (template and `docs/notes.md`, a late 11:01 line passes).
  - `int(parts[1])` (the line number in the writing commit, not at the head): `test_the_message_names_the_line_at_the_head`.
  - no `sha not in branch` filter (a line a merge commit wrote is checked): `test_a_line_a_merge_commit_wrote_is_not_checked` (ruling 1).
  - no `is_file()` skip (blame of a deleted lane file crashes): `test_a_deleted_lane_file_is_not_blamed`.
  - the commit time converted to the machine's zone (`.astimezone()`, or `%ct` with `fromtimestamp`): every test commit was `+01:00`, so a CET machine passed it; `test_the_commit_offset_counts_not_the_machine_zone` (a `+00:00` commit, 10:00 passes, 10:01 fails).
  - `RESTART_FILES` without "later than": `test_check_agents_catches_restart_files_without_later_than` (`test_late_stamps_wiring.py`).
- Survivors:
  - E: `if not boundary` always true (the `sha not in branch` filter drops boundary lines too); blame of `HEAD` instead of `base..HEAD` (same filter); `LOG_ENTRY` without `^` (`.match` anchors); no `second=0, microsecond=0` (a written time has no seconds, so `written > when` holds the same for `when` and its minute).
  - NE: `re.search` for `re.fullmatch` in `is_logged` (differs only for paths like `x/handoff/lane-a.md` or `handoff/lane-a.md.bak`, none in the repo); `docs_report_ci` without `cd "$ROOT"` (each step runs in a subshell of the gate, which runs from the worktree root).

## Done

- `MKC-334` (`#334`): PR #349 merged 03.12.2026 01:18 as `23c5079` after the review agent's round 2 PASS. The tests and mutation pass are in this file's git history at `23c5079`.

## Next steps

1. Coordinator: the docs-drift pass and the review of PR #366 once `gh pr checks` is green (the mutation pass is done).

## Recent log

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
