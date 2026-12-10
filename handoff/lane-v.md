# Lane V: extractor faults of Berlin run 3 (MKC-655)

**Last updated:** 10.12.2026, 23:25

Only this lane's agents write this file; the coordinator keeps `internal/HANDOFF.md` (outside git, decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-655` (#655, the extractor: note under the diagram, printed band labels, no duplicate meters)
- **Branch and worktree:** `mkc-655-extractor-faults` in `mkc-lanes/lane-v`, cut from `main` `9578a7d`
- **Owns:** `backend/src/mkc/extraction/` (prompts and post-processing for the three faults), the new tests `backend/tests/extraction/test_mkc655_*.py`, this file
- **Decision numbers:** 307–309 (coordinator; 307 band warning, 308 the model-facing contract, 309 repeated meters)
- **Status doc:** never edited by a lane (decision 142); the lane's state and its facts for the coordinator's status-doc section go in this file

## In progress

- `MKC-655` (`#655`): the development agent builds against the pinned interfaces. Done: all three faults and decision rows 307–309 (design section 18). Next: the PR; then the review. The final evals must measure the new model-facing contract (decision 308).

### Red tests and pinned interfaces

No live call, no PDF: synthetic pages from `tests/extraction/conftest.py` (`layout_pdf`) and the `validate_draft` bench of `tests/extraction/diagrams.py`.

