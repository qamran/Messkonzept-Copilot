# Lane G: pr_docs_report.py hardening and written times

**Last updated:** 03.12.2026, 01:28

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md` (decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-334` (done) → `MKC-305` (written times are never later than their commits)
- **Branch and worktree:** `mkc-305-late-stamps` in `mkc-lanes/mkc-334`, cut from `main` `23c5079` (MKC-334 merged)
- **Owns:** `scripts/pr_docs_report.py` (MKC-334's stamp code, extended so one place checks both sides of a stamp), `scripts/pre_pr.sh`, `scripts/check_pre_pr.py` and CI's `docs` job where the check must run, `backend/tests/test_check_handoff.py`, `handoff/TEMPLATE.md`, their tests, and the AGENTS.md "Restart files" line that names the check
- **Decision numbers:** 132

## In progress

- `MKC-305` (`#305`): the test agent writes the red tests. The check covers `**Last updated:**` lines and new `- **dd.MM.yyyy HH:MM**` log entries in `HANDOFF.md`, `handoff/lane-*.md` and the status doc; each must be no later than the committer time of the commit that wrote it (local time, minute precision); merge commits are skipped.

## Done

- `MKC-334` (`#334`): PR #349 merged 03.12.2026 01:18 as `23c5079` (review round 2 PASS). Details in the log below.

## Next steps

1. Test agent: red tests for every MKC-305 criterion, then the development agent.

## Recent log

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
