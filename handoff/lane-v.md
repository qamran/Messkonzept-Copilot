# Lane V: extractor faults of Berlin run 3 (MKC-655)

**Last updated:** 10.12.2026, 23:02

Only this lane's agents write this file; the coordinator keeps `internal/HANDOFF.md` (outside git, decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-655` (#655, the extractor: note under the diagram, printed band labels, no duplicate meters)
- **Branch and worktree:** `mkc-655-extractor-faults` in `mkc-lanes/lane-v`, cut from `main` `9578a7d`
- **Owns:** `backend/src/mkc/extraction/` (prompts and post-processing for the three faults), the new tests `backend/tests/extraction/test_mkc655_*.py`, this file
- **Decision numbers:** the lane's block from the coordinator (a decision row only if the prompt contract changes)
- **Status doc:** never edited by a lane (decision 142); the lane's state and its facts for the coordinator's status-doc section go in this file

## In progress

- `MKC-655` (`#655`): the test agent wrote the red acceptance tests, one file per fault (below). Next: the development agent builds against the pinned interfaces.

### Red tests and pinned interfaces

No live call, no PDF: synthetic pages from `tests/extraction/conftest.py` (`layout_pdf`) and the `validate_draft` bench of `tests/extraction/diagrams.py`.

1. **Fault 1, the unnumbered note under the diagram** (`backend/tests/extraction/test_mkc655_note_under_diagram.py`). Cause: `text._footnotes` keeps only `*n)` lines. Pinned: `read_page` / `extract_text` return the note in `TextFields.footnotes`, verbatim, as its own entry, wrapped lines joined with one space, in page order (the note under the diagram before `*1)`); diagram labels, title, bullets and sidebar stay out (`footnotes == [NOTE, *FOOTNOTES]`). This follows the `gold_draft.v2` rule: one entry per unmarked note paragraph. No schema change.
2. **Fault 2, invented band labels** (`backend/tests/extraction/test_mkc655_band_labels.py`). Cause: `tables._meter_rows` drops the kVA header row, so the model gets cells without their bands. Pinned:
   - `tables.Row.bands: list[str]`: a `meter_tech` row's power-band headings as printed, one per cell; `[]` for an `lbs` row; in `model_dump()`, so in the `extract_tables` tool result. Raise `operations.TABLES_VERSION` (the cached rows change).
   - `validate.band_errors(draft, printed: set[str]) -> list[dict]`: one error `band_not_printed` (field `band`) per distinct `meters[].types[].band` that is none of `printed`, whitespace ignored. `printed` = the bands of the meter-tech rows whose `concepts` hold the item's concept key.
   - `validate_draft` runs it (the bench document prints no meter-tech table, so any drafted band is an error).
   - Worth a look: `MeterType.band`'s description still gives the example `'<= 100 kW'`, the kind of band the drafts invented; changing it changes `prompts/messkonzept_draft.schema.json` (re-export).
3. **Fault 3, the repeated "Z" meter** (`backend/tests/extraction/test_mkc655_repeated_meters.py`). The review form refuses two meters with one `label` (`frontend/src/lib/messkonzept.ts` `checkForm`). Pinned:
   - `MesskonzeptDraft` drops a meter that repeats an earlier one exactly (all fields equal), keeping the first and the order; so `SaveDraftArgs.draft` and the body `drafts.draft_body` stores hold it once. No schema field change.
   - `validate.repeated_label_errors(draft) -> list[dict]`: one error `meter_label_repeated` (field `label`) per label that differing meters share; `validate_draft` (so the queue's `check_draft`) reports it.
   - No committed JSON (gold, fixtures) holds a draft with a repeated meter label (checked 10.12.2026).

Red run (from `backend/`, `uv run pytest tests/extraction/test_mkc655_*.py -q -p no:cacheprovider`): 13 failed, 1 passed. The one green test (`test_the_other_fields_stay_as_they_were`) is a guard that title, applications and stated codes stay as they are once the note is read.

Notes for the development agent:

- `mypy` reports `band_errors` and `repeated_label_errors` as missing attributes until they exist; the tests import them inside the test functions, so collection works.
- Existing tests that must stay green: `test_tables.py::test_meter_tech_rows_correct` (compares `(page, concepts, label, cells)`, so a new `bands` field is compatible), `test_text.py::test_text_fields_of_a_concept_page` (`footnotes == FOOTNOTES` on a page with no note), the `validate_draft` suites.

## Next steps

1. The development agent builds the three fixes test-first against the pinned interfaces, updates this file, then the gate, the docs-fresh pass and the PR.

## Recent log

- **10.12.2026 23:02** Test agent: fault 3 red tests committed (`test_mkc655_repeated_meters.py`, 5 failed). All three files: 13 failed, 1 passed. Ready for the development agent.
- **10.12.2026 23:02** Test agent: fault 2 red tests committed (`test_mkc655_band_labels.py`, 6 failed).
- **10.12.2026 23:01** Test agent: fault 1 red tests committed (`test_mkc655_note_under_diagram.py`, 2 failed, 1 passed guard) and this file with the pinned interfaces of all three faults.
