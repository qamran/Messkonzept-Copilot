# Lane B: Advisor

**Last updated:** 06.12.2026, 23:06

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md`. Times are local time from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-36` (done, PR #196) → `MKC-37` (done, PR #306) → `MKC-38` (done, PR #312) → `MKC-313` (done, PR #314; production makes live model calls, a small infra fix the coordinator gave this lane) → `MKC-315` (done, PR #316) → `MKC-317` (done, PR #357) → `MKC-311` (done, PR #378) → `MKC-39` (done, PR #426) → `MKC-393` (done, PR #480) → `MKC-488` (wave 13, Testing: PR #509, round 2)
- **Branch and worktree:** `mkc-488-review-editable-key` in `mkc-lanes/lane-b`, cut from `main` `b01c0d7`
- **Owns:** `backend/src/mkc/advisor/`, the advisor API routes (`/api/advisor/*`), the advisor UI pages and components (`frontend/src/pages/AdvisorPage*`, `frontend/src/pages/AdvisorRulesPage*`, `frontend/src/components/advisor/`, `frontend/src/lib/advisor*`)
- **Owns for MKC-488 (lane brief, ruling B4):** the review page and its components under `frontend/src/` (the records panel, `LabelForm`, `src/lib/catalogue.ts`), the backend revision API's key check and its tests (lane A's catalogue code only where that check lives), design section 18 rows 207–209, the backlog's MKC-488 entry, this file.
- **Owned for MKC-393 (done; lane brief, ruling 7):** the frontend review, rule and catalogue pages and components the items touch (`frontend/src/pages/**`, `frontend/src/components/**` as needed, `RequireAdmin`, `SignInPage`) and their tests; the backend only where item 1 or 5 needs it (`mkc/api/catalogue.py`, with a red test); the runbook only if an operator step changes; design section 18 rows 188–190; the backlog's MKC-393 entry; this file. `handoff/lane-b-next.md` is stale; leave it.
- **Decision numbers:** 207–209 (MKC-488, wave 13); 188–190 (MKC-393, wave 12); 146–148 (MKC-39, wave 11); 138 (MKC-311, wave 10); 121–123 (MKC-317, assigned by the coordinator, wave 9); 111–113 (MKC-38 used 111, MKC-315 112); 108–110 (MKC-37); MKC-36 used 65–66 (67 not used)
- **Status doc:** never edited by a lane (decision 142); the lane's state and its facts for the coordinator's status-doc section go in this file

## In progress

### MKC-488 (`#488`, review page: editable key for invalid records, exact labels; wave 13)

