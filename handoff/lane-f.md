# Lane F: Catalogue and comparison view

**Last updated:** 02.12.2026, 20:17

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md`. Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-41` (catalogue and comparison view, feature 59)
- **Branch and worktree:** `mkc-41-catalogue-view` in `mkc-lanes/lane-f`, cut from `main` `0abfd0c`
- **Owns:** `backend/src/mkc/api/catalogue.py` (or a module under `backend/src/mkc/catalogue/`; lane A's code read-only), one `include_router` line in `backend/src/mkc/api/app.py`, `frontend/src/pages/CataloguePage*`, `frontend/src/components/catalogue/`, `frontend/src/lib/catalogue*`, one route in `frontend/src/App.tsx` and one nav link in `frontend/src/components/AppShell.tsx`, new backend tests under `backend/tests/catalogue/` or `backend/tests/api/`
- **Decision numbers:** 118–120 (118 and 119 used; 120 not used)

## In progress

### MKC-41 (`#41`, catalogue and comparison view)

- **State:** the test agent's red tests are committed (`f257000` to `20180f2`, the lane file in `fbcbc49`). Built, PR #330 for review: sub-issues MKC-41.1 (`#323`, API routes), MKC-41.2 (`#324`, page, client, route and nav) and MKC-41.3 (`#325`, docs). Red first: `tests/catalogue/test_catalogue_operators.py` (3 tests, coordinator ruling 1: only operators with committed records are listed; a fourth pins decision 119 (3), the comparison names an operator whose concepts carry no code, and fails on a mutant that names only operators with a code). Backend built: `mkc/api/catalogue.py` (both routes, Pydantic response models, reads the `messkonzept` table directly), router included in `app.py`; `uv run pytest tests/catalogue -q`: `87 passed`. Frontend client `src/lib/catalogue.ts` (`fetchCatalogue`, `fetchComparison`, the types, `marker`: anything not `stated` reads "(inferred)"). Page `src/pages/CataloguePage.tsx` with `components/catalogue/ComparisonTable.tsx` and `OperatorConcepts.tsx`: the lib and page vitests pass (13). Route `/catalogue` (any signed-in user) in `App.tsx` and the "Catalogue" link in `AppShell.tsx`; `npx vitest run`: `Test Files  60 passed (60)`, `Tests  309 passed (309)`.
- **Coordinator rulings (pinned in the tests):** (1) only committed records, per operator; a draft or pending approval never appears; (2) rows grouped by LBS code from the data, each concept with its own stated or inferred marker, concepts without a code listed apart; (3) `GET /api/catalogue` and `GET /api/catalogue/comparison`, read-only; (4) the page never renders an inferred code as stated; (5) synthetic records only, Berlin alone handled cleanly; (6) no model calls.
- **Access (test agent's choice, confirmed by the coordinator):** any signed-in user (`require_user`), not admin. `/api/advisor/recommend` reads the same table for any signed-in user, and MKC-43 makes the view public.

#### Red tests (test agent, 02.12.2026)

Backend, `backend/tests/catalogue/`:

- `shelf.py` (fixtures, no tests): synthetic records `Rec` and `seed` (committed `messkonzept` rows; operator in `body.operator`; the `document_hash` column per operator differs from the body's `source.document`); dataset A (Berlin 4.4 stated and SachsenNetze 3-5 inferred on one code; Berlin 1.1 with two codes, one with a condition; Berlin 2.1 sharing 1.1's code; Berlin 1; SachsenNetze 1 without a code); dataset B (other pairings and a fictional third operator `musterstadt-netz`); `client()` builds the app with the Clerk test key.
- `test_catalogue_api.py` (17): 401 without a token on both routes; 200 for a signed-in user without the admin role; POST, PUT, PATCH and DELETE give 405 on both routes; the records per operator (operators sorted; `record_id`, `concept_key`, `number`, `title`, `document` = the `document_hash` column, `page` = `source.page`, `lbs` with `code`, `provenance`, `condition`; the two "1"s stay apart; no `approved_by`); Berlin alone; an empty catalogue; a draft pending approval (`Desk.pending`) never appears on either route; no model, decision or embedding client is built.
- `test_catalogue_comparison.py` (4): `test_comparison_groups_by_lbs` (rows sorted by code; `by_operator` cells; the 4.4/3-5 row keeps stated and inferred; a concept with two codes is in two rows; two concepts of one operator in one cell; the condition; `no_lbs` lists the concept without a code); rows follow other data (dataset B; the third operator is a column; code A is absent); every row matches the stored records (nothing added or dropped); Berlin alone gives rows without a partner.

Frontend:

- `src/pages/CataloguePage.fixtures.ts` (fixtures): synthetic responses in the backend's shapes for datasets A and B and Berlin alone.
- `src/lib/catalogue.test.ts` (3): `fetchCatalogue()` reads `GET /api/catalogue`, `fetchComparison()` reads `GET /api/catalogue/comparison`, both throw with the status; types `Catalogue` and `Comparison`.
- `src/pages/CataloguePage.test.tsx` (10): `CataloguePage` (no props); a level-1 heading "Catalogue"; a table named "LBS comparison" with a column header per operator and a row header per code; 4.4 and 3-5 in their operators' cells of the shared code's row; each list item reads `Messkonzept <number>`, the title, `page <page>` and "(stated)" or "(inferred)", and an inferred item never contains "(stated)"; every list item of an inferred-only concept anywhere on the page (the per-operator lists too) never reads "(stated)" and reads "(inferred)" when it shows the code; two concepts in one cell with the condition; a region "No LBS code"; a region per operator; other data gives other columns and rows; Berlin alone without a partner column or alert; an alert and no table on error.
- `src/App.catalogue.test.tsx` (2): `/catalogue` shows the page to a signed-in user without the admin role; the navigation has a link "Catalogue" to `/catalogue`.

Red run (backend 02.12.2026, 18:55; frontend re-run after `20180f2`, 18:59; `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc`):

- `uv run pytest tests/catalogue/test_catalogue_api.py tests/catalogue/test_catalogue_comparison.py -q`: `21 failed in 3.67s`. Every failure is the missing route: 10 `AssertionError: assert 404 == 200`, 9 `AssertionError: {"detail":"Not Found"}` (`assert 404 == 200`), 2 `AssertionError: assert 404 == 401`.
- `uv run pytest tests/catalogue -q`: `21 failed, 63 passed in 13.95s` (MKC-30's tests stay green).
- `npx vitest run src/lib/catalogue.test.ts src/pages/CataloguePage.test.tsx src/App.catalogue.test.tsx`: `Test Files  3 failed (3)`, `Tests  2 failed (2)`. Reasons: `Failed to resolve import "./catalogue"`, `Failed to resolve import "./CataloguePage"`, `Unable to find role="heading" and name /catalogue/i`, `Unable to find an accessible element with the role "link" and name "Catalogue"`.
- `npx vitest run`: `Test Files  3 failed | 57 passed (60)`, `Tests  2 failed | 294 passed (296)`.
- `ruff check .`, `ruff format --check .`, `uv run mypy` and `eslint` on the new files pass. `tsc -b` reports only the two missing modules.
- Satisfiable: a throwaway route and page kept in the scratchpad, outside the repo, made all 21 backend tests and the 13 lib and page tests pass. With that page printing "(stated)" for every code in the table, the marker test and the other-data test failed; with its per-operator lists printing bare codes or "(stated)", the page-wide marker test failed. The two `App.catalogue` tests were not run against a stub.
- `python scripts/commit_report.py origin/main`: over 200 lines, to disclose in the PR: `af37505` 202 lines (a test file).

#### Mutation pass (test agent, 02.12.2026)

52 mutants, one at a time, by a throwaway script outside the repo (each restored with `git checkout`), on the head `4f94ffa`. Tests run per mutant: the four backend `test_catalogue_*` files of this lane, or the three frontend test files. Mutants 37 to 39 were run again on their own after a git lock left mutant 36 in place during the first run.

- `backend/src/mkc/api/catalogue.py` and `app.py`: 22 tried, 19 killed, 3 survived.
- `frontend/src/lib/catalogue.ts`: 5 tried, 4 killed, 1 survived.
- `frontend/src/components/catalogue/ComparisonTable.tsx`: 8 tried, 8 killed.
- `frontend/src/components/catalogue/OperatorConcepts.tsx`: 5 tried, 3 killed, 2 survived.
- `frontend/src/pages/CataloguePage.tsx`, `App.tsx`, `AppShell.tsx`: 12 tried, 10 killed, 2 survived.
- Total: 52 tried, 44 killed, 8 survived.

Survivors:

- Real gap, killed by a new test: dropping the sort of the comparison rows (dataset A in storage order is already sorted by code) and reading the body's number as `concept_key` (the fixtures used the number as the key): `test_catalogue_view_mutants.py` (2 tests, `86342d9`). `marker` with `provenance !== 'inferred'` (an unknown provenance would read "(stated)"): `src/lib/catalogue.marker.test.ts` (1 test, `7dd3aa1`). All three tests fail on their mutant and pass on the real code (re-run: 3 tried, 3 killed).
- NE: no `order_by(Messkonzept.id)` (the order inside a cell is not part of the contract); the per-operator list without its codes, or without their conditions (the table shows both; no code is shown as stated); no "Loading the catalogue…" text (transient).
- E: the `live` flag dropped in the page's effect (it matters only when the page unmounts before the fetch ends).

After the pass: `uv run pytest tests/catalogue -q`: `90 passed in 15.07s`; `npx vitest run`: `Test Files  61 passed (61)`, `Tests  310 passed (310)`.

## Next steps

1. Review of PR #330 (Fable) once `gh pr checks` is green.

## Recent log

- **02.12.2026 20:17** Development agent: docs-fresh pass after the mutation pass: the status doc section and the backlog's "As built" name `test_catalogue_view_mutants.py` and `catalogue.marker.test.ts`; "Last updated" no later than the last commit.
- **02.12.2026 19:40** Test agent: mutation pass on PR #330: 52 tried, 44 killed, 8 survived (3 real gaps, now killed by `86342d9` and `7dd3aa1`; 4 NE; 1 E).
- **02.12.2026 19:25** Development agent: the decision 119 (3) test in `test_catalogue_operators.py` (green; fails on the mutant that names only operators with a code); the lane log split per commit time.
- **02.12.2026 19:18** Development agent: `bash scripts/pre_pr.sh` at `1a6db29`: "pre-PR gate: all steps passed" (`2444 passed, 5 skipped, 24 deselected`); frontend CI commands green (`Tests  309 passed (309)`); branch pushed, PR #330 opened.
- **02.12.2026 19:13** Development agent: the gate failed on markdownlint (MD033, two bare `<number>` and `<page>` in this file's red-test list); fixed (`1a6db29`).
- **02.12.2026 19:08** Development agent: decisions 118 and 119, the status doc section and the backlog's "As built" (`722d09e`).
- **02.12.2026 19:07** Development agent: the `/catalogue` route and the nav link (`577da04`); all frontend tests green.
- **02.12.2026 19:06** Development agent: the catalogue client (`631ab75`) and the page (`c9930e8`).
- **02.12.2026 19:05** Development agent: the catalogue routes (`620cd91`); the backend tests green.
- **02.12.2026 19:04** Development agent: sub-issues MKC-41.1 to 41.3 (`#323`–`#325`) created and linked; the ruling-1 red test (`79abb85`), 3 failed (404).
- **02.12.2026 18:59** Test agent: the page-wide marker test (`20180f2`), red (the page is missing).
- **02.12.2026 18:57** Test agent: lane file created (`fbcbc49`).
- **02.12.2026 18:55** Test agent: red tests committed (`f257000` to `3d0a9e4`): backend 21 failed (404, no route), frontend 2 failed and 2 suites unresolved (no module).
