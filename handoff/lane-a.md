# Lane A: Extraction

**Last updated:** 30.11.2026, 13:20

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md` (decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-21` → `MKC-22` → `MKC-23` → `MKC-25` → `MKC-26` → `MKC-28` → `MKC-29` → `MKC-30`
- **Branch and worktree:** `mkc-26-legend-diagrams` (worktree `mkc-lanes/lane-a`, cut from `main` `3297e10`; renamed from `mkc-26-diagram-reading`, see the log of 30.11.2026)
- **MKC-26 (wave 5):** decision numbers 90–92; live vision budget €1.00 (role `extract_vision`, public PDFs only), spent so far: EUR 0.026506 (3 calls on 30.11.2026, 12:21 to 12:22).
- **Owns:** `mkc/extraction/`, the item tools in `mkc/harness/registry.py`, `backend/data/operators.yaml`; for MKC-26 (coordinator grants, wave 5): `backend/prompts/` (new files), two lines in `backend/Dockerfile`, one block in `config.py` and `.env.example`, `mkc/harness/loop.py` and `mkc/harness/runner.py` for the wiring, design section 7's purpose list and decisions 90–92, the status doc section `## Diagram reading (MKC-26)`, the backlog's MKC-26 entry. No migration.
- **Decision numbers:** 90–92 (wave 5; 85–87 used by MKC-25, 82–84 by MKC-23, 76–78 by MKC-22, 62–64 by MKC-21)

## Done

- `MKC-21` (`#21`): merged with PR #197 (merge commit `2a841a2`). Its pinned interfaces, assumptions and mutation pass are in this file at `e40115b`.
- `MKC-22` (`#22`): merged with PR #215 (merge commit `6d3aee9`). Its pinned interfaces, assumptions and mutation pass (15 survivors) are in this file at `502c30a`.
- `MKC-23` (`#23`): merged with PR #225 (merge commit `6208e97`). Its as-built notes, assumptions and mutation pass (9 survivors) are in this file at `47e110a`.
- `MKC-25` (`#25`): merged with PR #235 (merge commit `6a55eff`); the user decided **go** (30.11.2026). Its red tests, assumptions and notes for the coordinator are in this file at `c6df974`; its mutation pass is below. Spent EUR 0.038337 of its EUR 1.00 (5 live calls).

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

- `MKC-26` (`#26`, diagram reading with agentic re-render): sub-issues MKC-26.1 (`#239`, the legend), MKC-26.2 (`#240`, `read_diagram`), MKC-26.3 (`#241`, run wiring and the vision cost), MKC-26.4 (`#242`, `Summenzähler`, prompts in the image, the MKC-25 wording), MKC-26.5 (`#243`, live check and docs), assigned to `qamran`, linked to #26, all `Testing` with #26. PR #244 (branch `mkc-26-legend-diagrams`). The test agent's red tests: `fd02812` to `c6df974`.

### Red tests (MKC-26; test agent, 30.11.2026)

All in `backend/tests/extraction/`; no model calls, no live tests. Shared helpers in `diagrams.py` (the synthetic catalogue, the fake vision replies, the database rows, the `Bench` that renders and reads through the real registry).

