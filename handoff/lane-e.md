# Lane E: pre-eval for the final evals (MKC-365.2)

**Last updated:** 11.12.2026, 11:18

Only this lane's agents write this file; the coordinator keeps `internal/HANDOFF.md` (outside git). Times are local time (CET) from git and GitHub, never estimated. The lane's earlier tickets (MKC-40, MKC-333, MKC-365.1) are merged; their history is in git.

- **Tickets, in order:** `MKC-365.2` (#672, sub-issue of `MKC-365`, #365)
- **Branch and worktree:** `mkc-365-e3-facts`, cut from `main` `b4337bb6`
- **Owns:** for this ticket only, the `--facts-from-text` option of `mkc eval e3` in `backend/src/mkc/cli.py` (lane B's code; lane B is closed, the coordinator gave this one option to lane E); the `evalJob.env` guard in `deploy/helm/mkc/` and its rules in `scripts/check_helm.py`; new tests `backend/tests/eval/test_e3_facts_from_text_365.py` and `backend/tests/test_check_helm_eval_env_case_365.py`
- **Decision numbers:** 326
- **Status doc:** never edited by a lane (decision 142)

## In progress

- `MKC-365.2` (#672): one agent writes the tests and the code (a small ticket), tests first. Red tests committed.

## Next steps

1. The option, the guard, the docs; then the PR and `Testing`.

## Recent log

- **11.12.2026 11:18** The option (`cli.py` 30 lines in, 3 out; `e3.py` docstring): the E3 tests 9 passed (with `test_e3_cli.py`); `mypy` "Success: no issues found in 152 source files".
- **11.12.2026 11:15** Red tests: the E3 option 4 failed, 5 passed (with `test_e3_cli.py`; the 4 fail on "No such option: --facts-from-text"); the guard 10 failed, 13 skipped (no Helm on PATH here).
