# Lane E: pre-eval for the final evals (MKC-365.2)

**Last updated:** 11.12.2026, 11:53

Only this lane's agents write this file; the coordinator keeps `internal/HANDOFF.md` (outside git). Times are local time (CET) from git and GitHub, never estimated. The lane's earlier tickets (MKC-40, MKC-333, MKC-365.1) are merged; their history is in git.

- **Tickets, in order:** `MKC-365.2` (#672, sub-issue of `MKC-365`, #365)
- **Branch and worktree:** `mkc-365-e3-facts`, cut from `main` `b4337bb6`
- **Owns:** for this ticket only (lanes A and B are closed; the coordinator gave these files to lane E for PR #673, 11.12.2026): the operator stamp in `backend/src/mkc/harness/drafts.py`, `baseline.py`, `runner.py`, `backend/src/mkc/extraction/operations.py` (`_validate`) and `backend/src/mkc/eval/runner.py` (`_saved_draft`), lane A's; `backend/src/mkc/advisor/derive.py`, `match.py`, `explain.py`, `backend/src/mkc/eval/e3.py` and the recommendation card (`frontend/src/components/advisor/RecommendationCard.tsx`, `frontend/src/lib/advisor.ts`), lane B's; the `--facts-from-text` option of `mkc eval e3` in `backend/src/mkc/cli.py` (lane B's code; lane B is closed, the coordinator gave this one option to lane E); the `evalJob.env` guard in `deploy/helm/mkc/` and its rules in `scripts/check_helm.py`; new tests `backend/tests/eval/test_e3_facts_from_text_365.py` and `backend/tests/test_check_helm_eval_env_case_365.py`
- **Decision numbers:** 326 to 329
- **Status doc:** never edited by a lane (decision 142)

## In progress

- `MKC-365.2` (#672, PR #673 open): built; one agent wrote the tests and the code, tests first.
- Built: `mkc eval e3 --facts-from-text` (decision 326 (1)); the `evalJob.env` guard reads names without case and refuses `MKC_BACKUP_UPLOAD_URL` (decision 326 (2)); runbook E3 section, "What the Job gets" and step 5; row 325's `HOME` reason; the backlog lines.
- Added on 11.12.2026 (the ruling on the three product findings; the user wants few PRs): the harness writes a draft's `operator` (decision 327); a singular title over two or more generation meters is several plants (decision 328, amends 122 (2)); every printed code with its condition, and E3's LBS check takes any shown code (decision 329, the user's go). Rows 111, 122, 147 and 319 name their amendments; ADR 001, the runbook's E3 section and the backlog line say so.
- For the coordinator's status-doc section: decisions 326 to 329; no migration, no dependency, no live call, EUR 0. A scenario without `text` already exits 2 (the set check), so no second check was added. Not built (outside the issue): ruling B3's "the E3 report's notes name the bands used"; the runbook says the decision client reads `MKC_DECISION_BANDS_FILE`.

## Next steps

1. Push to PR #673 and update its body; the coordinator starts the review.
2. For the coordinator after the merge and deploy: `mkc advisor rules sync` (decision 328 changes record 5's derived row); the data fix of finding 1 (revise 5.1, 5.2, 6.1 and 11.1 on the user's go, then the sync) is outside this PR.

## Recent log

- **11.12.2026 11:53** Docs: decisions 327 to 329 in design section 18; rows 111, 122, 147 and 319 name their amendments; row 326 says the option changes no harness file (the fixes in this PR do); ADR 001 (decision 327); the runbook's E3 section (the LBS check on a two-code record); the backlog line of MKC-365.2.
- **11.12.2026 11:53** Finding 3 built: `RankedConcept.lbs` (`LbsOption`), `LbsMark.condition`, the explanation for two or more codes, the card's "if <condition>"; `e3._lbs_right` needed only its text. `test_recommend_api.py` pinned the JSON mark without `condition`; it now has `"condition": None` (lane B's test, reason in the PR body). The 112 modules that use the advisor or E3: 1 failed (that test), 1137 passed; after the change the three files 16 passed. The card tests (vitest, `src/components/advisor/`): 18 files, 101 passed. `mypy`: "Success: no issues found in 152 source files".
- **11.12.2026 11:46** Red tests for finding 3 (decision 329, the user's go of 11.12.2026): `test_mkc365_every_code.py` fails to import `LbsOption` from `mkc.advisor.match`; `test_mkc365_lbs_any_code.py` 1 failed, 2 passed (the second printed code is not shown); `RecommendationCard.codes.test.tsx` 2 failed (no condition in the list).
- **11.12.2026 11:46** Finding 2 built: `derive._plants` reads a singular title over two or more `Erzeugung` meters (distinct labels) as several plants. The 18 modules that use `derive_rules` or the advisor fixtures: 213 passed. On the export of 11.12.2026 (`internal/gold-work/catalogue.json`, 26 rows) only `stromnetz-berlin-5` changes (`several_plants` false to true). The coordinator runs `mkc advisor rules sync` after the deploy (decision 123).
- **11.12.2026 11:45** Red tests for finding 2 (decision 328): the pinned `test_the_title_decides_not_the_meters_drawn` becomes `test_a_singular_title_over_two_generation_meters_is_several_plants` (its singular half flips), plus a one-meter singular, a repeated meter and a title naming neither; `test_a_split_singular_stays_one_plant` reads a one-meter record. `test_derive_separating.py` and `test_derive_titles.py`: 1 failed, 23 passed.
- **11.12.2026 11:45** Finding 1 built: `stamp_source(body, document_hash, operator)` and `item_operator` (the document row's operator, else the task's `operator_id`) in `save_draft`, the baseline's `save_draft` (`RunMemory.operators`, read in `load`), `validate_draft`, the queue edit and `runner._saved_draft`. The harness test's fixture now adds a new edition per document (the harness fixture keeps `source_document` rows; the red commit's fixture collided). The new tests 18 passed; the 92 modules that use the harness drafts, the queue, `validate_draft` or the E1 runner: 799 passed, 3 skipped.
- **11.12.2026 11:38** The ruling of 11.12.2026 (product findings 1 to 3) goes into this PR (the coordinator; the user wants few PRs). Red tests for finding 1, the operator stamp: 3 failed, 2 passed in the edit, validate and saved-draft files; the harness file fails to import `item_operator`.
- **11.12.2026 11:24** A test for a client that can't be built (exit 2 with `facts:`, no report; the api degrades instead), its clause in row 326 and the runbook; row 325 names decision 326. The option's tests 6 passed.
- **11.12.2026 11:20** Docs: runbook E3 option, "What the Job gets" and step 5 lists; decision 326 and row 325's `HOME` reason; the backlog lines for MKC-365.1 and MKC-365.2.

- **11.12.2026 11:19** The guard: `upper $k` and `MKC_BACKUP_UPLOAD_URL`; `check_helm.py` mirrors both. Helm tests: 44 passed, 30 skipped (no Helm on PATH). Rendered with Helm 3.16.4 in Docker (`alpine/helm`): the 7 names tried (`database_url`, `Home`, `mkc_langfuse_public_key`, `mkc_storage_bucket`, `mkc_other_api_key`, `MKC_BACKUP_UPLOAD_URL`, `mkc_backup_upload_url`) fail the render; on `main` `database_url` and `MKC_BACKUP_UPLOAD_URL` rendered (exit 0); the default Job renders the same as on `main` (`diff` empty); `check_helm.py --rendered-eval` exit 0. MKC-365.1's "Open" line was wrong: CI's `backend` job has Helm (job 149840656054: 24 passed, 0 skipped).
- **11.12.2026 11:18** The option (`cli.py` 30 lines in, 3 out; `e3.py` docstring): the E3 tests 9 passed (with `test_e3_cli.py`); `mypy` "Success: no issues found in 152 source files".
- **11.12.2026 11:15** Red tests: the E3 option 4 failed, 5 passed (with `test_e3_cli.py`; the 4 fail on "No such option: --facts-from-text"); the guard 10 failed, 13 skipped (no Helm on PATH here).