- `test_legend.py` pins `mkc.extraction.legend`: `LegendEntry(wording, kind: "meter" | "device", code: str | None)`, `Legend(entries: dict[label, LegendEntry], page: int | None)` (pydantic, JSON round trip), `extract_legend(pdf: bytes) -> Legend`. Reads the `Bezeichnungen` page in the real Berlin layout (label at x 56.6 pt, wording at 85 pt); "Messeinrichtung" in the wording means meter, else device; codes are ours or None; no legend page gives `entries == {}` and `page is None`; a prose mention of "Bezeichnungen" is no legend; no model call.
- `test_read_diagram.py` pins the item tool through `default_registry(sessions=..., documents=DocumentOps(sessions, store, vision=client))`:
  - args stay `{image_ref}`, `side_effect=False`; `legend` or `url` arguments are `invalid_args`; a ref not in the store, or the PDF's own ref, is refused with no model call; without a vision client a structured error.
  - one call, role `extract_vision`, method `vision`, the rendered PNG as the image; the system message says "untrusted"; the legend inside `<legend>...</legend>` in every read; a `</legend>` in the legend or in page text can't close a wrapper.
  - the prompt file `backend/prompts/read_diagram.v1.md` is used (a line of 40+ characters of it is in the messages), `prompt_version == "read_diagram.v1"`, and `MKC_PROMPTS_DIR` is honoured.
  - result `data`: `topology` (meters and components in `MesskonzeptDraft`'s shapes; it validates inside a draft), `findings` (objects with `code`), `valid`, `counts`, `prompt_version`.
  - findings: `label_not_in_legend` (kept as read, not renamed; `Z2a`/`Z2b` count as `Z2`), `label_without_code` (`ZQ`), `dangling_upstream`, `dangling_attached_to`, `symbol_unmatched` (an unlabelled WR on a page with no marker or word for it), none for the WR whose marker `*2` has footnote `*2)` naming "Wechselrichter"; two WR count 2; one WR read where the page shows `*2` twice is `count_mismatch`. The first three structural codes set `valid` false; the review flags leave it true. An invalid result names `render_region` and DPI (description or result); `read_diagram` stores no image itself.
  - `test_schema_violation_triggers_one_corrective_reprompt`: two bad replies give exactly 2 calls, `tool_failed` with "schema" in the message, the second request longer and naming `label`; a corrected or a non-JSON-then-valid reply succeeds after 2 calls.
  - the legend is extracted once per document hash, before the first vision call, also across two `DocumentOps` on the same database and store; `clean()` empties `tool_cache` too, so an earlier test's cached legend can't hide the call; a document without a legend reports `Z1`, `Z2`, `G` as missing.
- `test_diagram_examples.py` pins `mkc.extraction.diagram.select_examples(session, operator_id) -> list[dict]` (draft bodies): only items `approved` or `committed`, only documents of the other operator (by `source_document`, not the body's `operator`), 2 or 3, deterministic, `[]` with none; in the prompt only selected drafts appear, inside `<examples>`, and a draft can't close that wrapper.
- `test_diagram_rerender.py`: `test_validation_failure_leads_model_to_rerender_higher_dpi` (loop and vision models separate: render 100 dpi, read gives `dangling_upstream` and `valid` false, the model sees that finding, renders 200 dpi, reads again, valid, saves; each read sent its own PNG; only two PNGs stored); and `execute_run(..., documents=DocumentOps(db, store))` with no vision client gives `read_diagram` the run's client.
- `test_purpose_gap.py` and `drafts.py::PURPOSES`: `Summenzähler` in `Purpose`, in the exported schema, in the test list; design section 7's `meters[]` line lists every purpose (green now, red once the purpose is added without the doc).
- `test_prompts_in_image.py`: the runtime stage has `COPY prompts <dir>` and `MKC_PROMPTS_DIR=<that dir>`; `.dockerignore` does not drop them; both prompt files exist.
- `test_mkc25_wording.py` (ruling 13): `vision_check.py`'s docstring and the sheet's first two lines say "drafted" and "verified", not "the user filled in".
- Green now, guards: the `{image_ref}` and `side_effect` pin, the two `invalid_args` cases, the no-vision-client error, the `.dockerignore` check, the design-doc purpose line.

### Assumptions (MKC-26; the coordinator's answers, 30.11.2026: 1 to 14 confirmed; 3 and 12 within the grants)

1. Names: `mkc.extraction.legend` (`Legend`, `LegendEntry`, `extract_legend(pdf)`), `mkc.extraction.diagram.select_examples`, `DocumentOps(..., vision=client)`, the result keys and the six finding codes above. Internals are the development agent's.
2. The vision reply: meters `{label, purpose, directions, upstream}`, components `{kind, label, marker, attached_to}` (`label` None for an unlabelled symbol). The result's topology drops `label` and `marker`, so it fits `MesskonzeptDraft` (`extra="forbid"`).
3. `runner.py`: with `documents` and no vision client, `execute_run` wires the run's `ModelClient` into `read_diagram`. That is more than the brief's "legend wiring" grant for `runner.py`.
4. The legend is extracted lazily by the tool the first time a document hash is read, through the module attribute `mkc.extraction.legend.extract_legend` (the once-only test counts there), and cached durably (`tool_cache` or the store), so a second worker or a resume reuses it. No new table.
5. The tool finds the page and operator itself: the item's task (`operator_id`, `page`, `bbox`, as `mkc run start` queues it) and the `source_document` row by hash are in the database. `ToolEnv` (`tools.py`, not granted) stays as it is.
6. Legend codes pinned: `Z1` Zweirichtung, `Z2` Erzeugung, `Z3` Abgrenzung; `S`, `SE`, `SV`, `G`, `B` their own kind. `vZ`, `Zsv`, `Z` only need a valid purpose or None. The `LBS` line is neither meter nor device and is not asserted.
7. A label with an alphabetic suffix (`Z2a`) counts as its legend label (Berlin's rule under the legend).
8. `valid` is false only for `dangling_upstream`, `dangling_attached_to` and `count_mismatch` (a re-render can fix them); the review flags do not trigger a re-render, so a missing label can't loop.
9. The new purpose is exactly `Summenzähler` (the word the model used in gold batch 1).
10. `count_mismatch`: the number of a marker's occurrences in the region's text (not the footnote line `*2)`) against the components read with that marker. Synthetic pages print `*2`; the real Berlin text gives markers spaced or split (`* 1`), so the matching needs tolerance.
11. Cross-check: a marker's footnote names the kind's German word (WR: "Wechselrichter"). Pages where `*2)` is about something else (Berlin pp. 18, 22, 27) and "named only in the title" (p. 22) are not pinned.
12. Prompts in the image: `COPY prompts ./prompts` plus `ENV MKC_PROMPTS_DIR=/app/prompts` in the runtime stage and a setting in the `config.py` block, like `MKC_OPERATORS_FILE`. That is two Dockerfile lines, against the grant's "one line (or the equivalent)". `SCHEMA_FILE` should resolve the same way; not pinned.
13. A second schema failure is `tool_failed` with "schema" in the message (`ErrorCode` is closed in `tools.py`, not granted).
14. Tag names pinned: `<legend>` and `<examples>`; any page text sent is only required not to close a wrapper. The tests count `</legend>` and `</examples>` in the user text, so the prompt's own instructions must not spell out those closing tags.

### Open questions (MKC-26): the coordinator's answers, 30.11.2026

- **SachsenNetze legend:** it has one (p. 9, "Legende Komponenten"). Read it in this ticket by code (pdfplumber), test first, plus a `@pytest.mark.live` test that fetches both public catalogues (no model call) and checks the legends' labels. If it can't be read reliably by code: an empty legend for Sachsen, logged as a finding; no model call for it.
- **Vision call and the limits:** it counts against the item's and the run's cost limits and is traced in the item's scope (the existing tracer and `ModelClient` cost path). Its retry is the one corrective re-prompt, not an extra loop step. Pinned with a test.
- **Start DPI or pixel cap:** the development agent's choice; a pixel cap in the `config.py` block is welcome (PR #225 finding 7), pinned with a test if added.

### Mutation pass (MKC-26; test agent, 30.11.2026, head `2f91ce4`)

- Method: one hand-written mutant at a time on `extraction/legend.py` (L), `extraction/diagram.py` (D), `extraction/operations.py` (`read_diagram`, the legend cache, the pixel cap; O), `harness/runner.py` (R), `harness/loop.py` (`charge`; C) and `config.py` (F). Exact string replacement, CRLF-aware, checked as applied exactly once, restored byte for byte and checked; `PYTHONDONTWRITEBYTECODE=1`. Tests per mutant (`-x`, non-live): `tests/extraction`, `tests/harness/test_loop.py`, `test_run_documents.py`, `test_item_limits.py`, `test_registry.py`. Unmutated base run: `450 passed, 1 skipped, 7 deselected, 2 warnings in 25.59s`. No mutant committed, no production code changed, no model calls; `git status` clean afterwards.
- Result: **87 tried, 49 killed, 38 survived, 0 not applied** (26 L, 37 D, 16 O, 2 R, 5 C, 1 F). No new tests written in this pass (the coordinator asked for the classification).
- Survivors, the mutant, and the verdict (E equivalent, NE near-equivalent, G real gap in the tests):
  1. L1 `HEADING` without `^`/`$`. G: a prose line that starts with "Bezeichnungen" or "Legende" opens a legend; the prose test's line starts with "Die".
  2. L5 `HEADING_SHARE` 0.9 -> 2.0 (the legend never ends at the next heading). NE on the synthetic and Berlin pages (no label-shaped word after `Messtechnik`); G for a page with a table after its legend.
  3. L6 a heading with no entries keeps its page number. G: no test has a legend heading without labels (`page` should then be None).
  4. L7 `LINE_TOLERANCE` 0 in `_lines`. NE: synthetic words share exact tops; real PDFs jitter, untested.
  5. L9 `_below` keeps every word under the heading. NE, like L5.
  6. L11 the label gap checked on the right side only. G: a short word ending a running-text line counts as a label; untested.
  7. L12 the `LBS` line not skipped. G: `test_legend.py` excludes `LBS` from its assertions (my assumption 6); add `"LBS" not in entries`.
  8. L20 the `summe` -> `Summenzähler` meter code removed. G: no legend wording names a Summe.
  9. L22 `fold` without umlauts. G: the synthetic wording is ASCII (`fuer`, `Verbraeuchen`); the real Berlin legend has `für`, `Verbräuchen`, and Sachsen's `Zähler`. An umlaut wording test would kill it.
  10. L24 the `sVE` meter code removed (Zsv then maps to `Bezug`). G: assumption 6 left Zsv open; pin `Zsv` -> `sVE`.
  11. L26 the generator wording code removed. NE: a `G` label returns its own code first; it matters only for an unknown label with generator wording.
  12. D4 no `Draft.document_hash.in_(other)`. NE: `not_in(own)` alone differs only for a draft whose document has no `source_document` row.
  13. D5 no `not_in(own)`. NE: differs only for the same bytes registered by two operators.
  14. D6 `order_by(Draft.id.desc())`. E: still deterministic; the order is the development agent's.
  15. D9 two attempts -> three. E: `if attempt:` raises on the second failure anyway.
  16. D17 labelled components cross-checked too. G: no test has a labelled component whose kind the page text doesn't name (it would be flagged wrongly).
  17. D18 the marker's footnote ignored (the whole page searched). G: the page where `*2)` is about something else (Berlin pp. 18, 22) is not tested (assumption 11).
  18. D21 footnote lines counted for markers. E: `_MARKER`'s lookahead already skips `*2)`.
  19. D22 `_MARKER` without its lookaheads. NE: `_FOOTNOTE` filtering already drops footnote lines; but a reference like `PV-Anlagen *2)` on a continuation line (Berlin p. 22) would count, untested.
  20. D24 no `next_step` on an invalid result. NE: the tool description already names `render_region` and dpi, which the test accepts.
  21. D26 meter labels not de-spaced (`Z 1`). G: no reply with inner spaces.
  22. D27 `upstream` not de-spaced. G: as D26.
  23. D28 no ```json fence parsing. G: no fenced reply in the tests (it would cost a re-prompt).
  24. D29 no "one JSON object" check. E: a list fails `model_validate` as `ValueError` anyway.
  25. D31 no check of the prompt's sections. NE: a missing section raises `KeyError` -> `tool_failed`; only the message differs.
  26. D33 the footnotes not sent to the model. NE: page text in the prompt is optional (assumption 14); nothing asserts it.
  27. D36 `attached_to` not de-spaced. G: as D26.
  28. D37 the `SV` kind words removed. G: no unlabelled SV in the cross-check tests.
  29. O2 a ref without `blob:sha256:` still goes to `store.get`. NE: the memory store raises `KeyError`; a Storage store would ask its own bucket, never a model URL.
  30. O5 operator from the task instead of the document row. NE in the tests (task and document agree); the selector itself is tested on the document rule.
  31. O13 the whole page's text instead of the region's. G: no sidebar or neighbouring-concept text with a marker or kind word on the synthetic pages (SachsenNetze has two concepts per page).
  32. O14 `with_vision` drops `render_max_pixels`. G (a real bug class): a `DocumentOps` with its own pixel cap loses it when the runner adds the vision client.
  33. O15 no "no vision client" check. E: `None.vision` gives `tool_failed` anyway; only the message differs.
  34. R2 the runner always replaces the vision client. G: no test passes `DocumentOps(vision=...)` to `execute_run` without a registry.
  35. C3 the item's running cost leaves out the tool spend (the turn's cost keeps it). G: the item cost limit with a vision call is untested (the run limit test passes).
  36. C4 no charge when a tool error escapes the step. G: untested.
  37. C5 no `_TOOL_SPEND.reset`. NE: the next step sets a new list; only a `charge` outside the loop after a step would append to a dead list.
  38. F1 the default pixel cap 12 MP -> 50 MP. G (minor): no test pins the default.
- Tally by survivor number: **E 5** (14 D6, 15 D9, 18 D21, 24 D29, 33 O15); **NE 13** (2, 4, 5, 11, 12, 13, 19, 20, 25, 26, 29, 30, 37); **G 20** (1, 3, 6, 7, 8, 9, 10, 16, 17, 21, 22, 23, 27, 28, 31, 32, 34, 35, 36, 38).
- Follow-up (the coordinator's ruling, 30.11.2026: close the 20 gaps, tests only): `test_legend_mutants.py` (L1, L5/L9, L6, L11, L12, L20, L22 with `für`/`Verbräuchen`/`Zähler`, L24), `test_diagram_mutants.py` (D17, D18, D26/D27/D36, D28, D37, O14, F1) and `test_diagram_wiring_mutants.py` (O13, R2, C3, C4; database). All 19 tests pass on the current code (`19 passed in 2.08s`), so none marks a bug: O14 and R2 are covered, not broken. Each of the 20 gap mutants and L5, L9 re-applied against the three files: **22 tried, 22 killed**. After it: **87 tried, 71 killed, 16 survived** (5 E, 11 NE: 2 L5 and 5 L9 now killed; the 20 G all killed).

## Next steps

1. Review agent: PR #244 once its checks are green.
2. Coordinator: the 16 remaining survivors of the MKC-26 mutation pass (5 equivalent, 11 near-equivalent).
3. Coordinator: the old remote branch `mkc-26-diagram-reading` (it still ends at `1ed6dde`).

## Recent log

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