**State:** Testing again (round 2): review round 1 FAIL (comment 7456121095, F1) fixed per ruling B11 (`7f55bd2` red, `bf86c57` fix, `907d219` docs; the test agent's mutation pass on it: 6 of 6 killed, `0c16855`); the full gate on `1dea102` passed (exit 0, `4228 passed, 5 skipped, 24 deselected, 7 warnings in 680.71s (0:11:20)`); pushed; PR body updated (a "Review round 1 fixes" section); #488 and #501 back in Testing. Next: the round 2 review. Earlier: Testing (assigned to `qamran`; PR #509, opened 06.12.2026 11:19:49 CET, from GitHub `createdAt` 10:19:49Z). Branch `mkc-488-review-editable-key`, cut from `main` `b01c0d7`. The test agent's red tests are committed: `cd8ba54`, `5a3da87`, `56a91a9`, `28cb8d7`, `cae4341` (red head; no production file). The development agent's build is done (sub-issues #501 and #502, see "the build" below; head after the lane-file commit that follows `4645a3b`). The test agent's mutation pass is done (section "Mutation pass (MKC-488)"; 24 tried, 21 killed, 3 survived, all equivalent after one gap test). The coordinator merged `main` at `baf2449`. The full gate on `e30a61b` passed (exit 0, `4225 passed, 5 skipped, 24 deselected, 7 warnings in 693.04s (0:11:33)`); the branch was pushed and PR #509 opened; #488, #501 and #502 are in Testing. Next: the review. Sources: PR #480 review comments 7426434797 (note 4) and 7427020886; the MKC-393 follow-ups 1 to 3 below.

#### Coordinator rulings (lane brief MKC-488, 06.12.2026)

Rules for all lanes (AGENTS.md wins on anything not said here):

1. Read `AGENTS.md`, this file, the ticket (`gh issue view 488 -R qamran/Messkonzept-Copilot`) and the review comments it cites (`gh api repos/qamran/Messkonzept-Copilot/issues/comments/<id>`).
2. This file is the only restart file the lane writes. Its header names MKC-488. Update it in every commit. Times from `date` just before the commit, never estimated; numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc (`docs/241120261430-project-status.md`), another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency without asking the coordinator.
5. Commits: `MKC-488: <summary>`, short body, then `Refs: qamran/Messkonzept-Copilot#<issue or sub-issue>` directly above the `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` and `Claude-Session:` lines (no blank line between them). Check the owner is `qamran/`. Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install` (any `--hook-type commit-msg`). If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: from `<worktree>\backend`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_b uv run pytest <paths> -q -p no:cacheprovider`. Run only the tests needed; the full suite runs in the gate.
8. The gate queues: never run `bash scripts/pre_pr.sh` until the coordinator says this lane holds the gate slot. A docs-only gate needs no slot.
9. Board: each agent moves only its own ticket and sub-issues; everything assigned to `qamran`. Helper: the coordinator's board helper (scratchpad `board.sh`).
10. Questions go to the coordinator in the final report; never to the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (block 207–209), the matching ADR if any, the runbook if behaviour it describes changes, and the backlog's MKC-488 entry.

Role order (decision 162): the test agent's red tests; the development agent builds (sub-issues only if the ticket has more than one separable item, else "no sub-issues" with the reason), then reports "ready for mutation"; the test agent's mutation pass; the development agent, once it holds the gate slot: docs-fresh pass, one gate, PR body, `pr_docs_report.py --body`, push, PR, Testing.

Lane B rulings (decisions 207–209):

- B1. Item 1: the revise form lets the reviewer enter the key fields (concept number, operator, source document, page) when the record's own fields can't be read; the server checks the entered key against the record's `record_key` and refuses a mismatch (the existing revision API key check; extend it only as far as needed). No record needs a script to be revised. Tests for each listed bad shape (a string or list body, `number: ["3"]`, an object `operator`, `source: 5`).
- B2. Item 2: `marker()` returns "(inferred)" only for `inferred`, nothing extra for `stated`, and "provenance missing" for anything else.
- B3. Item 3: the progress line's invalid count updates after a revise without a reload.
- B4. Grants: the review page and its components under `frontend/src/` (the records panel, `LabelForm`, `src/lib/catalogue.ts`), the backend revision API's key check and its tests, design section 18 rows from 207, the backlog's MKC-488 entry, this file. Lane A's catalogue code only where the revision key check lives, nothing else.
- B5. Mutation pass: about 20 mutants (backend and frontend).

Coordinator answers to the test agent's questions (06.12.2026, at the start of the build):

- B6 (page check): option (a). A committed record's revision accepts the item's page or the stored readable page, and refuses any other page with 422, the same way `_check_key` treats the other key fields. `test_a_committed_record_refuses_a_page_other_than_its_items` stays.
- B7 (no `source_document` row, unreadable operator): such a record must still be revisable in the page (no invalid record needs a script). The entered operator is accepted when the key it forms with the other entered fields equals the record's `record_key` (if `record_key` carries the operator), or else when it matches the operator of the record's item/run; pick what the data model supports, record it as a decision (from 207) and add a red-first test.
- B8: B2 confirmed: `stated` stays "(stated)", `inferred` "(inferred)", anything else "provenance missing".
- B9: grant: the runbook bullet "Repair it by script" (`docs/251120261645-runbook.md`, around line 1217) and the lines next to it that item 1 makes stale.
- B10 (06.12.2026, with the mutation-pass order): decision 208's last resort (any registered operator when nothing else can be read) is accepted with its stated limit; the runbook "Refusals" bullet and the row 188 pointer edits are accepted.
- B11 (06.12.2026, after PR #509 review round 1 FAIL, comment 7456121095, F1): code fix. Every invalid record's revise form offers the key fields (or at least an editable page, whichever is smaller and consistent), filled from the stored key when readable; the server's existing key checks stay the guard. The test agent's guard test that pins a read-only key for a readable key changes, with the reason in the PR body. Red first: the three probe cases (stored page 99, 1, 2 on an imported invalid record, fixed to 3 through the page) in the backend and through `ReviewPage`. Also: note 1 (decision 207's known limit: no task page and an unreadable stored page give an empty allowed page set, not produced by the product), note 3 (a pointer on row 140 to 207), note 4 (the PR body says `messkonzept.key.test.ts` was never seen red). Then a small mutation pass (at most 6 mutants) before the gate; no full gate, no push, no merge of `main` until then.
- The two older tests that pin the old behaviour (`ReviewPage.records.invalidScript.test.tsx`, `catalogue.marker.test.ts`) change with a reason for the PR body. The red commit `5a3da87` (235 lines) is disclosed in the PR body.

#### MKC-488: the build (development agent, 06.12.2026)

- **Sub-issues:** #501 (MKC-488.1, item 1: the editable key, the page check B6, the operator B7, the runbook B9) and #502 (MKC-488.2, items 2 and 3: the provenance marker and the live count). Two, because item 1 spans the backend check, the form and the runbook, while items 2 and 3 are small frontend-only label and count fixes that stand alone. Both assigned to `qamran`, on the board, linked to #488, In progress.
- **Item 2 (#502):** `marker(provenance: unknown)` gives "(stated)", "(inferred)" or "(provenance missing)" (decision 209).
- **Item 3 (#502):** `RecordsPanel` counts a record as invalid by its detail when the page has loaded it (`details[key].invalid`), else by the list's flag; the list item and the progress line use the same rule (decision 209).
- **Own red tests (#501):** `backend/tests/catalogue/test_revise_key_fallbacks.py` (9; B6 and B7): seen red `5 failed, 4 passed in 9.35s` (the four green are guards: a committed record keeps its stored readable page or takes its item's page; another operator than the item's is refused; a document row wins over the fallbacks).
- **Item 1 backend (#501), `mkc/harness/revise.py`:** `_check_page` (decision 207, B6): a committed record's `source.page` is its item's task page or the stored body's readable page, else 422 `record_key_mismatch` naming `source.page` and the allowed pages; an imported record keeps decision 140 (1). `_operators` (decision 208, B7): the document row's, the stored body's and the item's task `operator_id`; if none can be read, the readable operators of the other records of the same document; if none, every id of the `operator` table (and, since `ac4f898`, of the allow-list; below). `tests/catalogue`: `2 failed, 202 passed in 44.50s` (only the docs tests, rows 207–209 not written yet).
- **Item 1 frontend (#501):** `lib/messkonzept.ts`: `KeyEntry` (four texts), `keyEntryOf` (the stored body's readable parts, else the list entry's concept key and document hash; operator and page empty), `checkKey` (`key.*` paths; the page a whole number of at least 1), `withKey`; own test `frontend/src/lib/messkonzept.key.test.ts` (18). `LabelForm` gains the optional `keyEntry` prop: four labelled fields ("Operator", "Concept number", "Source document", "Source page") in place of the read-only `label-source` list; without it the queue, gold and blind pages are unchanged. `RecordsPanel`: `BY_SCRIPT` and `revisable` go; every record offers "Revise"; an invalid record whose key couldn't be read (`keyReadable` false) got the key fields (until the round 1 F1 fix: now every invalid record does; see the "Round 1 F1 fix" bullet below); save sends `withKey(toLabel(form), key)`.
- **Docs:** design section 18 rows 207 (item 1, B1 and B6), 208 (the operator, B7) and 209 (items 2 and 3); row 188 gains a closing pointer to 207 (it named the editable key as a follow-up). The backlog's new `### MKC-488:` entry. The runbook (ruling B9): the MKC-393 section's intro, "Revise it in the page" and the "Repair it by script" bullet (now "Enter its key", with the operator rule of decision 208); the MKC-288 "Refusals" bullet names the committed page check (decision 207). No ADR covers decision 140 (none in `docs/adr/`).
- **Decision 208, the allow-list (after the advisor's note):** the `operator` table is filled only by a fetch, so a restored database may have no row; the last resort takes the `operator` table's ids and the allow-list's (`load_operators()`, `operators.yaml`). Red first: `test_an_empty_operator_table_falls_back_to_the_allow_list` (`operator 'sachsennetze' is not this record's ()`), `0a2574d`; fix `ac4f898`. Row 207 names its known limit (an item task without a readable page allows only the stored page; `mkc run start` always writes one).
- **"Show JSON" with an entered key:** `LabelForm`'s JSON shows `withKey(toLabel(value), key)` when `keyEntry` is set (it showed the form's empty key). Red first: `frontend/src/components/review/LabelForm.keyEntry.test.tsx` (1), `Tests  1 failed (1)`; fix `4645a3b`.
- **Own tests written after the code (never seen red):** `frontend/src/lib/messkonzept.key.test.ts` (18; `ecc8108`, with the helpers). The rest were seen red first: `test_revise_key_fallbacks.py` (9 at `29eb7f3`: `5 failed, 4 passed`; the 10th at `0a2574d`: `1 failed, 9 passed`), `LabelForm.keyEntry.test.tsx`.
- **Over 200 lines (to disclose; `python scripts/commit_report.py b01c0d7`):** the test agent's `5a3da87` (235) and the development agent's `29eb7f3` (218, the red tests for B6 and B7).
- **Green run (06.12.2026, at `4645a3b`):** from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_b uv run pytest tests/catalogue -q -p no:cacheprovider`: `205 passed in 49.23s`; `ruff check .`: `All checks passed!`; `ruff format --check .`: `667 files already formatted`; `mypy`: `Success: no issues found in 133 source files`. From `frontend/`: `npx vitest run`: `Test Files  114 passed (114)`, `Tests  652 passed (652)`; `npm run typecheck` and `npm run lint` pass. Markdown lint on the four touched docs: `Summary: 0 error(s)`; every `scripts/check_*.py` passes (at `13363b5`). The five MKC-488 red files of the test agent are unchanged against `cae4341` (`git diff cae4341 HEAD` on them is empty).
- **Round 1 F1 fix (ruling B11):** `RecordsPanel` gives every invalid record the key fields (`keyed = record.invalid`), filled by `keyEntryOf` from the stored key where readable; the server's checks are unchanged and stay the guard. Red: `frontend/src/pages/ReviewPage.records.readableKeyPage.test.tsx` (3), `Tests  3 failed (3)`; backend guard `backend/tests/catalogue/test_revise_readable_key_page.py` (3, green before and after). Changed test agent test (reason for the PR body): `ReviewPage.records.editableKey.test.tsx`, the guard "an invalid record whose key is readable" pinned a read-only key; it now pins the four key fields filled from the stored key (F1: a readable key can hold a wrong page only the page field can fix). Docs: row 207 (1) for every invalid record, a line on a valid committed record's wrong page (note 2), the known limit's empty page set (note 1); row 140 points to 207 (note 3); the runbook's "Check or enter its key"; the backlog's "As built". Note 4 goes in the PR body.
- **Coordinator merge of `main`:** `baf2449` (06.12.2026 11:05, from `git log -1`), PRs #503 to #506 merged into the branch by the coordinator (design rows 201–215 in number order; the backlog keeps MKC-486, 490, 497 before MKC-488; code without conflicts).
- **Changed older tests (reasons for the PR body):** `frontend/src/lib/catalogue.marker.test.ts` (MKC-41): `''`, `Stated`, `printed`, `derived` now read "(provenance missing)", not "(inferred)" (item 2 changes that); its safety point (never stated) still holds. `frontend/src/pages/ReviewPage.records.invalidScript.test.tsx` (MKC-393, the development agent's own): it pinned "can only be repaired by script" and no "Revise" for the five shapes, the state item 1 removes; it now pins the listing as invalid, no script text, "Revise", and the key fields filled from the list entry (concept number `3`, the document hash).

#### Mutation pass, round 1 fix (MKC-488) (test agent, 06.12.2026)

6 hand mutants on `907d219` (decision 162, at most 6; the F1 fix `bf86c57`: the `keyed` condition and the key fields' prefill from a readable key), one at a time, each applied and reverted with `git checkout`, never committed (driver: the scratchpad's `mut488/r1.py`). Killed means `npx vitest run src/lib/messkonzept src/components/review src/pages/ReviewPage.records` (from `frontend/`) fails. Baseline: `Test Files  17 passed (17)`, `Tests  122 passed (122)`.

| Mutant | What it changes | Result |
|---|---|---|
| R1 | `keyed = record.invalid && !keyReadable(body)` (the round 1 code) | killed, `Tests  4 failed \| 118 passed (122)` |
| R2 | `keyed = true` (key fields for valid records too) | killed, `Tests  1 failed \| 121 passed (122)` |
| R3 | `keyed = false` (no key fields) | killed, `Tests  25 failed \| 97 passed (122)` |
| R4 | the prefill ignores the stored body (`keyEntryOf({}, ...)`) | killed, `Tests  8 failed \| 114 passed (122)` |
| R5 | the stored operator not prefilled | killed, `Tests  9 failed \| 113 passed (122)` |
| R6 | the stored page not prefilled | killed, `Tests  9 failed \| 113 passed (122)` |

Tried 6, killed 6, survived 0; no gap tests needed. No real bug found; no production file changed.

#### Mutation pass (MKC-488) (test agent, 06.12.2026)

24 hand mutants on `5e128a6` (ruling B5), one at a time, each applied and reverted with `git checkout` (never committed; the driver stays in the scratchpad). Killed means the run fails.

- Backend run (from `backend/`, lane DB): `uv run pytest tests/catalogue/test_revise_key_mutation_gaps.py tests/catalogue/test_revise_entered_key.py tests/catalogue/test_revise_key_fallbacks.py tests/catalogue/test_revise_rulings.py tests/catalogue/test_revise_mutants.py tests/catalogue/test_revise_record.py tests/catalogue/test_revise_checks.py -q -p no:cacheprovider -x` (the gap file added after the first run). Baseline: `pytest tests/catalogue -q` `205 passed in 51.78s`.
- Frontend run (from `frontend/`): `npx vitest run src/lib/messkonzept src/lib/catalogue src/components/review src/pages/ReviewPage.records src/pages/CataloguePage`. Baseline: `Test Files  21 passed (21)`, `Tests  155 passed (155)`.

| Mutant | Where | What it changes | Result |
|---|---|---|---|
| B01 | `_page` | no `bool` guard (`true` counts as page 1) | survived (`90 passed`); killed by the gap test (`1 failed`) |
| B02 | `_page` | page 0 accepted | survived (E) |
| B03 | `_operators` | the record's own operators ignored | killed |
| B04 | `_operators` | siblings include the record itself | survived (E) |
| B05 | `_operators` | the allow-list left out of the last resort | killed |
| B06 | `_operators` | the `operator` table left out of the last resort | killed |
| B07 | `revise_record` | `_check_page` never called | killed |
| B08 | `_check_page` | the stored page not allowed | killed |
| B09 | `_check_page` | the item's page not allowed | killed |
| B10 | `_operators` | the item's task operator left out | killed |
| B11 | `_text` | an empty string accepted | survived (E) |
| F01 | `marker()` | `INFERRED` (any case) reads "(inferred)" | killed |
| F02 | `keyEntryOf` | no concept-key fallback for the number | killed |
| F03 | `keyEntryOf` | no document-hash fallback | killed |
| F04 | `keyEntryOf` | stored page 0 prefilled | killed |
| F05 | `checkKey` | an empty operator passes | killed |
| F06 | `checkKey` | page 0 passes | killed |
| F07 | `checkKey` | the page pattern unanchored (`1.5` passes) | killed |
| F08 | `withKey` | the page sent as a string | killed |
| F09 | `withKey` | the operator sent untrimmed | killed |
| F10 | `RecordsPanel` | key fields for every invalid record (readable key too) | killed |
| F11 | `RecordsPanel` | the count from the list flag only (the old bug) | killed |
| F12 | `LabelForm` | no `aria-invalid` on a key field | killed |
| F13 | `RecordsPanel` | `checkKey` not run before Save | killed |

Tried 24, killed 21, survived 3 (B02, B04, B11, all equivalent); B01 survived the first run and is killed by the gap test.

- B02 (E): the revised body's page is a `StrictInt` with `ge=1` (`MesskonzeptDraft`), so a 0 in the allowed set can never match.
- B04 (E): the siblings are read only when the record's own stored operator can't be read, so adding the record itself adds no operator.
- B11 (E): `_operators` drops empty values itself (`if o`), so `""` never becomes an allowed operator.

Gap tests: `backend/tests/catalogue/test_revise_key_mutation_gaps.py` (2): a stored page of JSON `true` is no page (a committed record still refuses page 1; kills B01); a stored `operator: ""` falls back to a registered operator (a guard for decision 208; B11 stays equivalent). On the real code: `2 passed in 3.35s`; `ruff check` and `ruff format --check` pass. No real bug found; no production file changed.

#### MKC-488: for the status doc (the coordinator writes it)

- MKC-488 (lane B, wave 13): every invalid catalogue record is revised in `/review`; its form gets the key as four fields, filled from the stored key where it can be read, checked by the server (a committed record's page too); the operator falls back to the item, the document's other records, then the registered operators. `marker()` reads "(provenance missing)" for anything but `stated` or `inferred`; the progress line's invalid count follows a revise. Decisions 207 to 209. No live call, no spend, no migration, no new dependency.

#### MKC-488: for the coordinator (development agent; answered by B10)

1. Decision 208's last resort (any registered operator: the `operator` table or `operators.yaml`) goes beyond B7's two options (the record key carries no operator; an imported record has no item or run). Please confirm.
2. The runbook's MKC-288 "Refusals" bullet (outside the bullet B9 names) gained the committed page check, since the behaviour it describes changed (brief rule 11).
3. Design row 188 (MKC-393, lane B) gained a closing pointer to decision 207 (it called the editable key a follow-up).

#### MKC-488 red tests (test agent, 06.12.2026)

Five new test files; no existing test and no production file changed. `5a3da87` has 235 lines (over 200, to disclose in the PR).

- `backend/tests/catalogue/test_revise_entered_key.py` (35, item 1; `cd8ba54`): the five stored shapes of B1 (`"a string"`, `["a", "list"]`, `number: ["3"]`, `operator: {"id": "x"}`, `source: 5`). Guards (green today): the right entered key (number `3`, the document's operator, the document hash) gives 200 and one history row, for an imported record and a committed one (10); a wrong number, operator or document gives 422 `record_key_mismatch` and changes nothing (15); an imported record's page the document lacks gives 422 `page_not_in_document` (5). Red: a committed record (with an item) refuses a page other than its item's page (page 1 instead of 3): 422 and nothing changed (5).
- `frontend/src/pages/ReviewPage.records.editableKey.test.tsx` (24, item 1; `5a3da87`): per shape, the card offers "Revise" and no "repaired by script" (5); the form has the four key fields, editable (5); "Save revision" posts the entered key (`number`, `operator`, `source: {document, page}` with a numeric page) with `If-Match` = the 409's `body_hash`, then the card shows the record and the list item is no longer invalid (5); a 422 `record_key_mismatch` shows its code and message, the form stays open with the entered value (1); an empty operator, concept number or source document, an empty page or page 0 sends nothing and marks the field `aria-invalid="true"` (5). Guards (green today, 3): no key field and the `label-source` list in a valid record's revise form, in the form of an invalid record whose key is readable, and in `LabelForm` as the queue, gold and blind pages render it.
- `frontend/src/lib/catalogue.marker.provenance.test.tsx` (11, item 2; `56a91a9`): `marker('stated')` is `(stated)` and `marker('inferred')` is `(inferred)` (guard); `''`, `Stated`, `INFERRED`, `printed`, `derived`, `undefined`, `null`, `5` read "provenance missing" and neither "stated" nor "inferred" (8); through `OperatorConcepts` and `ComparisonTable` (2).
- `frontend/src/pages/ReviewPage.records.liveCount.test.tsx` (3, item 3; `28cb8d7`): with readable-key invalid records (revisable today), "1 committed record, 1 invalid" becomes "2 committed records" after the revise; "1 committed record, 2 invalid" becomes "2 committed records, 1 invalid"; a refused revise (422) keeps "1 committed record, 1 invalid" (guard).
- `backend/tests/catalogue/test_review_key_docs.py` (2; `56a91a9`): design section 18 rows 207–209 each name MKC-488 or "not used" (at least one MKC-488); the backlog has one `### MKC-488:` entry naming 207.

Red run (06.12.2026, 08:40, on the committed files):

- From `backend/`: `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_b uv run pytest tests/catalogue/test_revise_entered_key.py tests/catalogue/test_review_key_docs.py -q -p no:cacheprovider`: `7 failed, 30 passed in 8.86s`. Reasons: `assert 200 == 422` (the committed record stored page 1; 5 tests); no rows 207–209 and no `### MKC-488:` entry (2 tests).
- From `frontend/`: `npx vitest run src/lib/catalogue.marker.provenance.test.tsx src/pages/ReviewPage.records.liveCount.test.tsx src/pages/ReviewPage.records.editableKey.test.tsx`: `Test Files  3 failed (3)`, `Tests  33 failed | 5 passed (38)`. Reasons: `expected '(inferred)' to match /provenance missing/i`; the progress line still reads `1 committed record, 1 invalid`; the card reads "can only be repaired by script" and has no "Revise" button.
- `npx vitest run src/pages/ReviewPage src/pages/CataloguePage src/lib/catalogue src/components`: `Test Files  3 failed | 47 passed (50)`, `Tests  33 failed | 267 passed (300)` (only the new files fail).
- `npm run typecheck` and `npx eslint` on the three new files pass; `ruff check` and `ruff format --check` on the two Python files pass.

#### MKC-488 pinned interfaces (also in each test file's header)

- **Item 1, frontend:** an invalid record whose key can't be read (today's `keyReadable` false) offers "Revise". Its form has four editable key fields with these accessible names (exact, case-insensitive): "Operator", "Concept number", "Source document" (text boxes) and "Source page" (any input). Prefill is free (the tests clear and type each). Save posts `number`, `operator`, `source: {document, page}` (page a number) with `If-Match: "<the 409's body_hash>"`. A 422 with `errors` shows each code and message on the card (today's `Findings`), and the form stays open. Before sending, an empty operator, concept number or source document, or a page that is not a whole number of at least 1, sends nothing and sets `aria-invalid="true"` on that field. The key stays read-only (the `label-source` list, no key field) for a valid record, for an invalid record whose key is readable, and in `LabelForm` without a new prop.
- **Item 1, backend:** no API change for the key itself: `_check_key` already serves the entered key. New: a committed record (with an item) refuses a revision whose `source.page` is not its item's task page (422, nothing changed; the code and message are free). An imported record keeps decision 140 (1): its page must be in the document.
- **Item 2:** `marker(provenance)` gives `(stated)` for `stated`, `(inferred)` for `inferred`, and a text containing "provenance missing" (without "stated" or "inferred") for anything else; its return type widens.
- **Item 3:** the progress line counts a record as invalid only while the page still holds it as invalid: after a 200 revision it counts as committed; a refused revision changes nothing.

#### MKC-488: for the development agent

- **Existing tests that pin the old behaviour** (change each with a reason in the PR body):
  - `frontend/src/pages/ReviewPage.records.invalidScript.test.tsx` (5, MKC-393, the development agent's own): pins "can only be repaired by script", no Revise and no text box for the five shapes. Item 1 removes that state; the file goes or is rewritten.
  - `frontend/src/lib/catalogue.marker.test.ts` (1, MKC-41): pins `(inferred)` for `''`, `Stated`, `printed`, `derived`. Item 2 changes that to "provenance missing" (its safety point, "never stated", still holds).
  - `CataloguePage.test.tsx` asserts `(inferred)` only for real `inferred` codes; it should stay green. `recordBody.test.ts` tests `keyReadable`; it stays if the function stays.
- **Item 1 backend:** the page check fits `document_check` in `mkc/harness/revise.py` (the committed branch reads the item's task, which holds the page). That is lane A's catalogue code, but it is where the revision key check lives (ruling B4).
- **Item 1 frontend:** `RecordsPanel`'s `revisable` and `BY_SCRIPT` go; the list's `invalid` entry already carries `concept_key` and `document` (the hash), which can fill the form. The operator is not in the list entry or the 409. `checkForm` checks no key field today.
- **Item 1 tests, unrun half:** in `ReviewPage.records.editableKey.test.tsx` everything after the click on "Revise" has never run (it fails there today). `retype` clears each field and pastes the value (a typed 64-character hash risks vitest's default 5 s timeout). If a test fails there for a test-mechanics reason (a label, the meter helper), tell the test agent rather than changing it silently.
- **Item 3:** `RecordsPanel`'s count uses the list's `invalid` flag (`records`), which a revision does not update; `details[key].invalid` does.

#### MKC-488: open questions for the coordinator (test agent; answered by B6 to B9 above)

1. **The page check (red, beyond the key check):** the key includes the page (B1), but the server compares the body's page only for an imported record. For a committed record a mistyped page would be stored (probe: 200 with page 1 instead of 3; the item's task holds `page`, as `mkc run start` queues it). The red tests ask for a 422. Caveat: a committed record whose stored page is readable but differs from its item's page would then be refused while the form shows that page read-only, so it would need a script again (a valid one too). Two ways out: (a) allow the item's page or the stored body's readable page, like `_check_key` does for the other fields; (b) make the key editable for every invalid record and for such pages. The red tests fit both (their stored pages are 3 or unreadable; they send page 1). If the coordinator rules the page check out, the development agent drops `test_a_committed_record_refuses_a_page_other_than_its_items` with the reason. No existing `test_revise*.py` revises a committed record with another readable page.
2. **No operator to check against:** `_check_key` allows the document's operator (`source_document.operator_id`) or the stored body's. `mkc catalogue import` writes no `source_document` row, so an imported record whose document has no such row and whose stored operator can't be read has no allowed operator: every revision is refused, and it still needs a script. Not pinned by a test (needs a ruling: e.g. accept the operator only when a document row exists, or take it from another record of the same document).
3. **B2 wording:** "nothing extra for `stated`" is read as "`stated` stays `(stated)`". The tests pin that.
4. **Runbook:** `docs/251120261645-runbook.md` line 1217 ("Repair it by script", MKC-393 section) says unreadable-key records are repaired by script; item 1 makes that stale, and ruling B4 does not grant the runbook (brief rule 11 says the runbook follows changed behaviour). The development agent needs the grant for that bullet.

## Done earlier

### MKC-393 (done: PR #480 merged 05.12.2026 00:23, `7c25b82`; review and rule pages: Clerk ids and odd stored bodies, wave 12)

**State:** done: round 2 PASS (comment 7427020886), merged 05.12.2026 00:23 CET (`7c25b82`, from GitHub). Its follow-ups 1 to 3 are MKC-488. The state as it stood before the merge: PR #480 open (opened 23:30:52 CET, from GitHub, before the lane-file commit `c3ca959` of 23:33, which still said "PR opened right after this commit"); review round 1 FAIL (comment 7426434797, F1); the fix (`b5eaed2` red, `21811a5` fix, `0ba32ba` docs) and the test agent's round-1 mutation pass (section below) are in; the gate passed and the branch is pushed right after the last lane-file commit; #393 and #477–#479 go back to Testing right after the push; next: the round 2 review. The ticket spans lanes A and B; lane B builds all of it (lane A is idle). Sources: PR #378 review comment 7374180833 notes 2–3; PR #386 round 2 comment 7377517985 N5–N6; PR #386 round 1 comment 7376025508 N1.

#### Coordinator rulings (lane brief, 04.12.2026; decisions 188–190)

1. **Decision block 188–190.** Mark unused numbers "not used".
2. **Item 1:** the rule review page shows "Sent to review by" with MKC-311's name rule (decision 138), never the raw Clerk id. Red-first test (vitest, or the API if the name is resolved server-side; follow how MKC-311 did it).
3. **Item 2:** `RequireAdmin`'s bounce to `/sign-in` keeps the full path and query (`?rule=...`) as the return target, and the page returns there after sign-in. Red-first test.
4. **Item 3:** the read-only history view of catalogue records shows applications, formulas, footnotes and meter types like the current view (reuse its components). Red-first test.
5. **Item 4:** an earlier body that does not validate as a record shows "not a valid record" (with the raw JSON behind a "show" toggle) instead of a sparse record; `LbsCodes` never throws on a string `code` with an object `condition`/`rationale`; an entry without `provenance` is shown as "provenance missing", never "stated"; an error boundary around each record body shows a short error instead of a blank page. Red-first tests for each.
6. **Item 5:** records listed in `invalid` appear in "Catalogue records" marked invalid, with the revise action available (follow MKC-288's revise path; if that needs an API change, keep it small and red-first). If it turns out larger than a small change, stop and report to the coordinator with what it needs.
7. Grants: the frontend review/rule/catalogue pages and components these items touch (`frontend/src/pages/**`, `frontend/src/components/**` as needed, `RequireAdmin`), their tests; the backend only where item 1 or 5 needs it (the API module serving the page, with a red test); the runbook only if an operator step changes; design section 18 rows 188–190; the backlog's MKC-393 entry; `handoff/lane-b.md` (header switched to MKC-393). `lane-b-next.md` is stale: leave it unless the lane file says otherwise.
8. **Decision 162:** production logic changes, so the test agent's mutation pass (at most **12** mutants, items 2, 4 and 5) runs on the finished branch before the first push.
9. No live calls. Never `HANDOFF.md` or the status doc. No migration (head `0021`); ask first if item 5 seems to need one.
10. **One push for the first version:** the lane file reaches its final state ("pushed; PR opened right after this commit; Testing; next: the review"), with "Next steps" and "Recent log" both current (PR #476 round 1 F1), in the last commit before the one gate run and the one push.

Coordinator answers to the test agent (04.12.2026, after red head `d7bb892`):

11. **Item 5 stays small.** An invalid record whose key fields are readable (number, operator, source document and page as the schema's types) is listed as invalid and revisable through the 409's `body` and `body_hash`, as pinned. A record whose key fields can't be read (a string or list body, `number: ["3"]`, an object `operator`, `source: 5`, PR #386 round 1 shapes) is still listed as invalid, with the text "can only be repaired by script" (runbook section named) and no revise form. Pin that with a red test. The PR body closes that part with the reason; a follow-up (an editable key in the form) goes in the lane file's follow-ups.
12. Item 3 covers the current body too: accepted. Item 4's validity check stays in the frontend (accepting `rationale: null`): accepted.
13. The red commit `0279c7a` (203 lines) is disclosed in the PR body; `AdvisorRulesPage.review.test.tsx`'s changed assertion carries its reason.
14. **Answer 14 (after the build):** yes: a one-line closing sentence on decision row 141 pointing to decision 188, and one line on the runbook's MKC-288 "An invalid stored body" bullet pointing to the new MKC-393 section; one commit, no gate, no push.

#### MKC-393 red tests (test agent, 04.12.2026)

Commits `8ca0caf`, `0279c7a`, `8c41bc0`, `561406a`, `432e571`, `d893415`, and the fixes `84e7c48` (tests only; no production file changed). `0279c7a` has 203 lines (over 200, to disclose in the PR; `python scripts/commit_report.py 1b86227`). Seven new vitest files and two new pytest files:

- `frontend/src/pages/AdvisorRulesPage.sentBy.test.tsx` (5, item 1): "Sent to review by" names the signed-in sender by `fullName`, else email, else "you"; another sender "another admin (…r_77)"; no `user_...` text on the page.
- `frontend/src/App.signInReturn.test.tsx` (7, item 2): through `App`, signed out at `/advisor/rules?rule=...`, `/review?mode=records&key=11#history` and `/runs`, Clerk's mocked `<SignIn>` gets the full path, query and hash as `forceRedirectUrl ?? fallbackRedirectUrl`. Guards (green today): `/sign-in` without a target, and `redirect_url` = `https://evil.example/x`, `//evil.example/x`, `javascript:alert(1)` all return to `/`.
- `frontend/src/pages/ReviewPage.records.fullBody.test.tsx` (2, item 3): the current body and an opened earlier body show the application, the formula with its provenance, the footnote and the meter type's band and type.
- `frontend/src/components/review/LbsCodes.odd.test.tsx` (7, item 4): an object `condition` or `rationale` renders without throwing and never as `[object Object]`; a missing, null or unknown `provenance` reads "provenance missing", neither "stated" nor "inferred". Green today (guards): an array condition; real `stated` and `inferred` keep their markers.
- `frontend/src/pages/ReviewPage.records.invalidBody.test.tsx` (19, item 4): nine invalid earlier bodies (the six shapes of the PR #386 round 1 table, an LBS entry with an object condition, one without provenance, meters that are not a list) read "not a valid record", never "Concept ?", "No LBS code." or "stated"; each has a toggle button named "... JSON" (`aria-expanded`) that shows and hides the stored JSON. Green today: the list and string shapes' "not a valid record" (already named) and a complete body shown as a record without a toggle (guard).
- `frontend/src/pages/ReviewPage.records.boundary.test.tsx` (2, item 4): `LbsCodes` is mocked (a partial mock of `@/components/review/EntryCard`) to throw for an entry whose rationale is `BOOM`; a current or earlier body that throws shows `role="alert"` with "could not be shown" in its place; the list, title, "Revise", history and the other bodies stay.
- `frontend/src/pages/ReviewPage.records.invalidListed.test.tsx` (4, item 5): `invalid` records listed after the valid ones (`data-key` = record id), the item text has the concept key and "invalid"; listed also when no record is valid; selecting one: a 409 detail with `body` gives "not a valid record", the JSON toggle and "Revise"; the form is filled from the stored body (`toForm`), "Save revision" posts with `If-Match` = the 409's `body_hash`; after the 200 the card shows the record and the item is no longer marked invalid.
- `backend/tests/catalogue/test_invalid_record_detail_body.py` (8, item 5): the admin-only 409 `detail` gains `body` (the stored body as stored: a sparse object, a list in a field, a list, a string). Guards (green today): the list routes' `invalid` entries keep exactly `record_id`, `concept_key`, `document` and never the stored title; the detail route stays 401 without a token and 403 without the admin role.
- `backend/tests/catalogue/test_review_pages_docs.py` (2): design section 18 rows 188–190 each name MKC-393 or "not used" (at least one MKC-393); the backlog has one `### MKC-393:` entry naming 188.

Red run (04.12.2026, 22:43):

- `npx vitest run` over the seven new files (from `frontend/`): `Test Files  7 failed (7)`, `Tests  37 failed | 9 passed (46)`. Reasons: "Sent to review by user_admin_1"; `<SignIn>` gets `/` (the page hard-codes `fallbackRedirectUrl="/"`, and `RequireAdmin` sends only `location.pathname` in router state, which the sign-in page never reads); the view has no applications, formulas, footnotes or meter types; React "Objects are not valid as a React child" and no "provenance missing"; a sparse invalid body shows "Concept ?" and no JSON toggle; no error boundary (no `article` left, "a render failure" thrown); `invalid` records not listed (`[ '11' ]` against `[ '11', '21' ]`).
- `npx vitest run src/pages/ReviewPage src/pages/AdvisorRulesPage src/components src/App`: `Test Files  7 failed | 52 passed (59)`, `Tests  37 failed | 275 passed (312)` (only the new files fail).
- `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_b uv run pytest tests/catalogue/test_invalid_record_detail_body.py tests/catalogue/test_review_pages_docs.py -q` (from `backend/`): `6 failed, 4 passed in 2.81s`. Reasons: `assert 'body' in {'message': ..., 'record_id': 2, 'body_hash': 'eee...'}`; no rows 188–190, no `### MKC-393:` entry.
- `npm run typecheck` and `npx eslint` on the new files pass; `ruff check` and `ruff format --check` on the two Python files pass.

#### MKC-393 pinned interfaces (also in each test file's header)

- **Item 1:** the text `Sent to review by <who>`, `<who>` by MKC-311's `verifiedByName` rule (from `useUser()`); no backend change.
- **Item 2:** pinned end to end only: `<SignIn>` from `@clerk/react` receives the return target (path, query and hash) as `forceRedirectUrl` or `fallbackRedirectUrl`; `/` without a target; a target that is not a same-site path (`https:`, `//`, `javascript:`) is never used. How the target travels is free (router state or a query parameter such as Clerk's `redirect_url`).
- **Item 3:** one read-only view for the current and earlier bodies; it shows applications, formulas (expression, with its provenance after it), footnotes and meter types (band and type). The history list keeps `aria-label="History"` (the test removes it to read the current body alone).
- **Item 4:** the page decides validity from the body alone, and the check must accept `rationale: null` in an LBS entry (see the hints) (the history carries no validity flag); invalid gives "not a valid record" and a button whose name contains "JSON", with `aria-expanded`, showing the stored JSON (the first line of `JSON.stringify(body, null, 2)` must appear, so a string body shows with its quotes). `LbsCodes` (still exported from `@/components/review/EntryCard` and used by the record view) shows "provenance missing" for anything but `stated` or `inferred`. The boundary: `role="alert"` with "could not be shown", per body; for an earlier body the alert sits inside its "Earlier body" region, which stays.
- **Item 5:** `GET /api/catalogue/{id}` stays 409 for an invalid stored body, `detail` = `{message, record_id, body_hash, body}`; the list routes are unchanged. Frontend: the invalid record's view is an `article` (like a valid record's card); invalid items after the valid ones, `data-key` = record id, text with the concept key and "invalid"; a 409 whose detail has a `body_hash` is the invalid-record view (no `role="alert"`); a 409 without one stays the load error of MKC-288 N3 (`ReviewPage.revise.history.test.tsx`, unchanged); Revise posts `toLabel(toForm(stored))` with `If-Match: "<the 409's body_hash>"`. No migration.

#### MKC-393: for the development agent

- **Existing test to change (item 1):** `frontend/src/pages/AdvisorRulesPage.review.test.tsx` asserts `/sent to review by user_admin_1/i`; with its mock user (`user_admin_1`, "Ada Admin") it becomes "Sent to review by Ada Admin". Change it with a reason in the PR body. No other test file matches "sent to review by".
- **Item 2:** `SignInPage` hard-codes `fallbackRedirectUrl="/"`. Router state is lost when Clerk moves between its own steps (`/sign-in/factor-one`, ...); a `redirect_url` query parameter survives them and Clerk reads it itself, so the guard sending `/sign-in?redirect_url=<encoded path+search+hash>` and the page passing the same checked value as `fallbackRedirectUrl` is the robust shape. Accept only a value that starts with one `/` (not `//`).
- **Item 4 validity and an existing fixture:** `ReviewPage.revise.history.test.tsx` has `rationale: null` in an LBS entry of a body that must still render as a record, though the schema (`Lbs.rationale: Text`) requires a string. The safe default: the frontend check does not decide on `rationale` (leave that test unchanged). Run every `ReviewPage*.test.tsx` after adding the check: another fixture may be loose in the same way.
- **Item 4 validity:** there is no frontend schema validator; a small structural check of `MesskonzeptDraft` (strings, lists, `source.document` a string and `page` a number, each meter, component, formula and LBS entry with its required fields and types, LBS `provenance` `stated` or `inferred`) covers the nine shapes. `messkonzept-enums.json` has the enum values.
- **Item 4 boundary:** the boundary test works only while the record view renders `LbsCodes` imported from `@/components/review/EntryCard`; if it moves, keep that export or tell the test agent.
- **Item 5 backend:** `mkc/api/catalogue.py::record` already holds the stored body in `detail["body"]`; add it to the 409's `detail`. The route is admin only; the list routes are for any signed-in user (`Reader`, `require_user`; the module docstring says MKC-43 makes them public) and must not carry it. Update the module docstring, decision 141's wording where it describes the 409, and the runbook's "An invalid stored body" if it names the 409's fields.
- **Item 5 frontend:** `fetchRecord`'s `read` throws a plain `Error` and drops the 409's body; the page needs the status and `detail`. Selecting an invalid record must not break the MKC-288 N3 test (a 409 with a string detail stays an alert).

#### Open questions for the coordinator (test agent; answered by 11 to 13 above)

1. **Item 5 needs an API change; small only for some shapes.** The red tests pin one field: the admin-only 409 of `GET /api/catalogue/{id}` adds the stored `body`, so the form starts from it (the 409 already carries `body_hash` for `If-Match`). That revises a stored body whose key fields are readable (the pinned case: an extra field the schema forbids). It does **not** reach the round-1 shapes whose key fields are unreadable (a string, a list, `number: ["3"]`, `operator: {...}`, `source: 5`): `LabelForm` shows `operator`, the concept number and `source` read-only (`<dd>`, no input), `toForm` leaves them empty or null, and the revision's key check (`_check_key`, decision 140 (2)) needs `number` = the concept key, `operator` = the document's operator and `source.document` = the document hash; `source.page` exists only in the body. Making those records revisable needs either the 409 to carry the record's key (`concept_key`, `document_hash`, the document's operator) and the form to fill them, plus an editable source page, or a decision that such records are repaired by script. Not pinned by a red test; the coordinator's ruling is needed (the brief says to stop and report when item 5 grows beyond a small change).
2. **Item 3, "like the current view":** the current body's view lacks the same four parts (it is the same `RecordBody`), so the tests ask both views to show them.
3. **Item 4 validity:** the tests pin a frontend decision from the body alone; a `valid` flag per history entry from the API would be the alternative (a second backend change). Safe default: frontend only.

#### MKC-393: the build (development agent, 04.12.2026)

- **Sub-issues:** #477 (MKC-393.1, items 1 and 2), #478 (MKC-393.2, items 3 and 4), #479 (MKC-393.3, item 5); assigned to `qamran`, on the board, linked to #393; In progress during the build, Testing when the PR opens.
- **Item 1:** `AdvisorRulesPage`'s `verifiedByName` is now `adminName` and names "Sent to review by" too.
- **Item 2:** `frontend/src/lib/returnTarget.ts`: `RequireAdmin` sends `/sign-in?redirect_url=<path+query+hash>`; `SignInPage` passes `safeReturnTarget(...)` as `forceRedirectUrl`: a path or a same-origin absolute URL that, parsed with `new URL(target, origin)`, keeps this origin, passed as its path, query and hash; else `/`. Round 1 F1 fix: the returned value is checked again (no leading `//` or `/\`, and parsed again it keeps this origin), since parsing removes dot segments (`/.//evil.example/x` gave `//evil.example/x`).
- **Items 3 and 4:** `RecordsPanel`'s `RecordBody` shows the whole body; `frontend/src/lib/recordBody.ts` (`isRecordBody`, `keyReadable`); `NotARecord` (JSON toggle); `BodyBoundary` per body; `LbsCodes` in `EntryCard` (`asText`, "provenance missing").
- **`keyReadable`:** a non-empty concept number, operator and source document and a whole page of at least 1 (the schema's types).
- **Item 5:** backend `mkc/api/catalogue.py::record`: the 409's `detail` adds `body`. Frontend: `CatalogueRefused` and `invalidBodyOf` in `lib/catalogue.ts`; the panel lists `invalid` records after the valid ones and shows them in the same card (no approval line, no history), "Revise" only when `keyReadable`, else the script pointer.
- **Changed test of the test agent:** `AdvisorRulesPage.review.test.tsx` line 98: `/sent to review by user_admin_1/i` became `/sent to review by ada admin/i` (its mock user's name): the old assertion pinned the raw Clerk id that item 1 removes. No other test agent test changed.
- **Own tests:** `frontend/src/lib/returnTarget.test.ts` (23 since round 1; 13 before), `frontend/src/App.signInReturn.dots.test.tsx` (3, round 1), `frontend/src/lib/recordBody.test.ts` (13), `frontend/src/pages/ReviewPage.records.invalidScript.test.tsx` (5, answer 11; seen red: `Tests  5 failed (5)`).
- **Docs:** decisions 188 to 190 (design section 18; 188 amends decision 141; row 141 gains one closing sentence pointing to 188, answer 14); the backlog's MKC-393 entry; the runbook's new section "Invalid catalogue records in `/review` (MKC-393)" and a pointer to it on the MKC-288 "An invalid stored body" bullet (an operator step changes: such records are now found and revised in the page).
- **Over 200 lines (to disclose; `python scripts/commit_report.py 1b86227`):** the test agent's `0279c7a` (203); the development agent's `b1531a3` (233: `RecordsPanel`'s whole-body view, the invalid-body toggle and the boundary in one component change, with `recordBody.ts` and its test).

#### MKC-393: open question for the coordinator (development agent; answered by answer 14: one pointer line each, done)

1. **Decision 141's row and the runbook's "An invalid stored body" bullet** (lane A's row 141 said the pages "do not show it yet"; the MKC-288 bullet named only the `body_hash`): answered by answer 14. Row 141 ends with a sentence pointing to decision 188, and the bullet ends with a line pointing to the runbook section "Invalid catalogue records in `/review` (MKC-393)".

#### MKC-393: for the status doc (the coordinator writes it)

- MKC-393 (lane B, wave 12): no raw Clerk id on the rule page ("Sent to review by"); the sign-in bounce returns to the full path, query and hash; the catalogue record view shows the whole body, names an invalid body "not a valid record" with its JSON, never claims "stated" without provenance, and has an error boundary per body; invalid records are listed in "Catalogue records" and revised there when their key can be read. Decisions 188 to 190. No live call, no spend, no migration.

#### MKC-393: follow-ups (for the coordinator to open)

1. An editable key (concept number, operator, source document and page) in the revise form, so an invalid record whose key fields can't be read is revised in the page, not by script (coordinator answer 11).
2. `marker()` in `frontend/src/lib/catalogue.ts` (the catalogue and comparison pages) still reads anything but `stated` as "(inferred)"; it never shows "stated" without provenance, so it is safe, but it does not say "provenance missing" as `LbsCodes` now does. Only valid records reach those lists, so no change was made.
3. After an invalid record is revised in the page, its list item loses the "invalid" mark, but the progress line ("1 committed record, 1 invalid") keeps its count until the page is reloaded (PR #480 round 1 note 4).

#### Mutation pass (MKC-393) (test agent, 04.12.2026)

12 hand mutants on `dae25b9` (ruling 8: items 2, 4 and 5), one at a time, each reverted with `git checkout` (never committed; the driver stays in the scratchpad). Killed means the relevant files fail. Baselines: `npx vitest run src/lib/returnTarget src/App src/components/RequireAdmin src/lib/recordBody src/lib/catalogue src/pages/ReviewPage src/components/review` `Test Files  32 passed (32)`, `Tests  180 passed (180)`; `pytest tests/catalogue -q` (lane DB) `158 passed in 34.02s`.

| Part | First run | Gap tests | Final |
|---|---|---|---|
| `returnTarget.ts` (M01 to M03), `recordBody.ts` (M04 to M08), `catalogue.ts` (M09, M10), `RecordsPanel.tsx` (M11), `api/catalogue.py` (M12) | tried 12, killed 9, survived 3 | `frontend/src/lib/catalogue.invalidBody.gaps.test.ts` (11), `frontend/src/pages/ReviewPage.records.boundary.gaps.test.tsx` (1) | 12 tried, 12 killed, 0 survived |

Mutants:

- `safeReturnTarget`: M01 the origin check always true; M02 the path-or-same-origin prefix check dropped; M03 the hash dropped from the target.
- `isRecordBody` and `keyReadable`: M04 any LBS provenance accepted; M05 the LBS `condition` type not checked; M06 page 0 accepted; M07 a page that is not a whole number accepted; M08 the operator not checked.
- `invalidBodyOf`: M09 any status read as the invalid-body 409; M10 a `body_hash` that is not a string accepted.
- `BodyBoundary`: M11 the boundary around the current body without `key={record.body_hash}`.
- The 409's `body`: M12 `body` left out of the 409's `detail`.

First-run survivors, all killed by the gap tests (each re-run against them):

- M09 (near-equivalent in the page: `GET /api/catalogue/{id}` gives no other status with a `body_hash`): the gap tests give a 400, 403, 404, 412, 422 and 500 with a `body_hash` and expect null.
- M10 (near-equivalent in the page: the server always sends a string): the gap tests give a number, null and an object as `body_hash`.
- M11: no test revised a record whose body had failed to render; without the key the boundary kept the old body's error after the revision. The gap test revises it and expects the new body and no alert.

Gap tests on the real code: `Test Files  2 passed (2)`, `Tests  12 passed (12)`; eslint and `npm run typecheck` pass. No real bug found; no production file changed.

#### Mutation pass, round 1 fix (test agent, 04.12.2026)

6 hand mutants on `0ba32ba` (the coordinator's limit), all on the line of `safeReturnTarget` that checks the returned value (`21811a5`, PR #480 round 1 F1): one at a time, each reverted with `git checkout`, never committed. Killed means `npx vitest run src/lib/returnTarget src/App.signInReturn` fails (three files: `returnTarget.test.ts`, `App.signInReturn.test.tsx`, `App.signInReturn.dots.test.tsx`). Baseline: `Test Files  3 passed (3)`, `Tests  33 passed (33)`.

| Mutant | What it drops | Result |
|---|---|---|
| R1 | the `//` refusal | survived (E) |
| R2 | the `/\` refusal | survived (E) |
| R3 | the second parse (origin check of the result) | survived (E) |
| R4 | both prefix refusals (only the second parse stays) | survived (E) |
| R5 | all three checks (the round 1 code) | killed, `Tests  12 failed \| 21 passed (33)` |
| R6 | the `//` refusal and the second parse (only `/\` stays) | killed, `Tests  12 failed \| 21 passed (33)` |

Tried 6, killed 2, survived 4; no gap tests (none can kill them): the checks are two independent guards of the same fact, so dropping either one alone changes no result.

- R1, R4 (E): a result starting with `//` also fails the second parse (it resolves to another origin), so the second parse alone refuses it.
- R3 (E): the result is a parsed same-origin URL's path, query and hash; its path always starts with `/`, so it leaves the site only when it starts with `//`, which the prefix refusal catches.
- R2 (E): the `/\` refusal can't be reached: for `http:` and `https:` the URL parser turns `\` in a path into `/` (node: `new URL('/.' + String.fromCharCode(92) + '/evil', 'http://localhost:3000').pathname` is `//evil`), so a parsed path never holds a backslash. Harmless; kept as written.

No real bug found; no production file changed.

### MKC-39 (done: PR #426 merged 03.12.2026 21:17, `006ec14`; E3, the advisor evaluation, wave 11)

#### Coordinator rulings (lane brief, 03.12.2026; decisions 146–148)

1. No live calls. The issue was amended: expected answers are derived from verified data where possible (the approved catalogue records and the verified rule table of MKC-37/317); drafted ones are marked `drafted` and cross-checked by a second model in MKC-365; the user verifies only disagreements and a blind subset in MKC-355's form, in MKC-365. The live advisor run and the live judge go to MKC-365.
2. Scenario set: about 25 scenarios per operator (Berlin and SachsenNetze), the split (dev/test) marked per scenario, each with the site facts, the expected concept, expected LBS code and its provenance, expected follow-up questions where relevant, and `source: derived|drafted`. Only Berlin has approved catalogue records; SachsenNetze expected answers are `drafted` unless derived from verified gold, and the report says so. A set check function validates the file (like `mkc.eval.e8_sets.check_set`). Data under `eval/e3/` (match the `eval/e8/` layout).
3. Report: top-1 concept accuracy, LBS accuracy, citation validity, question precision, judge scores (rubric for explanation quality); per operator, test split reported; drafted vs derived counts shown. The judge is a role (`e3_judge`, an appended role line in `models.yaml`) with a prompt file `backend/prompts/e3_judge.v1.md`, through `ModelClient`, tested on a fake/replay.
4. Grants: new `backend/src/mkc/eval/e3.py` (+ `e3_*.py`), `backend/tests/eval/test_e3*.py`, `eval/e3/`, the prompt file, one role line, one `mkc eval e3` CLI block. Read-only use of `mkc/advisor/` (lane B owns it; change it only if E3 cannot run without, and say why). Decisions 146–148.
5. Next in lane B after this ticket: MKC-393 (wave 12); nothing to do for it now.

Criterion 3 ("MKC-365's scope names the E3 live run and the user's verification") is already true in issue #365's body (its E3 line); `test_e3_docs.py` asks the backlog's MKC-39 entry to name MKC-365 too.

#### MKC-39 red tests (test agent, 03.12.2026)

Five new files in `backend/tests/eval/` (64 tests); no production file changed:

- `test_e3_sets.py` (30): the set format, `check_set`, `disagreements`, and the committed `eval/e3/` set (both operators, 20–30 scenarios each, at least 10 per split, Berlin's derived answers from `stromnetz-berlin*` keys, SachsenNetze's derived answers only from gold-split keys, expected concepts are gold-split keys).
- `test_e3_runner.py` (15): `run_e3` metrics on the real `recommend` over the synthetic `musterstadt-netz` catalogue of `tests/advisor/scenarios.py`, the tie rule, empty denominators, a bad citation, a failing advisor call, an operator without approved records, the judge in the run, and `e3_report` through `write_report` and `regressions`.
- `test_e3_judge.py` (12): `RUBRIC`, `Judgement` (scores 1–5), `PROMPT_VERSION`, the `e3_judge` role in `ROLES` and `models.yaml`, the prompt file's sections, one `chat_structured` call on a fake model, the explanation as user data, failures as `ModelError`, record then replay without the model, a replay miss.
- `test_e3_cli.py` (4, test database): `mkc eval e3` on the test split and with `--split dev`, a judge replay miss counted with the report still written, a bad set exits 2 with `sets:`.
- `test_e3_docs.py` (3): decisions 146–148 in design section 18, a runbook section for `mkc eval e3`, the backlog's MKC-39 entry naming `eval/e3`, `e3_judge` and MKC-365.

Red run (from `backend/`): `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_b uv run pytest tests/eval/test_e3_sets.py tests/eval/test_e3_runner.py tests/eval/test_e3_judge.py tests/eval/test_e3_cli.py tests/eval/test_e3_docs.py -q` gives `64 failed in 3.01s`. Reasons: `ModuleNotFoundError` for `mkc.eval.e3_sets`, `mkc.eval.e3` and `mkc.eval.e3_judge`; `'e3_judge' in ROLES` is false; the CLI answers `No such command 'e3'`; the docs have no rows 146–148, no runbook section and no `eval/e3` in the backlog entry. ruff check and format pass on the new files.

The tests were checked against a throwaway reference implementation kept outside the repo and loaded by a pytest plugin (no repo file touched): the set and runner files passed except the five committed-set tests (no `eval/e3/` yet); the judge file passed except the four tests that need the real role, the repo prompt file and `models.yaml`. The CLI tests were not run against it.

#### MKC-39 pinned interfaces (also in each test file's header)

- `mkc.eval.e3_sets`: `SETS_DIR` (the repo's `eval/e3/`), `OPERATORS == ("stromnetz-berlin", "sachsennetze")`, one `<operator>.yaml` per operator with `set: e3`, `operator` and `scenarios`. A scenario has `id`, `split` (`dev` or `test`), `text` (a synthetic German site description), `facts` (the `SiteFacts` fields without `operator_id`; the loader fills in the operator), `expected` (`concept`: the number as printed and as the gold key writes it, or null; `lbs` or null; `lbs_provenance`: `stated` or `inferred`; `questions`: fact keys, default `[]`), `source` (`derived` or `drafted`), `derived_from` (default `[]`; required for a derived answer), `check` and `verified` (optional, shaped like `expected`). `load_set(path)` (a wrong shape raises `ValueError`), `scenario.truth` (`verified`, else `expected`), `check_set(set) -> list[str]` (each problem names the id or the split; it does not restrict the operator), `disagreements(set)`.
- `check_set` refuses: duplicate ids, a split other than dev or test, a derived answer without `derived_from`, a concept without an LBS code or a code without a concept, a code with a wrong check digit (`mkc.reference.lbs.is_valid_code`), a code without its provenance, a question that is not a fact key or not listed in `facts.unknown`, a bad code in `check`, an empty text, an empty dev or test split, and a test scenario with a dev scenario's text or facts. A drafted scenario without `check` is sound.
- `mkc.eval.e3`: `run_e3(sets, advise, *, concepts, split, judge=None)`; `result.cases` (`.operator`, `.id`, `.passed`, `.error`); `result.metrics[operator]` (`scenarios`, `derived`, `drafted`, `top1_concept`, `lbs`, `citation_validity`, `question_precision`, `question_recall`, `judge`, `judged`, `judge_errors`); `e3_report(result, *, mode)` with `suite`, `split`, `mode`, `set_sizes`, `prompt_versions`, `metrics`, `notes`, `not_run` and `cases` (`key == "<operator>:<id>"`, `passed`). The rule for each metric is in the header of `test_e3_runner.py`.
- `mkc.eval.e3_judge`: `PROMPT_VERSION == "e3_judge.v1"`, `RUBRIC` (at least three names), `Judgement` (one int from 1 to 5 per rubric name, and `rationale`), `judge(client, scenario, recommendation)`: one `chat_structured` call with role `e3_judge` and schema `Judgement`; the system message is the prompt's System section; the recommendation goes into the user message as data; a failed call or an invalid reply raises `ModelError`.
- CLI: `mkc eval e3 [--split test|dev] [--sets <folder>] [--out <folder>] [--no-judge]`, split default `test`; the sets are checked first (exit 2, `sets:`); the judge's client comes from `mkc.cli.make_client(settings, tracers)`; the report goes through `write_report`, and the output line names `e3`.

#### MKC-39: for the development agent

- **Outside the brief's grant (answered: ruling 1 below, approved):** the `e3_judge` role needs the `Role` literal in `backend/src/mkc/models/types.py` as well as the `models.yaml` line (`ModelsConfig` refuses an unknown role key). `tests/models/test_config.py:41` asserts the exact role set, so it goes red once the role is added; change it with a reason in the PR body.
- **Top-1 and ties (answered: ruling 2 below, confirmed, with counts added):** the top-1 answer is the shown concept only when the recommendation confirms exactly one (`status == "match"`). An `ambiguous` tie or a conditional concept is no top-1 answer, so a scenario that expects a concept scores wrong there, and one that expects `null` scores right.
- **Citation validity:** call `recommend`, not `recommend_site` (which raises `CitationError`), and check with `check_citations` against the operator's approved records; a bad citation fails its case and the run goes on.
- **Operators without approved records** (Berlin on a fresh database or in CI; SachsenNetze until its records are approved): not run, no metrics, named in `not_run` and in a note; never 0 %.
- **`text` (answered: ruling 3 below, approved):** the brief lists only the site facts; the tests also require a German `text` per scenario, for the live run (fact extraction) and the user's blind subset in MKC-365. If the coordinator rules it out, drop the empty-text test with a reason.
- **The CLI test** stores the synthetic heat-pump rule `wp-modul2` as `needs_review` and verifies it with `verify_rule`, because `sync_rules` never stores a human-verified row.
- **The committed set:** expected concepts must be gold-split keys (`backend/data/gold_split.yaml`). Berlin's derived answers can be read from the approved records' LBS codes and the verified rule rows. A question is expected only for a fact the scenario lists in `facts.unknown`.
- `report.py` is read-only: its Markdown prints nested metrics as they are. The `.md` must still contain the operator, `test`, `drafted` and `top1_concept`; it does when they are in `metrics` and `notes`.

#### Coordinator rulings on the test agent's questions (03.12.2026; decisions 146 to 148)

1. **Role grant approved:** `e3_judge` is appended to the `Role` literal in `backend/src/mkc/models/types.py` and to `models.yaml`; `tests/models/test_config.py`'s exact role set gains it (the reason is in the PR body). Lane D may add E7 roles to the same lines; the coordinator resolves that merge.
2. **Ties:** top-1 counts only for `status == "match"`; `ambiguous` and conditional results are no answer. The report also gives, per operator, how many scenarios ended ambiguous or conditional.
3. **Site text:** a German `text` per scenario is approved (MKC-365's live run and the blind subset need it).
4. The backlog's MKC-39 entry is aligned with the amended issue (the user task moved to MKC-365).

#### MKC-39 as built (development agent, 03.12.2026)

- **Sub-issues** (on the board, assigned to `qamran`, linked to #39): `#412` MKC-39.1 (the scenario set and its check), `#413` MKC-39.2 (the runner and report), `#415` MKC-39.3 (the judge, `mkc eval e3`, the docs).
- **Built:** `mkc.eval.e3_sets`, `eval/e3/stromnetz-berlin.yaml` and `eval/e3/sachsennetze.yaml`, `mkc.eval.e3`, `mkc.eval.e3_judge`, `backend/prompts/e3_judge.v1.md`, the role `e3_judge` (`anthropic/claude-haiku-5.5`, a model already priced), one `mkc eval e3` block at the end of `mkc/cli.py`. No change in `mkc/advisor/`, `report.py`, `runner.py` or `metrics.py`. No migration, no new dependency, no live call.
- **The sets** (counts from `load_set`): Stromnetz Berlin 25 scenarios (test 12: 7 derived, 5 drafted; dev 13: 7 derived, 6 drafted; 19 expect a concept); SachsenNetze 23 scenarios (test 12, dev 11, all drafted, every code inferred; 17 expect a concept).
- **How the expected answers were written (decision 146):** by hand, never by running the advisor. Berlin: from the 19 approved records in `mkc_lane_b` (titles, printed codes). `derived` only where one record's title and single code settle it, or where titles differ only in the open fact; two-code records (4.x, 5.x, 11.1) and the two answers without a concept that rest on them (b12, b23), concept 11 (its prose row is in review) and 1.1 (no approved record in the lane's copy) are `drafted`. SachsenNetze: drafted from the titles and applications of the operator's public catalogue, read as text in the scratch folder (not committed, no model call); its raster diagrams were not read.
- **Own tests:** `test_e3_sets_facts.py` (8: an unknown fact key, the operator or a guard field in `facts` is refused), `test_e3_runner_counts.py` (7: the ambiguous and conditional counts, a conditional result where a concept is expected, a failed advisor call against the LBS share, a judge without any score, no judge call after a failed advisor call, the user's verified answer as the truth).
- **Changed tests of other agents (reason also in the PR body):** `tests/models/test_config.py::test_roles_match_the_ticket` gains `"e3_judge"` in its exact role set (coordinator ruling 1). The test agent's five E3 files are unchanged.
- **Beyond the pinned interface:** `metrics[operator]` also has `ambiguous`, `conditional` (ruling 2) and `errors`; `e3_report` takes optional `models` and `spend_eur` (the judge's); the report's cases also carry `source`, `expected`, `top1`, `status` and `error`; `e3_judge.load_prompt` and `build_messages`; `load_set` refuses unknown fact keys.
- **Trailer:** the commits carry `Co-Authored-By: Claude Fable 5.2` (the session's attribution), not the brief's `Claude Opus 5.5`.

#### MKC-39 sanity run (not a result; the lane's own database)

`mkc eval e3 --no-judge` over `mkc_lane_b` after `mkc advisor rules sync` there (`19 derived, 12 drafted: 0 added, 31 replaced, 0 kept (verified or sent to review by a person)`): 19 approved Berlin records, the 12 prose rows as `rules.yaml` holds them (5 `needs_review`, never verified by a person in this database). SachsenNetze: `not_run`. Reports went to the scratch folder, not to `eval/reports/`.

| Split | Scenarios | `top1_concept` | `ambiguous` | `conditional` | `lbs` | `citation_validity` | `question_precision` | `question_recall` |
|---|---|---|---|---|---|---|---|---|
| test | 12 | 0.5 | 3 | 2 | 0.3333333333333333 | 1.0 | 1.0 | 1.0 |
| dev | 13 | 0.6923076923076923 | 2 | 2 | 0.6 | 1.0 | 1.0 | 1.0 |

What the failing cases show (findings for MKC-365 or a later advisor ticket; nothing was changed for them):

- Concepts 1, 1.2, 2.2, 11 and 11.1 end `none`; the likely cause (not traced): their prose rows are `needs_review` in this database (production's were verified by the user, MKC-315 ruling 3), and 1.1 has no approved record here.
- Concept 2 ends `ambiguous` (b03, b08) and so does concept 5 (b20): another record probably fits the same facts (not traced).
- b12 and b23 expect no concept and end `ambiguous`, which counts as right for top-1; the expected question is asked.

#### MKC-39: for the status doc (the coordinator writes it)

- MKC-39 built E3 on replay and fakes: the scenario sets (`eval/e3/`, Berlin 25, SachsenNetze 23), the runner (`mkc.eval.e3`), the judge (role `e3_judge`, prompt `e3_judge.v1`, rubric faithfulness, completeness, honesty, clarity) and `mkc eval e3`. Decisions 146 to 148.
- Spend: EUR 0 (no live call). User verification time: 0 h (moved to MKC-365).
- SachsenNetze's expected answers are all drafted with inferred codes; E3 does not run SachsenNetze until it has approved records.
- No E3 result is reported yet: the live advisor run, the live judge, the cross-check of the drafted answers and the user's verification are MKC-365's.

#### MKC-39 follow-ups (the coordinator opens tickets)

1. `mkc.eval.report.write_report` names the file by the minute, so two `mkc eval` runs of one suite in the same minute overwrite each other (seen with `--split test` then `--split dev`); `report.py` is read-only for this lane. The runbook says to use one `--out` folder per split.
2. SachsenNetze needs approved catalogue records (and synced rules) before E3 can run it.
3. The site facts cannot say that plants are combined under the EEG (Berlin 5.x prints one code with and one without "Anlagenzusammenfassung"), that plants share one generation meter (SachsenNetze 2-1a, 2-3a) or that a site is a customer installation (Berlin 6.x, 7.x). Two SachsenNetze scenarios stretch `several_plants` to plants that share one meter (s03 for 2-1a, s15 for 2-2a); the cross-check in MKC-365 should look at them first. The sets have no scenario for SachsenNetze 2-3a and Berlin 4.4, 6.x, 7.x, 8 and 12.
4. The image does not ship `eval/e3/` (a pod run needs `--sets`).
5. The advisor findings of the sanity run above.

#### MKC-39 disclosures

- Before writing the sets, the development agent ran read-only `SELECT`s against `mkc` (no tables found) and `mkc_lane_a` (the `gold_item` keys and payloads of 13 Berlin rows, the record count per operator) to look for SachsenNetze data. The brief says never to touch another lane's database; nothing was written, and the agent stopped once this was flagged. No expected answer rests on that data.
- The SachsenNetze catalogue PDF was fetched once from the URL in `backend/data/operators.yaml` into the scratch folder and read as text (pdfplumber). It is not in the repo.
- `mkc advisor rules sync` was run in `mkc_lane_b` (the lane's own database) for the sanity run.

#### Coordinator rulings on the development agent's open questions (03.12.2026)

1. s03 and s15 (SachsenNetze 2-1a and 2-2a, `several_plants` stretched to plants that share one meter) stay in the set, flagged as drafted for MKC-365's cross-check.
2. The Berlin 5.x drafted code `9992000000084` stays `drafted`.
3. The development agent's read-only `SELECT`s against `mkc_lane_a` (disclosed above and in the PR body): no action.

#### MKC-39 mutation pass (test agent, 03.12.2026)

20 hand mutants on `f563244`, one at a time, each reverted with `git checkout` (never committed; the driver stays in the scratchpad). Killed means `pytest tests/eval/test_e3*.py` fails (exit 1). Baseline before the pass: `79 passed in 8.35s`.

| Part | First run | Gap tests | Final |
|---|---|---|---|
| `mkc.eval.e3` (M01 to M16), `mkc.eval.e3_sets` (M17 to M20) | tried 20, killed 15, survived 5 | `test_e3_mutation_gaps.py` (5 tests) | 20 tried, 20 killed, 0 survived |

Mutants:

- `e3.py`: M01 top-1 without the `status == "match"` check; M02 the LBS code without its provenance; M03 the LBS check without the top-1 guard; M04 a conditional-only result has no citation check; M05 a `CitationError` counts as valid; M06 a failed advisor call gets `lbs_right=None`; M07 `passed` without the citation part; M08 `passed` without the LBS part; M09 the asked keys not de-duplicated; M10 top-1 without `c.error is None`; M11 precision and recall denominators swapped; M12 the LBS share over all cases; M13 an empty denominator gives `0.0`; M14 no split filter; M15 a not-run operator is run all the same; M16 the judge's `except Exception` narrowed to `ValueError`.
- `e3_sets.py`: M17 `truth` always `expected`; M18 the provenance check only one way (a provenance without a code passes); M19 the same-facts check needs the same text too; M20 `disagreements` without `verified is None`.

First-run survivors, all killed by the gap tests (each re-run against them):

- M01: the real advisor never shows exactly one concept without `match`, so the mutant was near-equivalent; ruling 2 is now pinned on a built recommendation (one concept, status `ambiguous`).
- M06: the existing failed-call test gave `0.0` either way (0 of 3 and 0 of 2); the gap test fails t2 while t1 is right (1 of 3).
- M09: no test asked one key twice.
- M10: no test failed the advisor on a scenario that expects no concept; the mutant scored that case right for top-1.
- M18: no test gave a provenance without a code.

No real bug found. Not mutated (the limit of 20 was used on the runner and the set check): `e3_judge.py` itself (the `ValidationError` wrap, the tag escaping, `sort_keys`, `load_prompt`); the runner's handling of a failing judge is M16.

### Done earlier: MKC-311 and MKC-317

#### MKC-311 (`#311`, rule review: a double click on Verify verifies the next rule)

- **Rulings (coordinator, wave 10):** after a verify stay on the verified rule with "Next rule" elsewhere (the next rule opens only on that click); "Verify" disabled in flight; "Verified by" shows the signed-in user's full name, else primary email, else "you" for their own id, and "another admin" plus the id's last 4 characters for another id; no backend lookup.
- **Sub-issues** (on the board, assigned to `qamran`, Testing): `#373` MKC-311.1 (verify once, also after a remount), `#374` MKC-311.2 ("Verified by" shows a readable name).
- **Root cause (decision 138):** bounded search, no live call, no production read. Ruled out by the code: a verify reply with another id (`verify_rule` answers with the stored row's id; another id would leave the row open, not move), an unset `openId` (index 0 stays the verified row) and the layout ("Next rule" is the header arrow). The one page path that reproduces the report is a **remount**: `reviewed` and `openId` live in the page, so a remount (`RequireAdmin` renders nothing while Clerk's `useUser` is not loaded; a reload) reads the rows again, the verified rule drops out (no longer `needs_review`) and the first remaining rule opens with an armed "Verify" at the same spot. Rule ids sort `stromnetz-berlin-1-2-prose` directly before `stromnetz-berlin-1-prose`. Red test `AdvisorRulesPage.remount.test.tsx` (2 tests, `c00fc4c`). Not proven: what remounted the page in production.
- **Built:** the open rule's id in the URL (`?rule=<id>`, `d5e3574`); "Verified by" from `useUser()` (`00fc4c3`). The test agent's double-click tests were green on the unchanged page (pins); "Next rule" stays the header arrow; "Verify" was already disabled in flight.
- **Changed older tests (reason also in the PR body):** the 11 older `AdvisorRulesPage.*.test.tsx` files mock `@clerk/react` (`useUser` as a plain function: the real hook throws outside `ClerkProvider`); 5 assertions in `.edit`, `.gaps` (2), `.review` and `.test` expect "verified by Ada Admin" (the mock's name) instead of the raw id `user_admin_1`; `.test`'s header comment says `Verified by <name>`. The test agent's `verifyOnce` file is unchanged.
- **Not in the ticket:** "Sent to review by" still shows the Clerk id.
- **State:** merged (PR #378, 03.12.2026 10:45, `0840b3b`). Before the merge: built; the gate passes; PR #378 open (assigned to `qamran`, on the board); #311, #373, #374 and the PR set to Testing. The test agent's mutation pass is done (below; gap tests `7eff268`). Next: the review.

##### MKC-311 red tests (test agent, 03.12.2026)

`frontend/src/pages/AdvisorRulesPage.verifyOnce.test.tsx` (8 tests). Pinned names and texts:

- Buttons "Verify" (exact), "Edit", "Next rule" (exactly one button of that name on the page, now and after a verify: the progress arrow or a text button replacing it).
- After a verify the region of the verified rule stays and shows `Verified by <who>`; no button named "Verify" exists on the page until "Next rule" is clicked; the next rule then opens, unverified, with an enabled "Verify".
- "Verify" is disabled while the request is in flight; one request only.
- `<who>`: own Clerk id -> `fullName`, else `primaryEmailAddress.emailAddress`, else "you"; another id -> "another admin" and the last 4 characters (the id `user_admin_1` gives `in_1`), never the whole id. The page reads `useUser()` from `@clerk/react` (mocked in the tests with `id`, `fullName`, `primaryEmailAddress`).

Result on the unchanged page: 4 failed (all "Verified by"), 4 passed. The double-click tests already pass: the current page keeps the verified rule open and replaces its buttons by the text, so they are regression pins; the production report's move to another rule is not reproducible from the page's state alone, so the development agent should check the page for a path that advances (for example `openId` unset after a re-fetch).

Existing tests that match "verified by user_admin_1" (`AdvisorRulesPage.edit`, `.gaps`, `.review`, `.test`) will change with the new text and need a `@clerk/react` mock; the development agent changes them with a reason in the PR body.

##### MKC-311 mutation pass (test agent, 03.12.2026)

One mutant at a time by hand on `5d228f9` in `AdvisorRulesPage.tsx`, each reverted with `git checkout` (never committed; the driver stays in the scratchpad). Killed means `npx vitest run src/pages/AdvisorRulesPage` fails. Mutated: the URL read and write (key, no-op, `replaceState`, the write in `setOpenId`), the mount reads (`openId`, `pinned`), the list filter, the name chain (order, missing parts, own-id comparison), the id suffix (`slice` length and side), the missing-id text, `disabled={busy}` on Verify (both modes), Edit and Cancel, `busy` set and reset, the `reviewed`, `replace` and `setOpenId` calls after a verify and a send, the index fallback, the progress arrows, the `verified_at` check and the `useUser` read.

| Part | First run | Gap tests | Final |
|---|---|---|---|
| Frontend | tried 51, killed 35, survived 16 | `AdvisorRulesPage.verifyOnce.gaps.test.tsx` (11 tests, `7eff268`) | 51 tried, 48 killed, 3 survived |

Real gaps found and killed: a history entry added instead of replaced; the open rule at mount not read (the first rule opened when the URL named another); every verified rule listed, or a machine-verified rule named in the URL listed; own name and email swapped; the id suffix tested only as a substring (`slice(-5)`, `slice(4)` passed); a missing id shown as "you" or with a suffix; a verified row without a time shown as verified; Edit, Verify (form) and Cancel not disabled while a request is in flight.

Final survivors, all equivalent:

- M7: `replaceState(null, ...)` instead of the current state: equivalent; the page never reads `history.state`.
- M20: `id === me?.id` without the `me &&` guard: equivalent; the id is a string or null, `me?.id` is a string or undefined, so a null user never matches.
- M38: an unused `void caught` in the catch: equivalent (no behaviour).

Gap tests against the real code: `Test Files  1 passed (1)`, `Tests  11 passed (11)`.

#### MKC-317 (`#317`, advisor: facts that separate 3.3, 4.2 and 5.2)

- **Why (production, 02.12.2026):** PV surplus, a battery on its own inverter and an own generation meter "yes" gave 3.3, 4.2 and 5.2 at once. Their titles differ in "Erzeugungsmessung" / "Erzeugungsmessungen" and "Abgrenzungsmessung" / "ohne Abgrenzungsmessung"; no site fact covered either.
- **Coordinator rulings (brief, 02.12.2026):** the new facts come from what the approved records print (the titles); derive (MKC-37) fills them, the questions (MKC-315) ask them with answer buttons, conditional candidates depend on them; fixtures shaped like 3.3, 4.2, 5.2 (synthetic, no live drafting run); migration `0021` only if the rule table needs columns (the tests need none: `when` is stored as JSON); if production's rule table must be re-derived after the deploy, the PR body says so (the coordinator runs `mkc advisor rules sync`). Criterion 2 (the user tries production) is a user task after the deploy.
- **State:** red tests committed (`b3944bc` to `5e7812f`, the race fix `30948fb`); built by the development agent (`b1331e2` to `208ac3e`); PR #357 open (created 02.12.2026 23:46), ticket, sub-issues and PR set to Testing; the test agent's mutation pass is done (below; gap tests `7dd0c0c`, `24b037b`): backend 66 tried, 61 killed, 5 survived; frontend 42 tried, 42 killed; the 5 survivors equivalent or near-equivalent. Review next. Sub-issues (on the board, assigned to `qamran`, Testing): `#347` MKC-317.1 (facts, matcher, derive), `#348` MKC-317.2 (ask only result-changing questions), `#350` MKC-317.3 (the advisor pages).
- **Coordinator rulings on the open questions (02.12.2026; decisions 121 to 123):** (1) the title decides; normalise the PDF's hyphenation and whitespace in the title before matching. (2) Feature 52 wins: the several-plants and delimitation questions are asked only when they change the result (a remaining concept depends on them), not at every own generation meter; the tests that pinned "asked whenever" change with that reason. (3) Production needs `mkc advisor rules sync` after the deploy (the coordinator runs it). (4) Confirmed: the delimitation only after "several plants: yes"; 3.3 gets an explicit one-plant condition (the final recommendation for "own generation meter: no" stays 2.2). (5) The new TypeScript fields stay optional; the six existing frontend tests listed below are not broken by sending `null` everywhere.

#### MKC-317 red tests (test agent, 02.12.2026)

Backend, `backend/tests/advisor/`:

- `separating_fixtures.py`: synthetic concepts shaped like 4.1, 4.2, 5.1 and 5.2 (titles and pages as `rules.yaml` names them; stated codes 9992000000167 and 9992000000159 for 4.x, 9992000000084 and 9992000000133 for 5.x), with 2.x and 3.x from `conditional_fixtures`. The drawings are **assumed** (no 4.x or 5.x record is in the repo): two `Erzeugung` meters, 4.x also an `Abgrenzung` meter. Rows: `derive_rules` plus the drafted prose rows from `rules.yaml` (3.x, 4.x, 5.x set `machine_verified`, 2.2 `human_verified` explicitly). Today's code on the 'yes' case gives `ambiguous` 3.3, 4.2, 5.2, as production did (checked by a run before the tests were written). Helper `yes_case(listed=False, **pv)`.
- `test_separating_facts.py` (20): the fact keys, `SiteFacts`, `FACT_TEXT`, `ExtractedPv` and `to_site_facts`, `_unstate`; the nested questions (listed or not); the delimitation text names "Abgrenzungsmessung"; `open_facts`.
- `test_derive_separating.py` (10): 3.3 `several_plants: false`; 4.2 `several_plants: true`, `delimitation: true`; 5.2 `true`, `false`; 2.x and the synthetic MKC-37 rows unchanged; the title decides, not the meters drawn.
- `test_match_separating.py` (22): unanswered, no `ambiguous`: 4.2, 5.2, 3.3 conditional with their answers; every reachable combination gives one `match`; several plants leave the delimitation open; the shared-inverter twins never appear; an open generation meter names every path; a stated plant count is not reopened by an open meter; the 'no' case stays 2.2 (pin); the explainer's questions, `answers`, citations, `FACT_NAMES` and condition texts.
- `test_separating_api.py` (4): `/questions` asks the nested questions; `/facts` returns the new facts.

Changed MKC-315 and MKC-38 tests (`0806e16`, the reason in each test): 3.3's derived row gains `several_plants: false`, so it scores 7 to 2.2's 6, ranks first and also depends on (`pv.several_plants`, `no`): `test_match_conditional.py` (2 tests), `test_explain_conditional.py` (3), `test_conditional_gaps.py` (2). Sites with an own generation meter that pin "no open question" now state one plant (inputs only): `conditional_fixtures.answered`, `test_explain_more.py`, `test_questions_text.py`, `test_recommend_api.py`.

Frontend:

- `src/lib/advisor.separating.test.ts` (4): `applyAnswer` for both facts.
- `src/components/advisor/FactsCard.separating.test.tsx` (9): the read line, the nested edit selects "Several generation plants" and "Delimitation measurement", `unknown` handling.
- `src/pages/AdvisorPage.answers.separating.test.tsx` (4): answer buttons lead to 3.3, 4.2 or 5.2, one heading each; the facts card shows the answers.
- `src/components/advisor/RecommendationCard.separating.test.tsx` (2): the condition names; the answers list (pin).
- `src/pages/AdvisorRulesPage.separating.test.tsx` (4): `conditionSentence`; Verify and Edit keep the new conditions.

Red state (measured at 23:03, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc`):

- `uv run pytest tests/advisor/test_separating_facts.py tests/advisor/test_derive_separating.py tests/advisor/test_match_separating.py tests/advisor/test_separating_api.py -q`: `44 failed, 12 passed in 1.12s`. Reasons: `Pv` has no `several_plants`, the new keys are not in `FactKey` (literal errors), `RuleWhen` forbids the new keys, `KeyError: 'pv.several_plants'`, status `ambiguous` where `match` or `none` is pinned. The 12 passes are pins (nothing asked once answered, no PV, no meter, the 2.x rows, the synthetic rows, the 'no' case); some are green today only because `SiteFacts` ignores unknown keys.
- `uv run pytest tests/advisor -q`: `51 failed, 367 passed in 21.70s` (the 44 above and the 7 changed MKC-315 tests).
- `npx vitest run` over the five new files: `Test Files  5 failed (5)`, `Tests  20 failed | 3 passed (23)`. Failures: `applyAnswer` returns `undefined` for the new keys; no "Several generation plants" select; the PV line lacks the new parts; "if undefined is yes"; `bodyOf` drops the new conditions. Passes (pins): the MKC-36 line while unstated, the answers list, an MKC-37 row reads as before.
- `npx vitest run src/components/advisor src/pages/AdvisorPage src/pages/AdvisorRulesPage src/lib/advisor`: `Test Files  5 failed | 32 passed (37)`, `Tests  20 failed | 159 passed (179)`.
- `ruff check .`, `ruff format --check .`, `uv run mypy`, `npm run typecheck` and `npm run lint` pass.
- Joint green was checked on a throwaway copy of `mkc/advisor` in the scratchpad (outside the worktree, not committed) built to the pinned interface: `tests/advisor` and `tests/decision` `553 passed`. The frontend has no such check. The production code is the development agent's to write.
- `python scripts/commit_report.py origin/main`: over 200 lines, to disclose (test files): `b3944bc` 433, `beb7d1a` 234, `9dbc01e` 244.

Fix after the red run (`30948fb`): the `/advisor` answers test's mock answered `/recommend` with 5.2 while the delimitation was still open, so a heading could come from the first answer; it now returns no concept until both answers are in. `separating_fixtures._machine_verified` also drops a review reason a re-draft may leave. Counts after the fix (measured at 23:13) are in the log entry of 23:15.

#### Likely conflicts with existing frontend tests (for the development agent)

These pin an exact `pv` or rule `when` and would fail if the new fields are always sent as `null`: `FactsCard.pv.test.tsx:33` (a new PV system), `FactsCard.edit.test.tsx:115`, `AdvisorPage.answers.test.tsx:135`, `AdvisorRulesPage.edit.test.tsx:146`, `AdvisorRulesPage.form.gaps.test.tsx:55`, `AdvisorRulesPage.test.tsx:244`. Either send the new fields only when the input has them, or change those expectations with a reason in the PR body.

#### MKC-317 pinned interfaces (also in each test file's header)

- `mkc/advisor/facts.py`: `Pv.several_plants: bool | None = None`, `Pv.delimitation: bool | None = None`; `FACT_KEYS` = `pv.kwp`, `pv.feed_in`, `pv.generation_metered`, `pv.several_plants`, `pv.delimitation`, `battery.present`, `battery.inverter`, `sve.modul14a`, `extra_households`; a `FACT_TEXT` line each; `ExtractedPv` carries both.
- `mkc/advisor/questions.py`: `pv.several_plants` (yes / no) asked when `generation_metered` is true and the fact is `None`, listed or not; `pv.delimitation` (yes / no) asked when `several_plants` is true and the fact is `None`; its text names "Abgrenzungsmessung".
- `mkc/advisor/match.py`: `open_facts` adds `pv.several_plants` while `pv.generation_metered` is open and `pv.delimitation` while `pv.several_plants` is open, each only while it is `None`; the rule conditions `several_plants` and `delimitation` read those facts (answers "yes" / "no").
- `mkc/advisor/rules.py`: `RuleWhen.several_plants` and `RuleWhen.delimitation` (`bool | None`). No migration.
- `mkc/advisor/derive.py`: with PV and an `Erzeugung` meter, the title gives `several_plants` ("Erzeugungsmessungen" true, "Erzeugungsmessung" false) and `delimitation` ("ohne Abgrenzungsmessung" false, any other "Abgrenzungsmessung" true); a title naming neither leaves them unset.
- `mkc/advisor/explain.py`: `FACT_NAMES` "several generation plants" and "delimitation measurement".
- Frontend: `Pv.several_plants` and `Pv.delimitation`, `RuleWhen.several_plants` and `RuleWhen.delimitation` optional (`boolean | null`); `FactKey` gains both keys; `applyAnswer` yes = true, no = false; the card's `FACT_NAMES` as the backend's; the facts card read line and nested selects; `conditionSentence` after "generation metered"; the rules form selects "Several generation plants" and "Delimitation measurement"; `bodyOf` keeps both.

#### MKC-317 changed test-agent tests (development agent; reasons also in the PR body)

- `test_separating_api.py`: the three `/questions` tests ran with no database at operator `x`; under coordinator ruling 2 (feature 52) the route reads the operator's concepts, so they now run over the test database with the separating fixtures (expectations unchanged); one test added (an operator without such concepts is not asked). The facts-route test is unchanged.
- `test_separating_facts.py`: the header docstring says the pinned list is the candidate list that `asked_questions` filters (no test changed).
- `separating_fixtures.py` and `test_match_separating.py`: pure rename `KEY_33`, `KEY_42`, `KEY_52` to `CONCEPT_33`, `CONCEPT_42`, `CONCEPT_52` (gitleaks flags `KEY_* = ...` as a generic API key; the coordinator's request).
- The input changes of `0806e16` (sites that state one plant) stay: they are still valid under ruling 2.

#### MKC-317 development agent's tests

- `test_derive_titles.py` (ruling 1): `normalise_title` and derive on split, soft-hyphenated and upper-case titles; a suspended hyphen before a conjunction and a capitalised continuation stay.
- `test_asked_questions.py` (ruling 2): not asked at an operator whose concepts do not use the facts (listed or not), the recommendation has no open question and no "may change" there; asked at the separating operator; a nested delimitation dependency keeps the plant-count question; every dependency is asked or waits for an asked question; `site_questions` reads the database only for a gated question.

#### MKC-317 mutation pass (test agent, 03.12.2026)

One mutant at a time by hand on `199556a`, in the lane worktree, each file restored with `git checkout -- <file>` after its run (never committed; the driver script stays in the scratchpad). Backend: `pytest tests/advisor tests/decision -x` per mutant; frontend: `npx vitest run src/components/advisor src/pages/AdvisorPage src/pages/AdvisorRulesPage src/lib/advisor` per mutant. Mutated: the new facts and the `FACT_KEYS` order, `FACT_TEXT`, `ExtractedPv`, `normalise_title` and its split-word rule, the title rules in derive, `CONDITION_FACT`, `_site`, `open_facts`, the question gating and nesting (`RESULT_GATED`, `NESTED_UNDER`, `asked_questions`, `site_questions`), the `/questions` route's DB read, `FACT_NAMES`, `RuleWhen`; the facts card read line and nested selects, `applyAnswer`, the card's `FACT_NAMES`, `conditionSentence`, the rules form selects and `bodyOf`.

| Part | First run | Gap tests | Survivors again | Final |
|---|---|---|---|---|
| Backend | tried 66, killed 52, survived 14 | `test_separating_gaps.py` (9 tests, `7dd0c0c`) | tried 14, killed 9, survived 5 | 66 tried, 61 killed, 5 survived |
| Frontend | tried 42, killed 38, survived 4 | `FactsCard.separating.gaps.test.tsx` (2), `AdvisorRulesPage.separating.gaps.test.tsx` (2) (`24b037b`) | tried 4, killed 4 | 42 tried, 42 killed, 0 survived |

Real gaps found and killed:

- Backend: a suspended hyphen before "bzw." or "sowie" (only "und" and "oder" were pinned); a hyphen without whitespace is not a line-end split (`-\s*`); "Erzeugungsmessung" as a whole word (a compound like "Erzeugungsmessungszähler" gave "one plant" without the word end); `FACT_TEXT` names "Abgrenzungsmessung"; the plant-count question's text; `open_facts` opened the plant count at a site without an own generation meter, and reopened a stated delimitation under an open plant count; `asked_questions` reading only the first conditional concept's dependencies.
- Frontend: the delimitation select shown without an own generation meter (a stale "several plants: yes"); a delimitation set to "not stated" not listed unknown; the "Several generation plants" rules select writing the delimitation; the new sentence parts after the battery (the pinned row had no battery condition).

Final survivors (backend), all equivalent or near-equivalent:

- B15: the plural pattern without its word end: near-equivalent; only a longer word starting "erzeugungsmessungen…" would differ, and German has none in these titles.
- B17: "ohne" without its word start: near-equivalent; only a word ending in "ohne" right before "Abgrenzungsmessung" would differ.
- B18: one space for `\s+` after "ohne": equivalent; `normalise_title` collapses whitespace before the patterns run.
- B22: the singular check as `if` instead of `elif`: near-equivalent; the singular pattern's word end never matches inside "Erzeugungsmessungen", so only a title naming both forms would differ.
- B36: other wording of `FACT_TEXT["pv.several_plants"]`: near-equivalent; prompt wording for the decision request, checkable only live (waits for the final eval).

Gap tests against the real code: backend `9 passed`; frontend `Test Files  2 passed (2)`, `Tests  4 passed (4)`; `ruff check` and `ruff format --check` pass on the new file. CI's frontend commands with the gap tests: `npm ci`, `npm run lint` and `npm run typecheck` exit 0, `npm test` `Test Files  73 passed (73)`, `Tests  364 passed (364)`, `npm run build` `✓ built in 2.68s`.

#### Open questions for the coordinator (MKC-317; answered by the rulings above)

1. Title against drawing: the tests pin the title (the ruling's "what the records print"); the rule runs on every operator's records, not only Berlin's. If a production 4.x or 5.x record's title does not say "Erzeugungsmessungen" (for example a hyphen left from the PDF, "Erzeugungsmessun- gen"), derive gives `several_plants: false`. Worth a look at the real records before the deploy.
2. The several-plants question is asked at every site with an own generation meter, also at an operator whose concepts never use it (feature 52 asks only result-changing facts; the questions do not see the rules). The alternative, asking only when the extraction listed it, would leave an unasked `None` and "no match" again.
3. Production's rule table needs `mkc advisor rules sync` after the deploy (the derived rows gain the new conditions).
4. Pinned without a ruling, for the coordinator to confirm: the delimitation is asked only after "several plants: yes" (nested, as the battery inverter); 3.3 gets an explicit one-plant condition, so in the production case of MKC-315 it now ranks before 2.2 with two dependencies; the frontend's new fields are optional and the UI strings are pinned exactly.
5. Cross-lane: `FACT_TEXT` grows by two, so every advisor decision request carries two more "is it stated?" questions (lane C, MKC-48, evaluates that layer).

## MKC-315 (done: PR #316 merged 02.12.2026 16:41)

- **Why (production, 02.12.2026, the user's first live try):** "Einfamilienhaus mit PV-Anlage, Überschusseinspeisung, Speicher mit eigenem Wechselrichter, keine Wärmepumpe." gave PV surplus, a battery on a separate inverter, no §14a device, the generation meter and further households unknown, and "No matching concept". The questions had no answer control ("Options: yes, no" as text) and the edit form had only feed-in, inverter and §14a module. The ticket's comment widens the scope to answer controls and a full edit form.
- **State:** the test agent's red tests are committed (`7f72ec6` to `ecb367c`) and green; built by the development agent (`a8cf386` on); the gate passes; PR #316 merged 02.12.2026 16:41 (Done). The test agent's mutation pass is done (below): backend 41 tried, 40 killed, 1 survived; frontend 47 tried, 41 killed, 6 survived; all 7 survivors equivalent or near-equivalent. No sub-issues (a single-lane fix ticket; the commits name `#315`). Decision 112 (lane B block 111–113, the coordinator's rulings below).
- **Coordinator rulings (02.12.2026) on the open points below:** (1) `conditional` is a `Recommendation.status` only; `MatchResult.status` keeps its MKC-37 meaning, `MatchResult.conditional` is the new list; decision 112. (2) Mixed case (a confirmed match plus conditional concepts): the explanation names the confirmed concept as the recommendation and lists the conditional ones as depending on the answer, never mixed; pinned by the development agent's `test_explain_mixed.py` (red first). (3) Production's 2.2 drafted row is already `human_verified` there (the user reviewed all 5 on 02.12.2026); no action. **Success criterion 3 (the user tries the site in production) is checked with the user after the deploy.** (4) The households question naming no concept is fine; its text stays honest (no "leads to" part when no concept depends on it).
- **Inverter check (the ticket's comment):** the edit form's inverter select starts from the facts. `FactsCard.edit.test.tsx` "shows the separate inverter the read view showed" (a pin, green before the change and after) renders the production facts, reads "Battery: separate inverter" and finds the select at `separate`. So "shared" in production was the user's change or a card kept from older facts; the card is now remounted after each answer (`AdvisorPage.answers.confirm.test.tsx`).
- **Built:** the matcher's conditional concepts (`match.py`: `Dependency`, `ConditionalConcept`, `MatchResult.conditional`, `open_facts`); the explainer's `conditional` status, `Recommendation.conditional`, `OpenQuestion.answers` and the stricter `check_citations` (`explain.py`); the frontend types (`advisor.ts`) the card's "Depends on your answer" region (`RecommendationCard.tsx`); the full edit form (`FactsCard.tsx`); the answer controls on `/advisor` (`AdvisorPage.tsx`, `applyAnswer` in `advisor.ts`).

### MKC-315 red tests (test agent, 02.12.2026)

Backend, `backend/tests/advisor/`:

- `conditional_fixtures.py`: synthetic records shaped like the operator's 2.1, 2.2, 3.2 and 3.3 (PV and battery; stated 9992000000042 or 9992000000133; a bare `concept_key`, as the real catalogue stores it), their rows from `derive_rules`, and the four concepts' drafted rows read from the real `rules.yaml`. One deliberate change: 2.2's prose row is `needs_review` in the file, so `PROSE` holds it as `human_verified`; `PROSE_AS_FILED` holds it as `needs_review`. Both set 2.2's status explicitly, so a re-draft of the file cannot change the tests. Helpers `production_facts()` and `answered()`.
- `test_match_conditional.py` (17): the production case gives 2.2 (needs `pv.generation_metered` "no") and 3.3 ("yes"); each carries its record like a candidate; 2.1 and 3.2 (shared inverter) never appear; answering narrows to one match (2.2 or 3.3); the generation meter alone decides it (no row uses `extra_households`); a concept with an own `needs_review` row is never conditional (answered, it is in `pending_review`, as in MKC-37). Synthetic: a full match has no conditional concept; candidates and conditional concepts side by side (a general PV row gives `ambiguous` 2, 4, 8; C3 is conditional on "yes"); an open generation meter gives 2, 8 ("no") and 3 ("yes"), scores 5, 5, 4; a `None` nobody asks is not open (the dev scenario `pv-generation-meter-unknown` stays `none`); an unknown battery gives 4 (battery yes, inverter shared), then 2 and 8 (battery no); an absent battery is a known fact; no PV contradicts every PV row; an open module; open households ("0", "1 or more"); a general `needs_review` row never makes a concept conditional; deterministic under shuffles.
- `test_explain_conditional.py` (13): status `conditional`, `concepts` empty, `conditional` 2.2 then 3.3 with their dependencies, no `no_match` and no `ambiguous` question; one citation per conditional concept (record page, document hash column) passing `check_citations`; LBS provenance kept; the generation-meter question's `answers` are yes to 3.3 and no to 2.2, the households question's are empty, both texts are `required_questions`'s; the explanation names 2.2 and 3.3 and says "depend", never "fits the confirmed site facts"; both answers give one match (2.2) and no question; a full match has no conditional concept; `no_match` only when nothing fits even conditionally; the unknown-battery answers; inferred stays inferred; `check_citations` rejects an uncited conditional concept, a confirmed concept in a `conditional` result and a conditional one in a `none` result.
- `test_recommend_api.py` (one test appended): the route returns the conditional shape for an open generation meter (2, 8, 3; `depends_on`, citations, `answers`).

Frontend:

- `src/components/advisor/FactsCard.edit.test.tsx` (9): every field starts from the facts; the separate inverter the read view showed (a pin, green before the change); an unstated fact starts as not stated; every fact set on an empty site; the production questions answered in the form leave `unknown`; an answered battery leaves `unknown` (else the matcher reads it unknown while no question asks it); "not stated" lists the fact unknown; "no" removes the PV and battery fields; a §14a device is removed.
- `src/pages/AdvisorPage.answers.test.tsx` (10): an answer control per question (option buttons; a number input and "Answer" without options); answering posts the new facts to `/questions` and then `/recommend` (bodies asserted: the value set, the key out of `unknown`); a number answer; a second answer keeps the first; the facts card (read view and a fresh Edit) shows the answered value; one case each for `battery.present` yes and no, `battery.inverter`, `pv.feed_in`, `sve.modul14a`.
- `src/components/advisor/RecommendationCard.conditional.test.tsx` (9): the "Depends on your answer" region with one article per conditional concept, each heading once on the card; the condition text; LBS marks; citations; no "No matching concept"; "yes: Messkonzept 3.3" in the question; a confirmed concept stays out of the region; no region without conditional concepts; an uncited conditional concept hides the recommendation.

Red state (red run measured at 15:10; committed in `ecb367c` at 15:11) (`DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_b`):

- `uv run pytest tests/advisor/test_match_conditional.py tests/advisor/test_explain_conditional.py tests/advisor/test_recommend_api.py -q`: `30 failed, 7 passed in 2.42s`. Reasons: 16 `AttributeError: 'MatchResult' object has no attribute 'conditional'`, 6 the same for `Recommendation`, 2 `DID NOT RAISE CitationError`, the rest status `none` where `conditional` is pinned, and the no-match explanation. The 7 passes: the six MKC-38 route tests and the determinism guard (vacuous until `conditional` exists).
- `uv run pytest tests/advisor -q`: `30 failed, 318 passed in 18.13s` (MKC-36, 37 and 38 stay green).
- `npx vitest run` over the three new files: `Test Files  3 failed (3)`, `Tests  24 failed | 4 passed (28)`. Failures: no group per question; no "PV system", "Own generation meter" or "Remove §14a device"; no "Depends on your answer" heading. The 4 passes are pins: the separate inverter, the citations list, no "No matching concept" for a status other than `none`, no region without conditional concepts.
- `npx vitest run src/components/advisor src/pages/AdvisorPage src/lib/advisor`: `Test Files  3 failed | 15 passed (18)`, `Tests  24 failed | 73 passed (97)`.
- `ruff check .`, `ruff format --check .`, `uv run mypy`, `npm run typecheck` and `npm run lint` pass (new names are read through `Any` or the module; the card's input is cast).
- Not done: a scratch stub over the production modules (as the MKC-38 pass did) was refused by the permission classifier (the test agent does not edit production files). The expected values were worked out by hand from the fixtures and the matcher's rules; that every test can go green together is not proven by a run. The Berlin fixtures were run through today's `match`: the production facts give `none` (as in production); answered, `match ['2.2']` and `['3.3']`.
- `python scripts/commit_report.py origin/main`: over 200 lines, to disclose in the PR (test files): `7f72ec6` 424, `bb1c6f4` 250, `cc7c7a4` 430.

### MKC-315 pinned interfaces (the development agent follows these; also in each test file's header)

`mkc/advisor/match.py`:

- `Dependency(field: FactKey, value: str)`. The value is in the question's option vocabulary: `pv.feed_in` `surplus` or `full`; `pv.generation_metered` and `battery.present` `yes` or `no`; `battery.inverter` `shared` or `separate`; `sve.modul14a` `"1"` or `"2"`; `extra_households` `"0"` (condition false) or `"1 or more"` (true).
- `ConditionalConcept(RankedConcept)` adds `depends_on: list[Dependency]` (in `FACT_KEYS` order).
- `MatchResult.conditional: list[ConditionalConcept] = []`, ordered like `candidates` (score, natural number, id; the score counts the open conditions too). `status`, `candidates` and `pending_review` keep their MKC-37 meaning. A concept is a candidate or conditional, never both.
- **Open fact:** a field of `required_questions(facts)`, plus `battery.inverter` while `battery.present` is open. A condition on an open fact becomes a dependency; any other condition must hold (a `None` nobody asks still satisfies nothing). A concept with an own `needs_review` row is never conditional; a general `needs_review` row never counts.

`mkc/advisor/explain.py`:

- `Recommendation.status`: `match`, `ambiguous`, `conditional` or `none`. `conditional` when no concept fits on the known facts and at least one fits conditionally; `none` only when nothing fits even conditionally.
- `Recommendation.conditional: list[ConditionalRecommendation] = []`; `ConditionalRecommendation(RecommendedConcept)` adds `depends_on: list[Dependency]`. `concepts` holds only confirmed concepts.
- `citations`: one per concept in `concepts` and one per concept in `conditional`, confirmed first.
- `OpenQuestion.answers: list[AnswerOutcome] = []`, `AnswerOutcome(answer: str, record_keys: list[str])`: on `unknown_fact` questions, only answers that lead to a conditional concept, in option order (households: `"0"` before `"1 or more"`). `text` and `field` stay `required_questions`'s.
- No `no_match` in a `conditional` result; no `ambiguous` question for conditional concepts. The explanation names each conditional concept and says it depends on the answers, never that it fits the confirmed facts.
- `check_citations` also raises for an uncited conditional concept, a confirmed concept in a `none` or `conditional` result, and a conditional concept in a `none` result.
- Route: `POST /api/advisor/recommend` returns the new fields (no route change expected).

Frontend:

- `src/lib/advisor.ts`: `Dependency`, `ConditionalConcept`, `AnswerOutcome`; `OpenQuestion.answers`; `Recommendation.status` gains `'conditional'`; `Recommendation.conditional`.
- `/advisor` questions: each a `role="group"` named by the question text; option buttons named by the option; without options a number input and a button "Answer". Answering sets the fact on the confirmed facts, removes its key from `unknown`, posts `/questions` and then `/recommend` (no extra click); the new facts become the confirmed facts and the facts card's facts (read view and Edit). Mapping: yes and no to booleans; `battery.present` yes `{present: true, inverter: null}`, no `{present: false, inverter: null}`; `sve.modul14a` to a number on every device without one; households the typed number.
- `FactsCard` edit labels: "PV system", "PV feed-in", "Own generation meter", "Battery", "Battery inverter", "Add §14a device" (adds a heat pump without a module), "§14a device type", `§14a module (<type>)`, "Remove §14a device", "Further households" (a number). A value takes the fact out of `unknown`; "not stated" puts it in.
- `RecommendationCard`: a region with the heading "Depends on your answer" (only when `conditional` is not empty), one `<article>` per conditional concept: the heading `Messkonzept <number>: <title>`, the list "LBS codes", the condition `if <fact> is <value>` (joined by " and "; fact names: PV feed-in, own generation meter, battery, battery inverter, §14a module, further households). A question with `answers` shows `<answer>: Messkonzept <number>` per answer. An uncited conditional concept hides the recommendation ("without a citation"). Never "No matching concept" for `conditional`.

### MKC-315 open points for the coordinator (answered: see the rulings above)

1. The status: a new `conditional` on `Recommendation` only (`MatchResult.status` unchanged). Not `ambiguous`: MKC-38 pins that as tied confirmed concepts under "Recommendation".
2. Conditional concepts beside a confirmed match: both lists are filled (`test_candidates_and_conditional_concepts_side_by_side`), and on the card a confirmed concept stays out of the region. The explainer's status, text and questions for that mix are not pinned.
3. **Production's 2.2 row:** `rules.yaml` holds 2.2's prose row as `needs_review`. Unless a person verified it on `/advisor/rules`, production holds 2.2 back: with the open generation meter 2.2 does not show as conditional, and the answer "no" ends at "waits for review", not at a match. Success criterion 3 (the user tries the site in production) then needs that review first. The fixture has only four concepts: in production 4.2 and 5.2 also fit a separate inverter with a generation meter (the MKC-37 data above), so the answer "yes" probably ends `ambiguous` (3.3, 4.2, 5.2); only "no" narrows to one concept.
4. No rule row conditions on `extra_households` (derive leaves it unset; no drafted row sets it), so its question names no concept.

### MKC-315 conflicts with existing tests (unchanged; for the development agent)

- `FactsCard.details.test.tsx` "shows no edit fields for parts the site does not have": expects no combobox in the edit form of an empty site; the new "PV system", "Battery" and "Further households" fields are always there. Change it with a reason in the PR body (for example: no feed-in, generation-meter or inverter field without PV or battery).
- `AdvisorPage.details.test.tsx` "shows the options of a question" (`Options: surplus, full`): stays green only if the page keeps that text next to the buttons; if the text goes, change the test with a reason.
- `advisor.recommend.test.ts`: its header comment lists the MKC-38 `Recommendation` type; a comment only, no assertion.
- No backend conflict found (every test in `tests/advisor` with an open fact checked by hand): the dev scenario `pv-generation-meter-unknown` (a `None` not listed unknown) stays `none` under the open-fact rule; `test_a_needed_unknown_fact_becomes_an_open_question` keeps the question text; `test_match.py::test_unknown_battery_satisfies_no_battery_condition` asserts only `MatchResult.status`, which stays `none`.
- Watch: `test_explain_more.py::test_open_facts_are_named_in_the_explanation` (`pv(feed_in=None)`, an open feed-in) becomes `conditional` (2 and 8 on "surplus", 7 on "full"); it stays green only if the conditional explanation keeps the words "open questions".
- Watch: `FactsCard` copies `facts` into its draft once, at mount. After an answer the page must give the card the new facts (for example a `key`), or "Confirm" re-posts the old ones.

### MKC-315 changed tests (development agent; reasons also in the PR body)

- `FactsCard.details.test.tsx` "shows no edit fields for parts the site does not have": the empty site's form now always has "PV system", "Battery", "Add §14a device" and "Further households" (every matcher fact can be set). The test now expects exactly the two selects "PV system" and "Battery", no feed-in, generation-meter, inverter or §14a fields, and still that an untouched Confirm sends the facts unchanged.
- `AdvisorPage.test.tsx` "asks the questions for the edited facts, not the extracted ones" (MKC-36, not flagged by the test agent): it expected `battery.inverter` to stay in `unknown` after the user set the inverter in the form. Under the MKC-315 pin a value takes its fact out of `unknown` (as the answer flow does), so the expected body now has `unknown: []`; the edited inverter is still asserted.
- The test agent's tests are unchanged (`git diff ecb367c -- <their files>` is empty). `AdvisorPage.details.test.tsx` ("Options: surplus, full") and `test_explain_more.py` ("open questions") stay green unchanged: the page keeps the "Options: …" text beside the buttons, the conditional explanation says "your answers to the open questions".

### MKC-315 development agent's tests

- `backend/tests/advisor/test_explain_mixed.py` (2, ruling 2, red first at `dff89f5`): a confirmed match (7) beside a conditional concept (3): status `match`, citations 7 then 3, no `ambiguous` question, the meter question's `yes` leads to 3; the explanation names 7, says "fits the confirmed site facts" once, then "depend on your answer", then 3 with `if own generation meter is yes`.
- `frontend/src/components/advisor/FactsCard.pv.test.tsx` (1, red first at `43846ef`): a PV system switched on in the form lists `pv.generation_metered` unknown (the meter question is asked only when listed; otherwise nothing asks it and the matcher reads it unknown).
- `frontend/src/pages/AdvisorPage.answers.confirm.test.tsx` (1, the coordinator's risk, red first at `8d0ab9b`): after an answer, Confirm posts the answered facts (`generation_metered: true`, `unknown: ['pv.kwp']`), not the old ones.

### MKC-315 mutation pass (test agent, 02.12.2026)

One mutant at a time on `ee0a012`, in a scratch copy of the tree exported with `git archive` (the lane worktree's production files were never touched), each file restored after its run; the script is not committed. Backend: `pytest tests/advisor -x -q` (`DATABASE_URL` on `mkc_lane_b`, the copy's `src` first on `PYTHONPATH`); frontend: `npx vitest run src/components/advisor src/pages/AdvisorPage src/lib/advisor --bail 1` (the lane's `node_modules` linked in). Scope: the conditional logic in `match.py`; the conditional parts of `explain.py` (status, answers, explanation, `check_citations`); `applyAnswer` in `advisor.ts`; the edit form in `FactsCard.tsx`; the answer controls in `AdvisorPage.tsx`; the conditional region in `RecommendationCard.tsx`.

| Part | First run | Gap tests | Survivors again | Final |
|---|---|---|---|---|
| Backend (`match.py`, `explain.py`) | tried 39, killed 24, survived 15 | `test_conditional_gaps.py` (12 tests, `b829602`) | tried 17 (the 15 and E8, E20, first applied in this round), killed 16, survived 1 | 41 tried, 40 killed, 1 survived |
| Frontend (lib, form, page, card) | tried 47, killed 26, survived 21 | `FactsCard.edit.gaps.test.tsx` (10), `AdvisorPage.answers.gaps.test.tsx` (4), `RecommendationCard.conditional.gaps.test.tsx` (1) (`42d941c`) | tried 21, killed 15, survived 6 | 47 tried, 41 killed, 6 survived |

Real gaps found and killed:

- Backend: a battery "no" with an inverter need (M7, M19); two rows needing different answers (M6); a bound row whose needs the drawing lacks (M9, untested since MKC-37); the row choice by more conditions, then fewer answers (M13, M14); dependencies in fact order for bound rows (M17); a bound conditional concept's score (M20); a held-back concept with an open fact named pending (M10); the households answers and their order (E1, E15); answers limited to the question's fact (E3); the "wait for a rule review" sentence (E6); the explanation's order (E14).
- Frontend: an empty number answer posted as 0 (P7); answer buttons not disabled while sending (P6); a stale card after a failed answer (P9); every module overwritten (L5); `unknown` after PV off, feed-in, battery "no", inverter "not stated", duplicates (F2, F3, F4, F10, F12, F19); an absent battery shown as "not stated" (F7); the added device's type (F14); negative households (F18); "not stated" offered for the PV system (F21); only the first concept of an answer named (R8).

Final survivors, all equivalent or near-equivalent:

- M5: `_satisfied` without `value is not None`: equivalent; a rule condition's wanted value is never `None`, so `None == wanted` is always false.
- P8: `onAnswer(count)` for `String(Number(count))`: equivalent; the button needs digits only, and `applyAnswer` takes `Number(answer)`.
- P10: no `confirmed === null` guard in `onAnswer`: equivalent; answer controls render only with questions, which only a confirmation sets.
- L3: a `battery.present` answer keeps the old inverter: equivalent; that question is asked only while `battery` is null.
- L4: a `battery.inverter` answer keeps the old `present`: equivalent; that question is asked only while a battery is present.
- F8: "Battery: yes" drops an earlier inverter: near-equivalent; the form nulls the inverter whenever the battery goes, so only an extracted `{present: false, inverter: x}` would differ.
- F22: "PV system: yes" always starts from no PV: equivalent; the select fires "yes" only when there is no PV.

Gap tests run against the real code: backend `12 passed`, frontend `Test Files  3 passed (3)`, `Tests  15 passed (15)`; `ruff`, `npm run typecheck` and `npm run lint` pass. `commit_report.py`: `b829602` 216 and `42d941c` 313 lines (test files), to disclose.

## MKC-313 (done: PR #314 merged 02.12.2026 13:54)

- **Why:** after the MKC-38 deploy, `POST /api/advisor/facts` answered 503 (`ModelConfigError`): production ran with the default `MKC_MODEL_MODE=replay` and had no OpenRouter key. The coordinator added `MKC_OPENROUTER_API_KEY` to `mkc-secrets` on the VM (02.12.2026); the live mode was missing.
- **No test agent** (a one-line config change); the development agent wrote the red check itself. No sub-issues; the commits name `#313`. No decision number.
- **Red check:** `scripts/check_helm.py` (run by the CI `docs` job and the pre-PR gate) now requires `env.MKC_MODEL_MODE: live` in the chart's `values.yaml`, `replay` in `ci-values.yaml` (the kind test calls no provider) and no override in `deploy/vm/values-production.yaml`. Seen red at `d24dc61` (the check over `main` `58162c2`): two problems, exit 1.
- **Board:** #313 added to the board and set to In progress; PR #314 (`Closes #313`, assigned to `qamran`) added; both set to Testing. PR #314 merged 02.12.2026 13:54 (merge commit `427088e`).
- **Fix:** `values.yaml` `env.MKC_MODEL_MODE: live`; `ci-values.yaml` `MKC_MODEL_MODE: replay` (the kind smoke test reads only `/health` and `/api/version`, which build no model client; the worker builds one only once it holds a run, and kind starts none). `python scripts/check_helm.py` exit 0. A copy with `MKC_MODEL_MODE: replay` added to the production values gives the override problem. No VM copy of the production values is needed: the deploy fetches the chart at the commit.
- **Docs:** runbook section "Production model settings (MKC-313)" (key, mode, what is live, spend limits, key rotation), the `backend/.env` and `mkc-secrets` rows; status doc MKC-313 line; backlog MKC-313 section.

## MKC-38 (done: PR #312 merged 02.12.2026 12:50)

- `MKC-38` (`#38`, explainer with checked citations): the test agent's red tests are committed (`8720fda` to `4cea1d5`, with this file in `6b32217` and `beb044c`); built by the development agent (`ebadddd` to `56d422f`, lane file `a3717cf`); PR #312 (`Closes #38`, assigned to `qamran`) merged 02.12.2026 12:50 after a review PASS; #38 closed. No sub-issues: the ticket is small and the commits name `#38`, as MKC-307 did. The test agent's mutation pass is done (below): backend 40 tried, 37 killed, 3 survived; frontend 25 tried, 23 killed, 2 survived; all 5 survivors equivalent or wording only.
- **Coordinator rulings (02.12.2026) on the test agent's open points:**
  1. The explanation is a template built by code from the match, the records and the facts. No model call in MKC-38 and no live call; `recommend` accepts `client` and does not use it.
  2. Accepted deviations from the ticket text: `check_citations(rec, concepts)` takes the approved set; the route body is a bare `SiteFacts`. The backlog's "Interfaces" and "As built" and the design doc say so.
  3. Each shown concept carries only its matched LBS code.
  4. The extra "Get recommendation" click after the questions.
  5. Decisions 111–113 for MKC-38.
- **Development agent, commits so far:**
  - `mkc.advisor.explain`: models, `recommend` (template), `check_citations`, `recommend_site`; `test_explain.py` 35 passed.
  - `POST /api/advisor/recommend` in `mkc.advisor.api` (no model client; a `CitationError` is a 500); `test_recommend_api.py` 6 passed.
  - `recommend(facts)` and the `Recommendation` types in `frontend/src/lib/advisor.ts`; `advisor.recommend.test.ts` 2 passed.
  - `RecommendationCard` (`frontend/src/components/advisor/`): concept headings, LBS codes stated or inferred, the explanation, citations (operator, Messkonzept number, page, the document hash's first 12 characters), open questions; nothing but a notice when a shown concept has no citation.
  - `/advisor`: "Get recommendation" appears once `/questions` has answered (also with questions still open: they come back as the card's `unknown_fact` questions) and posts the confirmed facts; a new extraction or confirmation clears the card. `AdvisorPage.recommend.test.tsx` 11 passed; the development agent's `AdvisorPage.recommend.flow.test.tsx` (2 tests, written next to the code, each checked to fail on a page without the behaviour).
  - `test_explain_more.py` (development agent, 2 tests): a citation with another record's number is rejected; an open fact is named in the explanation also without a match (red first: the no-match text left it out; fixed in the next commit).
  - Docs: design doc (section 7 `Recommendation`, section 9 step 5, decision 111, feature 55), backlog MKC-38 ("Interfaces" with both accepted deviations, "As built"), status doc (MKC-37 and MKC-307 done, the MKC-38 line, the 111–113 block row). No runbook step: the route reads the rule table and catalogue production already holds.

### MKC-38 red tests (test agent, 02.12.2026; the red state below is as it stood at 11:55, before the development agent)

Backend, `backend/tests/advisor/` (the module is imported inside each test, so each test fails on its own, not the collection):

- `test_explain.py` (35 tests, pure, no database): the ticket's three named tests `test_citation_to_unapproved_record_rejected`, `test_ambiguous_result_lists_questions_for_operator`, `test_explanation_mentions_inferred_lbs_as_inferred`; a match shows one concept with its stated LBS; one citation per shown concept, of its record's page; citations name the `document_hash` column, not the body; an inferred LBS never marked stated in an ambiguous result; no match shows no concept and no citation; an unknown fact becomes an open question; a concept waiting for rule review becomes an open question; an out-of-scope site lists its notes; another operator's records never shown; every dev scenario passes the citation check (10); same input, same output; `check_citations`: a valid one passes, and another operator's record, a wrong page, another record's id, the body's document, a record missing from the approved set, a concept without a citation and a concept in a `none` result are each rejected; `CitationError` is a `ValueError`; a model reply never marks an inferred code stated; model calls use role `explain`, `chat`, no tools, no record data in the system message; a model error never loses the recommendation.
- `test_recommend_api.py` (6 tests, database): the match with checked citations (column hash, record page), questions for an ambiguous site, no match shows nothing to cite, a citation that fails the check is never returned (500, detail `The recommendation failed its citation check`), 401 without a token, 422 for a body that is not `SiteFacts`. The fixture makes `ModelClient.from_settings` and `DecisionClient.from_settings` raise, so the route can only use the replaced `get_model_client`.

Frontend:

- `src/lib/advisor.recommend.test.ts` (2): `recommend(facts)` posts the confirmed facts to `/api/advisor/recommend`; it throws with the backend status.
- `src/pages/AdvisorPage.recommend.test.tsx` (11): posts after the questions; no button before the facts are confirmed; concept number and title; LBS stated or inferred, never an inferred one as stated; the explanation; citations with operator, record and PDF page; open questions; no match says so and still lists the questions; no concept without a citation is shown as a recommendation; nothing of the recommendation when one of two concepts has no citation; the status when the request fails.

Red state at 11:55 (`DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_b`):

- `uv run pytest tests/advisor/test_explain.py tests/advisor/test_recommend_api.py -q`: `41 failed in 2.01s`: 36 `ModuleNotFoundError: No module named 'mkc.advisor.explain'` (all of `test_explain.py` and the tampered-citation route test), 5 `404` (no route).
- `uv run pytest tests/advisor -q`: `41 failed, 265 passed in 17.81s` (MKC-36 and MKC-37 stay green).
- `npx vitest run src/lib/advisor.recommend.test.ts src/pages/AdvisorPage.recommend.test.tsx`: `Test Files  2 failed (2)`, `Tests  12 failed | 1 passed (13)`. The lib tests fail on "`recommend` is exported from @/lib/advisor"; the page tests on the missing "Get recommendation" button; the one pass is the guard "offers no recommendation before the facts are confirmed".
- `ruff check .`, `ruff format --check .`, `uv run mypy`, `npm run lint` and `npm run typecheck` pass (the lib test reads `recommend` through the module namespace, so the typecheck needs no export yet).
- Each file was checked once against a scratch stub (an `explain.py`, a route and a page card; not committed, removed): backend `41 passed`, frontend `Test Files  6 passed (6)`, `Tests  29 passed (29)` together with the four other `AdvisorPage*` files (MKC-36 and MKC-47), so the pinned flow keeps them green. A route that skips the check and builds its own client: `4 failed, 2 passed`.
- `python scripts/commit_report.py origin/main`: over 200 lines, to disclose in the PR: `8720fda` 383, `c3ec6af` 230 (test files).

### MKC-38 pinned interfaces (the development agent follows these; also in each test file's header; built as pinned, with the rulings above)

`mkc/advisor/explain.py` (new):

- `LbsMark(code, provenance: "stated" | "inferred")`; `RecommendedConcept(concept_id, record_key, number, title, lbs: list[LbsMark])`; `record_key` is `Concept.record_key`.
- `RecordCitation(record_key, concept_id, number, document, page)`: `document` is `Concept.document` (the `document_hash` column), `page` the record's `body.source.page`. Not named `Citation`: `mkc.advisor.rules.Citation` is a rule's quote.
- `OpenQuestion(kind, text, record_keys: list[str] = [], field: FactKey | None = None)`, `kind` one of `ambiguous`, `pending_review`, `unknown_fact`, `no_match`, `out_of_scope`.
- `Recommendation(operator_id, status: "match" | "ambiguous" | "none", concepts, explanation, citations, questions)`: design section 7's "ranked concept ids, LBS code" became `concepts` with their LBS marks.
- `recommend(facts, *, rules, concepts, client: ModelClient | None = None) -> Recommendation`, pure like `match`; the operator is `facts.operator_id`. Shown concepts: the top candidate for `match`, every candidate tied at the top for `ambiguous`, none for `none`, in rank order, each with the matched LBS code and its provenance. Exactly one citation per shown concept, nothing else. Questions: one `ambiguous` (the tied record keys; the text names each number); one `pending_review` (`MatchResult.pending_review`); one `unknown_fact` per `required_questions(facts)` entry (same `field` and `text`); one `out_of_scope` per scope note (its `message`, and nothing else); `no_match` when the status is `none`, the site is in scope and no concept waits for review. For a stated-only match without open facts, `questions` is empty and the explanation never says "inferred".
- `recommend_site(session, facts, client=None)`: `recommend` (read from the module at call time) over `load_rules` and `load_concepts(session, facts.operator_id)`, then `check_citations` against those concepts; a `CitationError` propagates.
- `CitationError(ValueError)`; `check_citations(rec, concepts) -> None`: the ticket's `check_citations(rec)` gets the approved set (`concepts`) as its second argument. It raises when a citation names a record not in `concepts` or another operator's, when its document, page or id is not that record's, when a shown concept has no citation, or when a `none` result shows a concept.
- The explanation, LBS marks, citations and questions come from code. A model is optional: if used, role `explain` (already in `models.yaml`), `ModelClient.chat`, no tools, record and site data only in user messages, wrapped as data; its reply can never mark an inferred code stated, and a `ModelError` falls back to the code-built text. Decided by the coordinator (ruling 1, decision 111): no model call in MKC-38; `client` is accepted and not used.

API: `POST /api/advisor/recommend` (any signed-in user), body a bare `SiteFacts` (as `/questions`), returns `Recommendation` from `recommend_site`; a `CitationError` becomes 500 with the detail `The recommendation failed its citation check`; 401 without a token, 422 for a bad body. The route takes its client only from `get_model_client` (the tests replace it with a fake) or uses none; it never builds a `ModelClient` or `DecisionClient` itself.

Frontend:

- `src/lib/advisor.ts`: the types above and `recommend(facts): Promise<Recommendation>` (POST, JSON, throws with the status like `requiredQuestions`).
- `/advisor`: after "Confirm" the page asks `/questions` as before; once they are shown (also while some are open), a button "Get recommendation" posts the confirmed facts. No automatic call: the MKC-36 tests mock facts then questions in order and count the calls.
- The card: a heading "Recommendation"; per shown concept a heading `Messkonzept <number>: <title>` and a list labelled "LBS codes" with items `<code> (stated)` or `<code> (inferred)`; the explanation as sent; a list labelled "Citations" (each item names the operator id, `Messkonzept <number>` and `page <page>`); a list labelled "Open questions" (every status); status `none`: "No matching concept" and no concept heading; if any shown concept has no citation, nothing of the recommendation is shown (no concept heading, no LBS code, no explanation), and the text "without a citation" says why.

### MKC-38 mutation pass (test agent, 02.12.2026)

One mutant at a time on `7d8f34e`, applied by a scratch script, the file restored after each run; production code unchanged, nothing of the script committed. Backend: `uv run pytest -x -q` over `test_explain.py`, `test_explain_more.py`, `test_recommend_api.py` (and `test_explain_gaps.py` once written), `DATABASE_URL` on the lane B server. Frontend: `npx vitest run` over `advisor.recommend.test.ts`, `AdvisorPage.recommend.test.tsx`, `AdvisorPage.recommend.flow.test.tsx` (and `AdvisorPage.recommend.gaps.test.tsx` once written). Scope: `mkc/advisor/explain.py`, the `/recommend` route in `mkc/advisor/api.py`, `recommend()` in `src/lib/advisor.ts`, `RecommendationCard.tsx` and the flow in `AdvisorPage.tsx`.

| Part | First run | Gap tests | Survivors again | Final |
|---|---|---|---|---|
| Backend (`explain.py`, route) | tried 40, killed 27, survived 13 | `test_explain_gaps.py` (9 tests, `b8e840a`) | tried 13, killed 10, survived 3 | 40 tried, 37 killed, 3 survived |
| Frontend (lib, card, page) | tried 25, killed 15, survived 10 | `AdvisorPage.recommend.gaps.test.tsx` (6 tests, `c5c9de3`) | tried 10, killed 8, survived 2 | 25 tried, 23 killed, 2 survived |

Real gaps found and killed:

- Backend: lower-ranked candidates shown (B2); the pending-review question named the record key or read " and Messkonzept 4" (B3, B8); the out-of-scope and pending-review explanations (B15, B16); a single match explained as a tie (B18); `record_key` taken from the bare `concept_key`, as the real catalogue stores it (B23); three citation checks masked by the uncited check (another operator's record as an extra citation B30, a concept and citation agreeing on a wrong id B31, a shown concept with a wrong id B36).
- Frontend: a single citation hidden (F10); a citation matched by record key only, or by key or id (F4, F5); the button before the questions arrive (F17), not disabled while loading (F18, F25); a stale card after a new confirm (F20) or a failed second request (F21).

Final survivors, all equivalent or wording only:

- B17: the no-match explanation without the operator id: wording; the card names the operator in each citation.
- B22: the explanation without the page: wording; every shown concept's page is in its citation, which the tests pin.
- B27: `by_key` without the operator filter: equivalent; `pending_review` holds only the asked operator's record keys, which carry the operator prefix.
- F23: a new extraction no longer clears `confirmed`: equivalent; the button also needs `questions`, which the extraction clears, and only a confirmation sets them again, with the new facts.
- F24: the card also waits for `questions`: equivalent; every path that clears `questions` clears the recommendation too.

## MKC-37 (done: PR #306 merged 02.12.2026 09:23; MKC-307, PR #308, merged 10:39)

The MKC-37 notes below are kept as they stood before the merge.

- `MKC-37` (`#37`): PR #306 is open (`Closes #37`); #37, sub-issues MKC-37.1 to 37.8 (#296 to #303) and the PR are assigned to `qamran` and set to Testing. Decisions 108–110 recorded. Built, mutation pass done, live drafting run done: `rules.yaml` holds the 12 drafted Berlin rows (7 `machine_verified`, 5 `needs_review`, EUR 0.125892).
- **Review:** the review agent's verdict on `74fd0f9` was FAIL, docs and PR body only (this file stale, a local path in this file, the old "user-verified" wording in the backlog and design doc, the status doc's "empty until the live run", a changed test without a reason in the PR body). This round fixes them; then the review agent checks again.
- **Test agent tests changed (each with its reason in the PR body):**
  - `test_rules_file.py` (ruling E: the file holds only drafted rows; the derived-row check became `test_the_file_holds_only_drafted_rows`; the non-empty check was relaxed until the live run and is back).
  - `test_derive.py` (ruling 1, decision 109 (2): `feed_in` only from a stated LBS structure; changed red first in `d1fcfd6`, built in `ecff6bf`).
  - `test_rules_db.py` (`221a35a`: `test_load_concepts_keeps_the_operators_records` also asserts `document_hash`; the guard bug fix: the live-run guard now compares the record's document hash column, not `body.source.document`).
  - `tests/models/test_config.py::test_roles_match_the_ticket` (the two new roles appended).
- **The development agent's own tests:** `test_match_bound.py` was seen red first; `test_rules_review.py`, `test_drafting_more.py`, `test_rules_cli.py`, `test_rules_api_review.py` (partly) and the two frontend `*.review.test.*` files were mostly written next to the code; the mutation pass (below) weighed them and added gap tests.
- **Interfaces beyond the pinned ones below:** `Rule.concept_key`, `Rule.review_requested_by/at`, `Rule.review_reason`, `RuleBody` holds the one-condition check (`RuleWhen` may be empty, for a drafter that finds none), `Concept.record_key`, `Concept.document_hash`, `MatchResult.pending_review`, `send_to_review`, `SyncResult`, `rules_path()`, `lbs_path()` (settings `MKC_RULES_FILE`, `MKC_LBS_FILE`, shipped in the image), `draft_with_cost`, `NoProseCondition`, `POST /api/advisor/rules/{id}/review`, `sendToReview`.
- **Shared files touched:** `mkc/models/types.py` `Role` and `models.yaml` (lane B block), `mkc/db/models.py` (appended `AdvisorRule`), migration `0020_advisor_rule.py` (`down_revision` 0019), `mkc/cli.py` (appended `advisor` mount), `mkc/models/client.py` (a read-only `config` property, 5 lines), `mkc/config.py` and `.env.example` (lane B block), `backend/Dockerfile` (the two data files), `frontend/src/App.tsx` (one route). `mkc/api/app.py` unchanged: the rule routes are on the existing advisor router.
- **Changed success criterion (the user, 01.12.2026):** "User task: only rows the two models disagree on are verified by the user; hours logged." (replaces "rule table verified; hours logged"). The rule table is derived plus two-model checked (decisions 108–110); the user reviews only the `needs_review` rows.
- **User task moved (the coordinator, 02.12.2026):** the user found the current `/advisor/rules` page too hard to use, so the review of the 5 `needs_review` rows and its hours move to MKC-307 (#307, the redesigned review page, criterion "The user reviews the 5 needs-review rows on the new page"). In PR #306 that criterion is marked as moved, not ticked.

### Coordinator rulings (wave 8; the development agent records them in decisions 108+)

1. **New ruling 1 (the user, 01.12.2026, "can we minimize reliance on me?"):**
   a. Derived first: rows built deterministically from verified data (the approved catalogue `messkonzept`, `lbs_structures.yaml`); status `derived`, sources record key and LBS structure; no further verification.
   b. AI only for prose conditions: role `rule_draft` drafts the condition with a page citation; a second model of a different family (role `rule_check`, the `ensure_independent` idea from `mkc/gold`) checks it against the cited text.
   c. Both agree and the quote is on the cited page: `machine_verified` (both model ids recorded); else `needs_review`.
   d. The user reviews only `needs_review` rows, in a form in the product; `human_verified` needs a human verifier and time.
   e. `match` uses `derived`, `machine_verified` and `human_verified`, never `needs_review`; each `RankedConcept` carries the rule's status and provenance.
   f. The matcher calls no LLM. The drafting and cross-check run is one live run on the coordinator's go, budget EUR 0.30, logged here. Tests use fakes and replay.
2. (Folded into 1 (f).)
3. Tests run on fixtures: synthetic catalogue rows and dev scenarios, not the 19 local Berlin records.
4. Migration: the next free number from `main` (0020); lane A may pick it too, the coordinator re-chains whichever PR lands second.

### Red tests (test agent)

Backend, `backend/tests/advisor/`:

- `scenarios.py`: synthetic operator `musterstadt-netz` (8 concepts, record keys `musterstadt-netz:<n>`) and `andere-netz` (1); 7 synthetic rules in all usable statuses; 10 `DEV_SCENARIOS` (no dev scenario set exists yet; E3 brings it). Rule semantics and ordering in its docstring.
- `test_match.py`: `test_dev_scenarios` (10), `test_no_match_returns_none_status`, `test_two_equal_candidates_returns_ambiguous`, `test_same_input_same_output` (shuffled rules and concepts), ranking, `test_needs_review_rules_are_ignored`, `test_usable_rule_statuses_match` (3), `test_ranked_concept_carries_the_rule_provenance`, operator filter, out of scope, unknown battery, extra households, LBS provenance, concept needs.
- `test_match_no_llm.py`: static import check of `match`, `rules`, `derive`; runtime check with every client entry point raising.
- `test_rules_model.py`: the four statuses and their provenance rules, `human_verified` only with verifier and time, `RuleBody` refuses status, provenance and verifier, file loader refusals.
- `test_rules_file.py`: the real `rules.yaml` (exists, not empty, holds only drafted rows each bound to a concept (ruling E; first pinned as "derived rows cite their LBS code"), sources, machine-verified rows name two families, unique ids, Codeliste codes, no human-verified row) and roles `rule_draft`, `rule_check` in `models.yaml`, independent.
- `test_derive.py`: one derived rule per concept, deterministic, sources, conditions read from the drawing except the feed-in, which comes only from a stated LBS structure that decides it (ruling 1; a stated, inferred and optional case), own rule never excludes its concept, non-Codeliste codes dropped, derived rules alone match three drawn scenarios.
- `test_drafting.py`: agreement plus valid citation is `machine_verified`; disagreement, a quote not on the page or a missing page is `needs_review`; the checker sees condition and cited text; page text never in the system message; stable id; same-model and same-family checker refused.
- `test_rules_db.py` (DB): sync stores status and provenance, refuses `human_verified`, replaces rows that aren't human-verified, never overwrites a human-verified one; `verify_rule` only for `needs_review` (`NotReviewableError`), keeps provenance, marks `edited`, refuses a blank verifier; `load_concepts` (keeps the record's `document_hash`, asserted since `221a35a`); `match_site` never uses `needs_review` rows, uses derived ones.
- `test_rules_api.py` (DB): list with status and provenance; verify sets `human_verified`, admin and time; 409 for derived and machine-verified rows; 422 for status, verifier, time, provenance or `edited` in the body and for bad bodies; 404; 401 and 403; `GET /api/advisor/lbs`.

Frontend: `src/lib/advisorRules.test.ts`, `src/pages/AdvisorRulesPage.test.tsx` (lists only `needs_review` rows).

Red state at 21:16 (backend with `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_b`):

- `uv run pytest tests/advisor -q`: `8 errors in 0.68s`, each a `ModuleNotFoundError`: `mkc.advisor.match` (4 files), `mkc.advisor.rules` (2), `mkc.advisor.derive` (1), `mkc.advisor.drafting` (1); collection errors stop the run. With `--continue-on-collection-errors`: `54 passed, 8 errors in 11.25s` (MKC-36 stays green).
- `npx vitest run src/lib/advisorRules.test.ts src/pages/AdvisorRulesPage.test.tsx`: `Test Files  2 failed (2)`, `Tests  no tests` (failed to resolve `./advisorRules` and `./AdvisorRulesPage`).
- `npm run typecheck`: 3 errors, all TS2307 for the missing modules.
- `ruff check`, `ruff format --check`, `uv run mypy` and `npm run lint` pass.
- The fixtures were checked once from a scratch script (stub `match` and `rules` modules, nothing committed): the 9 concept bodies validate as `MesskonzeptDraft`, the 10 scenarios as `SiteFacts`, every fixture LBS code is in the Codeliste.
- `python scripts/commit_report.py origin/main`: commits over 200 lines, to disclose in the PR: `42a1abe` 253, `df5bd73` 201, `79fe97b` 220, `4637793` 272, `5e7e837` 227.
- Full `npx vitest run` at 21:00: `Test Files  4 failed | 31 passed (35)`, `Tests  2 failed | 170 passed (172)`: the 2 new files plus two 5 s timeouts (`ReviewPage.gold.diff.test.tsx`, `BlindPanel.test.tsx`), load-dependent (alone on this branch: failed once, passed once; passed on `106c99a`); not lane B's files.

### Pinned interfaces (the development agent follows these)

`mkc/advisor/rules.py` (no model, decision, RAG, HTTP or drafting import):

- `RuleWhen` (extra forbidden), all optional, `None` = any: `pv`, `generation_metered`, `battery`, `sve`, `extra_households: bool`; `feed_in: "surplus" | "full"`; `battery_inverter: "shared" | "separate"`; `sve_modul14a: Literal[1, 2]`; at least one condition set
- `ConceptNeeds` (extra forbidden): `meter_purposes`, `no_meter_purposes: list[Purpose]`, `components`, `no_components: list[ComponentKind]`
- `RuleBody` (extra forbidden): `title`, `when`, `lbs` (at least one; each in the Codeliste), `concept`
- `Citation(document, page >= 1, quote)`; `Provenance(sources: list[str] (min 1, non-blank), drafted_by, checked_by: str | None, citation: Citation | None)`
- `RuleStatus = "derived" | "machine_verified" | "needs_review" | "human_verified"`; `USABLE_STATUSES`
- `Rule(RuleBody)`: `id`, `status`, `provenance`, `verified_by`, `verified_at`, `edited = False`; derived: no model ids or citation; machine_verified: drafter, checker, citation; needs_review: drafter, citation; human_verified if and only if verifier (not blank) and time
- `RULES_FILE`, `RulesFileError(ValueError)`, `load_rules_file(path=RULES_FILE)` (refuses bad rows, duplicate ids, human-verified rows)
- table `advisor_rule`; `sync_rules(session, rules)`; `load_rules(session)` by id; `UnknownRuleError(LookupError)`, `NotReviewableError(ValueError)`; `verify_rule(session, rule_id, body, verified_by, at) -> Rule` (needs_review only)

`mkc/advisor/derive.py` (no LLM): `derive_rules(concepts, structures) -> list[Rule]` (mapping in the test file's docstring).

`mkc/advisor/drafting.py`: roles `rule_draft`, `rule_check` (in `Role` and `models.yaml`); `DraftedCondition(when, page, quote)`, `ConditionCheck(supported, reason)`; `draft_rule(concept, pages, client) -> Rule` (refuses a same-family checker before any call); `ensure_rule_checker_independent(config)` (`ModelConfigError`).

Files outside lane B's package the development agent must edit (shared-file rules apply): `mkc/models/types.py` (`Role`), `mkc/models/models.yaml` (two roles), `mkc/db/models.py` (the `advisor_rule` model), a new migration, `mkc/api/app.py` (if a new router), `frontend/src/App.tsx` (the `/advisor/rules` route).

`mkc/advisor/match.py` (no LLM): `Concept(id, concept_key, body: MesskonzeptDraft)`; `MatchedRule(id, status, provenance)`; `RankedConcept(concept_id, concept_key, number, title, lbs_code, lbs_provenance, score, rules: list[MatchedRule], document, page)`; `MatchResult(status, candidates)`; `match(facts, operator_id, *, rules, concepts)`; `load_concepts(session, operator_id)`; `match_site(session, facts, operator_id)`.

API: `GET /api/advisor/rules` (admin, by id, all statuses), `POST /api/advisor/rules/{rule_id}` (admin, `RuleBody`, needs_review only: 409 otherwise, 404, 422), `GET /api/advisor/lbs` (signed-in).

Frontend: `src/lib/advisorRules.ts` (`RuleRow`, `RuleBody`, `listRules`, `listLbs`, `verifyRule`); `src/pages/AdvisorRulesPage.tsx` (labels in the test file's header); route `/advisor/rules` under `RequireAdmin` (not tested).

### Coordinator answers (01.12.2026; decisions 108–110)

- A. A prose row narrows its concept: a concept's own rows (bound by `concept_key`) are ANDed; an own `needs_review` row holds the concept back and names it in `MatchResult.pending_review` (tests in `test_match_bound.py`).
- B. `match` stays pure; `match_site(session, facts, operator_id)` is the ticket's `match`.
- C. Human verification lives in the database; no export back to `rules.yaml`.
- D. Ranking by specificity; equal top candidates are `ambiguous`; the drawing-to-condition mapping is in decision 109.
- E. `rules.yaml` holds only drafted prose rows; derived rows come from each environment's own catalogue at sync time (`mkc advisor rules sync`, never overwrites a row a human verified or sent to review).
- F. Derived rows follow the catalogue (MKC-288); machine-verified rows have "Send to review" (`POST /api/advisor/rules/{id}/review`, who and when recorded).
- G. One live drafting run (`rule_draft` plus `rule_check`) over Berlin's prose conditions, budget EUR 0.30, only after the coordinator's go.
- H. The two 5 s vitest timeouts in lane A's files are not lane B's; re-run and note them in the PR body.

### Coordinator rulings on the open questions (01.12.2026; decisions 108 (8) to (10), 109 (2))

1. The drawing doesn't decide the feed-in: derived rows set `feed_in` only from a stated LBS structure that decides it (required Verbrauch MaLo: `surplus`); otherwise unset, and a drafted row may state it. Built (`ecff6bf`, test changed test-first in `d1fcfd6`).
2. Drafted rows only narrow: a contradiction with the derived row is `needs_review` with `contradicts derived <field>`. Built (`5fc6e0f`).
3. Quotes: verbatim, at most 300 characters with the page, cut at a sentence boundary with "…". Built (`5fc6e0f`).
4. Ambiguous results with several Berlin concepts are fine; MKC-38 asks follow-up questions.
5. Live drafting go granted once 1 to 3 are built and the gate exits 0: one run, failed items not retried, cap EUR 0.30, own page only; then `mkc advisor rules sync` into `mkc_lane_b` after importing the catalogue backup.

Derived rows alone over the 19 local Berlin records before the rulings (`mkc_lane_a`, read-only):

- PV surplus, no generation meter: `ambiguous ['1', '2', '8']`; with a generation meter: `ambiguous ['3', '4', '5', '7.1', '6.2']`
- PV surplus, battery shared: `ambiguous ['1.2', '2.1', '2.2']`; generation meter and battery separate: `ambiguous ['3.2', '3.3', '4.1', '4.2', '5.1', '5.2']`
- PV full feed-in: `none []`; no PV: `none []`; heat pump Modul 2: `match ['11']`; PV, generation meter and heat pump: `match ['11.1']`

### Live drafting run (the coordinator ran it, 01.12.2026 22:36:48 to 22:39:33)

One run, no retries, from this worktree at `f2a1cda` against `mkc_lane_b`, `--max-eur 0.30`; drafter `openrouter:google/gemini-3.8-flash`, checker `openrouter:anthropic/claude-haiku-5.5`; each concept saw only its own page. 12 concepts, 24 calls (one drafter and one checker call each; the CLI prints the cost per concept, both calls together). The console output went to a temp file on the coordinator's PC.

| Concept | Status | EUR (2 calls) |
|---|---|---|
| `stromnetz-berlin:1` | needs_review | 0.005509 |
| `stromnetz-berlin:11` | needs_review | 0.002927 |
| `stromnetz-berlin:11.1` | needs_review | 0.020441 |
| `stromnetz-berlin:1.2` | needs_review | 0.012648 |
| `stromnetz-berlin:2.1` | machine_verified | 0.009847 |
| `stromnetz-berlin:2.2` | needs_review | 0.006939 |
| `stromnetz-berlin:3.2` | machine_verified | 0.008116 |
| `stromnetz-berlin:3.3` | machine_verified | 0.010892 |
| `stromnetz-berlin:4.1` | machine_verified | 0.012569 |
| `stromnetz-berlin:4.2` | machine_verified | 0.012659 |
| `stromnetz-berlin:5.1` | machine_verified | 0.011539 |
| `stromnetz-berlin:5.2` | machine_verified | 0.011806 |

- Printed total: `total: 0.125892 EUR; 12 rows written to <lane-b>\backend\data\rules.yaml`.
- Sync (the coordinator): `19 derived, 12 drafted: 12 added, 19 replaced, 0 kept (verified or sent to review by a person)`.
- `rules.yaml`: valid UTF-8, no replacement characters (the `�` was the console's code page); longest quote 215 characters; the table's rows equal the file's.
- Status counts after the sync (31 rows): `derived` 19, `machine_verified` 7, `needs_review` 5, `human_verified` 0.

The 5 `needs_review` rows, from the stored data (no new call):

- `1` (`feed_in: full`, page 8): `checker: ...does not state a "feed_in" field with the value "full"...` The checker reads the field name literally.
- `11` (`sve_modul14a: 2`, page 31): `checker: ...does not define a field named sve_modul14a...` Same cause.
- `11.1` (`sve_modul14a: 2`, page 32): `checker: ...does not say that the SVE/§14a module for the Messkonzept is 2...` Same cause.
- `1.2` (`feed_in: full`, `battery_inverter: separate`, page 10): `checker: ...the more accurate verdict is that both fields are supported.` The checker returned `supported: false` with a reason that ends supportive. Our code reads the verdict correctly (the `checker:` prefix is only written when `supported` is false). Not a code bug: `ConditionCheck` asks for `supported` before `reason`, so the model commits to the verdict before it reasons.
- `2.2` (`battery_inverter: separate`, page 13): `quote not on page 13`. The page text reads `2.2 Überschusseinspeisung ohne Erzeugungsmessung Messkonzepte und mit Speicher (separate Wechselrichter)`: the running header word `Messkonzepte` sits inside the heading in the PDF's text layer, and the drafter dropped it. The check is right (the quote is not verbatim). The checker agreed.

Findings for the final eval or a later ticket (no re-run: one run only):

1. **Checker prompt `rule_check.v2`:** add a field glossary (`feed_in: full` = Volleinspeisung, `surplus` = Überschusseinspeisung; `battery_inverter: shared` = gemeinsamer Wechselrichter, `separate` = getrennte or separate Wechselrichter; `sve_modul14a: 1 | 2` = §14a EnWG Modul 1 or 2; `extra_households`), so the checker judges meaning, not field names (rows 1, 11, 11.1).
2. **`ConditionCheck` field order:** `reason` before `supported`, so the verdict follows the reasoning (row 1.2).
3. **Quotes across interleaved header words:** tell the drafter to copy every word as it stands in the page text, header words inside a heading included (row 2.2).

### Data-quality finding (not lane B's to fix: extractor or catalogue)

The 19 approved Berlin records' `body.source.document` holds no document hash: `stromnetz-berlin` (14 records), `unknown` (11), `edition-1` (11.1), `dummy` (2.1), `ed1` (3.2), and another document's hash `b0eb66699b8a…` (4.1). The record's `document_hash` column is right (`4e12c90faeb3…` for all 19). Lane B now reads the column (`Concept.document_hash`).

### Mutation pass (test agent, 01.12.2026)

One mutant at a time on `d83a9ca`, each reverted before the next; none committed. Backend: `uv run pytest tests/advisor tests/models/test_config.py -q -x` (`DATABASE_URL` on `mkc_lane_b`); frontend: `npx vitest run` on the rule-page test files. Scope: `rules.py`, `derive.py`, `drafting.py`, `match.py`, `cli.py`, the API routes, migration 0020, `advisorRules.ts`, `AdvisorRulesPage.tsx`.

- First run: backend `tried 115, killed 77, survived 38`; frontend `tried 28, killed 25, survived 3`.
- Gap tests (test-only commits `aa25db8` to `bec2bc7`), then the survivors again: backend `tried 38, killed 29, survived 9`, then M18 alone `tried 1, killed 1`; frontend `tried 3, killed 3, survived 0`.
- Final: backend 115 tried, 107 killed, 8 survived (all equivalent or near-equivalent); frontend 28 tried, 28 killed.

Real gaps found and killed: an absent battery's inverter (M2); `no_meter_purposes` (M8); `lbs_code` is the code the rule names (M10); own rows shut out general rows (M18); natural concept order (M24); blank title, blank verifier, `edited` and review reason outside review (R2, R11, R12, R15); the table dropped the review reason and `edited` (R27, R28); the status check constraint (MIG1); row-id edge dashes, duplicate row ids, an `sVE` meter or `SV` component alone (D1, D9, D7, D13); the 300-character cap at its edges (F7, F8: a cut quote could reach 301); the check's cost (F16); codes outside the Codeliste (F19); the checker sees the narrowed condition (F21); facts closing their tag (F22); the CLI's duplicate-id refusal, spend limit, no-prose cost, `sVE`-only candidate, rerun replace and exit codes (C1, C4, C5, C6, C8, C9, C10, C13); yes/no selects, Verify disabled while busy, "No rows need review" while loading (FE5, FE14, FE18).

Survivors (verdicts): M29 `elif usable` to `else` (E: `usable == own`, non-empty, there); R22 and R26, the blank verifier and requester checks removed (E: `Rule` validation refuses them with `ValueError` anyway); R29, clearing the review reason on send-to-review (E: a machine-verified row never has one); D2, an optional Erzeugung MaLo (E on this Codeliste: no structure has one); D11, derived `components` needs emptied (NE: a derived row binds only its own concept, whose drawing always meets them; only the shown needs change); F4, the same-model check (E: the family check covers it); MIG2, `edited` nullable (NE: the ORM always writes it).

The development agent's changes to the red tests hold: `test_derive.py` follows ruling 1 (decision 109: feed-in only from stated structures; C3 and C7 open, a new stated/inferred/optional case); `test_rules_file.py` follows ruling E (the file holds only drafted rows, so the derived-row check became "only drafted rows, each bound"; derived sources stay covered in `test_derive.py`), and the non-empty check is back. `test_match_bound.py` expectations follow mechanically from the fixtures; note `test_a_prose_row_never_qualifies_another_concept` keeps C7 (full feed-in drawing, optional Verbrauch MaLo) as a lower-ranked candidate for a surplus site, a consequence of ruling 1 worth knowing for the explainer.

Gate on `bec2bc7`: `bash scripts/pre_pr.sh` exit 0, `2238 passed, 5 skipped, 24 deselected, 6 warnings in 217.01s (0:03:37)`, `pre-PR gate: all steps passed`. Frontend: `npx vitest run src/lib/advisorRules src/pages/AdvisorRulesPage` `Test Files  5 passed (5)`, `Tests  23 passed (23)`; `npm run typecheck` and `npm run lint` exit 0.

## Next steps

1. The round 2 review of PR #509 (after `gh pr checks` is green).

## Recent log

- **06.12.2026, 23:06** MKC-526: rule 9 names the coordinator's board helper (scratchpad `board.sh`), no local path (lane agent).
- **06.12.2026, 12:27** Development agent: the coordinator's round 2 docs-drift pass (FOUND, two lines): the "Item 1 frontend" build note puts the unreadable-key-only rule in the past (until the round 1 F1 fix); the PR body's "What changed" says every invalid record offers "Revise" with the key fields filled from the stored key. Next: the docs-only gate, the push, the body update, the round 2 review.
- **06.12.2026, 12:23** Development agent: full gate on `1dea102` exit 0 (`gate summary: head 1dea102, pytest 4228 passed, 5 skipped, 24 deselected, 7 warnings`; a first run with `PRE_PR_FULL=1` failed 3 tests in `tests/test_pre_pr.py`, whose nested docs-only gates inherited the variable; rerun without it). `pr_docs_report.py --body` exit 0; pushed `5eb9642..1dea102`; PR #509 body updated ("Review round 1 fixes"); `--pr 509` exit 0; #488 and #501 moved to Testing. Next: the docs-only gate on this commit, the body update, the round 2 review.
- **06.12.2026, 11:58** Development agent: gate slot for the round 1 fix; `main` unchanged since `baf2449` (not merged again). Docs-fresh pass: the status-doc line and the State line follow ruling B11 (key fields for every invalid record). Next: the full gate, the push, the body update, #488 and #501 to Testing.
- **06.12.2026, 11:57** Test agent: mutation pass on the round 1 fix (`907d219`; section "Mutation pass, round 1 fix"): 6 tried, 6 killed, 0 survived (the `keyed` condition and the prefill from a readable key); no gap tests; no real bug.
- **06.12.2026, 11:54** Development agent: F1 fix: every invalid record's form has the key fields, filled from the stored key; the editableKey guard for a readable key changed (reason above); docs (rows 207 and 140, runbook, backlog). `pytest tests/catalogue`: `210 passed in 43.09s`; `npx vitest run`: `Test Files  115 passed (115)`, `Tests  655 passed (655)`; typecheck, lint, ruff, ruff format, mypy pass; markdownlint `Summary: 0 error(s)`; every `scripts/check_*.py` passes. Fix ready: next the test agent's small mutation pass (at most 6), then the gate.
- **06.12.2026, 11:50** Development agent: PR #509 review round 1 FAIL (comment 7456121095, F1: an invalid imported record with a readable key and a wrong stored page still needs a script). Ruling B11 copied in. Red tests: `frontend/src/pages/ReviewPage.records.readableKeyPage.test.tsx` (3; stored page 99, 1, 2 set to 3 in the page): `Tests  3 failed (3)` (no "Operator" text box); `backend/tests/catalogue/test_revise_readable_key_page.py` (3, the same probes through the route): `3 passed in 2.40s` (a guard: the server already accepted page 3).
- **06.12.2026, 11:25** Development agent: the coordinator's docs-drift pass (FOUND, two wording fixes): the runbook's "Enter its key" sub-bullet no longer reads as a precedence among the document's, the stored body's and the item's operator (`_operators` accepts any of them together); the State line says the red head changed no production file. Next: the docs-only gate, the push, the body update, the review.
- **06.12.2026, 11:20** Development agent: full gate on `e30a61b` exit 0 (`gate summary: head e30a61b, pytest 4225 passed, 5 skipped, 24 deselected, 7 warnings`); `pr_docs_report.py --body` exit 0; pushed; PR #509 opened 06.12.2026 11:19:49 CET (GitHub `createdAt` 10:19:49Z), assigned to `qamran`, `Closes #488`; #488, #501 and #502 moved to Testing. Next: the docs-only gate on this commit, the body update, the review.
- **06.12.2026, 11:06** Development agent: the coordinator granted the gate slot and merged `main` at `baf2449` (06.12.2026 11:05). Docs-fresh pass: the build notes name the allow-list in decision 208 and the merge; the questions for the coordinator are marked answered (B10); the backlog's MKC-488 entry names the mutation result and the registered operators. Next: the full gate, the push, the PR, Testing.
- **06.12.2026, 09:20** Test agent: MKC-488 mutation pass on `5e128a6` (section "Mutation pass (MKC-488)"): 24 tried, 21 killed, 3 survived (B02, B04, B11, equivalent); B01 (`_page` without its `bool` guard) killed by the gap test `test_revise_key_mutation_gaps.py` (2 tests, `2 passed in 3.35s`); no real bug. B10 (the coordinator's confirmations) added to the rulings.
- **06.12.2026, 09:06** Development agent: after the advisor's review: decision 208's last resort adds the allow-list (red `0a2574d`, fix `ac4f898`); "Show JSON" shows the entered key (`4645a3b`); row 207's known limit. `pytest tests/catalogue`: `205 passed in 49.23s`; `npx vitest run`: `Tests  652 passed (652)`; typecheck, lint, ruff and mypy pass. Ready for mutation.
- **06.12.2026, 08:55** Development agent: docs: decisions 207 to 209 (row 188 points to 207), the backlog's MKC-488 entry, the runbook (B9; the MKC-288 "Refusals" bullet names the page check).
- **06.12.2026, 08:53** Development agent: #501 frontend: key entry helpers (`ecc8108`) and the editable key in the revise form (`0ba9413`); `ReviewPage.records.invalidScript.test.tsx` rewritten (reason above).
- **06.12.2026, 08:50** Development agent: #501 backend: `_check_page` (decision 207) and `_operators` (decision 208) in `mkc/harness/revise.py`; red tests `29eb7f3` first (`5 failed, 4 passed in 9.35s`).
- **06.12.2026, 08:46** Development agent: sub-issues #501 (MKC-488.1) and #502 (MKC-488.2) created, assigned to `qamran`, on the board (In progress), linked to #488; rulings B6 to B9 copied in. #502: `marker()` reads "(provenance missing)" (`575a6fc`; `catalogue.marker.test.ts` changed with its reason) and the live invalid count (`19b63ee`).
- **06.12.2026, 08:41** Test agent: `retype` in `ReviewPage.records.editableKey.test.tsx` pastes instead of typing (vitest's 5 s timeout); vitest over the three new files still `Tests  33 failed | 5 passed (38)`. Fresh pytest on the committed files: `7 failed, 30 passed in 8.86s`. Open question 1 names the stored-page caveat; question 4 the runbook bullet. `python scripts/commit_report.py b01c0d7`: only `5a3da87` (235 lines) is over 200.
- **06.12.2026, 08:37** Test agent: MKC-488 started (wave 13, branch `mkc-488-review-editable-key` from `b01c0d7`); header, rules and rulings B1–B5 copied in; MKC-393 moved to "Done earlier" (PR #480 merged 05.12.2026 00:23, `7c25b82`, from GitHub). Red tests `cd8ba54`, `5a3da87`, `56a91a9`, `28cb8d7` (section above): pytest `test_revise_entered_key.py` `5 failed, 30 passed in 10.23s`, `test_review_key_docs.py` `2 failed in 0.25s`; vitest over the three new files `Tests  33 failed | 5 passed (38)`. Open questions 1 to 3 for the coordinator.
- **05.12.2026 00:12** Test agent: the "State" line and "Next steps" no longer say the push follows one particular commit (two lane-file commits came after the full gate). Next: the docs-only gate on this head, the PR body, the push, #393 and #477–#479 back to Testing, then the round 2 review.
- **05.12.2026 00:12** Test agent: docs-fresh pass on this file before the push: the "Own tests" bullet now gives `returnTarget.test.ts` 23 tests (`npx vitest run src/lib/returnTarget.test.ts` `Tests  23 passed (23)`) and names `App.signInReturn.dots.test.tsx` (3). The full gate on `b709a20` exited 0 (`gate summary: head b709a20, pytest 3914 passed, 5 skipped, 24 deselected, 7 warnings`); next: the docs-only gate on this head, the PR body, the push, #393 and #477–#479 back to Testing, then the round 2 review.
- **04.12.2026 23:58** Test agent: mutation pass on the round 1 fix (section "Mutation pass, round 1 fix"): 6 tried, 2 killed, 4 survived, all equivalent (the `//` refusal and the second parse each guard alone; the `/\` refusal can't be reached); no gap tests, no real bug. This file at its final state for the push: next the one gate run, the PR body update, the push, #393 and #477–#479 back to Testing, then the round 2 review.
- **04.12.2026 23:56** Development agent: round 1 notes: decision 190 (2) names the second check of the returned value and says what our code guarantees (Clerk's own `sign_in_force_redirect_url` query is outside it; note 3); #477's Interfaces line updated over `gh issue edit --body-file` (UTF-8; `forceRedirectUrl` only, same-origin absolute URLs accepted, the F1 check; note 1); this file: the state (PR #480 opened 23:30:52 CET, before `c3ca959`; note 2), the F1 build note, follow-up 3 (the progress line until reload; note 4), next steps. markdownlint `Summary: 0 error(s)`; every `scripts/check_*.py` exits 0.
- **04.12.2026 23:55** Development agent: F1 fix: `safeReturnTarget` checks the value it returns: a result starting with `//` or `/\` gives `/`, and the result is parsed again and must keep this origin. `npx vitest run src/lib/returnTarget src/App src/components/RequireAdmin`: `Test Files  7 passed (7)`, `Tests  43 passed (43)`; typecheck and lint pass.
- **04.12.2026 23:55** Development agent: PR #480 review round 1 FAIL (comment 7426434797, F1): `safeReturnTarget` returned `//evil.example/x` for targets whose path starts with `//` once dot segments are removed. Red tests: `returnTarget.test.ts` (8 shapes of the review, `<origin>//evil.example/x`, and a guard `/x/../runs?y=1` kept) and `App.signInReturn.dots.test.tsx` (3, through `App`). `npx vitest run src/lib/returnTarget src/App.signInReturn`: `Tests  12 failed | 21 passed (33)`.
- **04.12.2026 23:33** Test agent: the coordinator's docs-drift finding on the PR: the "Own tests" bullet gave `returnTarget.test.ts` 9 tests; at the head it has 13 (`npx vitest run src/lib/returnTarget` `Tests  13 passed (13)`). Fixed; next: the docs-only gate, the PR body, the push, the review.
- **04.12.2026 23:18** Test agent: this file at its final state for the push: MKC-393 Testing (#393, #477–#479), "Next steps" names the review. Next: the one gate run (`bash scripts/pre_pr.sh`) on this head, the PR body check (`--body`), the one push, the PR, the four issues to Testing.
- **04.12.2026 23:17** Test agent: MKC-393 mutation pass on `dae25b9` (section above): 12 tried, 9 killed, 3 survived (M09, M10, M11); gap tests `frontend/src/lib/catalogue.invalidBody.gaps.test.ts` (11) and `frontend/src/pages/ReviewPage.records.boundary.gaps.test.tsx` (1), `Tests  12 passed (12)` on the real code; final 12 killed, 0 survived; no real bug.
- **04.12.2026 23:11** Development agent: coordinator answer 14: decision row 141 ends with a sentence pointing to decision 188 (the pages show invalid records; the admin 409 carries `body`); the runbook's MKC-288 "An invalid stored body" bullet ends with a line pointing to "Invalid catalogue records in `/review` (MKC-393)"; this file: answer 14 in the rulings, the open question marked answered, the docs line. Docs-fresh pass on those lines against the head; markdownlint `Summary: 0 error(s)`; every `scripts/check_*.py` exits 0.
- **04.12.2026 23:10** Development agent: decision 190 (2) names the origin check; this file: the build notes for `safeReturnTarget` and `keyReadable`, the over-200 disclosure (`b1531a3` 233), an open question for the coordinator (decision 141's row and the runbook's MKC-288 bullet are stale; not edited, outside the grant). At this commit: frontend typecheck and lint pass, `npx vitest run` `Test Files  104 passed (104)`, `Tests  563 passed (563)`; `pytest tests/catalogue -q` (lane DB) `158 passed in 33.73s`; markdownlint `Summary: 0 error(s)`; every `scripts/check_*.py` exits 0. Next: the test agent's mutation pass.
- **04.12.2026 23:08** Development agent: MKC-393.3 `keyReadable` follows the schema's types: non-empty number, operator and document, a whole page of at least 1 (red first: `Tests  1 failed | 12 passed (13)`). `npx vitest run src/lib src/pages/ReviewPage src/components`: `Tests  341 passed (341)`; typecheck and lint pass.
- **04.12.2026 23:08** Development agent: MKC-393.1 `safeReturnTarget` decides by origin, not by prefix: `new URL(target, origin)` must keep this origin (a tab or newline after the `/`, which browsers drop, made `/<tab>/evil.example` pass the prefix check); a same-origin absolute URL becomes its path. Red first: `Tests  3 failed | 10 passed (13)`; green: `npx vitest run src/lib/returnTarget src/App src/components/RequireAdmin` `Tests  30 passed (30)`.
- **04.12.2026 23:04** Development agent: docs: decisions 188 to 190 (design section 18), the backlog's MKC-393 entry, the runbook section "Invalid catalogue records in `/review` (MKC-393)"; this file: the coordinator's answers 11 to 13, the build, the changed test, the status-doc facts, follow-ups, next steps. `pytest tests/catalogue/test_review_pages_docs.py tests/catalogue/test_invalid_record_detail_body.py -q`: `10 passed in 2.54s`; markdownlint on the four docs `Summary: 0 error(s)`; every `scripts/check_*.py` exits 0. Next: the test agent's mutation pass (decision 162), then the gate and the push.
- **04.12.2026 23:01** Development agent: MKC-393.3 frontend: `fetchRecord` throws `CatalogueRefused` (status and `detail`); `invalidBodyOf` reads a 409 with a `body_hash` as the invalid-record view (a 409 without one stays the load error, review N3). "Catalogue records" lists the `invalid` records after the valid ones (`Concept <key>`, status "invalid"); the invalid card shows "not a valid record" with the JSON toggle and "Revise" (form from the stored body, `If-Match` = the 409's `body_hash`), or, when the key fields cannot be read (`keyReadable`), "can only be repaired by script" with the runbook section and no form. Frontend at this commit: typecheck and lint pass; `npx vitest run`: `Test Files  104 passed (104)`, `Tests  559 passed (559)`.
- **04.12.2026 23:01** Development agent: MKC-393.2 items 3 and 4: one read-only `RecordBody` for the current and earlier bodies shows applications, meters with their types, components, formulas with their provenance, LBS codes and footnotes; a body that fails `isRecordBody` (`frontend/src/lib/recordBody.ts`, a structural check of `MesskonzeptDraft` that accepts an LBS `rationale` of null) reads "not a valid record" with a "Show the stored JSON" toggle; `BodyBoundary` around each body shows "This body could not be shown." (`role="alert"`). Own test `recordBody.test.ts` (13). `npx vitest run src/pages/ReviewPage src/components/review`: only the item 5 files fail (9 tests, next commit).
- **04.12.2026 22:56** Development agent: MKC-393.3 red test for coordinator answer 11: `ReviewPage.records.invalidScript.test.tsx` (5): an invalid record whose key fields cannot be read is listed as invalid, "not a valid record" with the JSON toggle, "can only be repaired by script" naming the runbook section "Revise a catalogue record", no Revise, no form. Red: `Tests  5 failed (5)` (`Unable to find role="navigation"`: no list when no record is valid).
- **04.12.2026 22:55** Development agent: MKC-393.2 `LbsCodes`: a condition, rationale or code that is not a string shows as JSON text (never `[object Object]`, never a throw); provenance other than `stated` or `inferred` reads "provenance missing". `npx vitest run src/components/review src/pages/ReviewPage.test src/pages/ReviewPage.edit`: `Tests  35 passed (35)`.
- **04.12.2026 22:55** Development agent: MKC-393.3 backend: the admin-only 409 of `GET /api/catalogue/{id}` adds the stored `body` (module docstring updated). `pytest tests/catalogue -q` (lane DB): `2 failed, 156 passed in 33.85s` (the two docs tests wait for decisions 188-190 and the backlog entry).
- **04.12.2026 22:53** Development agent: MKC-393.1 item 2: `RequireAdmin` sends `/sign-in?redirect_url=<path+query+hash>`; `SignInPage` passes the checked target (`safeReturnTarget`: one leading `/`, not `//` or `/\`, else `/`) as `forceRedirectUrl`, which wins over the `redirect_url` Clerk reads itself (`frontend/src/lib/returnTarget.ts`). Own test `returnTarget.test.ts` (9). `npx vitest run src/App src/components/RequireAdmin`: `Tests  17 passed (17)`; `src/lib/returnTarget`: `Tests  9 passed (9)`.
- **04.12.2026 22:52** Development agent: sub-issues #477 (MKC-393.1), #478 (MKC-393.2), #479 (MKC-393.3) created, assigned to `qamran`, on the board (In progress), linked to #393. MKC-393.1 item 1: "Sent to review by" uses the name rule of "Verified by" (`adminName`); `AdvisorRulesPage.review.test.tsx` now expects "sent to review by Ada Admin" (its mock user; reason: the test pinned the raw id the ticket removes). `npx vitest run src/pages/AdvisorRulesPage`: `Tests  74 passed (74)`.
- **04.12.2026 22:50** Test agent: fixes to the red tests `84e7c48`: `fullBody`'s LBS rationale no longer equals a formula provenance; the item 5 revise test waits for the invalid view to go before it reads the card; the boundary's alert must sit in its "Earlier body" region. Lane file: open question 1 (item 5's unreadable key fields), the `rationale: null` fixture, `Reader` for the list routes. Rerun of the three changed files: `Test Files  3 failed (3)`, `Tests  8 failed (8)` (all red, as before).
- **04.12.2026 22:45** Test agent: MKC-393 red tests committed (`8ca0caf` to `d893415`, section above): vitest over the seven new files `Tests  37 failed | 9 passed (46)`; pytest over the two new files `6 failed, 4 passed in 2.81s`. Open questions for the coordinator: item 5's one-field API change (the 409 carries the stored body), item 3 covering the current view too, item 4's validity decided in the frontend. MKC-39 is done (PR #426 merged 03.12.2026 21:17, `006ec14`, from GitHub); its section moved below.
- **03.12.2026 20:22** Test agent: MKC-39 mutation pass on `f563244` (section above): 20 tried, 15 killed, 5 survived; gap tests `backend/tests/eval/test_e3_mutation_gaps.py` (5 tests, `5 passed in 4.18s` on the real code); final 20 killed, 0 survived; no real bug. The coordinator's rulings on the development agent's open questions are recorded (s03 and s15 stay, flagged; Berlin `9992000000084` stays drafted; the `mkc_lane_a` read needs no action).
- **03.12.2026 20:00** Development agent: `eval/e3/stromnetz-berlin.yaml`: b12 and b23 are now `drafted` (they rest on the two-code records 4 and 5; decision 146 (2)); counts from `load_set`: test 7 derived and 5 drafted, dev 7 derived and 6 drafted; `check_set` reports no problem for both operators. The test agent's hints in the MKC-39 section are marked as answered by rulings 1 to 3; follow-up 3 names s03 and s15. Before the gate: `ruff check .` `All checks passed!`, `ruff format --check .` `543 files already formatted`, mypy `Success: no issues found in 123 source files`, `pytest tests/eval tests/models` and the prompt, rules-file and drafting tests `440 passed, 12 deselected in 22.44s`, markdownlint `Summary: 0 error(s)`.
- **03.12.2026 19:55** Development agent: the test agent's five files are green and unchanged since `ff7b93b`: `64 passed in 3.83s` (sets `30 passed`, runner `15 passed`, judge `12 passed`, CLI `4 passed`, docs `3 passed`); own files: `test_e3_sets_facts.py` `8 passed`, `test_e3_runner_counts.py` `7 passed`. `python scripts/commit_report.py origin/main`: over 200 lines, to disclose: `27da3a4` 436, `ccbb4f0` 410, `e924f08` 416 (the test agent's), `e852e77` 263, `ccba4f4` 363, `e415cba` 306, `c352cb9` 389.
- **03.12.2026 19:54** Development agent: docs: decisions 146 to 148 (design section 18), the runbook section "Advisor evaluation, E3 (MKC-39)", the backlog's MKC-39 entry (the amended issue's criteria; the user task moved to MKC-365); `tests/eval/test_e3_docs.py`: `3 passed`. Lane file: the coordinator's rulings on the test agent's questions, the build, the sanity run on `mkc_lane_b`, the status-doc facts, follow-ups and disclosures. Ticket #39 and the sub-issues stay In progress until the PR opens.
- **03.12.2026 19:52** Development agent: `mkc eval e3` (one appended block in `mkc/cli.py`); `tests/eval/test_e3_cli.py tests/eval/test_eval_cli.py`: `11 passed in 4.51s`. `e3_report` takes the judge's `models` and `spend_eur`.
- **03.12.2026 19:50** Development agent: `mkc.eval.e3` (`run_e3`, `e3_report`); coordinator ruling 2 built: `ambiguous` and `conditional` counts per operator in the metrics, a note in the report. Own test file `test_e3_runner_counts.py` (7 tests), seen red with the counts and the failed-call LBS rule removed (`3 failed, 4 passed`); green: `7 passed`. The test agent's `test_e3_runner.py`: 15 passed.
- **03.12.2026 19:50** Development agent: `mkc.eval.e3_judge` and `backend/prompts/e3_judge.v1.md` (rubric: faithfulness, completeness, honesty, clarity); `tests/eval/test_e3_judge.py`: 12 passed (in the run `64 passed in 1.32s` over the sets, runner, counts and judge files).
- **03.12.2026 19:48** Development agent: `eval/e3/sachsennetze.yaml`: 23 scenarios (12 test, 11 dev), all drafted, all codes inferred; drafted from the titles and applications of the operator's public catalogue (read as text in the scratch folder, not committed; the raster diagrams were not read). `tests/eval/test_e3_sets.py tests/eval/test_e3_sets_facts.py`: `38 passed`.
- **03.12.2026 19:48** Development agent: `eval/e3/stromnetz-berlin.yaml`: 25 scenarios (12 test, 13 dev; 16 derived, 9 drafted), written by hand from the approved records' titles and codes read in `mkc_lane_b` (never by running the advisor).
- **03.12.2026 19:45** Development agent: `mkc.eval.e3_sets` (`load_set`, `check_set`, `disagreements`, `truth`); own test file `test_e3_sets_facts.py` (8 tests: an unknown fact key, the operator or a guard field in `facts` is refused), seen red with the two checks switched off (`7 failed, 1 passed`). `tests/eval/test_e3_sets.py tests/eval/test_e3_sets_facts.py`: `5 failed, 33 passed` (the five committed-set tests wait for `eval/e3/`).
- **03.12.2026 19:44** Development agent: sub-issues #412 (MKC-39.1), #413 (MKC-39.2), #415 (MKC-39.3) created, assigned to `qamran`, on the board (In progress), linked to #39. Role `e3_judge` added to the `Role` literal, `models.yaml` (`anthropic/claude-haiku-5.5`, a model already priced) and `tests/models/test_config.py`'s exact role set (coordinator ruling 1); `uv run pytest tests/models -q`: `155 passed, 12 deselected`.
- **03.12.2026 19:35** Test agent: MKC-39 red tests on `mkc-39-e3-advisor-eval` (from `1371dae`): 5 files, `64 failed in 3.01s` (missing modules, role, CLI command and docs); ruff check and format pass. Rulings, pinned interfaces and hints in the MKC-39 section. PR #378 (MKC-311) merged 03.12.2026 10:45 (`0840b3b`, from `gh`).
- **03.12.2026 10:10** Test agent: MKC-311 mutation pass on `5d228f9` (section above): frontend 51 tried, 35 killed, 16 survived; gap tests `7eff268` (11); final 48 killed, 3 survived (all equivalent). No production file changed.
- **03.12.2026 09:40** Development agent: `bash scripts/pre_pr.sh` on `8b6f459`: exit 0, `2896 passed, 5 skipped, 24 deselected, 6 warnings in 466.73s (0:07:46)`, `pre-PR gate: all steps passed`; frontend `npm test` `Tests  417 passed (417)` (earlier runs under load had 5-second timeouts in other pages' tests). Pushed; PR #378 opened, assigned to `qamran`; PR, #311, #373 and #374 set to Testing.
- **03.12.2026 09:24** Development agent: MKC-311 root-cause search (decision 138): a remount loses the page's state and opens the next rule; red test `c00fc4c`, fix `d5e3574` (open rule in the URL), "Verified by" `00fc4c3`; sub-issues #373 and #374. `npx vitest run src/pages/AdvisorRulesPage`: `Tests  58 passed (58)`.

- **03.12.2026 00:51** Test agent: docs-drift fixes after the coordinator's merge of `main` (`25c84d0`): "Next steps" names the review, merge, deploy, rules sync and the user's try; the sub-issues are Testing in the "State" line.
- **03.12.2026 00:37** Test agent: MKC-317 mutation pass on `199556a` (section above): backend 66 tried, 61 killed, 5 survived (all E or NE); frontend 42 tried, 42 killed. Gap tests `7dd0c0c` (`test_separating_gaps.py`, 9) and `24b037b` (2 frontend files, 4); no production file changed.
- **02.12.2026 23:52** Development agent: The coordinator's second gitleaks finding (prose quoting the old fixture assignment, `a9f5b70`, this file): the log entry of 23:33 now names the fixture names KEY_42 and KEY_52 without the assignment; no later commit adds such a line (checked with a grep over every commit's added lines).
- **02.12.2026 23:46** Development agent: `bash scripts/pre_pr.sh` on `208ac3e`: exit 0, `2599 passed, 5 skipped, 24 deselected, 6 warnings in 428.15s (0:07:08)`, `pre-PR gate: all steps passed`; over 200 lines `b3944bc` 433, `beb7d1a` 234, `9dbc01e` 244 (test agent), `ac34292` 254 (development agent's red tests). Frontend at `208ac3e`: `npm ci`, lint, typecheck pass, `npm test` `Test Files  71 passed (71)`, `Tests  360 passed (360)`, `npm run build` `✓ built in 4.26s`. Pushed; PR #357 opened from the template (created 23:46), assigned to `qamran`, on the board; PR, #317, #347, #348, #350 set to Testing.
- **02.12.2026 23:37** Development agent: MKC-317 docs: decisions 121–123 in design section 18, `SiteFacts` (section 7), section 9 step 6 and feature 52; status doc MKC-317 line in wave 9's area; this file's rulings, changed tests and own tests; `test_separating_facts.py` header docstring (candidate list). markdownlint `Summary: 0 error(s)`; every `scripts/check_*.py` exits 0.
- **02.12.2026 23:35** Development agent: MKC-317.3: `/advisor/rules`: `RuleWhen.several_plants` and `RuleWhen.delimitation` (optional), `conditionSentence` after "generation metered", the form selects, `bodyOf` keeps them only when the row has them (an MKC-37 row's body is unchanged).
- **02.12.2026 23:35** Development agent: MKC-317.3: `/advisor`: `Pv.several_plants` and `Pv.delimitation` (optional), the two `FactKey`s, `applyAnswer`, the facts card read line and nested selects, the card's `FACT_NAMES`. With the rules page (next commit) `npx vitest run src/components/advisor src/pages/AdvisorPage src/pages/AdvisorRulesPage src/lib/advisor`: `Test Files  37 passed (37)`, `Tests  179 passed (179)`; typecheck and lint pass. The six existing tests the red-test section lists stay unchanged and green.
- **02.12.2026 23:33** Development agent: The coordinator's gitleaks finding (`generic-api-key` on the fixture names KEY_42 and KEY_52 in `separating_fixtures.py`, from `b3944bc`): pure rename to `CONCEPT_33`, `CONCEPT_42`, `CONCEPT_52` there and in `test_match_separating.py` (test agent's files, no other change); the coordinator adds the two old fingerprints to `.gitleaksignore` on `main`. `tests/advisor`: `446 passed in 52.66s`.
- **02.12.2026 23:30** Development agent: MKC-317.2: the explainer's open questions and "may change" sentence use `asked_questions`; `POST /api/advisor/questions` calls `site_questions` (reads the rule table and catalogue only when a gated question is a candidate); the route moved below `get_session` (the recommend route is untouched, lane D). `tests/advisor tests/decision`: `581 passed, 3 deselected in 37.22s`; ruff, format and mypy pass.
- **02.12.2026 23:28** Development agent: MKC-317.2 red tests (coordinator ruling 2, feature 52): `test_asked_questions.py` (new) and `test_separating_api.py` (the test agent's `/questions` tests now run over the test database with the separating fixtures; a new test: an operator without such concepts is not asked). `pytest tests/advisor/test_asked_questions.py tests/advisor/test_separating_api.py`: `2 failed, 19 passed in 1.87s` (the explainer and the route still ask the plant count at an operator whose concepts do not use it).
- **02.12.2026 23:27** Development agent: MKC-317.1: derive reads `several_plants` and `delimitation` from the normalised title (any case) when the concept has an own generation meter; `tests/advisor tests/decision`: `564 passed, 3 deselected in 22.37s`.
- **02.12.2026 23:26** Development agent: MKC-317.1 red test `test_derive_titles.py` (coordinator ruling 1: the title is normalised before derive reads it: soft hyphens, words split at the line end, whitespace; a suspended hyphen before "und" / "oder" and a capitalised continuation stay): collection error `ImportError: cannot import name 'normalise_title'`. The rest of `tests/advisor` at `b1331e2` (derive not built): `31 failed, 387 passed in 42.46s`.
- **02.12.2026 23:25** Development agent: MKC-317.1: the facts `pv.several_plants` and `pv.delimitation`, their nested questions (`RESULT_GATED`), `open_facts`, the rule conditions and `FACT_NAMES`; `tests/advisor` all but 3.3's derived-row tests pass (derive is next). Sub-issues `#347`, `#348`, `#350` created, linked, on the board.
- **02.12.2026 23:15** Test agent: MKC-317 race fix `30948fb` (the `/advisor` answers mock gives no concept until both answers are in; `_machine_verified` drops a stale review reason); measured at 23:13: backend new files `44 failed, 12 passed in 1.33s`; `tests/advisor` `51 failed, 367 passed in 32.08s`; frontend new files `Tests  20 failed | 3 passed (23)`, the advisor set `Tests  20 failed | 159 passed (179)`; the scratchpad copy of the pinned interface `553 passed`. Lint, format, typecheck pass. MKC-315 state line set to merged.
- **02.12.2026 23:08** Test agent: MKC-317 red tests `b3944bc` to `5e7812f` (7 commits, branch `mkc-317-separating-facts` from `0ebb9e3`). Backend new files `44 failed, 12 passed in 1.12s`; `tests/advisor` `51 failed, 367 passed in 21.70s`; frontend new files `Tests  20 failed | 3 passed (23)`. Lint, format, mypy, typecheck pass. PR #316 (MKC-315) merged 16:41 (from `gh`).
- **02.12.2026 16:26** Test agent: the coordinator's docs-drift item on PR #316: the review-fix log entry said 15:10, `ecb367c` was committed at 15:11; the entry now says 15:11 and the red-state line says the red run was measured at 15:10. The gate at `a435ba0` (logged here, before this change): `DATABASE_URL=…/mkc_lane_b bash scripts/pre_pr.sh` exit 0, `2420 passed, 5 skipped, 24 deselected, 6 warnings in 220.39s (0:03:40)`, `pre-PR gate: all steps passed`; over 200 lines `7f72ec6` 424, `bb1c6f4` 250, `cc7c7a4` 430, `b829602` 216, `42d941c` 313 (test files). The gate on this commit is in the PR body.
- **02.12.2026 16:16** Test agent: MKC-315 mutation pass on `ee0a012`: backend 41 tried, 40 killed, 1 survived; frontend 47 tried, 41 killed, 6 survived (all equivalent or near-equivalent); gap tests `b829602` (backend, 12) and `42d941c` (frontend, 15). The gate on this commit is in the PR body.
- **02.12.2026 15:48** Development agent: `bash scripts/pre_pr.sh` on `2fb40c0`: exit 0, `2408 passed, 5 skipped, 24 deselected, 6 warnings in 234.16s (0:03:54)`, `pre-PR gate: all steps passed`; over 200 lines `7f72ec6` 424, `bb1c6f4` 250, `cc7c7a4` 430 (test agent). Frontend at `2fb40c0`: lint and typecheck pass, `npm test` `Test Files  54 passed (54)`, `Tests  279 passed (279)`, `npm run build` `✓ built in 2.58s`. Pushed; PR #316 opened over REST from the template (created 15:48), assigned to `qamran`, added to the board; PR and #315 set to Testing.
- **02.12.2026 15:36** Development agent: the form lists a new PV system's generation meter unknown (`FactsCard.pv.test.tsx` red at `43846ef`, now green); decision 112 says it amends decision 111 (2), (3), (4), (6), with a pointer in 111; design section 12 and feature 52 name the full form and the answer clicks. The gate on `8f12338` (logged here, before this change): `DATABASE_URL=…/mkc_lane_b bash scripts/pre_pr.sh` exit 0, `2408 passed, 5 skipped, 24 deselected, 6 warnings in 230.08s (0:03:50)`, `pre-PR gate: all steps passed`, over 200 lines `7f72ec6` 424, `bb1c6f4` 250, `cc7c7a4` 430 (test agent). Frontend on `603ebb0`: lint and typecheck pass; the first `npm test` had 3 timeouts in lane A's untouched files (`ReviewPage.gold.diff`, `ReviewPage.linebreaks`, `BlindPanel`), green alone (`Tests  16 passed (16)`) and on the rerun `Test Files  53 passed (53)`, `Tests  278 passed (278)`; `npm run build` `✓ built in 2.54s`.
- **02.12.2026 15:28** Development agent: docs: decision 112 in design section 18, the `Recommendation` line (section 7), section 9 step 6 and feature 55; status doc MKC-315 line (and the MKC-313 line set to done, PR #314 merged 13:54), the decision table row 111–113; backlog section MKC-315 with "As built"; this file's rulings, inverter check, changed tests and own tests. markdownlint found MD033 in the pinned-interfaces line (`<type>` outside a code span, from the red-test commit); put in a code span, `Summary: 0 error(s)`; every `scripts/check_*.py` exits 0.
- **02.12.2026 15:25** Development agent: the facts card remounts (a `key` bumped per answer) and starts from the answered facts; `npx vitest run src/pages/AdvisorPage src/components/advisor src/lib/advisor`: `Test Files  19 passed (19)`, `Tests  98 passed (98)`.
- **02.12.2026 15:24** Development agent: answer controls on `/advisor` (a group per question, option buttons or a number and "Answer"; an answer posts `/questions` then `/recommend`). `AdvisorPage.test.tsx` "asks the questions for the edited facts" now expects `unknown: []` (reason in the MKC-315 section). Red test `AdvisorPage.answers.confirm.test.tsx`: Confirm after an answer re-posts the old facts (the meter question comes back); with "shows the answered fact in the facts card" `Tests  2 failed | 44 passed (46)` over `src/pages/AdvisorPage`.
- **02.12.2026 15:22** Development agent: `FactsCard.tsx` edit form covers every matcher fact (PV system, feed-in, own generation meter, battery, inverter, §14a devices added, typed and removed, further households); a value leaves `unknown`, "not stated" joins it. `FactsCard.details.test.tsx` "shows no edit fields for parts the site does not have" changed (reason in the MKC-315 section). `npx vitest run src/components/advisor`: `Tests  33 passed (33)`.
- **02.12.2026 15:20** Development agent: `advisor.ts` types and `RecommendationCard.tsx` (the "Depends on your answer" region, the conditions, the answer outcomes per question, an uncited conditional concept hides the card); `npx vitest run src/components/advisor/RecommendationCard src/pages/AdvisorPage.recommend`: `Tests  28 passed (28)`.
- **02.12.2026 15:19** Development agent: `explain.py` builds the `conditional` status, the conditional concepts with their citations, the answers per open question and the three new `check_citations` refusals; `tests/advisor` `350 passed in 17.51s`; ruff and mypy pass.
- **02.12.2026 15:18** Development agent: red test `test_explain_mixed.py` (ruling 2: a confirmed match beside a conditional concept; the explanation keeps them apart): `2 failed` (`'Recommendation' object has no attribute 'conditional'`, `substring not found`).
- **02.12.2026 15:17** Development agent: `match.py` builds conditional concepts; `test_match_conditional.py` green, `tests/advisor` `14 failed, 334 passed in 17.44s` (the 14 are the explainer and route tests, next).
- **02.12.2026 15:11** Test agent: review fixes to the MKC-315 red tests: a side-by-side matcher test, an answered battery leaves `unknown` in the form, 2.2's status set explicitly in the fixtures, a race fixed in "keeps the first answer"; backend `30 failed, 7 passed in 2.42s`, frontend `Tests  24 failed | 4 passed (28)`. Open point 3 corrected (production has 4.2 and 5.2 too).
- **02.12.2026 15:02** Test agent: MKC-315 red tests committed (`7f72ec6`, `bb1c6f4`, `ce4461f`, `cc7c7a4`): backend `29 failed, 7 passed in 2.33s`, frontend `Tests  23 failed | 4 passed (27)`; the rest of the advisor suites stay green. Pinned interfaces, open points and conflicts in the MKC-315 section.

- **02.12.2026 13:43** Development agent: the coordinator's docs-drift findings on PR #314 fixed: the status doc's MKC-38 line now says done (PR #312 merged 12:50; the coordinator allowed the edit); the runbook and status doc say "up to two" `decide` requests per waiting draft in the review queue (the injection guard only for non-blank region text) and that the queue still loads with the checks named unchecked when the decision client or a call fails. Gate runs not logged before: on `f939113` exit 0, `2375 passed, 5 skipped, 24 deselected, 6 warnings in 210.83s (0:03:30)`, `pre-PR gate: all steps passed`; on `8ad7a5a` exit 0, `2375 passed, 5 skipped, 24 deselected, 6 warnings in 210.40s (0:03:30)`, `pre-PR gate: all steps passed`; both with no commit over 200 lines. The gate on this commit is in the PR body.
- **02.12.2026 13:36** Development agent: second docs-fresh pass. The runbook's "What is live" named only the facts route: `GET /api/review/queue` (admins) also calls `decide` (priority and injection guard per waiting draft), now in the runbook and the status doc's spend sentence. The MKC-38 section's first bullet still said PR #312 open; now merged. `scripts/kind_smoke.sh` checked to the end: its only HTTP calls are `/health` and `/api/version`.
- **02.12.2026 13:31** Development agent: `bash scripts/pre_pr.sh` on `36e8e6a`: exit 0, `2375 passed, 5 skipped, 24 deselected, 6 warnings in 209.99s (0:03:29)`, `pre-PR gate: all steps passed`; no commit over 200 lines. Pushed; PR #314 opened from the template (created 13:30), assigned to `qamran`, added to the board; PR and #313 set to Testing.
- **02.12.2026 13:26** Development agent: `bash scripts/pre_pr.sh` on `ffb4f6a` (with the two docs-fresh fixes below not yet committed): exit 0, `2375 passed, 5 skipped, 24 deselected, 6 warnings in 208.39s (0:03:28)`, `pre-PR gate: all steps passed`; no commit over 200 lines. Docs-fresh pass: the runbook called the `decide` calls a fallback (they are the fact checks of the decision layer, `MKC_DECISION_BACKEND=llm`); this file said the check was red "on `58162c2`" (it was red at `d24dc61`, the check over `58162c2`).
- **02.12.2026 13:22** Development agent: the chart sets `MKC_MODEL_MODE: live`, the kind values `replay`; `python scripts/check_helm.py` exit 0. Runbook, status doc and backlog updated.
- **02.12.2026 13:20** Development agent: MKC-313 red check in `scripts/check_helm.py`; `python scripts/check_helm.py` exit 1 with `deploy/helm/mkc/values.yaml: env.MKC_MODEL_MODE must be 'live', not None` and `deploy/helm/mkc/ci-values.yaml: env.MKC_MODEL_MODE must be 'replay', not None`. #313 on the board, In progress.
- **02.12.2026 12:36** Test agent: mutation pass on `7d8f34e`. Backend 40 tried, 37 killed, 3 survived; frontend 25 tried, 23 killed, 2 survived (all equivalent or wording only). Gap tests `b8e840a` (backend, 9) and `c5c9de3` (frontend, 6), test-only. The gate at the final head and its output are in the PR #312 body.
- **02.12.2026 12:14** Development agent: `bash scripts/pre_pr.sh` on `a3717cf`: exit 0, `2366 passed, 5 skipped, 24 deselected, 6 warnings in 217.84s (0:03:37)`, `pre-PR gate: all steps passed`. Pushed; PR #312 opened over REST from the template (created 12:14), assigned to `qamran`, added to the board; PR and #38 set to Testing.
- **02.12.2026 12:09** Development agent: `bash scripts/pre_pr.sh` on `56d422f` (with this file's wording fixes not yet committed): exit 0, `2366 passed, 5 skipped, 24 deselected, 6 warnings in 221.16s (0:03:41)`, `pre-PR gate: all steps passed`; over 200 lines: `8720fda` 383, `c3ec6af` 230 (test agent), `ebadddd` 259 (`explain.py`, one module). Frontend CI commands: `npm run lint`, `npm run typecheck` pass, `npm test` `Test Files  48 passed (48)`, `Tests  243 passed (243)`, `npm run build` `✓ built in 2.39s`. Docs-fresh pass: this file's pinned-interfaces section said the model question was open and the button came "once they are answered"; both now match the build.
- **02.12.2026 12:04** Development agent: `56d422f` decision 111 and the docs (design doc, backlog "Interfaces" and "As built", status doc).
- **02.12.2026 12:04** Development agent: `c7a4429` red test (an open fact was not named in a no-match explanation), `a83bee0` the fix.
- **02.12.2026 12:03** Development agent: `a753128` the recommendation card, `10356ea` "Get recommendation" on `/advisor` with two flow tests.
- **02.12.2026 12:01** Development agent: `4e307b8` the route, `7211b1e` the `recommend()` client.
- **02.12.2026 12:00** Development agent: `ebadddd` `mkc.advisor.explain` (template, no model call, per the coordinator's rulings of 02.12.2026).
- **02.12.2026 11:54** Test agent: `c6f40ad` pins `check_citations` inside `recommend_site` (a tampered citation gives 500) and refuses a route-built client; adds a wrong record id case; `4cea1d5` hides an uncited recommendation in full. Backend `41 failed in 2.01s`; frontend `Tests  12 failed | 1 passed (13)`.
- **02.12.2026 11:46** Test agent: MKC-38 red tests committed, `8720fda` to `c3ec6af` (4 commits). Backend `39 failed in 1.99s` (missing `mkc.advisor.explain`, route 404); frontend `Tests  12 failed | 1 passed (13)`. Interfaces pinned above.
- **02.12.2026 09:12** Development agent: review FAIL fixes (docs and PR body only): `5cb2618` carries the user's ruling (derived plus two-model checked, the user reviews only `needs_review` rows; decisions 108–110) into the backlog (with an "As built" note), design section 3 and feature 53, points decision 16 to decision 108, and states the finished live run in the status doc; `6da4dea` adds the runbook section "Advisor rules (MKC-37)" (`mkc advisor rules sync` after every deploy). This file: "In progress" and "Next steps" brought up to the head, the local path in the live-run section removed. PR body: the reason for `221a35a`'s change to `test_rules_db.py`, and the user-task criterion marked as moved to MKC-307 (#307).
- **02.12.2026 09:05** Review agent (Fable): FAIL on `74fd0f9`, docs and PR body only (stale lane file, a local path in it, the old "user-verified" wording, the status doc's "empty until the live run", a changed test without a reason). The coordinator: the user's review of the 5 `needs_review` rows moves to MKC-307.
- **01.12.2026 23:44** Development agent: PR #306 opened over REST from the template (`Closes #37`, assigned to `qamran`); #37, sub-issues #296 to #303 and PR #306 set to Testing on the board. Waits for green CI, then the review agent.
- **01.12.2026 23:42** Development agent: `bash scripts/pre_pr.sh` on `7c05010` (the merge of main): exit 0, `2323 passed, 5 skipped, 24 deselected, 6 warnings in 220.43s (0:03:40)`, `pre-PR gate: all steps passed`. Frontend CI commands: `npm ci`, lint, typecheck and build pass; `npm test`: `Test Files  38 passed (38)`, `Tests  195 passed (195)` (no timeout flake). Opening the PR.
- **01.12.2026 23:37** Development agent: merged `origin/main` (`8258214`, MKC-31) into the branch with a merge commit; two conflicts resolved by keeping both sides (`mkc/cli.py`: lane A's `mkc eval` block, then lane B's `advisor` mount; design section 18: decisions 105–107, then 108–110). Migration 0020 stays (MKC-31 added none): `test_single_migration_head` and `test_revision_ids_are_unique`: `2 passed`.
- **01.12.2026 23:35** Test agent: mutation pass on `d83a9ca`. Backend 115 tried, 107 killed, 8 survived (E or NE); frontend 28 tried, 28 killed. Gap tests `aa25db8` to `bec2bc7` (test-only). `bash scripts/pre_pr.sh` exit 0, `2238 passed, 5 skipped, 24 deselected, 6 warnings in 217.01s (0:03:37)`.
- **01.12.2026 22:46** Development agent: `bash scripts/pre_pr.sh` on `6374776`: exit 0, `2208 passed, 5 skipped, 24 deselected, 6 warnings in 218.66s (0:03:38)`, `pre-PR gate: all steps passed`. Ready for the test agent's mutation pass.
- **01.12.2026 22:41** Development agent: `test_rules_file.py`: the test agent's non-empty check restored (the file now holds 12 rows); `tests/advisor`: `235 passed in 13.49s`.
- **01.12.2026 22:41** Development agent: live drafting run logged (the coordinator ran it 22:36:48 to 22:39:33; EUR 0.125892; 7 `machine_verified`, 5 `needs_review`); `rules.yaml` checked (UTF-8, quotes at most 215 characters) and committed; the 5 `needs_review` rows investigated from stored data: no code bug; three findings for a later ticket (checker glossary `rule_check.v2`, reason before verdict, interleaved header words in quotes).
- **01.12.2026 22:36** Development agent: `bash scripts/pre_pr.sh` on `221a35a`: exit 0, `2208 passed, 5 skipped, 24 deselected, 6 warnings in 231.16s (0:03:51)`, `pre-PR gate: all steps passed`. Pushed; the coordinator starts the live run.
- **01.12.2026 22:31** Development agent: the coordinator's live run at 22:29:45 stopped before any call (EUR 0): `the PDF 4e12c90faeb3 is not the approved records' document`. Cause: the guard read `body.source.document`, which holds the operator id or a placeholder in the real catalogue. `Concept` now carries the record's `document_hash` (from `load_concepts`); the guard, the candidates and the citations use it. Fixtures made realistic (`_store` puts the operator id in the body); `test_document_hash.py`, `test_rules_cli.py::test_draft_writes_the_rows` and `test_rules_db.py::test_load_concepts_keeps_the_operators_records` seen red (`4 failed, 21 passed`); `tests/advisor`: `235 passed in 14.24s`. Data-quality finding recorded.
- **01.12.2026 22:29** Development agent: `mkc advisor rules sync` into `mkc_lane_b` (derived rows only, no drafted rows yet): `19 derived, 0 drafted: 19 added, 0 replaced, 0 kept`. Status counts: `derived` 19, others 0. `feed_in` open: `stromnetz-berlin:1`, `stromnetz-berlin:1.2`. Matching on the synced rows: no PV `none []`; PV surplus, no generation meter `ambiguous ['2', '8', '1']`; with a generation meter `ambiguous ['3', '4', '5', '6.2', '7.1']`; PV full feed-in `match ['1']`; PV surplus, battery shared `ambiguous ['2.1', '2.2', '1.2']`; generation meter, battery separate `ambiguous ['3.2', '3.3', '4.1', '4.2', '5.1', '5.2']`; heat pump Modul 2 `match ['11']`; PV, generation meter, heat pump `match ['11.1']`; `pending_review` empty everywhere. Live run waits for a live model configuration in this worktree.
- **01.12.2026 22:28** Development agent: gate on `3986cd6`: `2205 passed, 5 skipped, 24 deselected, 6 warnings in 292.40s (0:04:52)`, `pre-PR gate: all steps passed`. Catalogue backup `011220262025-catalogue-lane-a.json` imported into `mkc_lane_b` at 22:26: `19 records imported, 0 already stored`. Live drafting run started 22:27:04 and stopped before any model call: `ModelConfigError: mode 'replay' needs MKC_MODEL_REPLAY_DIR` (lane B's worktree has no `backend/.env`, so no live mode and no OpenRouter key; reading another checkout's `.env` was refused). No call, EUR 0. `draft` now exits 2 with the message instead of a traceback (`test_draft_without_a_usable_client_exits_2`, seen red).
- **01.12.2026 22:21** Development agent: gate on `bc495d2`: `2205 passed, 5 skipped, 24 deselected, 6 warnings in 290.04s (0:04:50)`, markdownlint failed (MD033 on `<n>`, `<field>`, `<reason>` placeholders); placeholders put in code spans, `markdownlint-cli2@0.18.1`: `Summary: 0 error(s)`.
- **01.12.2026 22:14** Development agent: live-run estimate recomputed (read-only, `mkc_lane_a` and lane A's cached PDF): 12 concepts (`1`, `1.2`, `2.1`, `2.2`, `3.2`, `3.3`, `4.1`, `4.2`, `5.1`, `5.2`, `11`, `11.1`; `1` added because its stated `9992000000034` leaves the feed-in open), at most 24 calls; about 6,900–9,200 drafter and 4,300–5,700 checker input tokens; EUR 0.03196–0.03493 expected, EUR 0.171 if every call spends 2,000 output tokens; cap EUR 0.30.
- **01.12.2026 22:14** Development agent: found while recomputing the live-run list: the catalogue stores the bare concept number (`1.2`), so two operators' rows would share a binding and an id. Rows now bind by `Concept.record_key` (`<operator>:<number>`); `test_record_keys.py` seen red (`3 failed`), now `tests/advisor`: `232 passed`.
- **01.12.2026 22:09** Development agent: coordinator rulings recorded: decisions 108 (8) to (10), 109 (2) rewritten (feed-in), 110 (review reason), status doc.
- **01.12.2026 22:09** Development agent: the review page shows `Why it needs review: REASON`; `npx vitest run src/pages/AdvisorRulesPage src/lib/advisorRules`: `Tests  20 passed (20)`.
- **01.12.2026 22:09** Development agent: `prose_candidates` adds PV concepts whose derived row leaves the feed-in open.
- **01.12.2026 22:09** Development agent: rulings 2 and 3 built: drafted rows drop values the derived row repeats, a contradiction is `needs_review` with `review_reason` `contradicts derived <field>`, every `needs_review` row says why, quotes capped at 300 characters (`cap_quote`, `Citation` max 300); `feed_in` added to the drafted fields; column `review_reason` added to migration 0020 (not merged yet); `tests/advisor`: `229 passed`.
- **01.12.2026 22:09** Development agent: ruling 1 built: `derive.py` takes `feed_in` only from stated Codeliste structures (surplus when every stated structure with an Erzeugung MaLo has a required Verbrauch MaLo); `test_match_bound.py` expectation now `match ['2', '7', '8']` (C7 and C8 leave the feed-in open).
- **01.12.2026 22:05** Development agent: coordinator rulings 1 to 3 received (feed-in only from a stated LBS structure; drafted rows only narrow; quotes capped at 300 characters) and the live-run go once they are built and green. Red tests: `test_derive.py` changed (C3 and C7 `feed_in` now unset; a new stated/inferred/optional case), `test_match_bound.py` (C8's inferred code now makes [2, 8] a `match`), new `test_drafting_rulings.py`: `14 failed, 13 passed in 1.09s`.
- **01.12.2026 22:02** Development agent: `bash scripts/pre_pr.sh` on `3e3378e`: exit 0, `2190 passed, 5 skipped, 24 deselected, 6 warnings in 246.13s (0:04:06)`, `pre-PR gate: all steps passed`. Branch pushed; PR waits for the mutation pass; live run waits for questions 1 to 3 and the go.
- **01.12.2026 21:58** Development agent: decision 108 (4) wording (a general row's score is the largest condition count), 108 (7) and 109 (6); lane file: board done, tests never seen red named, interfaces beyond the pinned ones, real-catalogue match output and open questions 1 to 3, live-run figures for own pages.
- **01.12.2026 21:58** Development agent: fixes after self-review: `draft` now sends only the concept's own page (the next page is often another concept's; `test_draft_writes_the_rows` asserts it, seen red on the old code); the image ships `rules.yaml` and `lbs_structures.yaml` with `MKC_RULES_FILE` and `MKC_LBS_FILE` (`test_rules_in_image.py`, seen red); `tests/advisor`: `217 passed in 17.43s`.
- **01.12.2026 21:50** Development agent: `bash scripts/pre_pr.sh` on `7e1a596`: exit 0, `2187 passed, 5 skipped, 24 deselected, 6 warnings in 245.03s (0:04:05)`, `pre-PR gate: all steps passed`. CI frontend commands: lint and typecheck pass, `npx vitest run` `Test Files  37 passed (37)`, `Tests  192 passed (192)` (no timeout flake this run), build passes. Branch pushed; PR waits for the mutation pass.
- **01.12.2026 21:44** Development agent: pre-PR gate run 1 failed: `tests/models/test_config.py::test_roles_match_the_ticket` (the role list did not name the two new roles; appended as earlier lanes did) and markdownlint MD032/MD022 in this file; both fixed.
- **01.12.2026 21:39** Development agent: decisions 108–110 in design section 18, status doc (MKC-37 line, decision block 108–110), lane file (answers A to H, open question on Berlin's full feed-in, live-run request).
- **01.12.2026 21:36** Development agent: `AdvisorRulesPage.tsx` and the `/advisor/rules` route under `RequireAdmin` (one route in `App.tsx`); machine-verified rows listed with "Send to review"; `npx vitest run src/lib/advisorRules src/pages/AdvisorRulesPage`: `Test Files  4 passed (4)`, `Tests  20 passed (20)`; lint and typecheck pass.
- **01.12.2026 21:36** Development agent: `frontend/src/lib/advisorRules.ts` (`listRules`, `listLbs`, `verifyRule`, `sendToReview`); `npx vitest run src/lib/advisorRules` green.
- **01.12.2026 21:33** Development agent: rule routes in `mkc/advisor/api.py` (the existing advisor router, so no `app.py` change): list, verify, send to review, LBS options; `test_rules_api.py`, `test_rules_api_review.py`: 24 passed.
- **01.12.2026 21:32** Development agent: CLI `mkc advisor rules sync|draft` (`mkc/advisor/cli.py`, mounted in `mkc/cli.py` as an appended block); `test_rules_cli.py`: 9 passed.
- **01.12.2026 21:32** Development agent: `mkc/advisor/drafting.py` (`draft_rule`, `draft_with_cost`, `NoProseCondition`, `ensure_rule_checker_independent` also refuses `-contributor` models) and a read-only `ModelClient.config` property (shared file `mkc/models/client.py`, 5 lines); `test_drafting.py`, `test_drafting_more.py`, `test_rules_file.py`: 26 passed.
- **01.12.2026 21:29** Development agent: `mkc/advisor/match.py` (match, `pending_review`, `load_concepts`, `match_site`) and `test_match_bound.py` for ruling A; `test_match.py`, `test_derive.py`, `test_match_bound.py`: 40 passed.
- **01.12.2026 21:29** Development agent: `mkc/advisor/derive.py`: one derived row per concept, bound by record key; `test_derive.py` green.
- **01.12.2026 21:29** Development agent: `mkc/advisor/rules.py` (row, statuses, `concept_key`, file loader, `sync_rules`, `load_rules`, `verify_rule`, `send_to_review`); `rules.yaml` holds only drafted rows (ruling E), empty until the live run; the test agent's `test_rules_file.py` changed for ruling E (no non-empty check, no derived rows in the file); own tests `test_rules_review.py` (11 passed).
- **01.12.2026 21:28** Development agent: `advisor_rule` table: ORM model and migration 0020 (down_revision 0019, main's head).
- **01.12.2026 21:28** Development agent: sub-issues #296 to #303 (MKC-37.1 to .8) created, assigned to `qamran`, linked to #37; roles `rule_draft` (google/gemini-3.8-flash) and `rule_check` (anthropic/claude-haiku-5.5) added.
- **01.12.2026 21:16** Test agent: `12fb59c` mints tokens per request in `test_rules_api.py`, makes the missing-page case real, keys the system-message check on a marker, and refuses a same-family checker in `draft_rule`. Backend `8 errors in 0.68s`; with `--continue-on-collection-errors` `54 passed, 8 errors in 11.25s`. Branch pushed.
- **01.12.2026 21:08** Test agent: red tests adjusted for the new ruling 1, `2bf320a` to `5e7e837` (6 commits; new `test_derive.py`, `test_drafting.py`). Backend `8 errors in 0.76s` (missing `match`, `rules`, `derive`, `drafting`); frontend `Test Files  2 failed (2)`; typecheck 3 TS2307.
- **01.12.2026 21:00** Test agent: MKC-37 red tests committed, `42a1abe` to `79fe97b` (8 commits). `scenarios.py` is over 200 lines (fixtures in one file).
- **27.11.2026 21:23** Development agent: pulled the test agent's `ac30db9` and `f75c9fa`; on `f75c9fa` `bash scripts/pre_pr.sh` exits 0 (`716 passed, 1 skipped, 12 deselected in 128.09s (0:02:08)`, `pre-PR gate: all steps passed`) and CI's frontend commands exit 0 (`Test Files  10 passed (10)`, `Tests  54 passed (54)`). Opening the PR; tickets to `Testing`.
- **27.11.2026 21:18** Test agent: mutation pass on `37151fe`. Backend `tried 40, killed 37, survived 3`; frontend `tried 30, killed 27, survived 3`. `ac30db9` adds two acceptance tests that kill survivors 1 and 2; survivors 3 to 6 are listed above.
- **27.11.2026 21:00** Development agent: more frontend cases for the mutation pass (generation-meter wording, "Other consumer", the button disabled while extracting, a second extraction clears the questions); the card's `key` was redundant (the page unmounts the card on a new extraction) and is gone. `npx vitest run` gives `Test Files  10 passed (10)`, `Tests  53 passed (53)`.
- **27.11.2026 20:54** Development agent: `bash scripts/pre_pr.sh` on `d16ca1a`: exit 0, `715 passed, 1 skipped, 12 deselected in 129.53s`, `pre-PR gate: all steps passed`; CI frontend commands (`npm ci`, lint, typecheck, `npm test`: `Tests  49 passed (49)`, build) pass. No test agent test changed. Branch pushed; PR waits for the mutation pass.
- **27.11.2026 20:50** Development agent: live check of the `facts` schema, three calls, €0.013138; docs: decisions 65, 66, design 7, backlog and status doc lines.
- **27.11.2026 20:48** Development agent: `AdvisorPage.tsx` and the `/advisor` route; `npx vitest run` gives `Test Files  10 passed (10)`, `Tests  49 passed (49)`; eslint, `tsc -b`, `npm run build` pass.
- **27.11.2026 20:47** Development agent: `FactsCard.tsx` (view, edit with native selects, confirm; out of scope shows the notes only); `npx vitest run src/components` gives `Test Files  5 passed (5)`, `Tests  21 passed (21)`.
- **27.11.2026 20:47** Development agent: `frontend/src/test/setup.ts` unmounts after each test (`cleanup`): vitest runs without globals, so a second render in one file saw the first (the test agent's `FactsCard.test.tsx` renders five times).
- **27.11.2026 20:46** Development agent: `frontend/src/lib/advisor.ts` (types, `extractFacts`, `requiredQuestions`); `npx vitest run src/lib/advisor.test.ts` gives `Tests  3 passed (3)`.
- **27.11.2026 20:45** Development agent: red frontend tests `FactsCard.details.test.tsx`, `AdvisorPage.details.test.tsx` (`Test Files  2 failed (2)`, missing modules).
- **27.11.2026 20:44** Development agent: `mkc/advisor/api.py` (`POST /api/advisor/facts`, `POST /api/advisor/questions`, `get_model_client`); `uv run pytest tests/advisor -q` gives `53 passed in 12.44s`.
- **27.11.2026 20:44** Development agent: red test `test_api_errors.py` (`No module named 'mkc.advisor.api'`).
- **27.11.2026 20:42** Development agent: `mkc/advisor/questions.py` (`required_questions`); `tests/advisor/test_questions.py tests/advisor/test_questions_text.py` give `17 passed`.
- **27.11.2026 20:42** Development agent: red test `test_questions_text.py` (`1 error in 0.55s`, missing `mkc.advisor.questions`).
- **27.11.2026 20:41** Development agent: `mkc/advisor/facts.py` (SiteFacts, FactsExtraction, extract_facts); `tests/advisor/test_facts.py tests/advisor/test_facts_mapping.py` give `22 passed`.
- **27.11.2026 20:40** Development agent: sub-issues #176, #177, #178, #180, #183 created; red test `test_facts_mapping.py` (`1 error in 0.35s`, missing `mkc.advisor.facts`).
- **27.11.2026 20:33** Test agent: `4be85d4` tightens the red tests (page test no longer matches the typed text; `extra_households` cleared out of scope; no module question without an SVE). Backend `3 errors in 0.65s`; full vitest `Test Files  3 failed | 5 passed (8)`, `Tests  26 passed (26)`.
- **27.11.2026 20:29** Test agent: red tests committed, `f1d3a05` (ruff isort config) to `6de3f64`. Backend `3 errors in 0.74s` (missing `mkc.advisor`); frontend `Test Files  3 failed (3)` on the three new files.
