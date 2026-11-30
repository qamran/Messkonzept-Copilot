# Lane A: Extraction

**Last updated:** 30.11.2026, 14:43

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md` (decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-21` → `MKC-22` → `MKC-23` → `MKC-25` → `MKC-26` → `MKC-28` → `MKC-29` → `MKC-30`
- **Branch and worktree:** `mkc-28-validate-lbs` (worktree `mkc-lanes/lane-a`, cut from `main` `2c5eed5`)
- **MKC-28 (wave 6):** decision numbers 93–95; live-call budget €1.00 (roles `infer_lbs`, and `extract_vision` if a live end-to-end item needs it; public PDFs only), spent so far: EUR 0.
- **Owns:** `mkc/extraction/`, the item tools in `mkc/harness/registry.py`, `backend/data/operators.yaml`; for MKC-28 (coordinator grants, wave 6): `backend/prompts/infer_lbs.v1.md`, one role line in `models.yaml` and the `Role` literal, `mkc/reference/lbs.py` (additions for matching compositions only), `mkc/harness/loop.py` only to reuse the cost path, one append block in `config.py` and `.env.example`, the runbook (append to the extraction settings), the status doc section `## Validation and LBS inference (MKC-28)`, decisions 93–95, the backlog's MKC-28 entry. No migration expected (`0016` only after asking the coordinator).
- **Decision numbers:** 93–95 (wave 6; 90–92 used by MKC-26, 85–87 by MKC-25, 82–84 by MKC-23, 76–78 by MKC-22, 62–64 by MKC-21)

## Done

- `MKC-21` (`#21`): merged with PR #197 (merge commit `2a841a2`). Its pinned interfaces, assumptions and mutation pass are in this file at `e40115b`.
- `MKC-22` (`#22`): merged with PR #215 (merge commit `6d3aee9`). Its pinned interfaces, assumptions and mutation pass (15 survivors) are in this file at `502c30a`.
- `MKC-23` (`#23`): merged with PR #225 (merge commit `6208e97`). Its as-built notes, assumptions and mutation pass (9 survivors) are in this file at `47e110a`.
- `MKC-25` (`#25`): merged with PR #235 (merge commit `6a55eff`); the user decided **go** (30.11.2026). Its red tests, assumptions and notes for the coordinator are in this file at `c6df974`; its mutation pass is below. Spent EUR 0.038337 of its EUR 1.00 (5 live calls).
- `MKC-26` (`#26`): merged with PR #244 (merge commit `7b1e888`). Its red tests, assumptions, open questions and mutation pass (87 tried, 71 killed, 16 survived: 5 equivalent, 11 near-equivalent) are in this file at `b452747`. Spent EUR 0.026506 of its EUR 1.00 (3 live calls).

### Mutation pass (MKC-25; test agent, 30.11.2026, head `58df98f`)

