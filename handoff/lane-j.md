# Lane J: E6 judge v2 (MKC-661: printed column and the fit rubric)

**Last updated:** 10.12.2026, 23:53

Only this lane's agents write this file; the coordinator keeps `internal/HANDOFF.md` (decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-661` (#661, E6 judge v2: printed column and the fit rubric)
- **Branch and worktree:** `mkc-661-e6-judge-v2` in `mkc-lanes/lane-j`, cut from `main` `3777bf7`
- **Owns:** what the lane touched: `backend/src/mkc/eval/e6_judge.py`, `backend/prompts/e6_judge.v2.md`, the E6 judge tests in `backend/tests/eval/`, the `e6-calibration` output line in `backend/src/mkc/cli.py` (the development agent's addition: the line names the printed rule), the E6 judge lines of the runbook, the MKC-661 backlog line, this file
- **Decision numbers:** 321–323 (the coordinator's brief); 321 used (the judge v2 contract, amends 295 (2) and 305 (3)–(4)); 322 and 323 not used
- **Status doc:** never edited by a lane (decision 142); the lane's state and its facts for the coordinator's status-doc section go in this file

## In progress

- `MKC-661` (`#661`): built; the red tests are green. `printed` set in `_report` (`_with_printed`, only for a key with gold); `agreement` adds `printed_agreed`, `printed_share`; `build_messages` adds `structures` (`_structures`, Codeliste order); `e6_judge.v2.md`, `PROMPT_VERSION` bumped; the `e6-calibration` line names the printed rule. Changed test: `test_e6_judge_sources.py::test_the_labels_are_scored_without_a_model_call` (its exact `calibration` dict gains the two pinned keys; checks the new CLI line). Added: `test_a_report_without_printed_gives_no_printed_agreement` (a v1 report gives `printed_agreed`/`printed_share` None, not 0).

### Red tests (MKC-661)

- `backend/tests/eval/test_e6_judge_printed_661.py` (part A): `printed` per LBS code on the rebuild of the committed `eval/reports/10122026174514-e6-judge.json` (132 LBS items, 42 printed); the verdicts unchanged; the calibration on `eval/e6/calibration/10122026174514-form.yaml` gives the judge 5 of 12 and the printed rule 12 of 12; the rule's mapping; a fresh `run_judge` pass marks `printed`.
- `backend/tests/eval/test_e6_judge_v2_661.py` (part B): the `structures` tag in `build_messages` for `infer_lbs`, no gold and no model names; `e6_judge.v2` and its fit rubric. `test_an_extraction_request_has_no_structures` is a guard and is green now.
- Changed to name v2: `test_e6_judge_pass.py` (`prompt_versions`) and `test_e6_judge_role.py` (the catalogue's version).

### Pinned interfaces

- **`printed`:** each item of `concepts[].grades[<model>]` of a judged `infer_lbs` concept has `printed: bool` = the code is in `e1.stated_codes(gold[key])`. Set in `_report`, so `run_judge` and `merge_judges` (the `e6-rescore --judge-report` rebuild) both give it. The judge's fields are unchanged; extraction items get none; the judge never sees it.
- **`agreement(form, judge_report)`:** same signature; keeps `status`, `labelled`, `agreed`, `share` (the judge) and adds `printed_agreed`, `printed_share` (the user's rule from the items' `printed`: printed -> `follows`, else `unsupported`; a `weak` label never matches the rule).
- **`build_messages(role, systems, outputs, context, prompt)`:** same signature. For `infer_lbs` a `structures` tag: a JSON list, one entry per code any system names, each `{code, bezeichnung, objects}` with the objects' `infer.OBJECT_KEYS`, from `load_lbs()` (as `infer.user_text` shows them). None for extraction.
- **Prompt:** `PROMPT_VERSION == "e6_judge.v2"`, file `backend/prompts/e6_judge.v2.md`, v1 kept. The System part names `structures` (no angle brackets), holds "Grade whether the code fits the facts." and "A reason that itself says the facts lack what the structure needs is `unsupported`", and drops the v1 line "the reason follows from the facts and the BDEW rules".
- **Gold in the test:** the dev gold is not committed; `STATED` in the part A test holds the six dev keys' stated codes, and the rebuild must reproduce the committed report's `infer_lbs` disagreements.
- **Not pinned:** `printed` for a key with no gold payload (built: no flag; `agreement` counts such an item as not matching the rule, and gives None when no item carries `printed`).
- **Commit size:** the red commit `bea22bf9` has 348 changed lines (over 200); the PR body discloses it.

## Next steps

1. The PR goes to review (Fable) once its checks are green; `#661` is in `Testing`.
2. After the merge and deploy: one judge pass in production (Claude API, capped) re-grades the E6 LBS reasons, and the calibration is recomputed (the coordinator; the last success criterion).

## Recent log

- **10.12.2026 23:53** Development agent: docs-fresh pass over the lane file, decision 321, the runbook and backlog lines; no `pre_pr.sh` gate (decision 303, 544 modules selected), so `pr_docs_report.py --body` reports no gate summary for the head (said in the PR body). Push, PR, `#661` to `Testing` next.
- **10.12.2026 23:52** Development agent: a report with no `printed` (v1) gives `printed_agreed` and `printed_share` None and the `e6-calibration` line says to rebuild (red test first); runbook names it. Targeted set rerun: `1326 passed, 9 skipped in 166.81s (0:02:46)`; the four red-test files: see the PR body.
- **10.12.2026 23:45** Development agent: backlog line for MKC-661. Targeted gate (decision 303; the selector picks 544 modules): from `backend/`, `uv run pytest tests/eval tests/extraction/test_mkc572_lbs_gaps.py tests/models/test_config.py tests/models_admin tests/rag/test_corpus_57_docs.py tests/safeguards tests/test_cli*.py -q`: `1325 passed, 9 skipped in 211.93s (0:03:31)`; every `scripts/check_*.py` exit 0; markdownlint `0 error(s)`; `commit_report.py`: `bea22bf 350 lines` over 200 (disclosed in the PR).
- **10.12.2026 23:41** Development agent: decision 321 in design section 18 (amends 295 (2), 305 (3)–(4); both rows name it); the runbook's E6 judge lines name `structures`, `printed`, `printed_agreed`, `printed_share`. No ADR names the judge's prompt contract (ADR-001 names only the role), so none changes.
- **10.12.2026 23:41** Development agent: the red tests made green (`printed`, `printed_agreed`, `structures`, `e6_judge.v2`). From `backend/`: `uv run pytest tests/eval -q -k "e6_judge or e6_calibration"`: `38 passed, 3 skipped, 961 deselected`; ruff clean; mypy `Success: no issues found in 152 source files`. `select_tests.py --base origin/main` selects 544 modules (`cli.py` changed), so no full gate (decision 303).
- **10.12.2026 23:32** Test agent: follow-up, the judge-pass test also checks the outputs hold only `code`, `condition`, `rationale`. Rerun of the four test files: `12 failed, 12 passed`; bare `uv run mypy`: `Success: no issues found in 152 source files`; `select_tests.py` selects both new tests for the committed reports, the form and the prompt.
- **10.12.2026 23:29** Test agent: red tests committed. Run from `backend/`: `12 failed, 16 passed` over the two new files, the two touched E6 judge tests and `test_e6_calibration.py` (untouched); each fails for the missing `printed`, `printed_agreed`, `structures` or v2.
