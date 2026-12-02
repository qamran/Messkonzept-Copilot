# Lane G: pr_docs_report.py hardening

**Last updated:** 02.12.2026, 23:01

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md` (decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-334` (`scripts/pr_docs_report.py` never passes a check it could not run)
- **Branch and worktree:** `mkc-334-report-hardening` in `mkc-lanes/mkc-334`, cut from `main` `0ebb9e3`
- **Owns:** `scripts/pr_docs_report.py`, `scripts/pre_pr.sh`, `scripts/commit_msg_hook.py`, `.pre-commit-config.yaml`, their tests, and the AGENTS.md lines the ticket names (ticket-flow step 4, the hook install line)
- **Decision numbers:** 131

## In progress

- `MKC-334` (`#334`): the test agent's tests are committed (`270c916`, `73aba8f`, `0aef77e`). No sub-issues yet; the development agent builds next.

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
- Scope 4 (the `uv.lock`/migrations exemption) has no test: it waits for decision 131.

## Next steps

1. Development agent: sub-issues, decision 131 (scope 4), then make the tests green.

## Recent log

- **02.12.2026 23:01** Test agent: `0aef77e` keeps `git` on the PATH in the no-`gh` test; `17 failed, 47 passed in 48.07s`.
- **02.12.2026 22:57** Test agent: tests committed in `270c916` and `73aba8f`; `17 failed, 47 passed in 52.41s` on the three test files.