- Method: one hand-written mutant at a time on `mkc/extraction/vision_check.py`, `mkc/harness/drafts.py` (the `draft_locked` fix, `b7648e3`) and `scripts/check_go_no_go.py` (exact string replacement, CRLF-aware, checked as applied once and restored byte for byte; `__pycache__` removed, `PYTHONDONTWRITEBYTECODE=1`), then the relevant tests with `-x`, non-live, `test_the_repo_passes` deselected (it waits for the user's decision). No mutant was committed; no production code changed; no model calls.
- Unmodified base run of the relevant tests: `1 failed, 106 passed in 12.58s` (the 1 is `test_the_repo_passes`).
- First run: 59 mutants tried (33 vision check, 10 drafts, 16 check script), 29 killed, 30 survived, 0 not applied.
- New tests (`6dac20b` `test_vision_check_mutants.py`, 15 tests; `2e765f1` `test_draft_locked_mutants.py`, 1; `afce047` `test_check_go_no_go_mutants.py`, 4; all green on the real code) killed 22 of the 30 (re-run of the 30: 22 killed, 8 survived). With them: **59 tried, 51 killed, 8 survived**.
- Killed by the new tests: V1 (blank label accepted), V2 (empty meters accepted), V3 and V4 (`load_truth` shape), V11 (`None` normalised to `"none"`), V15 (`compare` raising on a bad read), V17 (plain fence), V18 (no `re.S`), V19 (a JSON list kept as the read), V20 (operator check), V24 (no untrusted-data system message), V27 (the CLI's check of the sheet before the PDF), V28 (fetch without the allow-list), V29 (cost not printed), V30 (table not printed), V31 (`--dpi` ignored), V32 (the read not carried), D8 (queue rows of other drafts), C6 (separator), C7 (cell count), C11 (two decisions), C13 (a later table counted).
- Survivors (8), file:line, the mutant, why (E equivalent, NE near-equivalent):
  1. V6 `extraction/vision_check.py:130` `not entry["meters"]` -> `entry["meters"] is None`. E: `ReadTopology.model_validate(entry)` (line 133, `min_length=1`) refuses empty meters with ValueError anyway.
  2. V8 `extraction/vision_check.py:133` no validation of the truth entry in `require_filled`. **Fixed** (30.11.2026, 10:04): `require_filled` validates each entry with the strict `TruthEntry`; `test_vision_check_rules.py::test_the_cli_refuses_a_malformed_entry_before_any_call` kills it. So 7 survivors remain, all accepted by the coordinator.
  3. D1 `harness/drafts.py:97` no `Item.id.in_(queued)`. E: the queue row's item is always an item of the key (`enqueue_approval` queues only the caller's own draft), so `same_key` already covers it.
  4. D6 `harness/drafts.py:88` no `FOR UPDATE` on the draft row. NE: a race between two savers or a save and a decision; needs two sessions at once (like D4 and D5 of MKC-23; PR #225 finding 2).
  5. D9 `harness/drafts.py:98` no `order_by(Item.id)`. E: changes only which decided item the refusal message names.
  6. C3 `scripts/check_go_no_go.py:87` no row count. E: 5 distinct sheet concepts, the set equality and the duplicate check together force 5 rows.
  7. C4 `scripts/check_go_no_go.py:95` no duplicate check. E: with 5 rows a duplicate leaves 4 distinct concepts, which the set equality refuses.
  8. C5 `scripts/check_go_no_go.py:76` no count of the sheet's concepts. E: a sheet without 5 distinct concepts fails the row count or the set equality; only the message differs.

## In progress

- `MKC-28` (`#28`, validation and LBS inference): `In progress`, assigned to `qamran`. The test agent's red tests: see below. Sub-issues MKC-28.1 to 28.5 (#250 to #254), linked to #28, on the board `In progress`, assigned to `qamran`.

### Coordinator answers (MKC-28, 30.11.2026)

- Assumptions 1 to 13: confirmed. Assumption 7 (a plain-text JSON reply): the development agent's choice; kept (no fake changed).
- Q1: granted: `mkc/harness/tools.py` and `loop.py` may change minimally so that a `ModelAuthError` raised inside a tool stops the run as `setup_error`, as for the loop's own call; also for `read_diagram`'s vision call. Every other tool exception stays `tool_failed`. Recorded in a decision.
- Q2: a label the legend knows but the region doesn't print (`Z3` on concept 3) is an error (`label_not_in_text`): the diagram labels are text in the PDF, so a missing one is a misread.
- Q3: only the LBS table row of the item's own concept number counts as printed for a stated code.
- Q4: two meters at the grid connection (two roots): a warning (a review flag); no root stays an error.
- Q5: `_png` accepts only renders of the item's own document (small, with a test). Provider-error backoff inside `read_diagram`: a later hardening item (below).
- Q6: the `test_config.py` edit is fine; the coordinator resolves any conflict with lane C's `decide` role at merge time.

### Later hardening (MKC-28, logged)

- A provider error (429, 5xx) inside `read_diagram` or the inference call comes back as `tool_failed` with no backoff; the loop's retry budget per tool covers it, but a backoff like the loop's own `call_model` would be kinder to the provider (Q5).

### Red tests (MKC-28; test agent, 30.11.2026)

All in `backend/tests/extraction/`; no model calls, no live tests. Shared helpers and every guessed name in `validation.py` (codes, finding codes, the synthetic document, the drafts, the inference reply).

- `test_validation_fixtures.py` (9 tests, green on purpose): guards that the fixtures say what the red tests assume: `9992000000013` fails the check digit and `9992000000042` is valid and in the Codeliste; the `LBS 9992 00000 013 3` bullet is read as `9992000000133`; a misprinted check digit is read as printed; the ruled table row is read; the region text holds `Z 1`, `Z 2`, `G`, `*2` and none of `Y4`, `SE`, `Summenz`; the umlaut of `Summenzähler` survives the PDF; the legend is read; the baseline draft is a `MesskonzeptDraft`.

- `test_validate_draft.py` (21 tests; 20 red, 1 guard) pins `validate_draft` through `default_registry(sessions=..., documents=DocumentOps(sessions, store, vision=client))`, args `{draft}`, result `data` `errors`, `warnings` (objects with `code`), `candidates`:
  - baseline: concept 3 drafted correctly (Z1 root, Z2 under it, G and WR on Z2, the printed `9992000000133` `stated`) has `errors == []`, `warnings == []` and makes no model call.
  - (a) `schema`: no meters, an approval field (`status`), page 0: `invalid_args`, or `ok` with a `schema` error.
  - (b) `label_not_in_text`: `test_diagram_label_missing_from_text_is_error` (meter `Y4`, printed nowhere, no legend label); concept 3's `Z2` in concept 12's region; component `SE` (in the legend, not on the page); not for `Z1` (printed `Z 1`) nor WR (footnote `*2)` names "Wechselrichter").
  - (c) `lbs_not_printed`: `test_stated_lbs_not_in_table_is_error` (the wave 4 shift `9992000000013` for the printed `9992 00000 013 3`); a valid Codeliste code printed nowhere (`9992000000042`, and no `lbs_invalid` for it); none for a code printed only in the LBS table (then `errors == []`). `lbs_invalid`: a printed misprint (`...0134`, and no `lbs_not_printed`); a printed valid-digit code outside the Codeliste (`9992000000050`).
  - (d) `test_topology_incompatible_with_lbs_is_warning`: one `Bezug` meter with `133` gives `topology_lbs_mismatch` in `warnings` naming the code, and `errors == []`.
  - (e) `dangling_upstream` (`Z9`), `dangling_attached_to` (`Z7`), `root_count` (an error for no root; for two roots only reported, error or warning).
  - ruling 5: `summenzaehler_missing` in `warnings` when the region prints "Summenzähler" and the draft has none; not when a meter has purpose `Summenzähler`.

- `test_infer_lbs.py` (15 tests, all red) pins the inference inside `validate_draft` on a document that prints no code (no bullet, no table), the model being the `DocumentOps(vision=...)` client:
  - a draft with no code gets exactly one model call, role `infer_lbs`, traced with the item's scope; a stated code gets none (in `test_validate_draft.py`).
  - candidates come from code: for concept 3's topology `9992000000133` is one, every candidate is one of the 15 structures, no duplicates, and `...026`, `...018` and an invented valid code named in the reply are none; one `Bezug` meter gives `...026` and not `...133`.
  - each candidate has `code`, `condition`, `rationale` (the rationale the reply gave for that code) and no provenance other than `inferred`.
  - `test_inferred_lbs_never_marked_stated`: the candidate code marked `stated` is `lbs_not_printed`; marked `inferred` it draws no error naming it. An `inferred` code outside the candidates is `inferred_not_candidate`; an `inferred` candidate passes with `errors == []`.
  - the prompt `backend/prompts/infer_lbs.v1.md` exists and a line of 40+ characters of it is sent; the report names `infer_lbs.v1`; `MKC_PROMPTS_DIR` is honoured; the system message says "untrusted"; a `</draft>` in the title can't close `<draft>`; `...133` is inside `<structures>`.
  - one corrective re-prompt: a non-JSON reply then a good one gives 2 calls and the rationales; two bad replies give exactly 2 calls (the outcome is open).

- `test_infer_lbs_run.py` (4 tests, all red; rulings 4 and 6) runs one item through `execute_run` (loop: `validate_draft` on a draft with no code, then `save_draft`): the inference cost joins step 1 (turn costs `[2 * STEP_COST, STEP_COST]`); its one trace is `("infer_lbs", TraceScope(run, item, 1))`; it counts against the run cost limit (EUR 0.0005: `stopped`, `cost_limit`, one turn); `ModelAuthError("HTTP 401")` from the inference model stops the run as `setup_error`.

- `test_mkc28_settings.py` (5 tests; 4 red, 1 guard) and one edited existing test: ruling 3, `infer_lbs` in `ROLES` and the packaged `models.yaml` routes it to `openrouter` `google/gemini-3.8-flash`; `tests/models/test_config.py::test_roles_match_the_ticket` now expects the six roles (edited by the test agent, red now); ruling 5, `diagram.check` flags neither `G1` nor `G2` (`label_not_in_legend`) with the synthetic legend, `Z2a`/`Z2b` still count (guard); ruling 6, the runbook names `MKC_RENDER_MAX_DPI`, `MKC_RENDER_MAX_PIXELS` and `MKC_PROMPTS_DIR`.

- Green now, guards: the 9 fixture guards, the tool-list guard in `test_validate_draft.py`, the `Z2a`/`Z2b` guard. Every other new test is red.

### Assumptions (MKC-28; for the coordinator)

1. Names: `validate_draft` is real when `default_registry` gets a `DocumentOps`; it reads the item's region (the task's `page` and `bbox`), the document's legend and LBS table by the item's document hash. Args stay `{draft}`. Its model client is `DocumentOps(vision=...)` (in a run, the run's client); `infer_lbs` is code inside it, never a tool. Internals (`ValidationReport`, `LbsCandidate`, module names) are the development agent's.
2. The result `data`: `errors` and `warnings` (objects with a `code`; other fields open, the tests look for the label or code in a finding's JSON) and `candidates` (`[]` when no inference ran). Finding codes: `schema`, `label_not_in_text`, `lbs_invalid`, `lbs_not_printed`, `topology_lbs_mismatch`, `dangling_upstream`, `dangling_attached_to`, `root_count`, `inferred_not_candidate`, `summenzaehler_missing` (all in `validation.py`).
3. Rule (a): a draft that is no `MesskonzeptDraft` may be `invalid_args` (the args model becomes `MesskonzeptDraft`, as for `save_draft`) or an `ok` report with a `schema` error; both pass.
4. Rule (b): the region's text lines with all whitespace removed (`Z 1` = `Z1`); a meter label must be printed in the item's region. A draft component has no label, so its kind stands for it: backed when the region prints a label the legend gives that kind (`G`) or a word for the kind (WR: "Wechselrichter" in footnote `*2)`). Pinned only the clear cases: `Y4` (neither printed nor a legend label), concept 3's `Z2` in concept 12's region, `SE` (a legend label not printed on the page).
5. Rule (c): "valid" is the check digit and a structure of `lbs_structures.yaml` (decision 76 (2)); "printed" is in the region's `LBS` bullets or in a row of the document's LBS table, spaces ignored. Each failure gives its own error; for the shifted `9992000000013` only `lbs_not_printed` is pinned.
6. Rule (e): a dangling `upstream` or `attached_to` and a topology without a root are errors; two roots are only pinned as reported (error or warning): Summenmessung structures (`...109`, `...117`, `...125`) have two or more meters at the grid connection.
7. The inference reply is plain text with one JSON object `{"candidates": [{code, condition, rationale}]}` (a fence may be allowed), read like `read_diagram`'s reply, so the fakes answer text; `chat_structured` would need the fakes changed. A candidate's rationale is the reply's rationale for that code; a code the reply names that code did not compute is dropped. Only the inference uses the model in `validate_draft`.
8. The prompt: `backend/prompts/infer_lbs.v1.md` (from `MKC_PROMPTS_DIR`), `infer_lbs.v1` somewhere in the report, the system message says "untrusted", the draft inside `<draft>...</draft>` and the structures inside `<structures>...</structures>` (tag names pinned; the tests count `</draft>` in the user text, so the prompt's own text must not spell it out).
9. Ruling 5's numeric suffix (`G1`, `G2` count as `G`) must keep `test_read_diagram.py`'s `Z9` flagged `label_not_in_legend` (the legend also has a meter `Z`): for example the suffix rule only for device labels.
10. Candidates: concept 3's topology (a `Zweirichtung` meter at the grid connection, an `Erzeugung` meter under it, G and WR on it) includes `...133` and excludes `...026` and `...018`; one `Bezug` meter includes `...026` and excludes `...133`. Other members (`...125`, `...167` ...) and the order are open.
11. Inference runs when the draft has no `stated` code, or when the document prints none (no bullet in the region, no table row). In `test_inferred_lbs_never_marked_stated` the document prints none, so inference runs although the draft marks a code `stated`.
12. Ruling 6: a `ModelAuthError` in the inference call must reach the loop as a setup error; today `ToolRegistry.execute` turns every tool exception into `tool_failed`, so this may need `tools.py` or `loop.py` beyond "reuse the cost path".
13. The Summenzähler warning: the word "Summenzähler" in the region text (case-folded); the draft "has one" when a meter's purpose is `Summenzähler`.

### Open questions (MKC-28)

1. Grant for assumption 12: may the development agent change `mkc/harness/tools.py` (or `loop.py` beyond the cost path) so that a model setup error inside a tool stops the run?
2. Rule (b): is a label that the legend knows but the region does not print (`Z3` on concept 3) an error? My reading of "missing from text" says yes; not pinned.
3. Rule (c): does an LBS table row count for any concept, or only for the item's own concept number? Not pinned (the test row names concept 3).
4. Rule (e): two meters at the grid connection: error or warning?
5. Not pinned (ruling 6, "take what's cheap"): backoff for a provider error inside `read_diagram`, `read_diagram` stopping the run on a refused key, `_png` accepting only renders of the item's document. The development agent takes them or logs them.
6. I changed one existing test outside lane A's folders: `tests/models/test_config.py::test_roles_match_the_ticket` (the role set gains `infer_lbs`, ruling 3). Lane C works in `mkc/models/client.py`; a text conflict there is unlikely but possible.

## Next steps

1. Coordinator: answer the open questions (MKC-28) and confirm or change the assumptions.
2. Development agent (MKC-28): sub-issues, then make the red tests green.

## Recent log

- **30.11.2026 14:43** Development agent (MKC-28.1): sub-issues MKC-28.1 to 28.5 created (#250 to #254, GitHub `createdAt` 13:41:02Z to 13:41:19Z), linked to #28, on the board `In progress`, assigned to `qamran`; the coordinator's answers recorded above. Ruling 3: `infer_lbs` in `Role` and one line in `models.yaml`; ruling 5: a device label also matches the legend without a numeric suffix (`G1`, `G2` count as `G`; a meter keeps the alphabetic rule, so `Z9` stays flagged); ruling 6: the runbook names `MKC_RENDER_MAX_PIXELS` and `MKC_PROMPTS_DIR`. `pytest tests/extraction/test_mkc28_settings.py tests/models tests/extraction/test_read_diagram.py tests/extraction/test_diagram_mutants.py`: `201 passed, 12 deselected in 34.09s` (red before: 4 of `test_mkc28_settings.py` and `test_roles_match_the_ticket`).

- **30.11.2026 14:33** Test agent (MKC-28): full suite at `15380cc` (`uv run pytest -q`): `44 failed, 1615 passed, 2 skipped, 22 deselected, 6 warnings in 285.27s (0:04:45)`; the 44 are exactly the new red tests (20 `test_validate_draft.py`, 15 `test_infer_lbs.py`, 4 `test_infer_lbs_run.py`, 4 `test_mkc28_settings.py`) and the edited `test_roles_match_the_ticket`. `ruff check .` "All checks passed!", `ruff format --check .` "319 files already formatted". Assumptions 1 to 13 and open questions 1 to 6 added. No model calls, no fetches (the public PDFs were not needed).

- **30.11.2026 14:27** Test agent (MKC-28): red tests `test_mkc28_settings.py` (5 tests) and the role set in `tests/models/test_config.py::test_roles_match_the_ticket`: `5 failed, 21 passed in 1.38s` over both files; red: `infer_lbs` not in `ROLES`, `KeyError: 'infer_lbs'` in the packaged models file, `G1` and `G2` flagged `label_not_in_legend`, the runbook lacks `MKC_RENDER_MAX_PIXELS`, the role set; green: the `Z2a`/`Z2b` guard.

- **30.11.2026 14:27** Test agent (MKC-28): red tests `test_infer_lbs_run.py` (4 tests, database, `execute_run`): `4 failed in 3.88s`; the run itself works (validate then save, the run ends `awaiting_approval`), but no inference call is made, so the turn costs are `[0.0003, 0.0003]`, no trace, no `cost_limit` and no `setup_error`.

- **30.11.2026 14:26** Test agent (MKC-28): red tests `test_infer_lbs.py` (15 tests): `15 failed in 8.05s`; 11 on `not_implemented`, 2 on the missing `backend/prompts/infer_lbs.v1.md`, 2 on no `infer_lbs` call (`[]`).

- **30.11.2026 14:25** Test agent (MKC-28): red tests `test_validate_draft.py` (21 tests): `20 failed, 1 passed in 9.96s`; every failure is `not_implemented` (`validate_draft` is still the placeholder); the green one is the guard on the tool list and args.

- **30.11.2026 14:24** Test agent (MKC-28): MKC-26 moved to "Done" (PR #244, merge commit `7b1e888`; its sections are in this file at `b452747`); head rewritten for MKC-28 (branch, grants, decisions 93–95, budget). Helpers `tests/extraction/validation.py` and the fixture guards `test_validation_fixtures.py`: `9 passed in 2.37s` (green on purpose). No model calls, no fetches.

- **30.11.2026 13:20** Test agent (MKC-26): mutation follow-up: `test_diagram_wiring_mutants.py` (4 tests, database), green; kills O13, R2, C3, C4. The three files: `19 passed in 2.08s`; the 22 mutants re-applied: 22 killed; full suite `1605 passed, 2 skipped, 22 deselected, 6 warnings in 178.59s (0:02:58)`; `ruff check .` "All checks passed!", `ruff format --check .` "313 files already formatted". No test red on the current code, so no bug found.

- **30.11.2026 13:20** Test agent (MKC-26): mutation follow-up: `test_diagram_mutants.py` (7 tests), green; kills D17, D18, D26, D27, D28, D36, D37, O14, F1.

- **30.11.2026 13:20** Test agent (MKC-26): mutation follow-up: `test_legend_mutants.py` (8 tests), green on the current code; kills L1, L5, L6, L9, L11, L12, L20, L22, L24 (each re-applied: `1 failed`).

- **30.11.2026 13:12** Test agent (MKC-26): mutation pass on `2f91ce4` (the run 12:44 to 13:10, times printed by `date`): 87 tried, 49 killed, 38 survived, 0 not applied; 5 equivalent, 13 near-equivalent, 20 real gaps (section "Mutation pass (MKC-26)"). Every mutant restored; `git status` clean before this commit. No production code, no model calls. This commit changes only this file.

- **30.11.2026 12:41** Development agent: `bash scripts/pre_pr.sh` at `e6e43d2`: exit 0, "pre-PR gate: all steps passed"; pytest `1586 passed, 2 skipped, 22 deselected, 6 warnings in 139.78s (0:02:19)`; `27 commits in origin/main..HEAD`; commits over 200 lines `fd02812` (484), `0f71616` (422), `25b204a` (224), `8d1ab2b` (321). PR #244 opened from `mkc-26-legend-diagrams` (createdAt 2026-11-30T11:41:08Z, 12:41:08 CET), head `e6e43d2`, assigned to `qamran`; #26 and #239 to #243 moved to `Testing`. This commit changes only this file.

- **30.11.2026 12:37** Development agent: new branch `mkc-26-legend-diagrams` (local branch renamed, plain push, no force). Reason: `1ed6dde`'s trailer typo (`qamra/`) failed the commit check; the reworded history needed a force push of `mkc-26-diagram-reading`, which the permission system refused; the user chose a new branch (through the coordinator). The old remote branch is left for the coordinator. Every `Refs:` line of the 26 commits in `origin/main..HEAD` reads `qamran/`.

- **30.11.2026 12:33** Development agent: `bash scripts/pre_pr.sh` at `495a37d` (local, not pushed): exit 0, "pre-PR gate: all steps passed"; pytest `1586 passed, 2 skipped, 22 deselected, 6 warnings in 137.38s (0:02:17)`; `25 commits in origin/main..HEAD`; commits over 200 lines `fd02812` (484), `0f71616` (422), `25b204a` (224), `8d1ab2b` (321); every `Refs:` line reads `qamran/`. This commit changes only this file.

- **30.11.2026 12:29** Development agent: blocked on the push. The reworded history (local head below) replaces `1ed6dde`, which is already on `origin/mkc-26-diagram-reading`; `git push --force-with-lease` was refused by the Claude Code permission system ("Destructive or Unwanted Actions"). Without it the commit check of `scripts/pre_pr.sh` fails on `1ed6dde`'s trailer, so no PR is open. The coordinator decides: allow the force push of this branch, or another way. The backup branch `backup-mkc-26-before-reword` (local only) keeps the old history.

- **30.11.2026 12:29** Development agent: the first `bash scripts/pre_pr.sh` at `3704cb3` failed only on the commit check: `1ed6dde bad trailer: 'Refs: qamra/Messkonzept-Copilot#240'` (my typo; every other step passed). Reworded: the branch reset to `dd15c8b`, `1ed6dde` cherry-picked with `qamran/` (now `35bbcde`), `3704cb3` cherry-picked (now `3d61dac`); the trees are identical (`git diff` against the backup branch: empty); not pushed yet: `1ed6dde` is on `origin`, and the push with `--force-with-lease` was refused by the permission system (see the entry above). Earlier commit ids in this file are unchanged. The recorded replies of the live check (replies only, no `base64`) show each inverter read with `label` null and `marker` `*2`, so the matched footnote and the count on p. 21 rest on them; the status doc says so, and decision 91 and the status doc state the limit (the count covers only symbols the model tags with a marker). My `test_diagram_checks.py` (3 tests, the gate on `count_mismatch`): written after the code, `3 passed in 0.41s`; with the gate removed `2 failed, 1 passed in 0.66s`. `draft.py`'s docstring no longer says its schema is the vision prompt's. Clean-up: the scratch copies of both PDFs deleted (12:28); the live check's rows in the local `mkc` database (run 1, items 1 to 3, the cached legend, the source document and the Berlin operator row) deleted. The test agent's files: `git diff c6df974 --stat` over the eight files and `drafts.py`: empty.

- **30.11.2026 12:24** Development agent (MKC-26.5): docs: decisions 90 (the legend), 91 (`read_diagram`) and 92 (`Summenzähler`, the prompts in the image, the pixel cap) in design section 18, none unused; status doc section `## Diagram reading (MKC-26)` (labels without a code of ours: Berlin `vZ`; SachsenNetze `Z`, `GW`, `EMS`; the live check and its findings); the backlog's MKC-26 criteria ticked and its "As built" note. markdownlint (`markdownlint-cli2@0.18.1`) on the five changed Markdown files: "Summary: 0 error(s)"; every `scripts/check_*.py` exits 0.

- **30.11.2026 12:22** Development agent (MKC-26.5): live check under the coordinator's EUR 1.00 (12:21:27 to 12:22:03): a scratch script outside the repo ran `render_region` (200 dpi) and `read_diagram` through the real registry on Berlin concepts 3 (p. 14), 6 (p. 24) and 5 (p. 21), local database, Berlin fetched from its allow-listed URL (sha256 `4e12c90f…29a18`), `MKC_MODEL_MODE=record` with the replay dir in the session scratchpad (replies only), the key passed without quotes. Printed per call: `call: extract_vision vision record openrouter:google/gemini-3.8-flash 5827 ms EUR 0.006757 scope=TraceScope(run_id=1, item_id=1, step=1)`, `... 7939 ms EUR 0.010801 ... item_id=2 ...`, `... 9740 ms EUR 0.008948 ... item_id=3 ...`; total from a script over that output: `3 calls, total EUR 0.026506`. Results: all three `valid`, `legend_page` 3, no re-prompt; concept 3: Z1, Z2 (upstream Z1), WR and G on Z2, no findings; concept 6: Z1, Z2, four `Z`, WR and G on Z2, no findings, Z1 read as Zweirichtung (the legend's code), not `Summenzähler`; concept 5: Z1, Z2a, Z2b, a WR and a G on each, `label_not_in_legend` for `G1` and `G2` (printed so on p. 21; the legend's suffix rule is alphabetic). No count mismatch on p. 21's two `*2`.

- **30.11.2026 12:20** Development agent (MKC-26.2, 26.3): `mkc.extraction.diagram` (prompt loader, reply schema `ReadTopology`, `user_text` with the legend, footnotes and examples as escaped JSON inside `<legend>`, `<page_text>`, `<examples>`; `read_image` with one corrective re-prompt; `check`; `result`; `select_examples`, cap 3, oldest draft first) (`8d1ab2b`, 12:18); `DocumentOps(vision=...)`, `read_diagram` real in the registry, the legend cached in `tool_cache` (`extract_legend`, code version `legend.v1`) (`2baf57c`); `loop.charge` puts a tool's own model cost into its step's turn, and `execute_run` gives `DocumentOps` the run's client (`dd15c8b`). My red tests `test_diagram_cost.py` (4) were `4 failed in 1.71s` before (`1a5fbd1`). Now `pytest tests/extraction tests/harness tests/worker`: `768 passed, 2 skipped, 7 deselected, 2 warnings in 79.92s (0:01:19)`; full suite (`uv run pytest -q`): `1583 passed, 2 skipped, 22 deselected, 6 warnings in 141.66s (0:02:21)`. No test agent test changed. Checked without a model on the real Berlin PDF (scratch copy): the marker counts per region and which footnote names which kind (`*1` names G, `*2` WR on most pages, B on pp. 18 and 22, `*3` B); `count_mismatch` only counts a marker whose footnote names a kind the model read with it and that the page text shows.

- **30.11.2026 12:12** Development agent (MKC-26.1): `mkc.extraction.legend` (`LegendEntry`, `Legend`, `extract_legend`), code only: the heading (`Bezeichnungen` or `Legende ...`), labels as short words with a gap of at least 5 pt to their neighbours, the wording to the right up to the next label, else just under the label, subscripts left out, ended by the next heading; `Messeinrichtung`, `Messstelle` or `Zähler` in the wording is a meter; codes from keywords, else None. Red first: `test_legend.py` and my `test_legend_layouts.py` (the SachsenNetze layout, 3 tests; 2 live): `25 failed, 2 deselected`; now `25 passed, 2 deselected in 1.07s`. Live, no model call (12:11, both PDFs fetched from their allow-listed URLs): `uv run pytest -m live tests/extraction/test_legend_layouts.py`: `2 passed, 3 deselected in 1.82s` (Berlin p. 3: Z1, Z2, Z3, vZ, Zsv, Z, S, SE, SV, G, B; SachsenNetze p. 9: Z, S, SE, GW, sVE, EMS). The SachsenNetze legend is read by code, so no empty-legend fallback. The times of the three entries below were corrected to their commit times (12:06, 12:07, 12:09; they had not been taken from a clock).

- **30.11.2026 12:09** Development agent (MKC-26.4): the prompts ship in the image (`COPY prompts ./prompts`, `ENV MKC_PROMPTS_DIR=/app/prompts`; ruling 5, assumption 12); settings `prompts_dir` (`MKC_PROMPTS_DIR`) and a pixel cap `render_max_pixels` (`MKC_RENDER_MAX_PIXELS`, default 12,000,000; PR #225 finding 7) in a `config.py` and `.env.example` block; `render_region` refuses a bitmap over the cap before drawing. The prompt `backend/prompts/read_diagram.v1.md` and its loader (`mkc.extraction.diagram.load_prompt`). My red tests `test_diagram_settings.py` (5): `5 failed in 1.47s` before; now with `test_render_region.py`, `test_prompts_in_image.py`, `tests/test_config.py`: `54 passed in 2.46s`.

- **30.11.2026 12:07** Development agent (MKC-26.4): `Summenzähler` added to `Purpose` (ruling 10), the schema re-exported (`uv run python -m mkc.extraction.draft`), design section 7's purpose list updated. `pytest tests/extraction/test_purpose_gap.py tests/extraction/test_draft_model.py tests/gold`: `141 passed in 7.45s` (`tests/gold` stays green).

- **30.11.2026 12:06** Development agent (MKC-26): sub-issues MKC-26.1 to 26.5 created (#239 to #243, GitHub `createdAt` 11:04:30Z to 11:05:07Z), linked to #26, on the board `In progress`, assigned to `qamran`. Ruling 13 (MKC-26.4): `vision_check.py`'s docstring and the truth sheet's header say the sheet was drafted by the coordinator and verified by the user; MKC-25 moved to "Done"; survivor V8 labelled fixed. `pytest tests/extraction/test_mkc25_wording.py tests/extraction/test_vision_check.py`: `32 passed in 3.46s`. Fetch disclosed: the Berlin (sha256 `4e12c90f…29a18`) and SachsenNetze (`7200b472…0bec`) PDFs once with `curl` at 11:57 into the session scratchpad outside the repo, to read both legend pages and build the legend reader; no model calls.

- **30.11.2026 11:55** Test agent (MKC-26): fixture fixes after a review of the red tests (none of these lines had run, each test stops at `vision=`): the loop test picks the `read_diagram` tool message by `tool_call_id` (the third request holds both earlier tool messages); `clean()` also empties `tool_cache` (a legend cached by an earlier test would hide the once-only call); the `MKC_PROMPTS_DIR` test copies the whole `prompts` folder; diagram labels one per line (they overprinted); the legend test closes the set of labels (no prose line becomes an entry). Four new files: `59 failed, 4 passed in 5.84s`. Full suite: `68 failed, 1503 passed, 2 skipped, 20 deselected, 6 warnings in 135.11s (0:02:15)`, the same 68.

- **30.11.2026 11:49** Test agent (MKC-26): full suite at `af4f21d` (`uv run pytest -q`): `68 failed, 1503 passed, 2 skipped, 20 deselected, 6 warnings in 148.06s (0:02:28)`; the 68 are exactly the new red tests (22 legend, 30 `read_diagram`, 5 examples, 2 re-render, 3 purpose, 3 image, 2 wording) and `test_draft_model.py`'s purpose loop. `ruff check .` "All checks passed!", `ruff format --check .` "303 files already formatted", `check_handoff.py` exit 0, markdownlint on this file "Summary: 0 error(s)". Commits over 200 lines: `fd02812` (480), `0f71616` (421), test files and this file only.

- **30.11.2026 11:46** Test agent (MKC-26): red tests `test_mkc25_wording.py` (2 tests): `2 failed` (the docstring and the sheet header still say the user filled the sheet in).

- **30.11.2026 11:46** Test agent (MKC-26): red tests `test_prompts_in_image.py` (4 tests): `3 failed, 1 passed` (no `COPY prompts`, no `MKC_PROMPTS_DIR`, no `read_diagram.v1.md`; the `.dockerignore` guard green).

- **30.11.2026 11:46** Test agent (MKC-26): red tests `test_purpose_gap.py` (4 tests) and `Summenzähler` in `drafts.py::PURPOSES`: `3 failed, 1 passed` (the design-doc line is green until the purpose is added); `test_draft_model.py`: `1 failed, 15 passed` (the purpose loop). `tests/gold`: `121 passed` (green guard).

- **30.11.2026 11:46** Test agent (MKC-26): red tests `test_diagram_rerender.py` (2 tests): `2 failed` (the `vision` keyword; the runner test on `read_diagram` answering `not_implemented`).

- **30.11.2026 11:46** Test agent (MKC-26): red tests `test_diagram_examples.py` (5 tests): `5 failed` (4 `No module named 'mkc.extraction.diagram'`, 1 the `vision` keyword).

- **30.11.2026 11:46** Test agent (MKC-26): red tests `test_read_diagram.py` (34 tests): `30 failed, 4 passed`. Red: 27 on `DocumentOps.__init__() got an unexpected keyword argument 'vision'`, 2 on the missing `read_diagram.v1.md` (the prompt-file test and the `MKC_PROMPTS_DIR` test; corrected at 11:46 from a per-reason count, it said 28 and 1), the once-only legend test on `No module named 'mkc.extraction.legend'`. Green guards: args `{image_ref}` and `side_effect`, the two `invalid_args` cases, the no-vision-client error.

- **30.11.2026 11:44** Test agent (MKC-26): red tests `test_legend.py` (22 tests): `22 failed`, each `No module named 'mkc.extraction.legend'`.

- **30.11.2026 11:43** Test agent (MKC-26): helpers `tests/extraction/diagrams.py`. Fetch disclosed: the Berlin (sha256 `4e12c90f…29a18`) and SachsenNetze (`7200b472…0bec`) PDFs once with `curl` at 11:26 into the session scratchpad outside the repo, to read the legend pages (Berlin p. 3, Sachsen p. 9) and the `*2)` footnotes; deleted at 11:43. No model calls.

- **30.11.2026 10:09** Development agent: PR #235 opened (createdAt 2026-11-30T09:08:46Z, 10:08:46 CET), head `3e5770b`, assigned to `qamran`; #25 and #228 to #230 moved to `Testing`. The test agent's red and mutation-pass test files are unchanged (`git diff 942bf3a` and `git diff 1937f50` over them: empty). This commit changes only this file.

- **30.11.2026 10:08** Development agent: `bash scripts/pre_pr.sh` at `7c7d63a`: exit 0, "pre-PR gate: all steps passed"; pytest `1360 passed, 2 skipped, 20 deselected, 6 warnings in 129.85s (0:02:09)`; commits over 200 lines `64d0eb2` (421), `097de14` (367), `951e40f` (281), `6dac20b` (204). Every `Refs:` line reads `qamran/`. This commit changes only this file.

- **30.11.2026 10:04** Development agent: the user's decision in the status doc: `**Decision:** go (the user, 30.11.2026)` (nothing in design section 15); backlog criteria ticked and the "As built" note completed. `python scripts/check_go_no_go.py`: exit 0.

- **30.11.2026 10:04** Development agent: V8 fixed: `require_filled` validates each truth entry with the strict `TruthEntry` (no unknown keys, every key present, `kind` from `ComponentKind`, `page` a strict int, labels not blank), so the CLI refuses a malformed sheet before any call. `pytest tests/extraction -k vision`: `53 passed, 264 deselected in 3.58s`; with V8 re-applied `test_vision_check_rules.py`: `4 failed, 3 passed in 1.15s` (killed); the repo sheet: "5 entries ok". mypy "Success: no issues found in 78 source files".

- **30.11.2026 10:03** Development agent: pulled `1937f50` (the test agent's mutation pass). The user decided go on 30.11.2026 (through the coordinator). Survivor V8, red tests first: `test_vision_check_rules.py::test_the_cli_refuses_a_malformed_entry_before_any_call` (5 cases, a fake client, no call allowed): `3 failed, 4 passed in 1.42s`; red: a typo key (`upsteam`), an unknown kind (`PV`), a component without `attached_to`, all accepted by the lenient read model.

- **30.11.2026 10:02** Test agent: mutation pass on `58df98f`: 59 tried, 51 killed, 8 survived (first run 29 killed, 30 survived; 20 new tests in `6dac20b`, `2e765f1`, `afce047` killed 22 of them); the 8 are equivalent or near-equivalent (section "Mutation pass (MKC-25)"). `bash scripts/pre_pr.sh` at `afce047`: exit 1, "pre-PR gate FAILED: backend: pytest docs: check scripts"; pytest `1 failed, 1354 passed, 2 skipped, 20 deselected, 6 warnings in 138.32s (0:02:18)`, the 1 being `tests/test_check_go_no_go.py::test_the_repo_passes`; check scripts: only `check_go_no_go.py`, "status doc: needs one '**Decision:**' line, has 0". Every other step ok; commits over 200 lines `64d0eb2` (421), `097de14` (367), `951e40f` (281), `6dac20b` (204). No model calls.

- **30.11.2026 09:46** Development agent: `bash scripts/pre_pr.sh` at `2cd8fad`: exit 1, "pre-PR gate FAILED: backend: pytest docs: check scripts"; pytest `1 failed, 1334 passed, 2 skipped, 20 deselected, 6 warnings in 143.74s (0:02:23)`, the 1 being `tests/test_check_go_no_go.py::test_the_repo_passes`; check scripts: only `check_go_no_go.py`, "status doc: needs one '**Decision:**' line, has 0". Everything else ok; commits over 200 lines `64d0eb2` (421), `097de14` (367), `951e40f` (281). The decision line is the user's; with it the gate should pass. This commit changes only this file.

- **30.11.2026 09:43** Development agent: live run (the coordinator's go): `MKC_MODEL_MODE=record`, replay dir in the session scratchpad outside the repo (5 recordings, replies only, no `base64`), `uv run python -m mkc.extraction.vision_check` (default sheet, Berlin fetched, sha256 `4e12c90f…29a18`, 200 dpi). First attempt 09:40:58 to 09:41:13: exit 1, `ModelAuthError: ... HTTP 401`, printed "call: extract_vision record openrouter:google/gemini-3.8-flash 840 ms failed" (no cost; the key had been passed with the quotes it has in `.env`). Second attempt 09:41:30 to 09:42:42, exit 0; printed per call (concepts 12, 3, 11, 3.3, 4.2 in order): `4074 ms EUR 0.003100`, `6226 ms EUR 0.005223`, `5860 ms EUR 0.006335`, `10811 ms EUR 0.009063`, `33791 ms EUR 0.014616`; total from a script over that output: `5 calls, total EUR 0.038337`. Result: every concept `yes` on meters, upstream and components. Status doc: the table and the recommendation (go); decision 87 names who drafted and verified the sheet. `python scripts/check_go_no_go.py`: exit 1, only "status doc: needs one '**Decision:**' line, has 0" (the user's decision).

- **30.11.2026 09:40** Development agent: labels compare without any whitespace (`_norm`: whitespace removed, case-folded), the coordinator's ruling; decision 86 and the status section say so. `pytest tests/extraction/test_vision_check_rules.py tests/extraction/test_vision_check.py`: `32 passed in 3.23s`.

- **30.11.2026 09:40** Development agent: red test for the label ruling: `tests/extraction/test_vision_check_rules.py`: `1 failed, 1 passed in 1.25s` (inner spaces still count).

- **30.11.2026 09:39** Development agent: the filled truth sheet committed as received (MKC-25.3): drafted by the coordinator (Claude Opus 5.5, reading the rendered regions, not the `extract_vision` model) before any vision call, verified by the user on 30.11.2026 ("both ok"; 1.5 h shared with the MKC-24 gold batch 1 review). Coordinator rulings: labels compare without inner spaces (`Z 1` = `Z1`); go for the live run (5 calls, cap EUR 1.00, record mode, replay dir outside the repo).

- **28.11.2026 11:23** Development agent: `bash scripts/pre_pr.sh` at `5dacac2` (ended 11:23): exit 1, "pre-PR gate FAILED: backend: pytest docs: check scripts", as expected until the user's results and decision are in. pytest `1 failed, 1332 passed, 2 skipped, 20 deselected, 6 warnings in 124.93s (0:02:04)`, the 1 being `tests/test_check_go_no_go.py::test_the_repo_passes`; check scripts: only `check_go_no_go.py` fails ("status doc: missing the result table header ..." and "needs one '**Decision:**' line, has 0"); `uv sync --locked`, ruff check, ruff format, mypy, markdownlint ("Summary: 0 error(s)"), the deploy script tests and the commit check ok. Commits over 200 lines: `64d0eb2` (421), `097de14` (367), `951e40f` (281). Every `Refs:` line reads `qamran/`. This commit changes only this file.

- **28.11.2026 11:20** Development agent: docs (MKC-25.3): decisions 85 (`draft_locked` for the whole key, no snapshot, MKC-29 decides), 86 (the comparison) and 87 (the procedure) in design section 18; status doc section `## Go/no-go vision check (MKC-25)` with the method and "results pending the user's truth sheet" (no table, no decision yet); the backlog's MKC-25 "As built" note.

- **28.11.2026 11:20** Development agent: the blank truth sheet `backend/data/go_no_go/truth.yaml` (MKC-25.3): concepts 12 (p. 33), 3 (p. 14), 11 (p. 31), 3.3 (p. 16), 4.2 (p. 19), `meters: null`, `components: null`, the labelling rules in its header comment; the proposal with a reason each is under "For the coordinator (MKC-25)". `pytest tests/extraction/test_vision_check.py tests/test_check_go_no_go.py`: `1 failed, 61 passed in 3.58s`, the 1 being `test_check_go_no_go.py::test_the_repo_passes` (no status section yet). Lane head rewritten to the rulings and grants.

- **28.11.2026 11:18** Development agent: `mkc.extraction.vision_check` (MKC-25.2): `load_truth`, `require_filled`, `compare` (decision 86), `parse_reply`, `check_concepts` (every entry checked, found and on its page before the first call; one `vision` call per concept, role `extract_vision`; system and user text are constants, the image the only document input; an unreadable reply is three `no`), `results_table`, and the CLI (`--truth`, `--pdf`, `--dpi`, default 200; fetches Berlin with the operator allow-list; prints each call's cost and the read). `pytest tests/extraction/test_vision_check.py`: `2 failed, 28 passed in 3.75s`, the 2 being the sheet tests (no sheet yet). `mypy`: "Success: no issues found in 78 source files". No model calls.

- **28.11.2026 11:16** Development agent: sub-issues MKC-25.1 to 25.3 created at 11:14 (#228 to #230, GitHub `createdAt` 10:14:35Z to 10:14:42Z), linked to #25, on the board `In progress`, assigned to `qamran`. `draft_locked` for the whole key (MKC-25.1): `_check_writable` locks the key's draft row and refuses when any item of the key, or the item its `approval` row points at, is `approved` or `committed`; `loop.py` unchanged. `pytest tests/harness`: `330 passed in 25.50s` (red before: `test_draft_locked.py` `6 failed, 3 passed in 2.91s`). Fetch disclosed: the Berlin PDF once with `curl` at 11:12 (sha256 `4e12c90f…29a18`) into the session scratchpad outside the repo, to read the concept list and look at five diagrams (rendered there at 70 dpi); deleted at 11:12. No model calls.

- **28.11.2026 11:09** Test agent: `942bf3a` (11:09): the check-script tests now build synthetic docs (copies of the real docs would break once the real MKC-25 section lands); two tests pin that the script reads the sheet's concepts as YAML does. Fresh runs at `942bf3a`: `ruff check .` "All checks passed!", `ruff format --check .` "267 files already formatted"; the three new files `39 failed, 32 passed in 3.83s`; full suite (`uv run pytest -q`) `39 failed, 1294 passed, 2 skipped, 20 deselected, 6 warnings in 117.87s (0:01:57)`, the 39 being exactly the new red tests (6 `draft_locked`, 30 vision check, 3 check script). The 11:05 time of the entry below was not taken from a clock: its commit `9d1e953` is 11:04:11.

- **28.11.2026 11:05** Test agent: MKC-25 red tests `304a81c`, `64d0eb2`, `097de14` (10:57 to 11:00). Red run of the three new files: `38 failed, 31 passed in 6.38s`. Full suite (`uv run pytest -q`): `38 failed, 1293 passed, 2 skipped, 20 deselected, 6 warnings in 127.46s (0:02:07)`; the 38 are exactly the new red tests (6 `draft_locked`, 30 vision check, 2 check script). `python scripts/check_go_no_go.py`: exit 1 (sheet missing, section missing); every other `scripts/check_*.py` exits 0. Commits over 200 lines: `64d0eb2` (421), `097de14` (367), test files only. No model calls, no fetches.

- **28.11.2026 09:31** Test agent: `bash scripts/pre_pr.sh` at `900883b`: exit 0, "pre-PR gate: all steps passed"; pytest `1262 passed, 2 skipped, 20 deselected, 6 warnings in 109.13s (0:01:49)`. Pushed `76c6240..900883b`. This entry's commit changes only this file.

- **28.11.2026 09:26** Test agent: mutation pass on `76c6240`: 72 tried, 63 killed, 9 survived (first run 46 killed, 26 survived; 23 new tests in `4d100c9`, `6bc7aba`, `aa034e2` killed 17 of them). The 9 survivors are equivalent or near-equivalent (section "Mutation pass (MKC-23)").

- **28.11.2026 08:39** Development agent: `bash scripts/pre_pr.sh` at `2bea0d8`: exit 0, "pre-PR gate: all steps passed"; pytest `1239 passed, 2 skipped, 20 deselected, 4 warnings in 115.16s (0:01:55)`; commits over 200 lines `5e00ed9` (253), `b1e5e98` (234), `ffd2601` (475), `4ac7548` (311). Every `Refs:` line reads `qamran/`. PR #225 opened (createdAt 2026-11-28T07:38:12Z, 08:38:12 CET), head `2bea0d8`, assigned to `qamran`; #23 and #219 to #224 moved to `Testing`. This commit changes only this file.

- **28.11.2026 08:35** Development agent: `bash scripts/pre_pr.sh` at `8ed6eda` failed on `check_handoff.py` (and its test): this file's "Last updated" line had lost its comma (`28.11.2026 08:32`); pytest in that run `1 failed, 1238 passed, 2 skipped, 20 deselected, 4 warnings in 114.26s (0:01:54)`, the 1 being `test_check_handoff.py::test_the_repo_passes`. Fixed.

- **28.11.2026 08:32** Development agent: `bash scripts/pre_pr.sh` at `dcfb1f5`: exit 0, "pre-PR gate: all steps passed"; pytest `1239 passed, 2 skipped, 20 deselected, 4 warnings in 112.63s (0:01:52)`; commits over 200 lines `5e00ed9` (253), `b1e5e98` (234), `ffd2601` (475), `4ac7548` (311). Then: `test_cli.py` `test_inspect_lists_items_and_log` also asserts the `enqueue_approval` row in `run_log` (decision 83 says it is traced); `fetch.py`'s module docstring names the hop rule. My tests against mutants: the owner check in `enqueue_approval` removed: `test_approval_queue.py` `1 failed, 8 passed`; `isascii` removed there: `1 failed, 8 passed`; `fetch_document` without `allowed_hosts`: `test_hop_allowlist.py` `1 failed, 1 passed`. `git diff 05c2c43 --stat` over the nine red test files: only `test_run_documents.py` (4 insertions, 2 deletions). The scratch copies of both operator PDFs and the rendered region are deleted.

- **28.11.2026 08:27** Development agent: the first `bash scripts/pre_pr.sh` at `b8369ed` failed only on mypy (`render.py`: `pypdfium2` has no `py.typed`); every other step passed. The import is marked `# type: ignore[import-untyped]` in `render.py` (no change to the shared `pyproject.toml`); `uv run mypy`: "Success: no issues found in 77 source files".

- **28.11.2026 08:23** Development agent: docs (MKC-23.6): decisions 82 to 84 in design section 18, decision 62 (5) reworded, sections 7 and 8.3 "Built in MKC-23", backlog "As built" and the success criterion ticked, status doc line, runbook "The allow-list" and "Render and the approval queue (MKC-23)" (`MKC_RENDER_MAX_DPI`); this file's head rewritten to the current state (PR #215 finding 1). Full suite at `2582dbb` (`uv run pytest -q`): `1239 passed, 2 skipped, 20 deselected, 4 warnings in 111.66s (0:01:51)`.

- **28.11.2026 08:18** Development agent: redirect hops held to the allow-list (MKC-23.5, PR #215 finding 8): `http_get(..., allowed_hosts=None)` checks every hop with `is_allowed_url` before requesting it (default: the given URL's host); `fetch_document` and `DocumentOps` default to `http_get` with the operator's `allowed_hosts`. Existing tests changed: `test_fetch_rules.py` `_chain` hops on the listed host instead of `cdnN.example`. My `test_hop_allowlist.py` (2 tests) was written with the code. Lane-file times above corrected from git (the 07:58, 08:06, 08:27 and 08:33 headers were not taken from a clock). `pytest tests/extraction`: `242 passed, 1 skipped, 5 deselected`; live fetch at 08:18:11 (`pytest -m live tests/extraction/test_live_berlin.py tests/extraction/test_live_extract.py`, no model calls): `3 passed in 12.25s`.

- **28.11.2026 08:16** Development agent (commit `b503163`): real runs get the real document tools (MKC-23.4, PR #215 finding 6): `execute_run(..., documents=...)` passes a `DocumentOps` to the default registry; the executor builds one on `storage_from_settings(settings)`, else the local cache `backend/.cache/blobs` (as `mkc run start` does), so `--inline` runs get it too. Red test changed: `test_run_documents.py` `replies()` passes the region's bbox to `extract_text` (reason in the PR body). `pytest tests/harness/test_run_documents.py tests/worker/test_executor_documents.py`: `2 passed`.

- **28.11.2026 08:13** Development agent (commits `2883c55` to `7a0b96d`): the approval queue (MKC-23.3): table `approval` (`2883c55`, migration `0014`), `save_draft` guards, `draft_locked` and the real `enqueue_approval` (`4ac7548`), and the loop: a turn with a `save_draft` call is fenced first (MKC-17 finding 2); a `draft_locked` save fails the item as `tool_error: draft_locked`; after an item ends `draft_saved` the harness runs `enqueue_approval` and moves it to `pending_approval` (after `faults.item_ended`), and every full run first queues the `draft_saved` items a crash left unqueued; the baseline queues in memory and its report walks `running -> draft_saved -> pending_approval`. `pytest tests/harness tests/worker tests/test_cli.py tests/observability tests/db`: `2 failed, 420 passed, 1 skipped` (the 2 are MKC-23.4). Existing tests changed (states `pending_approval`, the `enqueue_approval` trace): `test_baseline.py`, `test_faults.py`, `test_cli.py`. My `test_approval_queue.py` (9 tests) was written with the code.

- **28.11.2026 08:04** Development agent (commit `9a736ad`): `render_region` (`mkc/extraction/render.py`, PDFium) is real through `DocumentOps`; the PNG goes into the store, the result holds `image_ref`, `width`, `height`; page, bbox and the cap `render_max_dpi` (`MKC_RENDER_MAX_DPI`, default 300) are checked before anything is drawn (`ToolRefused("invalid_args")`); `page` and `dpi` are `StrictInt`, bbox coordinates refuse booleans (MKC-14 finding 10, also for `extract_text`). `pytest tests/extraction tests/harness/test_registry.py tests/harness/test_tools.py tests/harness/test_tools_hardening.py tests/test_config.py`: `3 failed, 310 passed, 1 skipped, 5 deselected` (the 3 are the redirect hops, MKC-23.5). Fetch disclosed: both operator PDFs with `curl` at 08:04 into a scratch folder outside the repo (Berlin `4e12c90f…29a18`, SachsenNetze `7200b472…0bec`): no page rotation, pdfium and pdfplumber agree on the page sizes, and Berlin page 14's region renders as concept 3.

- **28.11.2026 08:01** Development agent: `MesskonzeptDraft` and the schema export (`ffd2601`); sub-issues MKC-23.1 to 23.6 created at 07:56 (#219 to #224, GitHub `createdAt`), linked to #23, on the board `In progress`. Live redirect check at 07:49: both operator URLs answer 200 `application/pdf` with no redirect, so every hop is held to the allow-list (coordinator ruling on assumption 15).

- **28.11.2026 07:44** Test agent: red test `05c2c43` (a row-less `draft_saved` item in a full run, PR #167 finding 7). Red run at `05c2c43`: eight new test files `59 failed, 5 passed in 6.05s`; full suite `59 failed, 1169 passed, 2 skipped, 20 deselected, 4 warnings in 111.13s (0:01:51)`. Commit sizes corrected from `git log --shortstat`.

- **28.11.2026 07:40** Test agent: MKC-23 red tests committed (`5e00ed9` to `7923957`, 07:36) and the lane file (`11425dc`). Assumptions 1 to 15 above.

- **28.11.2026 00:37** Development agent: `bash scripts/pre_pr.sh` at `ec8fead`: exit 0, "pre-PR gate: all steps passed"; pytest `1080 passed, 2 skipped, 19 deselected, 4 warnings in 97.88s (0:01:37)`. PR #215 opened (createdAt 2026-11-27T23:37:01Z, 00:37:01 CET), head `ec8fead`, assigned to `qamran`; #22 and #208 to #213 moved to `Testing`. This commit changes only this file.

- **28.11.2026 00:33** Development agent: pulled the branch at `21d2b07` (the test agent's mutation pass and the coordinator's merge of `main`, MKC-27). The coordinator accepts the 15 survivors; no code change. Next: the gate and the PR.

- **28.11.2026 00:32** Test agent: the "Mutation pass (MKC-22)" section itself (the commit before, `e499198`, carried only its log line because an edit had failed).

- **28.11.2026 00:31** Test agent: mutation pass on `f0bf9e8`: 119 tried, 104 killed, 15 survived (first run 65 killed, 54 survived; 35 new tests in five commits killed 39 of them). The 15 survivors are equivalent or near-equivalent (section "Mutation pass (MKC-22)"). With the new tests: `231 passed, 1 skipped, 4 deselected in 6.51s`; `ruff check .`: "All checks passed!"; `ruff format --check .`: "230 files already formatted".

- **28.11.2026 00:30** Test agent: two tests in `test_lbs_digits.py` kill L2 (`check_digit` without `isascii`) and L3 (no length check).

- **28.11.2026 00:30** Test agent: `test_fetch_mutants.py` kills F9 (the `content-length` check before reading) and F11 (the default `max_bytes`).

- **28.11.2026 00:30** Test agent: `test_page_zero_is_invalid_args` kills R4 (`page` ge=0).

- **28.11.2026 00:30** Test agent: `test_table_grid_rules.py` (16 tests) and `test_naive_line_rules.py` (3 tests) kill the tables.py, cleantext.py and naive.py survivors B4 to B12, B16, B19 to B22, C3, C6, C7, C12, N2 to N5, N8, N10.

- **28.11.2026 00:30** Test agent (MKC-22 mutation pass): `test_text_layout_rules.py` (11 tests) kills text.py survivors T2, T4, T5, T8, T12, T14 to T17, T28, T29: pitch, indent, title stops, the list after `Anwendung:`, the 14th digit, a NaN bbox and a page past the end as `ValueError`.

- **28.11.2026 00:04** Development agent: `bash scripts/pre_pr.sh` at `af95d27`: exit 0, "pre-PR gate: all steps passed"; pytest `1011 passed, 2 skipped, 18 deselected, 4 warnings in 103.05s (0:01:43)`; commits over 200 lines `60c1f2e` (431), `b989630` (211), `fcd70e0` (239). Acceptance at `af95d27`: `uv run pytest tests/extraction -q`: `134 passed, 1 skipped, 4 deselected in 5.81s` (red at `c72296d`: `32 failed, 81 passed, 1 skipped, 4 deselected`); `test_tools_hardening.py test_lbs_digits.py`: `12 passed in 0.07s`. `git diff c72296d -- backend/tests`: 5 files, 276 insertions, all added files. Branch pushed; waiting for the mutation pass. This commit changes only this file.

- **28.11.2026 00:01** Development agent: the naive baseline resets its meter heading on each page; `join_lines` keeps the hyphen of a suspended compound (`Bezugs-` / `und`); decision 77 (4) and (7) say so. `pytest tests/extraction`: `134 passed, 1 skipped, 4 deselected in 6.30s`.

- **28.11.2026 00:00** Development agent: live run again at `334a483`, after the fetch hardening (23:57:24 to 23:57:35, 27.11.2026): `uv run pytest -m live tests/extraction/test_live_extract.py`: `2 passed in 9.08s`. Red tests: the naive meter heading must end with its page (`test_naive_rules.py`) and a suspended hyphen (`Bezugs-` / `und`) keeps its hyphen (`test_table_rules.py`): `2 failed, 3 passed in 0.37s`.

- **27.11.2026 23:54** Development agent: `bash scripts/pre_pr.sh` at `89b750d`: exit 0, "pre-PR gate: all steps passed"; pytest `1009 passed, 2 skipped, 18 deselected, 4 warnings in 106.90s (0:01:46)`. Commits over 200 lines: `60c1f2e` (431), `b989630` (211), `fcd70e0` (239). Every `Refs:` line reads `qamran/`. Branch pushed; no PR yet (the test agent's mutation pass comes first). This commit changes only this file.

- **27.11.2026 23:51** Development agent: docs: decisions 76 to 78 in design section 18, decision 62 (5) notes the hop rules, status doc line, backlog "As built", runbook "The allow-list". Full suite at `a4dc979` (`uv run pytest -q`): `1009 passed, 2 skipped, 18 deselected, 4 warnings in 103.00s (0:01:42)`. Fetch disclosed: the Berlin PDF was downloaded once with `curl` at 23:35 (sha256 `4e12c90f…29a18`) into a scratch folder outside the repo to read the real table grids and concept pages; deleted at 23:51. No model calls.

- **27.11.2026 23:49** Development agent: fetch hardening (PR #197 findings 1 to 4): a redirect to a URL with userinfo is refused before it is requested; the client's jar refuses every cookie; `is_allowed_url` allows only the default port and is False for a malformed one; `http_get` streams and raises `DownloadTooLarge` past `MAX_DOWNLOAD_BYTES` (50 MiB), `content-length` only as an early exit. `pytest tests/extraction`: `132 passed, 1 skipped, 4 deselected`. My `test_fetch_limits.py` (malformed `content-length`) was written with the code; against a plain `int()` it gives `2 failed, 1 passed`.

- **27.11.2026 23:47** Development agent: `extract_text` (`TextArgs`: `page`, optional `bbox` of four finite numbers, ordered) and `extract_tables` are real item tools through `default_registry(documents=DocumentOps(...))`; the PDF is read by the item's document hash. `test_extract_tools.py` (the red tests): passed; `pytest tests/extraction tests/harness/test_registry.py tests/harness/test_tools.py`: `11 failed, 148 passed, 1 skipped, 4 deselected`, the 11 all fetch hardening. My `test_extract_args.py` was written with the code; with the bbox rules taken out it gives `5 failed, 3 passed`, with them `8 passed`. Live run at 23:45:48: `uv run pytest -m live tests/extraction/test_live_extract.py`: `2 passed in 8.51s`.

- **27.11.2026 23:45** Development agent: `mkc/extraction/naive.py` (`naive_text`, `naive_tables`), pure Python: `test_tables.py`: `8 passed in 0.35s`. On the scratch copy of the Berlin PDF the baseline finds all 15 LBS codes and pairs 13 of them with the right concepts (`extract_tables`: 15 of 15); its labels are mostly cut. A first number for E1 (MKC-31), not a measurement.

- **27.11.2026 23:45** Development agent: `mkc/extraction/tables.py` (`extract_tables`, `table_rows`, `Row`): `test_table_rules.py test_tables.py`: 8 passed, the 3 naive-baseline tests still red. On the scratch copy of the Berlin PDF: 15 LBS rows (pages 6 and 7), 50 meter-tech rows (pages 4 and 5), the Z1 heading joined to `Bezugsmessung, Einspeisemessung (Z1 o. Zsv), Abgrenzungsmessung (Z3)`.

- **27.11.2026 23:43** Development agent: red tests for the grid-to-rows rules on grids in the real Berlin shapes (`test_table_rules.py`: the six-row Z1 header with `Abgren-`/`zungsmessung`, blank rows round the LBS header, a short code cell, the decoy): `3 failed`.

- **27.11.2026 23:43** Development agent: a footnote marker inside a footnote's text starts the next one: `test_text_rules.py test_text.py`: `10 passed in 0.42s`; Berlin page 22 now gives `*1)` and `*2)` apart.

- **27.11.2026 23:42** Development agent: red test: a `*2)` at the end of a footnote line starts the next footnote (Berlin page 22): `1 failed, 4 passed in 0.50s`.

- **27.11.2026 23:42** Development agent: `mkc/extraction/text.py` (`extract_text`, `read_page`, `TextFields`, `StatedLbs`) and `cleantext.py` (`clean`, `join_lines`): `test_text.py test_text_rules.py`: `9 passed in 0.34s`. On the scratch copy of the Berlin PDF all 26 regions give a title, applications and stated codes; on page 22 the PDF prints `*2)` at the end of the line before, so two footnotes merge (fixed next).

- **27.11.2026 23:40** Development agent: red tests for the open `extract_text` rules (`test_text_rules.py`: a wrong check digit kept as printed, wrapped bullets and conditions, a superscript after a code, a hyphenated title): `4 failed in 0.48s`.

- **27.11.2026 23:39** Development agent: `ToolRegistry.execute` gives `invalid_args` when a validator raises `TypeError`, `AttributeError` or `KeyError` (both the cached and the plain path), and `tool_failed` with the type name when an exception's `__str__` fails (MKC-14 finding 2): `test_tools.py test_tools_hardening.py`: passed.

- **27.11.2026 23:39** Development agent: sub-issues #208 to #213 created, linked to #22, on the board `In progress`. `is_valid_code` and `check_digit` take ASCII digits only (MKC-12 finding 11): `tests/reference`: passed.

- **27.11.2026 23:30** Test agent: lane file points at the final red commit `c72296d`; assumptions 5 to 7 added (the image test never ran; no `bbox` means the whole page; `runner.py` builds the item registry without `documents`).

- **27.11.2026 23:30** Test agent: tightened after a review of the red tests: the naive baseline must return a row for `9992000000133` (an empty list no longer passes); the streaming test uses a 10 MB body and asserts reading stops before its end (any chunk size); a NUL in a table cell must not reach `extract_tables`' result; `test_synthetic.py` proves `nul_for` yields a NUL. `uv run pytest tests/extraction -q`: `32 failed, 81 passed, 1 skipped, 4 deselected in 6.31s`. Full suite `uv run pytest -q`: `43 failed, 947 passed, 2 skipped, 18 deselected, 4 warnings in 105.80s (0:01:45)`; all 43 failures are this ticket's red tests (32 extraction, 7 tools hardening, 4 LBS digits).

- **27.11.2026 23:24** Test agent: pinned interfaces, assumptions and the items left to the development agent written above. Fetches disclosed: the Berlin PDF once with `curl` (sha256 `4e12c90f…29a18`, the same edition) into a scratch folder outside the repo to read the LBS table, the meter-tech tables and concept pages 14, 20 and 32; the folder is deleted. No model calls.

- **27.11.2026 23:23** Test agent: red tests outside lane A's package, allowed by the coordinator: `tests/harness/test_tools_hardening.py` (MKC-14 finding 2: a validator raising `TypeError`, `AttributeError`, `KeyError`; an exception whose `__str__` fails) and `tests/reference/test_lbs_digits.py` (MKC-12 finding 11: `²`, full-width and Arabic-Indic digits): `11 failed, 1 passed in 0.34s`. The live test `test_live_extract.py` pins the Berlin codes read by hand (3, 4.4, 11.1) and the Z2 row of concept 3; not run (it would only fail on the missing modules after two fetches).

- **27.11.2026 23:22** Test agent: red tests for the fetch hardening sub-issue (`test_fetch_hardening.py`): `11 failed, 3 passed, 1 skipped in 0.87s` with `test_image_operators.py`. Red: userinfo in a redirect, the hop cookie, four port cases, the download limit (`MAX_DOWNLOAD_BYTES`, `DownloadTooLarge`, `max_bytes`). Green pins: userinfo on a listed host (two cases) and `:443`. Skipped: the image test, which runs only with `MKC_TEST_IMAGE` set.

- **27.11.2026 23:20** Test agent: red tests `test_extract_tools.py` (the item tools through `default_registry(documents=...)`, JSON results, the tool cache, no NUL in a result): `7 failed in 1.52s` (`unexpected arguments: bbox`, `not_implemented`). `layout_pdf(nul_for=...)` maps one glyph to U+0000 through `/ToUnicode`; pdfplumber then reads `'PV-Anlagen \x00'`.

- **27.11.2026 23:18** Test agent: red tests `test_tables.py` (incl. `test_pdfplumber_rows_correct` and the naive baseline) and `test_text.py` (incl. `test_stated_lbs_parsed`): `13 failed, 4 passed in 0.54s` with `test_synthetic.py`; every failure is `No module named 'mkc.extraction.tables'`, `'...naive'` or `'...text'`.

- **27.11.2026 23:18** Test agent (MKC-22): synthetic documents in the Berlin layout (`tests/extraction/synthetic.py`; `layout_pdf` and `ruled_table` in `conftest.py`; `MemoryStore.gets`). Fixture checks `test_synthetic.py`: 4 passed. The layout was read once from the real Berlin PDF (sha256 `4e12c90f…29a18`), fetched with `curl` into a scratch folder outside the repo.

- **27.11.2026 21:55** Development agent: `bash scripts/pre_pr.sh` at `abfee85`: exit 0, `753 passed, 1 skipped, 14 deselected in 97.10s (0:01:37)`. PR #197 opened (createdAt 2026-11-27T20:54:19Z, 21:54:19 CET), head `abfee85`, assigned to `qamran`; #21 and #187 to #191 moved to `Testing`. This commit changes only this file.

- **27.11.2026 21:50** Development agent: the gate at `dfc03e4` failed on markdownlint in this file (no blank line before `## Next steps` after the mutation section); fixed. Pytest in that run: `753 passed, 1 skipped, 14 deselected in 96.55s`.

- **27.11.2026 21:48** Development agent: redirect hops written down as a known limit in decision 62 (5) and the runbook ("The allow-list"): hops off the list are requested, with a plain GET only; the final host decides. `check_runbook.py` passes; markdownlint 0 errors. #187 to #190 moved back to `In progress` until the PR exists.

- **27.11.2026 21:47** Development agent: mutation survivors 13, 14 and 17 killed: `test_run_operations.py` checks edition and `new_edition` across the registry and in the CLI output (`edition 2, a new edition`), the edition of `segment_document`'s result, and that `--operator` with a real `--items` file is refused with "exactly one" before any fetch; 11 passed, the three mutants fail it.

- **27.11.2026 21:46** Development agent: mutation survivors 3 and 7 killed: `test_fetch_rules.py` pins `MAX_REDIRECTS = 5` (5 hops followed, the 6th refused) and the final URL in the edition row; a new test shows redirect hops get a plain GET with no body, auth or cookie header. 12 passed; both mutants fail it.

- **27.11.2026 21:46** Development agent: mutation survivors 15 and 16 killed: `test_storage.py` checks each request's signature for its own method (against the botocore-checked `sigv4_headers`) and the PUT's `content-type`; 13 passed, both mutants fail it.

- **27.11.2026 21:45** Development agent: mutation survivors 18 to 20 killed: `tests/worker/test_executor_storage.py` (2 passed) sends large results through `process_run` and the executor, also on the turn that ends the item; each of the three mutants re-applied makes it fail.

- **27.11.2026 21:43** Test agent: mutation pass on `7427125`: 85 tried, 63 killed, 22 survived; two new acceptance tests (`6161098`) kill two survivors, leaving 20 (listed under "Mutation pass").

- **27.11.2026 21:19** Development agent: fetches disclosed: besides the live tests (Berlin twice in `test_live_berlin.py`, once in `test_live_storage.py`), the Berlin PDF was downloaded once with `curl` into a scratch folder outside the repo to study the layout (now deleted), and sachsen-netze.de was read for the catalogue link (two HTML pages, and the PDF once to `/dev/null` to check the status and type). Gitleaks over the branch (`pre-commit run gitleaks --from-ref origin/main --to-ref HEAD`): Passed.

- **27.11.2026 21:19** Development agent: regions keep drawings that start in the main column whole (page 27: x1 460.65, still left of the sidebar at 460.8; the other 25 pages unchanged); `pytest tests/extraction`: 65 passed, 2 deselected. The SachsenNetze entry is marked unverified for MKC-27 (`operators.yaml` comment, decision 62).

- **27.11.2026 21:19** Development agent: red test: a drawing that starts in the main column but reaches past 75 % (page 27, to 461 pt) must stay whole in the region; with the old rule `test_segment_rules.py`: 1 failed, 13 passed.

- **27.11.2026 21:13** Development agent: `bash scripts/pre_pr.sh` at `89ec4d1`: exit 0, `741 passed, 1 skipped, 14 deselected in 143.46s`, "pre-PR gate: all steps passed"; commits over 200 lines: `419f6fc` (209), `e8ff7a8` (269). Every commit's `Refs:` line reads `qamran/`. Branch pushed; no PR yet (the coordinator runs the mutation pass first).

- **27.11.2026 21:10** Development agent: first `scripts/pre_pr.sh` run: exit 1 on `ruff check` (import order in `test_run_operations.py`, sorted while `mkc.extraction.operations` did not exist yet); pytest in that run: `741 passed, 1 skipped, 14 deselected in 134.66s`. Fixed with `ruff check --fix`. `pip-audit` (CI's command): `No known vulnerabilities found`.

- **27.11.2026 21:07** Development agent: docs: decisions 62 (editions), 63 (Storage), 64 (segmentation and run start) in design section 18, decision 56 (1) marked done, ADR 003 amendment, status doc line for MKC-21, runbook section "Fetch and segment" and inventory rows, backlog "As built". All `scripts/check_*.py` pass; markdownlint on the six changed files: 0 errors.

- **27.11.2026 21:04** Development agent: `DocumentOps` makes `fetch_document` and `segment_document` real in `default_registry(documents=...)` (placeholders without it, so `test_placeholders_return_not_implemented` is unchanged); `document_by_hash`; `mkc run start --operator <id>` fetches and segments inside the run's transaction and queues one item per concept (concept key = the number). `pytest tests/extraction tests/harness/test_registry.py tests/harness/test_tools.py tests/test_cli.py`: passed.

- **27.11.2026 21:01** Development agent: red tests for the run operations in the registry (`DocumentOps`), `document_by_hash` and `mkc run start --operator` (`test_run_operations.py`: 6 failed, 2 errors).

- **27.11.2026 21:00** Development agent: large turn results go through `blobs` (`run_item`, `process_run`, `_Ctx`, `load_resume_context`): Storage first, the `blob` table as fallback for old refs; the executor builds the store from the Storage settings. `pytest tests/harness tests/worker`: 312 passed, 1 skipped.

- **27.11.2026 20:55** Development agent: red tests for large turn results through the configured store, old `blob`-table refs on resume, and the executor's store from settings (`test_resume_storage.py`: 3 failed).

- **27.11.2026 20:54** Development agent: `mkc.harness.storage`: `StorageBlobStore` (S3 protocol, SigV4 by hand, object key `sha256/<hex>`), `LayeredBlobStore`, `FileBlobStore`, `storage_from_settings` and the five `MKC_STORAGE_*` settings; `test_storage.py test_config.py`: passed. Live write into `mkc-storage` (coordinator's go): 20:53:51 to 20:54:03, `tests/extraction/test_live_storage.py`: `1 passed in 8.26s` (Berlin PDF `4e12c90f…29a18` put, read back with the same hash, 26 regions; a missing object answers 404, read as `KeyError`). Only the `MKC_STORAGE_*` variables were exported, so the test database stayed local.

- **27.11.2026 20:52** Development agent: red unit tests for the Storage `BlobStore` (SigV4 vectors made with botocore in a scratch environment, a fake bucket over `httpx.MockTransport`, the layered and file stores, the settings): `tests/harness/test_storage.py`: 12 failed.

- **27.11.2026 20:51** Development agent: live Berlin run (`uv run pytest -m live tests/extraction/test_live_berlin.py`, in-memory store, no model calls): 20:50:56 the first run reported `26 regions`, hints 1 … 12, sha256 `4e12c90faeb35383dafe86f9ae55ddad220dea50d827167f009d22fe27b29a18` (the same hash as the MKC-12 plan). Checked by hand against the contents on page 2 (26 concepts, pages 8 to 33, one page each). `EXPECTED_BERLIN_CONCEPTS = 26`; the second run at 20:51:21: `1 passed in 6.49s`.

- **27.11.2026 20:50** Development agent: `segment_document` and `segment_berlin` (first main-column line `<n> <title>`, sidebar left out, bbox top-left origin); `pytest tests/extraction`: 56 passed, 1 deselected. On the scratch copy of the September 2026 PDF it finds 26 regions on pages 8 to 33, the same 26 numbers and pages as the contents on page 2.

- **27.11.2026 20:49** Development agent: the synthetic Berlin PDF now has the real layout (`<n> <title>` heading, sidebar, appendix table rows); red unit tests for the heading rule (`test_segment_rules.py`); `pytest tests/extraction`: 16 failed, 40 passed, 1 deselected.

- **27.11.2026 20:48** Development agent: `fetch_document`, `http_get` (https-only redirects, at most 5), `is_allowed_url`, the edition rules and `LOCAL_CACHE_DIR` (`backend/.cache/blobs`); `test_fetch_rules.py test_fetch.py test_storage_only.py`: 27 passed.

- **27.11.2026 20:46** Development agent: red unit tests for the edition rules (A, B, A gives edition 3), non-PDF responses, unknown operators and `http_get` redirects (`test_fetch_rules.py`: 9 failed).

- **27.11.2026 20:46** Development agent: dependencies `pdfplumber` (MIT; brings `pdfminer.six`, `pypdfium2`, `pillow`) and `httpx` (was only transitive) added with `uv add`.

- **27.11.2026 20:45** Development agent: `operators.yaml` (Berlin September 2026 edition; SachsenNetze `Standard-Messkonzepte.pdf` from its download centre), `load_operators`, `MKC_OPERATORS_FILE`, the YAML in the image, `.cache` kept out of the image; `test_operators_file.py test_operators_yaml.py test_config.py`: 35 passed.

- **27.11.2026 20:42** Development agent: migration `0012` (`operator`, `source_document`) and the models; `tests/extraction/test_source_tables.py tests/db`: 30 passed.

- **27.11.2026 20:42** Development agent: sub-issues #187 to #191 created and linked; red unit tests for where `load_operators` finds the YAML and for the image shipping it (`test_operators_file.py`: 6 failed).

- **27.11.2026 20:33** Test agent: commit `c9202aa`. The Storage-only test now also checks that `LOCAL_CACHE_DIR` is unchanged, and the `OPERATORS_YAML` path pin is dropped. Full suite (`uv run pytest -q`): `28 failed, 662 passed, 1 skipped, 13 deselected in 178.42s`; the 28 failures are the extraction tests.

- **27.11.2026 20:28** Test agent: red acceptance tests in `backend/tests/extraction/`. `uv run pytest tests/extraction -q`: `28 failed, 1 deselected` (22 × `No module named 'mkc.extraction'`, 2 × missing `operators.yaml`, 4 × missing tables). `ruff check` and `ruff format --check` pass.
