# Lane G: pr_docs_report.py hardening

**Last updated:** 03.12.2026, 00:58

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md` (decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-334` (`scripts/pr_docs_report.py` never passes a check it could not run)
- **Branch and worktree:** `mkc-334-report-hardening` in `mkc-lanes/mkc-334`, cut from `main` `0ebb9e3`
- **Owns:** `scripts/pr_docs_report.py`, `scripts/pre_pr.sh`, `scripts/commit_msg_hook.py`, `.pre-commit-config.yaml`, their tests, and the AGENTS.md lines the ticket names (ticket-flow step 4, the hook install line)
- **Decision numbers:** 131

## In progress

- `MKC-334` (`#334`): the test agent's tests are committed (`270c916`, `73aba8f`, `0aef77e`). PR #349 open (review round 1 FAIL fixed at `3d0adb8`, back to `Testing`), built by the development agent; mutation pass done (`154491c`, `f8acd0f`). Sub-issues (each assigned to `qamran`, on the board, `Testing`): MKC-334.1 `--pr` read (#338), MKC-334.2 whole-word key and PR number (#339), MKC-334.3 stale "Last updated" (#340), MKC-334.4 docs and decision 131 (#341).
- The coordinator's rulings (02.12.2026), recorded in decision 131: (1) the "Last updated" check runs on docs-only branches too; (2) `MKC-30.1` names `MKC-30`, `MKC-309` does not; (3) item 6: document the shell hook and warn against the reinstall, no hook is reinstalled anywhere; (4) item 4: the exemption stays all-or-nothing, a re-chain commit touches only the migration files and `uv.lock`; (5) `PR #7` is not satisfied by `PR #70`.

### Tests (test agent, 02.12.2026)

- `backend/tests/test_pr_docs_report.py` (`270c916`), red:
  - `test_pr_fails_when_gh_cannot_read_the_body` (`gh` exits 1; `gh` prints no JSON) and `test_pr_fails_when_gh_is_not_installed` (`0aef77e`: `git` stays on the PATH where it shares a directory with `gh`, as in `/usr/bin` on CI): with `--pr 7`, exit 1, no "no --pr" message, no traceback (criterion 1, scope 1).
  - `test_the_ticket_key_is_a_whole_word` (branch `mkc-30-thing`; the lane file or the status doc names only `MKC-309`): exit 1 naming that file (criterion 3, scope 3). Green control: `test_the_ticket_key_as_a_word_still_passes`.
  - `test_a_stale_last_updated_line_fails` (lane file, status doc, `HANDOFF.md`): the file changed on 03.12. 11:00:30 +01:00, its line still says `02.12.2026, 10:00`; exit 1 naming the file and "Last updated" (criterion 4, scope 5). Green control: `test_a_current_last_updated_line_passes` (the same minute, or one before the commit). Checked on a branch that changes code.
- `backend/tests/test_pre_pr.py` (`73aba8f`): `test_gate_passes_pr_body_to_the_report_as_body` (a path with spaces) and `test_gate_without_pr_body_passes_no_body` (criterion 2, scope 2). Green on arrival, as the pass-through exists; removing `${PR_BODY:+--body "$PR_BODY"}` from `pre_pr.sh` by hand gave `1 failed, 1 passed, 16 deselected` (reverted).
- `backend/tests/test_agents_hook_and_pr_step.py` (`73aba8f`), 8 red, 1 green (`test_check_agents_passes_on_the_repo`, a control):
  - scope 6: no sentence in AGENTS.md, `scripts/commit_msg_hook.py` or `.pre-commit-config.yaml` says `pre-commit install --hook-type commit-msg` without a warning ("never", "do not", "don't"); AGENTS.md has a warning sentence on `pre-commit install` and names the shell hook (`commit-msg.legacy` or `/bin/sh`); `check_agents.py` fails on AGENTS.md with the old hook line.
  - scope 7: ticket-flow step 4 names `PR #<n>`, the restart file and `pre_pr.sh`; `check_agents.py` fails when `PR #<n>` is gone.
- Counts at `0aef77e`, `uv run pytest tests/test_agents_hook_and_pr_step.py tests/test_pr_docs_report.py tests/test_pre_pr.py -q`: `17 failed, 47 passed in 48.07s`. Each red test fails on its assertion (exit 0 where 1 is wanted, a traceback, a missing line in AGENTS.md), none on an import or a typo.
- Scope 4 (the `uv.lock`/migrations exemption) has no test: decision 131 keeps it all-or-nothing (ruling 4).

### Mutation pass (test agent, 03.12.2026)

By hand, one mutant at a time on the development agent's code, each reverted with `git checkout -- <file>`; none committed. Counts copied from the runner's output.

- First run (47 mutants, then 2 more for `--body` over `--pr` and the docs-only path): `tried 47`, 22 killed, 25 survived; `tried 2, killed 2, survived 0`.
- Gap tests added (`154491c` in `tests/test_pr_docs_report.py`, `f8acd0f` in `tests/test_agents_hook_and_pr_step.py`), green on the unmutated code (`64 passed in 39.05s` on the two files); the survivors rerun against them: `tried 25, killed 17, survived 8`.
- Total: 49 tried, 41 killed, 8 survived.
- Killed by the new tests (all gaps): the backlog warning's whole-word key; `gh` JSON without a body (`{"number": 7}`, `"body": null`, `[]`); the stamp tolerance (60, 11 and 9 minutes, `<=`, UTC instead of wall-clock time: 10:49 fails, 10:50 passes at 11:00:00 +01:00); a deleted stamped Markdown file; `check_agents.py`'s unwarned install line, missing warning, missing shell hook, each step-4 word removed from step 4 only (also kills "step 4 = whole file" and "step 4 runs to the section end"), and a "never" in another sentence of the line.
- Survivors:
  - `names` without its lookbehind, or with `(?<!\w)` only (NE: no real text glues a letter or `-` in front of `MKC-<n>` or `PR #<n>`).
  - `names` without `re.escape` (E: `MKC-<n>` and `PR #<n>` hold no regex characters).
  - `gh` timeout not caught (NE: a test would wait 60 s).
  - the `gh` failure message without its stderr line (NE: wording).
  - author date instead of committer date (NE: equal for a fresh commit; the spec picks neither).
  - the stamp read from non-Markdown files too, and the stamp pattern without `^` (NE: no code file has a `**Last updated:**` line; the line always starts the row).
- `scripts/pre_pr.sh` was not changed by the development agent; the `PR_BODY` pass-through mutant is killed by `test_gate_passes_pr_body_to_the_report_as_body`.

## Next steps

1. Coordinator: the docs-drift pass on the review round 1 fixes; `handoff/TEMPLATE.md`'s stamp is pinned by a test (see the log).
2. Review agent (round 2) once `gh pr checks 349` is green and the coordinator's docs-drift pass finds nothing.

## Recent log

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
