# Lane V (next): the extraction contract (MKC-667)

**Last updated:** 11.12.2026, 00:48

Only this lane's agents write this file; the coordinator keeps `internal/HANDOFF.md` (outside git, decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-667` (#667, the extraction contract: field rules, `source.document` by the harness, the judge rubric), with its sub-issue `MKC-668` (#668, MKC-667.1: the note rule takes no drawing caption or label fragments)
- **Branch and worktree:** `mkc-667-extraction-contract` in `mkc-lanes/lane-v-next`, cut from PR #662's branch (`mkc-655-extractor-faults`, MKC-655) with PR #666's branch (`mkc-661-e6-judge-v2`, MKC-661) merged in, at `e92f6e2` (pipelining, AGENTS.md "Parallel lanes")
- **Depends on:** MKC-655 (PR #662: `Row.bands`, `band_not_printed`) and MKC-661 (PR #666: `e6_judge.v2`). The development agent starts only after both are merged and `main` is merged into this branch.
- **Owns:** the extraction system prompt (`backend/src/mkc/harness/prompts.py`), the model-facing `save_draft` schema, the `source.document` stamp on the save paths, the E6 judge's extraction rubric, the new tests `backend/tests/**/test_mkc667_*.py`, this file
- **Decision numbers:** 319 (`source.document` by the harness), 320 (`ME Δt 15` is a meter type), and one row for the prompt contract (number from the coordinator)
- **Status doc:** never edited by a lane (decision 142); the lane's state and its facts for the coordinator's status-doc section go in this file

## In progress

- `MKC-667` (`#667`): #662 and #666 are merged and `main` is merged in (`9c45f789`); the development agent builds against the pins below. #667 and #668 are `In progress` on the board.
- `MKC-668` (`#668`): built (a note line starts at the text column's edge); tests `backend/tests/extraction/test_mkc668_note_captions.py` (a caption under the drawing, overlapping label fragments, a caption above a note: no caption or fragment in `footnotes`; a note at the text column's edge with no `*n)` line stays, a green guard).

### Red tests and pinned interfaces

Sources: the prompt critique (`internal/prompt-review/101220262315-prompt-critique.md`, P2, P3, P4 items 1–2) and the Fable rulings (`internal/prompt-review/101220262327-rulings.md`, decisions 319 and 320). Where they differ, the rulings win. No live call, no PDF: scripted fakes and the synthetic meter-tech page of `tests/extraction/synthetic.py`.

1. **P3, the extraction system prompt** (`backend/tests/harness/test_mkc667_extract_system.py`).
   - `default_prompt("extract_system").version == "extract_system.v2"` and `mkc.harness.prompts.PROMPT_VERSION == "extract_system.v2"` (today `prompt_catalog._code` hard-codes `.v1`).
   - The field rules are a new **fixed** part after `SYSTEM_RULES`. `SYSTEM_TASK` stays the one editable part. `SYSTEM_TASK + SYSTEM_RULES` stays byte for byte as sent before (the E5 data rule does not move). `SYSTEM_PROMPT` equals the whole default text (the checkpoint resume uses it).
   - Key sentences pinned, whitespace normalised, no Δ glyph: the ruling-319 line (`operator` from the task, `source.page` the task's page, "Do not write `source.document`: the harness sets it."), the critique's P3 lines (footnotes verbatim, `meters`/`components` from read_diagram, each meter label once, `inferred` codes from the candidates, validate before save, remove a `band_not_printed` band), and the ruling-320 lines (`meters[].types` only from the meter_tech rows naming the concept, the row whose heading names the meter, one entry per cell with `bands`, no band or type from memory; a diagram type label is not recorded again in any field; `formulas` only what extract_text returns, `=`, else `[]`).
   - The scripted item loop sends these rules in its system message.
   - Version pins moved to v2: `tests/eval/test_prompt_versions_609_e4.py`, `_e6.py`, `_runs.py` (the last one is seeded data; green either way). `tests/models_admin/test_prompt_defaults.py`: `extract_system` leaves the whole-text hash table; a new test keeps `SYSTEM_TASK + SYSTEM_RULES` on the old hash.
2. **P4 items 1–2** (same file). `MeterType.band`'s example is `'bis 30 kVA'` in the model and the exported schema: a guard, already green from MKC-655. The `extract_tables` tool text holds "Call it with meter_tech to fill `meters[].types`" and "use only the rows that name this concept" (red).
3. **Decision 319, `source.document` by the harness.**
   - `backend/tests/harness/test_mkc667_source_document.py`: `SaveDraftArgs.model_json_schema()`'s `draft.source` has `page` only; a sent `source.document` is dropped, not refused; `Source.document` in `MesskonzeptDraft` stays required, description `"the document hash; set by the harness, never by the model"`. The real `save_draft` (draft row) and the baseline's `save_draft` (`RunMemory.approvals`) store `ToolEnv.document_hash`, for a missing value, `"dummy"` and another hash, and keep `source.page`.
   - `backend/tests/extraction/test_mkc667_validate_source.py`: `validate_draft` on a draft without `source.document` has no errors (the stamp comes before the schema check). The `"dummy"` case is a green guard.
   - `backend/tests/review/test_mkc667_edit_source.py`: a queue edit with `source.document` `"dummy"` or another hash stores the draft row's `document_hash`; the answer's `body_hash` is the stored body's hash.
   - `backend/tests/eval/test_mkc667_saved_draft_source.py`: `mkc.eval.runner._saved_draft(turns, document_hash)` returns the last successful save with `source.document == document_hash`. E6's extraction arm reads stored draft rows (`e6.harness_extract`), so the `save_draft` stamp covers it; `_saved_draft` is E1's path for edited items only.
   - A helper name (for example `stamp_source`) is not pinned; the tests go through the public paths.
   - Other paths checked by grep (`save_draft`, `.body =` in `backend/src/mkc`): `eval/e4_langgraph.py` uses `default_registry`'s `save_draft` (covered); `harness/commit.py` copies the stored, stamped body; the E5 case `eval/e5_cases.py` (line 299) sends `source.document`, which is then dropped and stamped, and asserts nothing on it. No existing test compares a stored or judged body whole with a sent `source.document` or `operator`, so none of them needs a change for 319 or P2.
4. **Decision 320, `ME Δt 15` is a meter type.** The rulings specify prompt rules only, no code check and no validate finding: pinned as the P3 lines above and the judge lines below. The gold fix (`stromnetz-berlin:11.1` `formulas` → `[]`) is in the eval DB and the gitignored gold files, not in the repo: no test.
5. **P2, the E6 judge's extraction rubric** (`backend/tests/eval/test_mkc667_judge_extraction.py`).
   - `build_messages(role, systems, outputs, context, prompt, *, meter_table=None)`: extraction outputs lose `operator`, `source` becomes `{"page": n}`, the caller's outputs are not changed; a `meter_table` tag holds the rows as given (`[]` when None; the caller filters by concept). LBS requests have no `meter_table`; extraction still no `structures`.
   - `e6_judge.meter_tables(gold, pdf_of)`: key `<operator>:<number>` → the `extract_tables(pdf, "meter_tech")` rows naming `<number>`, `model_dump(mode="json")` with `bands`; `[]` without a PDF.
   - `run_judge(..., tables=None)`: each extraction call sends `tables(key)`. `mkc eval e6-judge` passes `tables=e6_judge.meter_tables(gold, pdf_of)`.
   - The System part holds the P2 lines (do not grade `operator`/`source.document`, the three conventions, "`invented` is only for a value that appears in none of the sources.") and the ruling-320 judge lines; it names `meter_table` without angle brackets; the old "cannot check … `invented`, not `correct`" sentence is gone. The version is not pinned: `e6_judge.v2` changed in place or a new `e6_judge.v3` is the coordinator's call (the critique says v2; MKC-661 took v2 for the LBS rubric and says "The extraction task is unchanged").
   - Guards: the E5 suite (`tests/safeguards`, 113 passed) and the MKC-661 judge tests stay green.

## Next steps

1. Wait for PRs #662 and #666 to merge; merge `main` into this branch; then the development agent builds against the pins above.
2. The development agent re-exports `backend/prompts/messkonzept_draft.schema.json` if the stored model's description changes, and writes decision rows 319, 320 and the prompt-contract row.

## Recent log

- **11.12.2026 00:48** Development agent: P2 built as a new prompt version `e6_judge.v3` (the coordinator's ruling: a merged prompt file is never changed; `e6_judge.v2.md` is unchanged): the extraction rubric of the critique and ruling 320, `build_messages(..., *, meter_table=None)` drops `operator` and `source.document` and sends the `meter_table` tag, `meter_tables(gold, pdf_of)` (each PDF read once), `run_judge(..., tables=None)`, wired in `mkc eval e6-judge`; runbook updated. MKC-661's version pins moved to v3 (`test_e6_judge_pass.py`, `test_e6_judge_role.py`, `test_e6_judge_v2_661.py`). Judge tests (`tests/eval/test_e6_*.py`, `test_mkc667_judge_extraction.py`, `test_prompt_versions_609_e6.py`, `test_e3_judge.py`, `tests/models_admin`): 299 passed, 6 skipped.
- **11.12.2026 00:46** Development agent: decision 319 built: `ExtractedDraft` (`source` = page only, a sent `document` dropped) is `save_draft`'s model-facing draft; `stamp_source` (`harness/drafts.py`, a copy) sets the item's hash in `save_draft`, the baseline's `save_draft`, before `validate_draft`'s schema check, on a queue edit and in `runner._saved_draft(turns, document_hash)`. Schema re-exported (only `Source.document`'s description changes). Targeted run (106 modules naming a save path, the draft model or the registry, with `tests/safeguards`): 1016 passed, 1 skipped.
- **11.12.2026 00:40** Development agent: P4.2 built: the `extract_tables` tool text says to call it with meter_tech to fill `meters[].types` and to use only the rows that name this concept. `test_mkc667_extract_system.py`: 22 passed.
- **11.12.2026 00:40** Development agent: P3 built: `extract_system.v2` (`prompts.PROMPT_VERSION`; `prompt_catalog._code` takes the version from it) with the field rules as a fixed third part `SYSTEM_FIELDS` (catalogue part `Fields`) after `SYSTEM_RULES`. Prompt tests: 137 passed, 1 failed (P4.2, next commit).
- **11.12.2026 00:39** Development agent: MKC-668 built: a note line starts at the text column's left edge (the title's `x0`, within 2 pt); decision 308 (1) and the `text.py` docstring corrected. The 4 MKC-668 tests and the MKC-655 tests pass (19 passed). Code-only on the local Berlin PDF: of 26 regions only pages 25 and 33 change (to no note); the notes of pages 9, 10, 12, 13, 15, 17, 18, 22, 23 (and 16, 19, 30) stay.
- **11.12.2026 00:34** Development agent: red tests for MKC-668 committed (3 red, 1 green guard). Code-only check on the local Berlin PDF (no model call): page 25 reads its caption and page 33 its label fragments as a note; the real notes and the `*1` note of page 30 start at x0 56.64, the title's x0.
- **11.12.2026 00:08** Test agent: grep of the other save paths and of tests that could contradict the pins; findings under decision 319 above. No test changed.
- **11.12.2026 00:05** Test agent: red tests for P2 and the judge lines of decision 320 committed (`test_mkc667_judge_extraction.py`, 16 red, 1 green guard). Guards green: `tests/safeguards` (113 passed) and the MKC-661 judge tests.
- **11.12.2026 00:05** Test agent: red tests for decision 319 committed (`source.document` on every save path: `test_mkc667_source_document.py` 11 red, `test_mkc667_validate_source.py` 1 red and 1 guard, `test_mkc667_edit_source.py` 2 red, `test_mkc667_saved_draft_source.py` 5 red).
- **11.12.2026 00:05** Test agent: red tests for P3 and P4 items 1–2 committed (`test_mkc667_extract_system.py`, 21 red, the band guard green); version pins moved to `extract_system.v2`. No live call.