1. **Fault 1, the unnumbered note under the diagram** (`backend/tests/extraction/test_mkc655_note_under_diagram.py`). Cause: `text._footnotes` keeps only `*n)` lines. Pinned: `read_page` / `extract_text` return the note in `TextFields.footnotes`, verbatim, as its own entry, wrapped lines joined with one space, in page order (the note under the diagram before `*1)`); diagram labels (also a label of several words inside the diagram's frame), title, bullets and sidebar stay out (`footnotes == [NOTE, *FOOTNOTES]`). This follows the `gold_draft.v2` rule: one entry per unmarked note paragraph. No schema change. The note's wording is shaped like the Berlin gold's unmarked notes; the layout is assumed, not a replay.
2. **Fault 2, invented band labels** (`backend/tests/extraction/test_mkc655_band_labels.py`). Cause: `tables._meter_rows` drops the kVA header row, so the model gets cells without their bands. Pinned:
   - `tables.Row.bands: list[str]`: a `meter_tech` row's power-band headings as printed, one per cell; `[]` for an `lbs` row; in `model_dump()`, so in the `extract_tables` tool result. Raise `operations.TABLES_VERSION` (the cached rows change).
   - `validate.band_warnings(draft, printed: set[str]) -> list[dict]`: one **warning** `band_not_printed` (field `band`) per distinct `meters[].types[].band` that is none of `printed`, whitespace ignored. `printed` = the bands of the meter-tech rows whose `concepts` hold the item's concept key. With `printed` empty it finds nothing.
   - `validate_draft` runs it: a document with a meter-tech row for concept 3 flags an invented band as a warning (not an error); a document with no meter-tech table flags nothing.
   - Why a warning and only with printed bands: saved drafts of other operators carry kW and A bands (`<= 30 kW (44 A)`, `> 60 A bis 100 A`, `Wandler`) from tables `extract_tables` does not read (it needs a kVA band row); an error there would make valid drafts invalid. The coordinator ruled a warning (decision 307).
   - Done: `MeterType.band`'s description now names the band as printed (`'bis 30 kVA'`), not `'<= 100 kW'`; `prompts/messkonzept_draft.schema.json` re-exported (decision 308).
3. **Fault 3, the repeated "Z" meter** (`backend/tests/extraction/test_mkc655_repeated_meters.py`). The review form refuses two meters with one `label` (`frontend/src/lib/messkonzept.ts` `checkForm`). Pinned:
   - `MesskonzeptDraft` drops a meter that repeats an earlier one exactly (all fields equal), keeping the first and the order; so `SaveDraftArgs.draft` and the body `drafts.draft_body` stores hold it once. No schema field change.
   - `validate.repeated_label_errors(draft) -> list[dict]`: one error `meter_label_repeated` (field `label`) per label that differing meters share; `validate_draft` (so the queue's `check_draft`) reports it.
   - No committed JSON (gold, fixtures) holds a draft with a repeated meter label (checked 10.12.2026). The saved drafts of Berlin concepts 6 to 6.3 held four identical `Z` meters each, so the exact-repeat test replays the fault.

Red run (from `backend/`, `uv run pytest tests/extraction/test_mkc655_*.py -q -p no:cacheprovider`): 13 failed, 2 passed. The two green tests are guards: `test_the_other_fields_stay_as_they_were` (title, applications and stated codes stay as they are once the note is read) and `test_validate_draft_leaves_bands_alone_without_a_meter_table`.

Notes for the development agent:

- The tests import `band_warnings` and `repeated_label_errors` inside the test functions, so collection works before they exist.
- Existing tests that must stay green: `test_tables.py::test_meter_tech_rows_correct` (compares `(page, concepts, label, cells)`, so a new `bands` field is compatible), `test_text.py::test_text_fields_of_a_concept_page` (`footnotes == FOOTNOTES` on a page with no note), the `validate_draft` suites.

## Next steps

1. Open the PR (`Closes #655`), set #655 to `Testing`; the review agent reviews it.

## Recent log

- **10.12.2026 23:25** Development agent: docs-fresh pass: the band ruling and the band description marked done in the pinned interfaces. `pr_docs_report.py --base origin/main` passes (one warning: the backlog has no MKC-655 line, the coordinator's). Next: push, the PR, #655 to `Testing`.

- **10.12.2026 23:25** Development agent: decision rows 307 (band warning), 308 (the model-facing contract: note in `footnotes`, `bands`, the band description, two new findings; no prompt text change) and 309 (repeated meters). `tests/eval`, `tests/harness`, `tests/api`: 1413 passed, 3 skipped. The selector picks 544 modules (`draft.py` is shared), so no `pre_pr.sh` (decision 303).

- **10.12.2026 23:21** Development agent: fault 1 green: `read_page` reads the region's graphics (`page_graphics`) and puts each unmarked note paragraph below the drawing and above the first `*n)` line into `footnotes`, in page order; no graphics, no note. `tests/extraction`, `tests/review`, `tests/gold`: 894 passed, 4 skipped. Not checked on the real Berlin layout (no live call, no PDF).

- **10.12.2026 23:18** Development agent: fault 2 green: `tables.Row.bands` (one printed band per cell), `validate_draft` runs `band_warnings` on the concept's meter-tech rows (cached as `tables.v2`); `MeterType.band`'s description no longer gives `'<= 100 kW'` (schema re-exported).

- **10.12.2026 23:17** Development agent: fault 3 green (`MesskonzeptDraft` drops exact repeats; `repeated_label_errors` in `validate_draft`); `band_warnings` added to `validate.py`, not yet run by `validate_draft`. `tests/extraction` and `tests/review`: 5 failed (the open faults 1 and 2), 750 passed, 4 skipped.

- **10.12.2026 23:06** Test agent: fault 2 pin narrowed to a warning (`band_warnings`, only when the concept has meter-tech rows; other operators' saved drafts carry kW and A bands), with a real meter-tech table in the `validate_draft` test; fault 1 fixture gets a label of several words inside the frame. All three files: 13 failed, 2 passed.
- **10.12.2026 23:02** Test agent: fault 3 red tests committed (`test_mkc655_repeated_meters.py`, 5 failed). All three files: 13 failed, 1 passed. Ready for the development agent.
- **10.12.2026 23:02** Test agent: fault 2 red tests committed (`test_mkc655_band_labels.py`, 6 failed).
- **10.12.2026 23:01** Test agent: fault 1 red tests committed (`test_mkc655_note_under_diagram.py`, 2 failed, 1 passed guard) and this file with the pinned interfaces of all three faults.
