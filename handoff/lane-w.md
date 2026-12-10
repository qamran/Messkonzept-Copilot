# Lane W: selector precision

**Last updated:** 11.12.2026, 00:54

- **Tickets, in order:** `MKC-656`
- **Branch and worktree:** `mkc-656-selector-precision`
- **Owns:** `scripts/select_tests.py` and its tests
- **Decision numbers:** 310 (311 and 312 not used)
- **Status doc:** never edited by a lane (decision 142)

## In progress

- `MKC-656` (`#656`): PR #660 open, ticket in `Testing`; review FAIL at `dd47e634` (finding 1.1: the `eval/e8/` sets lost `tests/eval/test_e8_cli.py`; minor 4.1 to 4.3); fixed in this round (decision 310 (4), the docs), pushed, the PR body updated; the review re-check next.

## Next steps

1. Coordinator: the review agent re-checks the fix round (no full-suite gate: the selector is a shared file, decision 303).

## Recent log

- **11.12.2026 00:54** Development agent: docs-fresh pass on every doc line the branch touched; the selector tests, `tests/eval/test_e8_cli.py`, ruff, mypy, the 18 check scripts, markdownlint and `pr_docs_report.py --base origin/main` pass (202 passed); no `pre_pr.sh` (it would run the full suite).
- **11.12.2026 00:51** Development agent: decision 310 (4) and its measured list (main's selector against this one for every tracked file under `backend/data`, `backend/prompts`, `eval/`, and `models.yaml`; the dropped modules pass on broken files), decision 303 (3) amended by 310 (finding 4.2), runbook line with `PurePath` and the pair users (finding 4.1), backlog line, this file current (finding 4.3).
- **11.12.2026 00:51** Development agent: `pair_users` (a module that imports a pair module directly and holds the stem) names the file; the three `eval/e8/` sets select `tests/eval/test_e8_cli.py` again; `PurePath` in both docstrings (finding 4.1). The new red tests and `test_select_tests_656.py`: 11 passed.
- **11.12.2026 00:39** Development agent: red test `tests/test_select_tests_656_loader_users.py` for review finding 1.1 (a module that imports a pair module and holds the stem names the file); 4 fail on the head's selector, 1 passes.
- **10.12.2026 23:19** Development agent: `check_handoff.py` wants a comma in the "Last updated" line (fixed); a backlog line for MKC-656. The gate would run the full suite (the selector is a shared file), so it is not run (decision 303): the 12 modules that name the selector pass.
- **10.12.2026 23:16** Development agent: runbook line and decision 310 (the path-part rule and the stem-equals-folder guard, with the measured counts).
- **10.12.2026 23:16** Development agent: `naming_apart` needs the folder as a path part and skips a stem equal to its folder; the docstring states the rule. `models.yaml` 376 to 325, `eval/e4/items.yaml` 129 to 27.
- **10.12.2026 23:16** Development agent: `models.yaml` bound 100 to 350 (the sound set is 325) and `test_cli.py` swapped for `test_cli_release_error_508.py` (`test_cli.py` names `items.yaml`); still 5 red on the old selector.
- **10.12.2026 22:56** Test agent: red tests for MKC-656 written; 5 fail for the right reasons.
