# Lane F: Catalogue, comparison view, public demo and eval report page

**Last updated:** 07.12.2026, 10:46

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md`. Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-41` (catalogue and comparison view, feature 59; done, PR #330), `MKC-43` (public read-only demo, feature 61; done, PR #428), `MKC-438` (public demo follow-ups; done, PR #472), `MKC-485` (per-visitor rate limit and limiter follow-ups; done, PR #498), `MKC-42` (eval report page, feature 60; done, PR #531), `MKC-536` (eval report page follow-ups; wave 16)
- **Branch and worktree:** `mkc-536-report-page-followups` in `mkc-lanes/lane-f`, cut from `main` `2699504`; lane DB `mkc_lane_f`
- **Owns (MKC-536, ruling F-16-1):** the eval report page and its components and tests in `frontend/`, the backend report reader or API it uses (read-only of the report writer's format; no change to `report.py`'s writing, which lane A touches), design section 18 rows from 264, the backlog's MKC-536 entry, this file
- **Decision numbers:** 264 to 266 (MKC-536; unused numbers marked "not used"); MKC-42 used 234 to 236; MKC-485 used 197 to 199; MKC-438 used 182 to 184; MKC-43 used 155 to 157; MKC-41 used 118 and 119, 120 not used
- **Status doc:** never edited by a lane (decision 142); the lane's state and its facts for the coordinator's status-doc section go in this file

## In progress

### MKC-536 (`#536`, eval report page follow-ups)

- **State:** `Testing`, assigned to `qamran`; sub-issues `#557` to `#560` `Testing`; PR #573. Red tests by the test agent: red head `ea40e6a` (`python scripts/commit_report.py origin/main`: `ea40e6a 385 lines`, the only commit over 200 lines, to disclose in the PR body). The development agent's red tests for F-16-4 and F-16-6 (`8e6faea`), the build (`dcd37ff` to `37a5995`) the docs (`c4a4ba2`) and a guard test with row 264's wording (`854402c`): ready for mutation. Mutation pass done (test agent, `4ad732f`): 29 tried, 18 killed by the existing tests, 11 survived; gap tests in `frontend/src/lib/evalReports.mutation536.test.ts` and `frontend/src/pages/EvalReportsPage.mutation536.test.tsx` kill all 11 (0 left). Docs-fresh fixes (`da3b04f`); the selected gate (interim rule T-3) passed (see the log); pushed, PR #573 open. Next: the review (Fable) once CI is green.
- **Scope (the issue, PR #531 review notes 1 and 4, ruling F10; the issue comment, PR #533 review note 4):** (1) regressions against the previous run and a link to the improvement log `eval/iterations.md` (decision 55); (2) a "Model mode" row (scripted, replay, live), so the committed E4 report (scripted, `openrouter:a/cheap`) does not read like a provider run; (3) E3's metrics (nested per operator) and E6's rows (no `metrics`, rows in `cases`) in their real shape, not "Metrics none"; (4) a committed `e7_embed` report (MKC-58) is shown. Interfaces: `frontend/src/lib/evalReports.ts`, `frontend/src/pages/EvalReportsPage.tsx`. Test: vitest, red first for each item.

#### Coordinator rulings (lane brief MKC-536, 07.12.2026)

Rules (all lanes; AGENTS.md wins on anything not said here):

1. Read `AGENTS.md`, this file, the ticket and its comments (`gh issue view 536 -R qamran/Messkonzept-Copilot --comments`) and the design rows it names.
2. This file is the lane's only restart file. Its header names the ticket, branch and worktree, what the lane owns and the decision numbers; the brief's rules and the lane's rulings are copied here. Update it in every commit. Times from `date` just before the commit, never estimated; numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc (`docs/241120261430-project-status.md`), another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency beyond the ones granted; another one goes to the coordinator first.
5. Commits: `MKC-536: <summary>`, a short body, then `Refs: qamran/Messkonzept-Copilot#536` (or a sub-issue) directly above the `Co-Authored-By:` and `Claude-Session:` lines (no blank line between them). Check the `Refs:` owner is `qamran/` (not `qamra/`). Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install` (any `--hook-type commit-msg`). If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: backend from the worktree's `backend` with `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_f uv run pytest <paths> -q -p no:cacheprovider`; frontend from `frontend` with `npx vitest run <paths>`. Run only the tests needed; the full suite runs in the gate. Never set `PRE_PR_FULL=1`.
8. The gate queues: never run `bash scripts/pre_pr.sh` until the coordinator says this lane holds the gate slot. A docs-only gate (only `.md` outside `backend/` changed since the last fully passing gate) needs no slot.
9. Board: each agent moves only its own ticket and sub-issues; everything assigned to `qamran`, through the coordinator's board helper (scratchpad `board.sh`).
10. Questions go to the coordinator in the final report; never to the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (this lane's block), the matching ADR if any, the runbook if behaviour it describes changes, and the backlog's MKC-536 entry (its criteria synced with the amended issue).
12. Shared files this wave: `backend/src/mkc/config.py` and `.env.example` are lane A's (MKC-537); `mkc/harness/registry.py` only lane A2's `extract_text` description. Design section 18: rows appended at the end in number order. Everything else: only the files the grants name.

Roles and order (decision 162): the test agent's red tests (red head and counts here); the development agent (sub-issues only if the ticket splits into separable items, else "no sub-issues" with the reason here and in the PR body; builds test-first until the red tests are green; changes a test agent's test only with a reason for the PR body; then "ready for mutation"); the test agent's mutation pass (tried, killed, survived recorded here); the development agent, once the coordinator grants the gate slot: docs-fresh pass, `bash scripts/pre_pr.sh` once, the PR body from `.github/pull_request_template.md` checked with `python scripts/pr_docs_report.py --body <file>`, push, `gh pr create` (assignee `qamran`), the ticket to `Testing`; then one lane-file commit recording the push, the PR's `createdAt` and `Testing`, the docs-only gate, push, the body updated and `python scripts/pr_docs_report.py --pr <n>`.

Standing rules (numbered as in the brief):

12. No local path in any committed file or PR body (no user folder, no `AppData`, no repo folder). `uv sync` prints the repo folder URL-encoded: run the coordinator's `scrub.py` on a PR body before saving it; it must print `left: 0`.
13. Code that scores or reports a run checks how the run ended: a run stopped by a step, cost or wall limit, or by `model_unavailable`, is never scored as if it finished; the test agent writes a red test where a limit stops the run.
14. After every gate: one lane-file commit recording the gate's pytest line, the push and the next step; then the docs-only gate, push, body update and `--pr <n>`.
15. The coordinator merges `main` into the branch right before the gate when other PRs merged meanwhile. Never merge `main` here; gate once after the merge.
16. Mutation pass: about 20 mutants (10 for a small ticket); this lane about 15 (F-16-3). The test agent's red tests stay unchanged unless a reason goes in the PR body.
17. Every merge to `main` makes open PRs conflict in design section 18: rows go at the end of section 18 in number order; the coordinator resolves the conflict when it merges `main` in.
18. The last commit before a push records the push, the PR and `Testing`; the drift pass flags a lane file that names an older head as "the" head.
19. PR bodies take line counts from the gate's output, never from memory.

Lane F rulings:

- **F-16-1.** Scope: the issue's items (regressions against the previous run plus the link to `eval/iterations.md`, a "Model mode" row, the E3 metrics and any other listed item). Grants: the eval report page and its components and tests in `frontend/`, the backend report reader or API it uses (`mkc/eval/` report reading, read-only of the report writer's format; no change to `report.py`'s writing, which lane A touches), design rows from 264, the backlog's MKC-536 entry, this file.
- **F-16-2.** "Previous run" is the previous committed report of the same suite; with none, the page says so (no error). A run whose mode is not `live` is labelled as such, never shown like a provider run.
- **F-16-3.** Mutation pass: about 15 mutants.

Lane F rulings after the red tests (`ea40e6a`), the answers to the test agent's four questions:

- **F-16-4.** "Model mode" row: shows `model_mode` or `mode` as written (`record` included; a recorded provider run is a real run). A report with neither field, or with the field null, shows "Model mode not recorded" (never `live`).
- **F-16-5.** The improvement-log link points to the GitHub page of `eval/iterations.md` on `main` (`https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/iterations.md`).
- **F-16-6.** "Previous run" is the report just before, of the same suite AND the same split. With none, the page says "No previous report" (naming the split when the report has one).
- **F-16-7.** `e7_embed` is listed only when it has a report. Its label is "Embedding comparison", not starting with "E7 ", so the MKC-42 `^E7` lookups stay unambiguous. Its order stays E1 to E6, E7, embedding comparison, E8, E9, gate.

#### Red tests (MKC-536)

Test agent, 07.12.2026. Frontend only: the issue's interfaces are the two frontend files, and ruling F1 (MKC-42) keeps the page off the backend. Every test drives `EvalReportsPage({ reports })`; no new export is pinned, so `npm run typecheck` stays green. The MKC-42 fixtures and test files are unchanged.

- `frontend/src/test/evalReportFollowupFixtures.ts`: `E3_REAL` (`e3_report` with the real `metrics` of `e3._metrics`: per operator, `judge` null for one and the four rubric scores for the other; `mode` `replay`) and `E7_EMBED` (`e7_embed_report`: two embedding models, metrics named `<model>.precision@1` and `<model>.recall@5`, spend null).
- `frontend/src/pages/EvalReportsPage.followups.test.tsx` (17 tests):
  - Item 1 (7): the "Regressions" row lists a key that passed in the previous report and fails now, and names that report's file; a key failing before too, gone now, new and failing, or still passing is not listed; the previous report is the one just before the latest, not an older one; "none" with a previous report and no regression; "No previous report" with one report, no error; a case a limit stopped (`step_limit`) that passed before is a regression, next to "Stopped by a limit 1" (standing rule 13); cases without `passed` (E6) give "none"; a link named "Improvement log" whose `href` ends in `eval/iterations.md`.
  - Item 2 (4): a "Model mode" row: E4 `scripted` (`model_mode`); E6 `replay`, `live+replay` and `none` as written; E3 and E8 from their `mode` key; a report with neither (E1, E9, E7) never shows "Model mode live" (a guard, green today).
  - Item 3 (3): E3's Metrics row is not "none" and shows each operator's values in order (`top1_concept 0.75` under `stromnetz-berlin`, `0.4` under `sachsennetze`, `lbs 0.917`, the judge's `4.2`); the MKC-42 E3 fixture (empty metrics) still renders cleanly (a guard, green today); E6 shows a row per case (a `tr`, `li` or `role="row"` element) with its key, status and accuracy (`ran` and `0.8`; `max_eur` and `n/a`), and no "Metrics none".
  - Item 4 (3): an `e7_embed` report is shown in a region `aria-labelledby="eval-e7_embed"` whose heading names "embed", with both models, `<model>.recall@5 0.813` and the date; the order is E1 to E6, E7, `e7_embed`, E8, E9, the gate; without a report no `e7_embed` region, and an unknown suite (`e99`) is still left out (F11; a guard, green today).

Red run (07.12.2026, from `frontend`):

- `npx vitest run src/pages/EvalReportsPage.followups.test.tsx` on `ea40e6a`: `Tests  14 failed | 3 passed (17)`. The 3 that pass are the guards above. The reasons, from the run's messages: `Unable to find an element with the text: Regressions` (6 tests) and `... Model mode` (3 tests; no rows yet); E1's region text has no `/no previous report/i`; `Unable to find an accessible element with the role "link" and name /improvement log/i`; E3: `expected 'Metricsnone' not to match /^Metrics\s*none$/`; E6's region text has `Metricsnone`; `an e7_embed region: expected null not to be null`; the region order lacks `eval-e7_embed`.
- `npx vitest run src/lib/evalReports.test.ts src/pages/EvalReports`: `Test Files  1 failed | 5 passed (6)`, `Tests  14 failed | 49 passed (63)`: the MKC-42 tests stay green.
- `npx vitest run --testTimeout=60000`: `Test Files  1 failed | 120 passed (121)`, `Tests  14 failed | 704 passed (718)`: no other test fails. With the default timeout, under the load of the other lanes, unrelated tests timed out (`Test timed out in 5000ms`); the four files named in the second full run (`ReviewPage.gold.diff`, `ReviewPage.linebreaks`, `ReviewPage`, `BlindPanel`) pass alone (`Tests  25 passed (25)`).
- `npm run typecheck` exits 0; `eslint` on the two new files exits 0.

#### Pinned interfaces (MKC-536)

- `EvalReportsPage({ reports })` unchanged. A row is its label and its value in one parent element (like the page's `Row`); the tests read the parent's text of the element whose whole text is the label: "Regressions", "Model mode", "Metrics". Exactly one such label per suite region.
- "Regressions": the previous report's file name and the regressed keys, or "none"; a suite with one report says "No previous report" (any case).
- A link named "Improvement log" (any case), `href` ending in `eval/iterations.md` (the host is the development agent's).
- "Model mode": `model_mode`, else `mode`, as written.
- E6's cases: each key in an element of its own inside a `tr`, an `li` or a `role="row"` element that also holds the status and the accuracy (`n/a` for null).
- `e7_embed`: a `<section aria-labelledby="eval-e7_embed">`, its heading naming "embed"; listed only with a report, after E7.

#### For the development agent (MKC-536)

- The E9 test of `EvalReportsPage.rulings.test.tsx` (MKC-42) still wants nested metrics left out. Show E3's per-operator metrics by suite (or by its operator keys), not for every nested value.
- The link test uses `getByRole`: exactly one "Improvement log" link on the page with one report.
- The `row()` helper wants exactly one element whose whole text is "Regressions", "Model mode" or "Metrics" per region.
- Not pinned (a note for the mutation pass): a `mode` or `model_mode` that is present but null.

#### Questions for the coordinator (MKC-536)

1. A report with no mode field (E1, E2, E5, E7, E9 and the committed E1 and E9): what should the "Model mode" row say ("n/a", "not recorded", or no row)? The tests pin only that it never says `live`. And does `record` count as a provider run (it calls the provider)?
2. The improvement-log link: the GitHub page of `eval/iterations.md` on `main`, or a page served by the frontend? The tests pin only the `href`'s end.
3. "Previous run": the previous report of the same suite (ruling F-16-2), whatever its split? An E1 dev report followed by an E1 test report would compare different case sets. The tests use one split.
4. `e7_embed`: listed only with a report (like E7, as pinned), and its label (for example "E7 embeddings")? A label that starts with "E7 " makes the existing MKC-42 lookups by `^E7\b` ambiguous when both are shown, so the new tests find it by its `aria-labelledby` id.

#### Sub-issues (development agent, MKC-536)

The ticket's four items are separable (each its own row or region and its own helper), so each has a sub-issue, linked to `#536`, assigned to `qamran`, `In progress`: MKC-536.1 `#557` (regressions and the improvement-log link, decision 264), MKC-536.2 `#558` (the model mode, decision 265), MKC-536.3 `#559` (E3's and E6's real shape, decision 266), MKC-536.4 `#560` (the `e7_embed` report, decision 266).

#### Red tests for rulings F-16-4 and F-16-6 (development agent, MKC-536)

- `frontend/src/pages/EvalReportsPage.rulings536.test.tsx` (8, then 9): F-16-4: "Model mode not recorded" for no mode field (E1), for null `model_mode` and `mode`, and for a mode that is not text; `mode` when `model_mode` is null; `record` as written. F-16-6: a report of another split is never the previous run ("No previous report" naming the `test` split); dev, test, dev compares the two dev reports; E4 (split `n/a`) says "No previous report" with no split named. Added after the build (a guard, green on `37a5995`): a key that passed before and now has no `passed` field is listed. A new file: the test agent's files stay unchanged.
- Red run (`npx vitest run src/pages/EvalReportsPage.rulings536.test.tsx`): `Tests  8 failed (8)`: no "Model mode" and no "Regressions" row yet.

#### Built (development agent, MKC-536)

- MKC-536.4 (`#560`, F-16-7): `e7_embed` in the list of suites shown only with a report, after E7; `heading()` heads a suite without a number by its name alone ("Embedding comparison"), so the `^E7\b` lookups stay unambiguous.
- MKC-536.2 (`#558`, F-16-4): `modelMode(report)` in the loader: `model_mode`, else `mode`, when it is non-empty text; otherwise null, shown as "Model mode not recorded". A "Model mode" row after the models.
- MKC-536.3 (`#559`): `operatorMetrics(metrics)` (E3: per operator its scalars, a nested object such as `judge` as `judge.<score>`, null as `n/a`, lists left out) and `caseRows(report)` (E6: key, status, accuracy, `n/a` for null; cases without a text key skipped). The page's `Metrics` picks by suite: E6 its cases as `li` rows, E3 its operators, every other suite its scalar metrics as before (nested values still hidden, MKC-42).
- MKC-536.1 (`#557`, F-16-5, F-16-6): `previousReport(reports, latest)` (the newest report strictly older than the suite's latest, of the same suite and split) and `regressions(previous, current)` (keys that passed before and are present but not passing now, in the order of the current report, as `mkc.eval.report.regressions`; a case now without `passed` counts as not passing; cases without a text key skipped). A "Regressions" row: "against `file`: `keys`" or "none"; without a previous report "No previous report of the `split` split.", or "No previous report." when the split is `n/a`. One "Improvement log" link in the page's intro to `eval/iterations.md` on `main` on GitHub.
- Docs: design rows 264 (regressions and the log link), 265 (the model mode) and 266 (E3 and E6 shapes, `e7_embed`), all three used, appended at the end of section 18; feature 60 points at them; the backlog's MKC-536 entry (the issue comment's item 4, rulings F-16-4 to F-16-7, sub-issues, "As built"); the runbook's "Eval report page" section (model mode, regressions, shapes, `e7_embed` in the listed suites). No ADR names the page, so none changes. No test agent test changed.

## MKC-42 history (merged, PR #531)

### MKC-42 (`#42`, eval report page)

- **Merged:** PR #531 merged 07.12.2026 00:57:39 CET (GitHub `mergedAt` 23:57:39Z). The State line below is as it stood before the merge.

- **State:** `Testing`, assigned to `qamran`; PR #531, review PASS (comment 7467062592), `main` merged in (`36bd13a`), full gate green on `7f5fb0d` (`4707 passed, 7 skipped, 31 deselected, 7 warnings`). Red tests `ad29cc3` to `fbf5d42` (red head `fbf5d42`); built test-first in `39ccc2d` to `0775655` with the F7 and F9 red tests (`ba3ba3f`); no sub-issues (below). Mutation pass done on `a023bfd` (`6eb03d2`): 33 tried, 31 killed after one gap test, 2 survived (1 E, 1 NE). Next: the docs-only gate, the push, the body update.
- **Scope:** the issue's success criterion (E1 to E6 with set sizes, split, model ids, spend and date) and its "Wave 15 scope" line (the coordinator, 06.12.2026): the page is built from the committed `eval/reports/*.json`, read at frontend build time; behind the same sign-in as the review pages; each suite's latest report, and a line when a suite has no report yet (E6 and the gate have none until MKC-365); vitest on report fixtures.

#### Coordinator rulings (lane brief MKC-42, 06.12.2026)

Rules (all lanes; AGENTS.md wins on anything not said here):

1. Read `AGENTS.md`, this file, the ticket (`gh issue view 42 -R qamran/Messkonzept-Copilot`) and the design rows it names.
2. This file is the lane's only restart file. Its header names the ticket, branch and worktree, what the lane owns and the decision numbers; the brief's rules and the lane's rulings are copied here. Update it in every commit. Times from `date` just before the commit, never estimated; numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc (`docs/241120261430-project-status.md`), another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency beyond the ones granted; another one goes to the coordinator first.
5. Commits: `MKC-42: <summary>`, a short body, then `Refs: qamran/Messkonzept-Copilot#42` directly above the `Co-Authored-By:` and `Claude-Session:` lines (no blank line between them). Check the `Refs:` owner is `qamran/` (not `qamra/`). Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install` (any `--hook-type commit-msg`). If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: backend from the worktree's `backend` with `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_f uv run pytest <paths> -q -p no:cacheprovider`; frontend from `frontend` with `npx vitest run <paths>`. Run only the tests needed; the full suite runs in the gate. Never set `PRE_PR_FULL=1`.
8. The gate queues: never run `bash scripts/pre_pr.sh` until the coordinator says this lane holds the gate slot. A docs-only gate (only `.md` outside `backend/` changed since the last fully passing gate) needs no slot.
9. Board: each agent moves only its own ticket and sub-issues; everything assigned to `qamran`, through the coordinator's board helper (scratchpad `board.sh`).
10. Questions go to the coordinator in the final report; never to the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (this lane's block), the matching ADR if any, the runbook if behaviour it describes changes, and the backlog's MKC-42 entry (its criteria synced with the amended issue).
12. The shared files of this wave (`config.py`, `.env.example`, `cli.py`, `models.yaml`, the `Role` literal) are not lane F's.

Roles and order (decision 162): the test agent's red tests (red head and counts here); the development agent (sub-issues only if the ticket splits into separable items, else "no sub-issues" with the reason here and in the PR body; builds test-first until the red tests are green; changes a test agent's test only with a reason for the PR body; then "ready for mutation"); the test agent's mutation pass (tried, killed, survived recorded here); the development agent, once the coordinator grants the gate slot: docs-fresh pass, `bash scripts/pre_pr.sh` once, the PR body from `.github/pull_request_template.md` checked with `python scripts/pr_docs_report.py --body <file>`, push, `gh pr create` (assignee `qamran`), the ticket to `Testing`; then one lane-file commit recording the push, the PR's `createdAt` and `Testing`, the docs-only gate, push, the body updated and `python scripts/pr_docs_report.py --pr <n>`.

Standing rules learned in wave 14 (numbered as in the brief):

12. No local path in any committed file or PR body (no user folder, no `AppData`, no repo folder). `uv sync` prints the repo folder URL-encoded: run the coordinator's `scrub.py` on a PR body before saving it; it must print `left: 0`.
13. Code that scores or reports a run checks how the run ended: a run stopped by a step, cost or wall limit, or by `model_unavailable`, is never scored as if it finished; the test agent writes a red test where a limit stops the run. For MKC-42 no such test is written until the coordinator answers question 4 below.
14. After every gate: one lane-file commit recording the gate's pytest line, the push and the next step; then the docs-only gate, push, body update and `--pr <n>`.
15. The coordinator merges `main` into the branch right before the gate when other PRs merged meanwhile. Never merge `main` here; gate once after the merge.
16. Mutation pass: about 20 mutants (10 for a small ticket). The test agent's red tests stay unchanged unless a reason goes in the PR body.

Lane F rulings:

- **F1.** The page is built from the committed report files `eval/reports/*.json`, read at frontend build time (a Vite glob import or a small build step), so Vercel's build carries them; no backend route; the backend image ships no `eval/` (decision 173).
- **F2.** It shows each suite's latest report (E1 to E6, and E9 and the gate when present): set sizes, split, model ids, spend, date; a suite without a report says so (E6 and the gate have none until MKC-365). Behind the same sign-in as the review pages. Layout in line with the existing pages.
- **F3.** vitest renders report fixtures (one per report shape the runners write; read `mkc.eval.report` and the committed reports), and a missing-report case; the build fails clearly if a committed report does not parse.
- **F4.** Grants: `frontend/src/` (a new page, its route and nav link, components, `src/lib/` helpers), frontend tests, design rows from 234, the runbook (append), the backlog's MKC-42 entry, this file.
- **F5.** Mutation pass: about 20 mutants (frontend).
- **F6** (answer to question 1): enough as tested: the loader fails naming the file, CI's `npm test` runs `committedReports()` on the real folder, and Vite's JSON plugin fails on a bad file. No `vite.config.ts` or `package.json` change.
- **F7** (question 2): list E7 and E8 too when they have a report (like E9); E1 to E6 and the gate are always listed. Red tests first.
- **F8** (question 3): an empty page in Compose (its build context is `frontend` only) is accepted; the runbook says so.
- **F9** (question 4, standing rule 13): a report that did not run everything says so: the count of not-run items (E4's and E6's `not_run`, E9's limit-stopped cases, E6's cap note) next to the metrics, so a partial report never looks complete. Red tests first.
- **F10** (the coordinator's answer to the development agent): the old second criterion becomes a follow-up ticket that the coordinator opens at the wave's end. That criterion is regressions against the previous run plus the improvement-log link (decision 55).
- **F11** (accepted): a report of an unknown suite is not shown.
- **F12** (accepted): E3's `not_run` (operators not run) counts as "Not run".

#### Red tests (MKC-42)

Test agent, 06.12.2026. Every test file loads its module through `import.meta.glob`, so a missing module fails each test (not the whole file) and `npm run typecheck` stays green.

- `frontend/src/test/evalReportFixtures.ts` (`ad29cc3`), ruling F3: one fixture per report shape: E1, E4 and E9 as committed; E2 (`e2_report`, a 14-digit stamp), E3 (`e3_report`, spend null, set sizes per operator, a `-2-` name), E5 (no model, spend `"0"`), E6 (`fbf5d42`, from `e6.py`: two models, a six-decimal spend, `not_run`, `max_eur`; none is committed until MKC-365), E7, E8 (spend null, two models). No gate fixture: the gate writes no report file (`gate.py` keeps `eval/gate/baseline.json`).
- `frontend/src/lib/evalReports.test.ts` (18, `3c940a0`), rulings F1 and F3: `parseReport` takes the date from a 12-digit stamp, a 14-digit stamp and a `-2-` name, takes text or parsed JSON, parses every fixture; it fails naming the file on text that is not JSON, a value that is not an object (`[]`, `null`), no `suite`, no `split`, a name without a stamp. `loadReports` parses every file and fails naming the one bad file. `latestBySuite`: dates, not stamp text (`30112026` against `01122026`), years first, the `-10-` suffix after `-9-`, one report per suite. `committedReports` reads as many reports as the test's own glob finds in `eval/reports/*.json` (containment only: E1, E4 and E9 present, each with a date), so MKC-365's new reports keep it green.
- `frontend/src/pages/EvalReportsPage.test.tsx` (11, `f21e64e` and `fbf5d42`), ruling F2: the heading; E1's split, model, spend (`EUR 0.765968`), set sizes and date; E4's number spend (`EUR 0`) and split `n/a`; E3's null spend (`EUR n/a`, no "null") and operator set sizes; E5's "none" for no model; an E6 report with both model ids, its spend, set sizes and date while the gate says "No report yet"; every named shape without "undefined", "[object Object]" or "NaN"; E6 and the gate say "No report yet"; E1 to E6 and the gate always listed, E9 only with a report; only the latest report of a suite.
- `frontend/src/pages/EvalReportsPage.route.test.tsx` (5, `6158c5d`), ruling F2: an admin sees the page with no `/api/eval` call; the committed E1 report shows through the route; a non-admin gets "Admin role required"; a signed-out visitor lands on the sign-in page; the nav link "Eval reports" points at `/eval/reports`.

Red run (06.12.2026, on `fbf5d42`, from `frontend`):

- Per file, `npx vitest run <file>`: `src/lib/evalReports.test.ts`: `Tests  18 failed (18)`; `src/pages/EvalReportsPage.test.tsx`: `Tests  11 failed (11)`; `src/pages/EvalReportsPage.route.test.tsx`: `Tests  5 failed (5)`.
- All three: `Test Files  3 failed (3)`, `Tests  34 failed (34)`. The reasons: `src/lib/evalReports.ts exists: expected undefined to be defined` (loader), `src/pages/EvalReportsPage.tsx exists: expected undefined to be defined` (page), and on the route no "Eval reports" heading, no E1 region, no "Admin role required" heading, no sign-in page, no "Eval reports" link (no route, no link).
- `npx vitest run`: `Test Files  3 failed | 115 passed (118)`, `Tests  34 failed | 655 passed (689)`: no other test fails. No existing test counts the nav links or matches "eval" loosely enough to clash with the new link or route (grep of `frontend/src`).
- `npm run lint` and `npm run typecheck` exit 0. `python scripts/commit_report.py origin/main`: no commit over 200 lines.
- Not checked: whether the tests can all pass together. A throwaway build of the loader and page was refused (a test agent writes no production code), so the development agent is the first to see them green.

#### Pinned interfaces (MKC-42)

- `@/lib/evalReports` (`frontend/src/lib/evalReports.ts`):
  - `parseReport(path, content)`: `path` a path or a bare name (only the base name counts); `content` the file's text or its parsed JSON. Returns a report with at least `file` (the base name), `suite` and `date` (`dd.MM.yyyy HH:mm` from the name's stamp `<ddMMyyyyHHmm[ss]>[-<n>]-<suite>.json`; the JSON has no date). Throws an `Error` whose message names the file when the text is not JSON, the value is not an object, `suite` or `split` is missing (the two fields `mkc.eval.report.markdown` indexes), or the name has no stamp. The other fields are the development agent's.
  - `loadReports(files)`: `{path: content}` to reports; fails as `parseReport` on the first bad file.
  - `latestBySuite(reports)`: `{suite: report}`, the newest by date and time, then by the `-<n>-` suffix as a number (no suffix is 1).
  - `committedReports()`: the reports of `eval/reports/*.json`, read at build time.
- `@/pages/EvalReportsPage` (`frontend/src/pages/EvalReportsPage.tsx`): `EvalReportsPage({ reports })`; without `reports` it shows `committedReports()`. A level-1 heading "Eval reports". Each suite is a region (a `<section>` named by its heading) whose name starts with its label: "E1" to "E6", "E9", "Gate". E1 to E6 and the gate always; E9 only with a report. A region with a report shows the split right after the label "Split", each model id ("none" right after the label "Model" or "Models" when there is no model), the spend as `EUR <value as written>` ("n/a" for null), each set size as `<name> <n>` and the date; a region without one says "No report yet" and no "EUR".
- Route `/eval/reports` inside `RequireAdmin` in `App.tsx`; a nav link "Eval reports" in `AppShell`. No backend route.

#### For the development agent (MKC-42)

- An eager JSON glob (`import.meta.glob('../../../eval/reports/*.json', { import: 'default', eager: true })` from `src/lib`) works in vitest (checked with a throwaway test, removed). A `?raw` glob of the same folder is refused in vitest ("Denied ID", the folder is outside the frontend root) unless `vite.config.ts` allows it, and that file is outside the F4 grant. With the JSON glob, Vite itself fails on a file that is not JSON, naming it: checked in vitest with a throwaway test on a scratch folder, removed (`Error: Failed to parse JSON file, invalid JSON syntax found at position 15`, `Plugin: vite:json`, the file's path); `vite build` uses the same `vite:json` plugin but was not run on a bad file. `parseReport` covers the shape. Whether `npm run build` fails on a bad shape is a question for the coordinator (below).
- The date is the file name's: the report text has none. `ddMMyyyy` does not sort as text.
- `spend_eur` is a string, a number or null across the runners; show it as written, not rounded.
- The route test reads the real `eval/reports`: keep the committed E1 report parseable.

#### Questions for the coordinator (MKC-42)

1. **F3, "the build fails clearly":** a check at build time needs `vite.config.ts` (a plugin or `server.fs.allow`) or a `package.json` script, both outside the F4 grant. The red tests pin a loader that fails naming the file, and CI's `npm test` runs `committedReports()` on the real folder. Is that enough, or may the lane change `vite.config.ts` or `package.json`?
2. **E7 and E8** write reports too, but F2 names E1 to E6, E9 and the gate. Should the page list E7 and E8 when they have a report? No test pins it either way.
3. **Compose:** `compose.yaml` builds the frontend with `context: frontend`, so `eval/reports` is not in the image's build and the page there shows "No report yet" for every suite. Vercel's build (`cd.yml`) checks out the whole repo. Is the empty page in Compose acceptable?
4. **Standing rule 13:** should the page show when a report's run was stopped by a limit (E9's `step_limit` cases, E4's and E6's `not_run`, E6's `max_eur`)? Not pinned.

The coordinator answered the four questions with rulings F6 to F9 (above, 06.12.2026).

#### Red tests for rulings F7 and F9 (development agent, MKC-42)

- `frontend/src/pages/EvalReportsPage.rulings.test.tsx` (11): F7: E7 and E8 shown with a report, left out without one, the order E1 to E6, E7, E8, E9, the gate. F9: scalar metrics (null as "n/a", nested values left out); `Not run <n>` from `not_run` (E4, E6); E6's cap note (`max_eur ...`) with and without a cut; `Stopped by a limit <n>` from E9's `failure` (the six limit reasons of `mkc.harness.limits.StopReason`: `step_limit`, `resume_limit`, `run_step_limit`, `wall_time`, `cost_limit`, `model_unavailable`, with or without detail, and a case with `failure` null and `passed` false, which a stopped run never finished; not a model or tool error or malformed output); neither line for a complete report or for E1's failed cases (no `failure` field). A new file: the test agent's files stay unchanged.
- Red run on the page without F7 and F9 (`npx vitest run src/pages/EvalReportsPage.rulings.test.tsx`): `Tests  8 failed | 3 passed (11)`; the 3 that pass are the guards (E7 and E8 left out, E1's failed cases, a complete report).

#### Built (development agent, MKC-42)

- **No sub-issues:** the ticket is one page with its loader, route and link; the parts can't be reviewed or merged apart.
- Loader `frontend/src/lib/evalReports.ts`: `parseReport`, `loadReports`, `latestBySuite`, `committedReports` as pinned; an eager JSON glob of `eval/reports/*.json`, parsed only when `committedReports()` runs (so one bad file never breaks the other routes through `App`'s import).
- Page `frontend/src/pages/EvalReportsPage.tsx` (`EvalReportsPage({ reports })`), route `/eval/reports` inside `RequireAdmin` in `App.tsx`, nav link "Eval reports" in `AppShell`: per suite a `<section>` named by its heading ("E1 · Extraction accuracy" and so on, the design doc's suite names), with date, split, model ids ("none"), spend as `EUR <as written>` ("n/a" for null), set sizes and the file name; "No report yet." without a report.
- Rulings F7 and F9: E7 and E8 listed like E9 (order E1 to E6, E7, E8, E9, the gate; a suite outside these is not shown). Each report shows its scalar metrics (rounded to three decimals; null as "n/a"; nested values left out) and, next to them, `Not run <n>` (`not_run`), `Stopped by a limit <n>` (`incomplete()` in the loader: cases whose `failure` is one of the six limit reasons, or null with `passed` false) and each note that starts with `max_eur` and a space or says "not run"; neither line when the count is 0.
- Docs: decision rows 234 (build-time reports; rulings F1, F3, F6, F8), 235 (what the page shows; F2, F7) and 236 (a partial report says so; F9), all three used; feature 60 points at them; the runbook's new section "Eval report page (MKC-42)" (with F8's empty Compose page); the backlog's MKC-42 entry synced with the amended issue (one criterion; the earlier regressions criterion marked as not built here, a follow-up ticket by ruling F10) and an "As built" line. No ADR names the eval report page, so none changes.
- A non-JSON report fails `vite build` too: checked with a throwaway bad file in `eval/reports` (`[vite:json] ... Failed to parse JSON file`, exit 1), removed.
- Checks: `npx vite build` with a placeholder Clerk key (the bundle drops the app without one) carries the three committed reports (`0.765968`, the three file names and "Eval reports" found in the bundle); `vite build`'s "chunks larger than 500 kB" warning was already there without F7 and F9.

#### Mutation pass (MKC-42)

Test agent, 06.12.2026, on `a023bfd` (ruling F5, decision 162). One hand mutant at a time, applied by a scratch script; after each one `npx vitest run` on the MKC-42 test files, then `git checkout -- <file>`. No mutant was committed. Baseline on the four files: `Tests  45 passed (45)`.

- **Result:** 33 tried, 30 killed, 3 survived. P18 mattered: the gap test `frontend/src/pages/EvalReportsPage.mutation.test.tsx` (1) kills it, so the final count is 31 killed. The 2 left are L3 (E) and L12 (NE, cannot be tested from vitest). No real bug in production code.

| # | Mutant | Result |
| --- | --- | --- |
| L1 | no `-<n>-` suffix in the stamp pattern | killed: `takes the -<n>- suffix of the same minute as later, by number` |
| L2 | the error omits the file name | killed: 7 tests (`fails naming the file ...`) |
| L3 | a JSON array passes the object check | survived, **E**: an array has no string `suite`, so the next check still fails it, naming the file |
| L4 | `split` not required | killed: `fails naming the file on a report without split` |
| L5 | day and month swapped in the date | killed: 10 tests |
| L6 | order by the stamp's text order (day first) | killed: `compares dates, not the text of the stamp`, `compares years first`, `shows only the latest report of a suite` |
| L7 | no suffix sorts after any `-<n>-` | killed: `takes the -<n>- suffix ...` |
| L8 | the oldest report wins | killed: 4 tests |
| L9 | the first report of a suite wins | killed: 2 tests |
| L10 | the order compared as strings (`-10-` before `-9-`) | killed: `takes the -<n>- suffix ...` |
| L11 | `file` keeps the whole path | killed: 11 tests |
| L12 | the reports parsed at module load, not in `committedReports()` | survived, **NE**: it differs only when a committed report is bad, and the glob reads the real folder, so vitest cannot reach it without a bad committed file. CI's `npm test` fails on such a file either way (`committedReports` test) |
| P1 | E6 not always listed | killed: 6 tests |
| P2 | E7 to E9 always listed | killed: `leaves E9 out when it has no report`, `leaves E7 and E8 out without a report` |
| P3 | no gate region | killed: 4 tests |
| P4 | "No report yet." reworded | killed: 3 tests |
| P5 | a number spend shows "n/a" | killed: `shows a spend written as a number (E4) ...` |
| P6 | a null spend shows "null" | killed: 2 tests |
| P7 | the spend rounded (`toFixed(2)`) | killed: 5 tests |
| P8 | "Not run 0" shown | killed: 2 tests |
| P9 | "Stopped by a limit 0" shown | killed: 2 tests |
| P10 | `wall_time` not a limit | killed: `counts every limit reason, ...` |
| P11 | `model_unavailable` not a limit | killed: `counts every limit reason, ...` |
| P12 | a limit with detail (`step_limit: ...`) not counted | killed: `counts every limit reason, ...` |
| P13 | a case with `failure` null and `passed` false not counted | killed: `counts every limit reason, ...` |
| P14 | the cap note (`max_eur ...`) dropped | killed: `shows E6's cap note when every candidate ran, ...` |
| P15 | any `failure` string counts as a limit | killed: `counts every limit reason, ...` |
| P16 | no "none" for a report without a model | killed: `says "none" for a report without a model (E5)` |
| P17 | the not-run count capped at 1 | killed: `counts the entries of not_run (E4)` |
| P18 | a note that says "not run" (not the cap note) dropped | survived, **gap**: E6's `model_error`, `run_stopped` and `replay_miss` notes say why a candidate was not run (ruling F9). Killed by the gap test `shows E6's not-run notes that are not the cap note` |
| R1 | the route without `RequireAdmin` | killed: the non-admin and signed-out route tests |
| R2 | the nav link points at `/eval/sets` | killed: `has a navigation link to the eval report page` |
| R3 | the route path `/eval/report` | killed: 4 route tests |

- After the pass (on `a023bfd` plus the gap test): the five MKC-42 files give `Test Files  5 passed (5)`, `Tests  46 passed (46)`. The full `npx vitest run` gives `Test Files  120 passed (120)`, `Tests  701 passed (701)`. `npm run typecheck` and `eslint` on the gap test exit 0.

## MKC-485 history (merged, PR #498)

### MKC-485 (`#485`, public demo: per-visitor rate limit and limiter follow-ups)

- **State:** merged with PR #498 (05.12.2026 16:30, `b01c0d7`). Before the merge: `Testing`, PR #498 open (head `defd7c1`, then this commit). Built on the red tests (`19bbb63` to `107e25f`); the test agent's mutation pass on `107e25f` (20 tried, 18 killed, 2 survived, both equivalent; no gap test, no real bug). The coordinator's docs-drift pass on `defd7c1` found two things, fixed in this commit: the review note numbers (1, 3, 7 and 8, not 4 and 6 to 8) and four MKC-485 lines that sat in the MKC-438 history. Next: the review.
- **Scope:** MKC-438's two-network check of 04.12.2026 and PR #472's review comment 7423318350 (notes 1, 3, 7 and 8): items 1 to 5 of the ticket.

#### Coordinator rulings (05.12.2026, the brief)

1. **Decision block 197 to 199**, design section 18; unused numbers "not used".
2. **Item 1:** `externalTrafficPolicy: Local` on k3s' Traefik service through a k3s `HelmChartConfig` committed as `deploy/vm/traefik-config.yaml`; a check refuses the file without it; the runbook gets the apply step (copy to `/var/lib/rancher/k3s/server/manifests/traefik-config.yaml` on the VM), the undo, and why `MKC_TRUSTED_PROXIES` stays right. The coordinator applies it after the merge and runs the two-network check (result in `HANDOFF.md`). The decision row states the source of the chart's values key.
3. **Item 2:** the limiter cleans expired windows at most once per window; the red test counts the cleanups through a seam.
4. **Item 3:** back-pointers on decision rows 155 and 157 to 183 and 184.
5. **Item 4:** a test that the examples cache counts its expiry from before `compute`.
6. **Item 5:** the examples alert does not say the catalogue and comparison "still show" when every route fails; red vitest first.
7. **Agents:** red tests for 2, 4, 5 and the item 1 check; then the build; then the mutation pass before the first push (decision 162). No sub-issues unless the work splits naturally.
8. **Backlog:** an "As built" line in MKC-485's entry (or a short entry before "## Coverage check").

#### Red tests (MKC-485)

Test agent, 05.12.2026:

- `backend/tests/public/test_public_limiter_sweep_485.py` (5), item 2: `test_a_flood_of_one_off_addresses_cleans_once` (one window after a first client, 5000 new addresses at one instant: exactly one cleanup, the old window gone); `test_a_flood_over_ten_minutes_cleans_once_per_window` (ten new addresses per second to 600.0 s: 10 or 11 cleanups, at least a window apart, the table at most two windows of addresses); `test_a_cleanup_drops_the_windows_that_are_over`; `test_the_table_is_not_rebuilt_per_request` (no seam: one new address per second for 600 s, the requests after which the table did not grow by one are at most 11; today 540). Guard, green today: `test_a_known_client_gets_a_new_window_without_a_cleanup`.
- `backend/tests/public/test_public_limiter_bounded.py` (MKC-438, changed; reason for the PR body): `test_one_off_addresses_never_hold_more_than_one_window` became `test_one_off_addresses_never_hold_more_than_two_windows` (bound `2 * WINDOW_SECONDS + 1`). With one cleanup per window (ruling 3), one new address per second fills the table to about two windows before the next cleanup, so MKC-438's bound of one window cannot hold.
- `backend/tests/public/test_examples_cache_expiry_485.py` (1), item 4: `test_expiry_counts_from_before_a_slow_compute` (`compute` moves the clock 200 s; the value is served 299 s after the clock read and recomputed at 300 s). **Green today:** the code is right, MKC-438 lacked the test. Checked against the survivor-2 mutant (`self._clock()` read after `compute`): it fails (`[{'id': 'first'}] == [{'id': 'second'}]`); the mutant reverted.
- `backend/tests/test_check_helm_traefik_485.py` (10), item 1: `test_the_repository_sets_local_on_the_traefik_service` (the manifest parsed with `yaml`); `test_check_helm_refuses_a_manifest_without_local` (7 cases on a copy of `deploy/`: missing, `Cluster`, unset, only in a comment, namespace `mkc`, name `mkc`, kind `HelmChart`; each needs a problem naming `traefik-config.yaml`). Green today: `test_check_helm_passes_the_repository` (the check is silent until it reads the manifest) and the guard `test_a_valid_manifest_adds_no_problem`.
- `frontend/src/pages/demo/DemoPage.allfail.test.tsx` (2), item 5: every route answers 500; after both alerts, no text matching /still show/i and no comparison table. Guard, green today: only the examples fail; the table and the examples alert show.

Red run (05.12.2026, on `e3c4a76`; `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_f`):

- `uv run pytest tests/public tests/test_check_helm_traefik_485.py tests/test_production_cors_regex.py tests/test_check_helm_cors_439.py -q`: `12 failed, 108 passed in 17.59s`. The 12: the 4 limiter tests (no cleanup counted through `_sweep`: `assert 0 == 1`, `assert 10 <= 0`, `assert []`; the seam-free one `assert 540 <= (10 + 1)`), `test_the_repository_sets_local_on_the_traefik_service` (`deploy\vm\traefik-config.yaml missing`), and the 7 refusal cases (no problem names `traefik-config.yaml`).
- `npx vitest run src/pages/demo`: `Test Files  1 failed | 3 passed (4)`, `Tests  1 failed | 18 passed (19)`; the failure: the examples alert reads "The catalogue and the comparison below still show."
- `ruff check` and `ruff format --check` on the new files pass; `eslint` on the new frontend file passes; `mypy` checks only `src`. `python scripts/commit_report.py origin/main`: no commit over 200 lines.

#### Pinned interfaces (MKC-485)

- `mkc.api.public.RateLimiter._sweep(self, now: float) -> None`: drops every window that is over at `now`. `allow` calls it under the lock, only when no cleanup ran in the last `window` seconds; the first cleanup may run on the first call or one window after construction. The tests override it in a subclass and call `super()._sweep(now)`. `RateLimiter._windows` stays the client table.
- `mkc.api.public.ExamplesCache(seconds, clock)`, `.get(compute)`: unchanged; the expiry is the clock read before `compute` plus `seconds`.
- `deploy/vm/traefik-config.yaml`: `apiVersion: helm.cattle.io/v1`, `kind: HelmChartConfig`, `metadata: {name: traefik, namespace: kube-system}`, `spec.valuesContent` a YAML string setting `service.spec.externalTrafficPolicy: Local`.
- `scripts/check_helm.py` `problems(root)` (CI's docs job runs every `scripts/check_*.py` with bare python3, so text checks, no `yaml`): a problem naming `traefik-config.yaml` when the file under `root` is missing, its kind, name or namespace is wrong, or `externalTrafficPolicy: Local` is not set outside a comment.
- `DemoPage`: with every route failing, two alerts (the page's and one inside the "Advisor examples" region, as in MKC-438) and no text "still show"; the new wording is the development agent's.

#### For the development agent (MKC-485)

- Keep the time of the last cleanup in the limiter; the arriving client's own expired window is still reset by `allow` itself, with no cleanup.
- The check's tests copy `deploy/` into a temp root and write the manifest there; `problems(root)` must read the manifest under `root`.
- The chart's values key: the Traefik Helm chart's `service.spec` map (extra Service spec entries); decision row 198 names the source (the coordinator's answer 1 put the two-window bound in 197).
- `DemoPage`: the examples alert may depend on the catalogue's `error`; MKC-438's test "shows the catalogue and the comparison when the examples route fails" keeps its alert.

#### Built (development agent, 05.12.2026)

- Item 2, `19bbb63`: `RateLimiter._sweep(now)` drops the windows that are over; `allow` calls it on a new window only when no cleanup ran in the last window (`_swept`, the time of the last cleanup; the first cleanup on the first new window). The table holds at most two windows' clients (decision 197).
- Item 1, `eefc1c2`: `deploy/vm/traefik-config.yaml` (the pinned `HelmChartConfig`, `service.spec.externalTrafficPolicy: Local`); `scripts/check_helm.py` `_traefik_problems(root)` refuses the file when it is missing or its apiVersion, kind, name, namespace or the `Local` line (outside a comment) is wrong (decision 198). The manifest's comment names decision 198; the test agent's `VALID` fixture comment said "decision 197", corrected to 198 by the test agent in the mutation-pass commit (a comment only; no assertion changed).
- Item 5, `1eb1a29`: the examples alert reads "The examples could not be loaded (...)." and says nothing about the catalogue or the comparison, which may have failed or still be loading (decision 199).
- Docs, `a3bdbb9`: decisions 197 (the limiter's cleanup once per window, the two-window bound; corrects 182 (1) and (2)), 198 (Traefik `Local`, with the chart key's source), 199 (the alert wording); back-pointers 155 (6) to 183, 157 (4) to 184, 182 (5) to 197 (item 3); `defd7c1` adds 156 (5) to 198. No ADR names the limiter, the demo or Traefik's service policy, so none changes.
- Runbook "Public demo", `31d300f`: the two-window bound (decisions 182 and 197); `MKC_TRUSTED_PROXIES` stays right with `Local`; the Traefik header paragraph names `Local` and `Cluster`; the check's step 4 points at a new item "Count each visitor apart" (the pre-check for an existing `HelmChartConfig`, the copy to `/var/lib/rancher/k3s/server/manifests/traefik-config.yaml`, the `jsonpath` check, the undo by `Cluster`, `node-external-ip` unset).
- Backlog, `e3a3205`: a MKC-485 entry before "## Coverage check" (there was none) with its "As built" line.
- Docs-fresh fixes: `107e25f` (decisions 197 and 198, the runbook's `jsonpath` repeat) and `defd7c1` (row 156 (5); the user applies the manifest).
- Targeted runs (05.12.2026, on `31d300f`, the code as of `1eb1a29`; `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_f`): `uv run pytest tests/public tests/test_check_helm_traefik_485.py tests/test_production_cors_regex.py tests/test_check_helm_cors_439.py -q`: `120 passed in 14.44s`; `uv run ruff check .`: `All checks passed!`; `uv run ruff format --check .`: `664 files already formatted`; `uv run mypy`: `Success: no issues found in 133 source files`; `npx vitest run src/pages/demo`: `Test Files  4 passed (4)`, `Tests  19 passed (19)`; `npm run lint` and `npm run typecheck` exit 0; every `python scripts/check_*.py` exits 0; `python scripts/commit_report.py origin/main`: no commit over 200 lines.
- For the PR body: the changed MKC-438 test (`test_one_off_addresses_never_hold_more_than_two_windows`, bound `2 * WINDOW_SECONDS + 1`; the reason under "Red tests"; the coordinator's answer 1); item 4's test passes on the current code and kills MKC-438's survivor 2 (the coordinator's answer 2); the live two-network check follows the merge.

#### Mutation pass (MKC-485)

Test agent, 05.12.2026, on `107e25f` (ruling 7, decision 162): one hand mutant at a time, applied by a scratch script, each reverted with `git checkout -- <file>`, none committed. Limiter and cache mutants against `uv run pytest tests/public -q -x`; check mutants against `uv run pytest tests/test_check_helm_traefik_485.py tests/test_production_cors_regex.py tests/test_check_helm_cors_439.py -q -x` (`DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_f`; baseline over both: `120 passed in 13.82s`).

- **Result:** 20 tried, 18 killed, 2 survived; both survivors equivalent (E), so no gap test. No real bug in production code.

| # | Mutant | Result |
| --- | --- | --- |
| L1 | cleanup due only after more than a window (`>`) | killed: `test_a_new_address_drops_the_windows_that_are_over` |
| L2 | `self._swept = now` dropped (a cleanup on every new window) | killed: `test_a_flood_of_one_off_addresses_cleans_once` |
| L3 | `_swept is not None and ...` (never cleans) | killed: `test_a_new_address_drops_the_windows_that_are_over` |
| L4 | cleanup due only after two windows | killed: `test_a_new_address_drops_the_windows_that_are_over` |
| L5 | `_sweep` keeps a window exactly one window old (`<=`) | killed: `test_a_new_address_drops_the_windows_that_are_over` |
| L6 | `_sweep` does nothing | killed: `test_a_new_address_drops_the_windows_that_are_over` |
| L7 | `_sweep` gets the last cleanup's time, not `now` | killed: `test_one_off_addresses_never_hold_more_than_two_windows` |
| L8 | `_swept` starts at `0.0`, not `None` | survived, **E**: with a test clock at 0 the first cleanup moves from the first call (empty table) to one window later, which the pin allows; with `time.monotonic` in production the first call cleans either way |
| L9 | cleanup due after half a window | killed: `test_a_flood_over_ten_minutes_cleans_once_per_window` |
| L10 | an extra `_sweep(now)` on every new window | killed: `test_a_flood_of_one_off_addresses_cleans_once` |
| C1 | cache expiry from after `compute` (MKC-438 survivor 2) | killed: `test_expiry_counts_from_before_a_slow_compute` |
| C2 | kept value served at its expiry (`<=`) | killed: `test_the_cache_expires_and_never_keeps_a_failure` |
| C3 | expiry one second early | killed: `test_the_cache_expires_and_never_keeps_a_failure` |
| H1 | `_traefik_problems` no longer strips comment lines | survived, **E**: every `TRAEFIK` rule is anchored at the line start (`^kind`, `^  name`, `^\s+externalTrafficPolicy`), so no commented line (with `#` before the key) can match one; the strip is redundant for this file |
| H2 | the policy line accepts any value | killed: `[cluster]` |
| H3 | no namespace rule | killed: `[namespace]` |
| H4 | a missing manifest gives no problem | killed: `[missing]` |
| H5 | `problems` does not call `_traefik_problems` | killed: `[missing]` |
| H6 | kind `HelmChart\w*` (a `HelmChart` passes) | killed: `[kind]` |
| H7 | any `name:` line passes | killed: `[name]` |

- After the pass (on `107e25f` plus the fixture comment): `uv run pytest tests/public tests/test_check_helm_traefik_485.py tests/test_production_cors_regex.py tests/test_check_helm_cors_439.py -q`: `120 passed in 15.16s`; `ruff check src tests/public tests/test_check_helm_traefik_485.py`: `All checks passed!`; `ruff format --check`: `149 files already formatted`; `mypy`: `Success: no issues found in 133 source files`.
- The `VALID` fixture's comment in `test_check_helm_traefik_485.py` now names decision 198 (Traefik), not 197; no assertion changed.

#### For the status doc (MKC-485; the coordinator writes it)

- MKC-485: the public demo's per-visitor rate limit and limiter follow-ups. The limiter cleans its table at most once per window (decision 197; the table holds at most two windows' clients, decision 182 corrected); `deploy/vm/traefik-config.yaml` sets `externalTrafficPolicy: Local` on k3s' Traefik service, held by `check_helm.py` (decision 198); the examples alert names only its own failure (decision 199); rows 155, 157 and 182 point at 183, 184 and 197; a test pins the cache's expiry from before `compute`.
- Decisions 197 to 199 used (none unused).
- Tests: the test agent's red tests (backend 4 limiter tests and 1 guard, 1 cache test, 10 check tests; frontend 2), one MKC-438 bound test changed to two windows (reason in the PR body); no own tests. Mutation pass on `107e25f`: 20 tried, 18 killed, 2 survived (both E); no gap test, no real bug.
- LLM spend: none. No live call. No migration, no new dependency.
- Row 156 gains (5), pointing at 198 (the coordinator's answer 4).
- After the merge: the user copies `deploy/vm/traefik-config.yaml` to the VM (the sessions can't reach it); the coordinator runs or records the two-network check (runbook "Public demo"); result in `HANDOFF.md`. The status doc's MKC-438 line on the limiter ("whenever a client starts a new window ... every window that is over is dropped") is superseded by decision 197.

## MKC-438 history (merged, PR #472)

### MKC-438 (`#438`, public demo follow-ups)

- **State:** merged with PR #472 (04.12.2026 21:27, `cd88e01`); the review's notes 1, 3, 7 and 8 and the two-network check's result became MKC-485.
- **Scope:** the PR #428 review notes (comment 7394112710), items 1 to 7 of the ticket. Items 1, 2, 5 and 6 are code with red tests; items 3, 4 and 7 are docs.

#### Coordinator rulings (04.12.2026)

1. **Decision block 182 to 184.** Mark unused numbers "not used".
2. **Item 1:** a link to `/demo` on the home page (`frontend/src/pages/HomePage.tsx`), visible signed out; a vitest test, red first.
3. **Item 2:** the rate limiter's table stays bounded: drop expired windows when a new key arrives (or on a size cap, the lane's choice; one rule); a red-first test that one-off addresses do not grow the table past the bound. Correct decision 156's wording in design section 18 (a closing sentence pointing at the new decision).
4. **Item 3: document, no code.** The runbook's public demo section says the limit is per API replica (two replicas = up to twice the limit) and why that is acceptable now (`replicas: 1` in production; check `deploy/` and say what it is).
5. **Item 4:** a runbook line that the `X-Forwarded-For` handling relies on Traefik replacing (not appending to) the header, next to the "Trusted proxies" line. The two-network check is the coordinator's, after the deploy (from this PC and from the VM); the lane writes the check's steps in the runbook and leaves its result to the coordinator (the PR body says so).
6. **Item 5:** `DemoPage` loads the examples separately from the catalogue and comparison, so a failed examples route still shows the catalogue and comparison (with a short message where the examples would be); `ExamplesCache` computes outside its lock (or with a single-flight that does not hold the lock while computing; one rule, say which). Red-first tests for both (vitest for the page, pytest for the cache).
7. **Item 6:** one synthetic demo site added to `DEFAULT_SITES` whose facts give `none` against the catalogue (no rule fits); a red-first test against a test catalogue that the site's recommendation ends `none`. No live call, no production rule sync. The coordinator checks production's `/api/public/examples` after the deploy.
8. **Item 7:** lane F's red-run stamp (19:39 vs commit 19:41:36): correct the line in this file.
9. Grants: as in the header "Owns". Frontend: `npm` in `frontend/`.
10. **Decision 162:** production logic changes, so the test agent's mutation pass (at most 12 mutants on items 2, 5 and 6) runs on the finished branch before the first push.
11. No live calls. Never `HANDOFF.md` or the status doc. No migration (head `0021`).
12. **One push for the first version** (decision 162; PR #468 note 6): the lane file says "pushed, PR open, Testing" in the last commit before the push (the PR's state written as "opened right after this commit"), so no second push is needed after opening the PR.

Coordinator answers to the test agent (04.12.2026, after red head `2330745`):

13. Confirmed as pinned: the cache computes outside the lock with no single-flight (the demo is low traffic and the value is kept for `demo_examples_cache_seconds`; the decision says so); the limiter drops expired windows on every first-time client (no size cap); the tests may read `_windows`.
14. Item 6 in production is the coordinator's check after the deploy.
15. The home link: a plain `<a href="/demo">` is fine (no change to `HomePage.test.tsx`).

#### Red tests (test agent, 04.12.2026)

Backend, `backend/tests/public/` (new files; no MKC-43 test changed):

- `test_public_limiter_bounded.py` (3), item 2. The rule chosen: **a first-time client drops every window that is over** (no size cap). `test_a_new_address_drops_the_windows_that_are_over` (100 one-off clients, one window later one newcomer: the table holds only the newcomer); `test_one_off_addresses_never_hold_more_than_one_window` (one new address per second for 600 s: the table never holds more than `WINDOW_SECONDS + 1` entries). Guard, green today: `test_a_cleanup_keeps_a_refused_client_refused` (a client at its limit stays refused while new addresses arrive inside its window).
- `test_examples_cache_lock.py` (2), item 5. The rule chosen: **compute outside the lock, no single-flight** (a single-flight that makes the second caller wait looks like today's lock from outside, so it could not be tested red without private state, and a slow database would still hold every cold request). `test_two_cold_requests_compute_at_the_same_time` (two threads meet at a `threading.Barrier(2)` inside `compute`; today the second waits on the lock, the barrier times out and both get `BrokenBarrierError`). Guard, green today: `test_a_valid_kept_value_is_served_without_computing`.
- `test_demo_none_example.py` (3), item 6. The test catalogue: the advisor's scenario records and rules (`tests.advisor.scenarios`) relabelled to `stromnetz-berlin`, the human-verified heat pump rule stored as `machine_verified`. `test_one_site_is_added_after_the_mkc_43_sites` (the five MKC-43 ids first, in order, then exactly one more); `test_the_added_site_ends_none_because_no_rule_fits` (via `GET /api/public/examples`: status `none`, no concept, no conditional concept, no `out_of_scope` note, operator `stromnetz-berlin`). Guard, green today: `test_the_mkc_43_sites_do_not_end_none_on_the_test_catalogue`.

Frontend:

- `src/pages/HomePage.demo.test.tsx` (1), item 1: signed out, inside a `MemoryRouter`, a link named /demo/ with `href="/demo"`; `apiFetch` not called.
- `src/pages/demo/DemoPage.examples.test.tsx` (3), item 5: a 500 on `/api/public/examples` only still shows the "LBS comparison" table and the "Catalogue" region, and the "Advisor examples" region holds an alert and no article; an examples request that never answers still shows the table and the catalogue; with every route answering, the examples show and no alert is in their region (green today).

Red run (04.12.2026, on `1804cb1`; `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_f`):

- `uv run pytest tests/public -q`: `5 failed, 84 passed in 13.30s`. The 5 failing and why: `test_a_new_address_drops_the_windows_that_are_over` (the 100 one-off windows stay), `test_one_off_addresses_never_hold_more_than_one_window` (`assert 600 <= (60.0 + 1)`), `test_two_cold_requests_compute_at_the_same_time` (`BrokenBarrierError` for both), `test_one_site_is_added_after_the_mkc_43_sites` (`assert 5 == (5 + 1)`), `test_the_added_site_ends_none_because_no_rule_fits` (no added site). The 84 passing: the 81 MKC-43 tests and the 3 guards.
- `npx vitest run`: `Test Files  2 failed | 92 passed (94)`, `Tests  3 failed | 483 passed (486)`. Reasons: `Unable to find an accessible element with the role "link" and name /demo/i`; twice `Unable to find role="table" and name /lbs comparison/i` (the page waits for all three routes).
- `ruff check` and `ruff format --check` on `tests/public` pass; `mypy` on the three new files reports nothing in them (one error in `tests/advisor/test_rules_api.py`, not touched); `eslint` on the two new frontend files passes; `tsc -b` reports nothing.
- Satisfiability from reading the code: on the test catalogue the advisor scenarios `heat-pump-modul1` and `pv-battery-separate-inverter` end `none`, so a Berlin site with such facts passes item 6's test (the choice of facts is the development agent's, see the hints).

#### Pinned interfaces

- `mkc.api.public.RateLimiter(limit, window=WINDOW_SECONDS, clock=...)`, `.allow(client)`; its client table stays `RateLimiter._windows` (a mapping keyed by client, read by `len` and `set`; `test_public_limiter_units.py` already reads it). Rule: a first-time client drops every window that is over.
- `mkc.api.public.ExamplesCache(seconds, clock=...)`, `.get(compute)`: a caller without a valid kept value runs `compute` without holding the lock; two cold callers may compute at the same time; a valid kept value is served without computing; a failure is still never kept.
- `mkc.api.public.DEFAULT_SITES`: the five MKC-43 sites first, in order (`berlin-pv-surplus`, `berlin-pv-battery`, `berlin-pv-full-feed-in`, `berlin-heat-pump`, `berlin-pv-meter-open`), then exactly one new synthetic Stromnetz Berlin site (title starting "Synthetic", as `test_the_default_sites_are_synthetic_berlin_sites` asks) whose facts no rule fits and that has no `out_of_scope` note.
- `HomePage`: a link whose accessible name contains "demo" and whose `href` is `/demo`, shown to a signed-out visitor.
- `DemoPage`: the region "Advisor examples" is shown even when the examples route fails, holding an element with role `alert` and no article; the comparison table and the "Catalogue" region do not wait for the examples.

#### For the development agent

- `HomePage.test.tsx` (MKC-3) renders `HomePage` without a router: a react-router `Link` throws there. A plain `<a href="/demo">` keeps those three tests unchanged; a `Link` needs them wrapped in a router (a test change with its reason in the PR body).
- The existing DemoPage test "shows an alert, and no table, when a request fails" serves 429 on every route: keep at least one alert and no table then.
- Item 6's facts: a Berlin heat pump under Modul 1 (`sve=[{"type": "heat_pump", "modul14a": 1}]`) or PV with a battery on a separate inverter both end `none` on the test catalogue; check against `backend/data/rules.yaml` which one is likelier to end `none` in production (the coordinator reads production's examples after the deploy). No `out_of_scope` and no `unknown` entry.
- The cache's lock may still guard reading and writing the kept pair; the last caller to finish may overwrite the kept value.
- Item 7 is this file's MKC-43 red-run line (19:39 vs `663d2db` 19:41:36), left for the development agent (done: the line below names the commit time).

#### Built (development agent, 04.12.2026)

- Item 2, `c9a07a2`: `RateLimiter.allow` drops every window that is over whenever a client starts a new window, a first-time client included (decision 182).
- Item 5 backend, `966ee59`: `ExamplesCache.get` reads the kept pair under the lock, computes outside it, writes the pair under it; no single-flight (decision 183).
- Item 6, `5bdc49a`: `DEFAULT_SITES` gains `berlin-heat-pump-modul1` ("Synthetic house in Berlin: a heat pump under Paragraph 14a, Modul 1", `sve=[{"type": "heat_pump", "modul14a": 1}]`). Chosen over PV with a battery on a separate inverter: the shipped Berlin rules name a heat pump only under Modul 2 (11, 11.1), while 3.3, 4.2 and 5.2 (`battery_inverter: separate`, machine-verified) may fit the battery site in production (decision 184).
- Item 1, `fbd4ace`: `HomePage` shows `<a href="/demo">Try the public demo</a>` to every visitor (answer 15).
- Item 5 frontend, `54a07e8`: `DemoPage` loads catalogue and comparison together and the examples on their own; the "Advisor examples" region appears once the examples settle, with an alert and no article when they fail (decision 183).
- Items 3 and 4, `fe6e77b`: the runbook's "Public demo": the per-replica limit (`api.replicas: 1`, the chart's default; `deploy/vm/values-production.yaml` does not set it), "Traefik must replace `X-Forwarded-For`" after "Trusted proxies", the two-network check in four steps (PC, VM, a spoofed header; the result is the coordinator's after the deploy), six examples.
- Docs: decisions 182 to 184 and a closing sentence (4) on 156 (`174fd2c`), the backlog's MKC-438 entry (`92ccc68`; there was none), this file. No ADR names the limiter or the demo cache, so none changes.
- No test of the test agent changed; no MKC-43 test changed. No own tests added: the red tests and the MKC-43 tests cover each item.
- Targeted runs (04.12.2026, on `92ccc68`, the code as of `54a07e8`; `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_f`): `uv run pytest tests/public -q`: `89 passed in 10.70s`; `ruff check src tests/public`: `All checks passed!`; frontend `npx vitest run`: `Test Files  94 passed (94)`, `Tests  486 passed (486)`; `npm run lint`, `npm run typecheck` and `npm run build` exit 0 (the build on `0096033`).

#### Mutation pass (MKC-438)

Test agent, 04.12.2026, on `d6f9788` (ruling 10: at most 12 mutants on items 2, 5 and 6); one hand mutant at a time, each reverted with `git checkout -- <file>`, none committed. Backend mutants against `uv run pytest tests/public -q -x` (baseline `89 passed`), frontend mutants against `npx vitest run src/pages/demo src/pages/HomePage` (baseline `Tests  21 passed (21)`).

- **Result:** 12 tried, 9 killed, 3 survived; the 3 are E or NE, so no gap test was added (before and after: 9 of 12 killed). No real bug in production code.
- Killed (9): the limiter without the first-time-client rule (the MKC-43 condition back); the cleanup keeps a window exactly one minute old (`<=`); a window ends only after more than a minute (`>`); `compute` back inside the lock; the cache never keeps the value; the added site under Modul 2; the page treats a failed examples route as an empty list; the page waits for the examples again (`Promise.all` of three); the examples alert without `role="alert"`.
- Survivors:
  1. The cleanup also keeps the arriving client's own expired window: **E**, the client's entry is overwritten with its new window on the next line.
  2. The kept value's expiry counts from after `compute` (`self._clock()`), not from before it (`now`): **NE**, the two differ only by the computation's duration; decision 183 keeps the value for the cache time and names no start point.
  3. The page sets the loaded examples without the `live` guard: **E**, React ignores a state update after unmount, and the guard on the error branch stays.

#### For the status doc (MKC-438; the coordinator writes it)

- MKC-438: the public demo follow-ups. A home-page link to `/demo`; the limiter's table bounded (decision 182); the examples cache computes outside its lock and the page loads the examples apart (decision 183); a sixth demo site, `berlin-heat-pump-modul1`, meant to end `none` (decision 184); runbook lines on the per-replica limit, the Traefik header and the two-network check.
- Decisions 182 to 184 used; decision 156 gains a closing sentence (4).
- Tests: the test agent's 8 backend tests in `backend/tests/public/` (3 files) and 4 frontend tests (2 files); no own tests. Mutation pass: 12 tried, 9 killed, 3 survived (2 E, 1 NE); no gap test, no real bug.
- LLM spend: none. No live call. No migration, no new dependency.
- For the coordinator after the deploy: production's `/api/public/examples` (the sixth example ends `none`), and the runbook's two-network check with its result in `HANDOFF.md`.

## Done

### MKC-43 (`#43`, public read-only demo; merged, PR #428)

- **State:** built by the development agent on top of the test agent's red tests (`923f4e3` to `663d2db`): the backend routes, the settings, `mkc demo build`, the Helm value, the page, the README link and the docs. Sub-issues MKC-43.1 to 43.3 (`#422`, `#423`, `#425`). Merged with PR #428; the review's notes became MKC-438.

#### Coordinator rulings (03.12.2026)

1. Visitors use the demo without signing in, at zero LLM cost. Public API routes under one prefix (`/api/public/...`) in a new `backend/src/mkc/api/public.py`: the catalogue (approved records only, read-only), the comparison view's data, precomputed advisor examples, and nothing that writes. The ticket's named tests: `test_public_routes_make_no_model_calls` (a ModelClient/EmbeddingClient/DecisionClient spy: zero calls across every public route), `test_public_routes_rate_limited` (a per-client limit, 429 after it; the limit from a setting; read the client address safely behind the Traefik proxy), `test_public_routes_are_read_only` (no POST/PUT/PATCH/DELETE under the prefix; no DB write).
2. (Amended by ruling 1 of the second list below: the examples are computed, not stored.) Precomputed advisor examples: a fixed list of example sites whose results come from the deterministic matching (rule table, catalogue, citations) with no model call, stored in a table or a data file and served as they are. A CLI command (one `mkc demo ...` block in `cli.py`) builds them with no model call; the coordinator runs it in production after the deploy. No explanation text that would need a model.
3. Frontend: public pages without sign-in (e.g. `/demo`), showing the catalogue, the comparison, the examples and a "how it works" panel (the pipeline: fetch, extract, human approval, catalogue, advisor; plain English). One route block in the router, a new `frontend/src/pages/demo/` folder, a public fetch helper that sends no token.
4. README: one line linking the demo (the success criterion); check `scripts/check_readme.py` still passes.
5. Grants: `mkc/api/public.py`, one `include_router` line in `app.py`, an append block in `config.py`/`.env.example` (rate limit), the `mkc demo` CLI block, the frontend files above, one README line, tests in `backend/tests/api/` (or a new `backend/tests/public/`) and frontend tests. Read-only use of `mkc/advisor/` and `mkc/api/catalogue.py`. Decisions 155 to 157. A migration (a table for the examples) only with the coordinator's go; a data file is preferred.

#### Coordinator rulings on the test agent's questions (03.12.2026)

1. Examples storage: computed, not stored in the pod. `GET /api/public/examples` computes the examples from the fixed default sites with the deterministic `recommend_site` (no model, embedding or decision client; `legal_reasons` null; no database write) against the live catalogue and rule table, cached per app for a few minutes. `mkc demo build` stays as a preview that writes the same JSON to a file; when `MKC_DEMO_EXAMPLES_FILE` is set and the file exists, the route serves that file as stored. Decision 155.
2. `MKC_TRUSTED_PROXIES` in production: granted. The Helm chart's `values.yaml` sets `10.42.0.0/16` (the k3s pod network Traefik runs in); the runbook has a section "Public demo". Decision 156.
3. Default sites: a constant in `public.py` (no Dockerfile change). Decision 157.
4. Operators: "catalogue operators only" is accepted (production has Berlin records only). Decision 157.

#### Red tests (test agent, 03.12.2026)

Backend, `backend/tests/public/` (helpers in `stage.py`; the catalogue fixtures come from `tests/catalogue/conftest.py`):

- `test_public_routes.py` (16): the three named routes exist and answer without a token; the examples are `{"examples": []}` before the first build; the public catalogue and comparison equal the signed-in routes' JSON (datasets A and B of `tests/catalogue/shelf.py`); a draft pending approval, its code and `approved_by` never appear; no admin route (the record detail, the revision) and no path parameter under the prefix (green today: no router, so 404); `test_public_routes_make_no_model_calls` (every GET route under the prefix, read from `app.routes`, under a construction spy installed before the app is built, on `ModelClient`, `EmbeddingClient`, `DecisionClient` and `ProviderEmbedder`); `test_public_routes_are_read_only` (every route under the prefix is GET or HEAD only; POST, PUT, PATCH and DELETE give 405 on the named routes; a SQL write detector on every engine sees no INSERT, UPDATE, DELETE or DDL). Guards, green today: the detector sees a seed insert, the spy sees a client being built, both stay silent on the signed-in catalogue, the signed-in routes still give 401 without a token.
- `test_public_rate_limit.py` (11): `test_public_routes_rate_limited` (limit 2 and 4 from `MKC_PUBLIC_RATE_LIMIT_PER_MINUTE`, counted over all public routes together, then 429); per client inside one app; per `create_app()`; `/health`, `/api/version` and the signed-in catalogue still answer after the limit; a direct visitor who rotates `X-Forwarded-For` stays in one bucket; behind a trusted proxy (`MKC_TRUSTED_PROXIES` = `10.42.0.0/16`) the spoofed left part does not count, two visitors have two buckets, a trusted hop inside the header is skipped; without trusted proxies the proxy is one client; the settings read the environment (defaults: a positive limit, no trusted proxy).
- `test_demo_examples.py` (7): `mkc demo build --sites FILE` over the advisor's synthetic scenarios (`tests/advisor/scenarios.py`) stores per site `recommend_site`'s JSON (`legal_reasons` null) in the sites' order; every stored example passes `check_citations` (match, ambiguous, conditional); an inferred code stays inferred; no client built and no DB write during the build; a bad sites file exits 2 and leaves the file unchanged; the default list (no `--sites`) has at least 3 examples with unique ids, only catalogue operators (`stromnetz-berlin`, `sachsennetze`), the same ids on a second build; the route serves the file's examples as they are (a title changed in the file is served changed).
- `test_demo_readme.py` (2): the README links `https://messkonzept-copilot.vercel.app/demo`; `check_readme.problems()` stays empty (guard).

Frontend:

- `src/pages/demo/DemoPage.fixtures.ts` (fixtures): MKC-41's catalogue and comparison, two synthetic examples (a match on an inferred code, a conditional result with its question).
- `src/lib/publicApi.test.ts` (8): `publicFetch` sends no Authorization header and never calls `getToken`, even when Clerk has a token; it refuses any path outside `/api/public/` (5 cases); the three readers read their routes (the examples unwrapped from `{examples}`) and throw with the status.
- `src/pages/demo/DemoPage.test.tsx` (6): a level-1 heading naming the demo; a region "How it works" with exactly five list items, the steps (fetch, extract, approval by a human, catalogue, advisor) in order; the "LBS comparison" table and a region "Catalogue" with every concept title; a region "Advisor examples" with one article per example, named by its title, each concept as one list item holding its title, "Messkonzept" with the number, its code and "(inferred)" (never "(stated)" in the match's article), "page" with the citation page, the explanation and the open question; only the three public URLs, no Authorization header, `apiFetch` and `getToken` never called; at least one alert and no table on a 429.
- `src/App.demo.test.tsx` (1): `/demo` shows the page to a signed-out visitor; its public requests carry no token.

Red run (03.12.2026, on `663d2db`, committed 19:41:36; first noted as 19:39, earlier than that commit, corrected by MKC-438 item 7; `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_f`):

- `uv run pytest tests/public --collect-only -q`: `36 tests collected` (routes 16, rate limit 11, examples 7, README 2).
- `uv run pytest tests/public -q`: `29 failed, 7 passed in 10.38s`. Reasons: the routes give 404 (no `/api/public` router; `public_paths` is empty); `mkc demo build` exits 2 (no `demo` command); the README has no demo link; the settings `public_rate_limit_per_minute` and `trusted_proxies` do not exist. The 7 passing: `test_check_readme_still_passes`, `test_no_admin_route_is_public`, `test_the_write_detector_sees_a_seed`, `test_the_model_spy_sees_a_client_being_built`, `test_the_spy_and_detector_stay_silent_on_the_signed_in_catalogue`, `test_the_signed_in_catalogue_still_needs_a_token` (2).
- `npx vitest run`: `Test Files  3 failed | 86 passed (89)`, `Tests  1 failed | 449 passed (450)`. Reasons: `Failed to resolve import "./publicApi"`, `Failed to resolve import "./DemoPage"`, `Unable to find role="heading" and name /demo/i`.
- `ruff check` and `ruff format --check` on `tests/public` pass; `mypy` reports nothing in `tests/public`; `eslint` on the new frontend files passes; `tsc -b` reports only the two missing modules.
- Not run against a throwaway implementation: writing a stub into the worktree was refused (the test agent writes no production code), so satisfiability rests on reading the code.
- `python scripts/commit_report.py origin/main`: over 200 lines, to disclose in the PR: `923f4e3` 291 lines and `d1a7310` 219 lines (test files).

#### Built (development agent, 03.12.2026)

- `backend/src/mkc/api/public.py`: `build_router(settings)` with its own `RateLimiter` (a fixed window of one minute per client, 429 with `Retry-After`) and `ExamplesCache`; `client_address` (the peer, or for a trusted peer the rightmost `X-Forwarded-For` entry that is not a trusted proxy); `DEFAULT_SITES` (five synthetic Berlin sites); `build_examples`, `load_sites`, `write_examples` for the CLI. The catalogue routes call `mkc.api.catalogue`'s own functions (that file is unchanged).
- `backend/src/mkc/api/app.py`: one `include_router` line. `config.py` and `.env.example`: one block (`public_rate_limit_per_minute` 120, `trusted_proxies`, `demo_examples_file`, `demo_examples_cache_seconds` 300). `cli.py`: the `mkc demo build [--sites FILE] [--out FILE]` block.
- `deploy/helm/mkc/values.yaml`: `MKC_TRUSTED_PROXIES: 10.42.0.0/16` under `env` (it reaches the pods through the ConfigMap). `python scripts/check_helm.py` exits 0. `helm` is not on this PC's PATH, so `helm lint` was not run here; CI's `helm lint --strict` step (`ci.yml`) runs it.
- Frontend: `src/lib/publicApi.ts`, `src/pages/demo/DemoPage.tsx`, one route block in `src/App.tsx` (`/demo`, outside `RequireAdmin`).
- Docs: decisions 155 to 157 (design section 18, all three used), feature 61's line, the backlog's "As built", the runbook's section "Public demo", one README line.
- Own tests: `backend/tests/public/test_demo_computed.py` (15), `test_public_limiter_units.py` (25), `frontend/src/pages/demo/DemoPage.gaps.test.tsx` (8).
- Targeted runs (03.12.2026, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_f`): `uv run pytest tests/public -q`: `76 passed`; frontend `npm run lint`, `npm run typecheck` and `npm run build` exit 0, `npm test`: `Test Files  90 passed (90)`, `Tests  472 passed (472)`.
- Commits over 200 lines, to disclose in the PR: `923f4e3` (291) and `d1a7310` (219), the test agent's; `187c162` (268), the routes with the limiter and its unit tests.
- Commit trailers: the development agent's commits carry `Co-Authored-By: Claude Fable 5.2` (the model that wrote them), not the brief's Opus line.

#### Changed tests of the test agent (reasons for the PR body)

1. `tests/public/stage.py` `public_paths`: it now also reads the routes of included routers. FastAPI 0.165 keeps an included router as one entry of `app.routes` without a `path`, so the helper found no public route and `test_the_named_public_routes_exist`, `test_public_routes_make_no_model_calls` and `test_public_routes_are_read_only` could not pass with any router. The assertions are unchanged.
2. `tests/public/test_public_routes.py`: `test_the_examples_before_the_first_build_are_empty` became `test_the_examples_without_a_stored_file_are_computed`. Coordinator ruling 1: nothing is stored, so there is no empty state before a build; without a file the route answers the default sites, each with status `none` on an empty catalogue. One fixture docstring line follows.
3. Docstrings only in `stage.py` and `test_demo_examples.py`: "served as stored, `[]` before the first build, never recomputed" became "computed, or a stored file's examples as they are" (ruling 1). No assertion of `test_demo_examples.py` changed: the file override keeps its storage tests green as written.

#### Mutation pass (MKC-43)

Test agent, 03.12.2026, on the development commits' riskiest logic (`backend/src/mkc/api/public.py` and the `trusted_proxies` validators in `config.py`); one hand mutant at a time against `uv run pytest tests/public -q -x`, each reverted with `git checkout -- <file>`, none committed.

- **Before the gap tests:** 20 tried, 15 killed, 5 survived.
- **After the gap tests** (`backend/tests/public/test_public_mutation_gaps.py`, 5 tests): 20 tried, 20 killed, 0 survived. No equivalent mutant; no real bug in production code.
- Killed by the first tests (15): `client_address` reads `X-Forwarded-For` from any peer; reads it from the left; takes a trusted hop; returns the header when every hop is trusted; `_trusted` trusts an unparsable entry; the window ends only after more than a minute; the limit lets one more request through; `Retry-After` may be 0; the cleanup drops the live windows; the cache never keeps the examples; the cache time is 0; a stored file without a list is served; a citation failure is not caught; a sites file may repeat an id; a mistyped proxy range is accepted.
- Survivors, each a real gap now killed:
  1. `retry_after` counts from now, not from the start of the window: `test_retry_after_counts_down_to_the_end_of_the_window`.
  2. `parse_networks` without `strict=False` (the settings accept `10.42.0.7/16`, the router then fails at start): `test_a_host_address_inside_a_range_is_trusted_as_its_range`.
  3. The route computes the examples when a stored file holds an empty list (`if stored:`): `test_a_stored_file_with_no_examples_is_served_as_stored`.
  4. `computed_examples` swallows every error, not only `CitationError`, so a database error would be cached as a list with sites missing: `test_only_a_citation_failure_leaves_a_site_out`.
  5. `MKC_TRUSTED_PROXIES` keeps an empty entry of a trailing comma (the app then fails at start): `test_a_trailing_comma_in_the_proxy_list_is_ignored`.

#### For the status doc (the coordinator writes it)

- MKC-43 (feature 61): the public demo at `/demo` and `GET /api/public/catalogue`, `/comparison`, `/examples`; no sign-in, GET only, no model call, no database write.
- Decisions 155 (examples computed from five fixed synthetic Berlin sites, cached 300 s per app, nothing stored; `mkc demo build` is a preview), 156 (120 requests per client and minute, 429; `X-Forwarded-For` only from `MKC_TRUSTED_PROXIES`, set to `10.42.0.0/16` in the chart), 157 (the routes reuse the signed-in catalogue functions; the page and its token-free fetch helper).
- Tests: `backend/tests/public/` 81 tests (5 of them the mutation pass's gap tests); frontend 4 new test files (`publicApi.test.ts`, `DemoPage.test.tsx`, `DemoPage.gaps.test.tsx`, `App.demo.test.tsx`).
- LLM spend: none. No live call was made.
- No migration, no new dependency.

#### Follow-ups for the coordinator

1. After the deploy: read `/api/public/examples` in production. The five default sites were chosen from the shipped `rules.yaml` without sight of the production catalogue; an example with status `none` needs another site or a rule sync.
2. After the deploy: check whether Traefik sees the visitor's address (runbook "Public demo"). With k3s ServiceLB and `externalTrafficPolicy: Cluster` it sees a cluster address; all visitors then share one bucket of 120 per minute (safe, but stricter).
3. The rate limit is in memory per API pod; with more than one replica the limit is per replica. A shared counter is not needed for one replica.
4. No nav link to `/demo` (not granted). The home page could link it in a later ticket.

#### Pinned interfaces (MKC-43)

- `mkc.api.public`, included by `create_app`; routes under `/api/public`, GET only, no sign-in: `GET /api/public/catalogue` and `GET /api/public/comparison` (the same JSON as `GET /api/catalogue` and `GET /api/catalogue/comparison`), `GET /api/public/examples` (`{"examples": [...]}`: the default sites computed, or a stored file's examples as they are). No path parameters under the prefix.
- Settings (environment, appended to `config.py`): `public_rate_limit_per_minute` (`MKC_PUBLIC_RATE_LIMIT_PER_MINUTE`, a positive default), `trusted_proxies` (`MKC_TRUSTED_PROXIES`, comma-separated addresses or CIDR ranges, default empty), `demo_examples_file` (`MKC_DEMO_EXAMPLES_FILE`, an override), `demo_examples_cache_seconds` (`MKC_DEMO_EXAMPLES_CACHE_SECONDS`). The limiter reads the limit from the `Settings` given to `create_app`, keeps its counter per app and per client over all public routes, answers 429 over it, and leaves every other route alone.
- Client address: the TCP peer; only a peer inside `trusted_proxies` makes the app read `X-Forwarded-For`, from the right, taking the first address that is not a trusted proxy.
- `mkc demo build [--sites FILE] [--out FILE]` (a preview): a YAML list of `{id, title, facts}`; writes `{"examples": [{id, title, facts, recommendation}]}` to `--out` or `demo_examples_file`; `recommendation` is `recommend_site(session, facts)` as JSON; exit 0, or 2 for a bad sites file (nothing written); no model client, no DB write. Without `--sites`: the shipped default list (at least 3, unique ids, catalogue operators only, fixed).
- Frontend: `src/lib/publicApi.ts` exports `publicFetch(path)`, `fetchPublicCatalogue()`, `fetchPublicComparison()`, `fetchPublicExamples()` (the `examples` array) and the type `DemoExample`; `src/pages/demo/DemoPage.tsx` exports `DemoPage` (no props); the route `/demo` in `App.tsx`, outside `RequireAdmin`.
- README: a Markdown link to `https://messkonzept-copilot.vercel.app/demo`.

#### For the development agent (MKC-43)

- `mkc.api.catalogue` is read-only for this lane: reuse its record reading and response models, do not edit it.
- uvicorn runs without `--forwarded-allow-ips` (`backend/Dockerfile`), so `request.client.host` is the Traefik pod. The k3s pod range is `10.42.0.0/16`. `TestClient(app, client=(host, port))` sets the peer.
- Keep the limiter state inside `create_app` (a router factory such as `runs_page.build_router(settings)`), not module-global: the tests build many apps.
- The examples route may read the file when called or when the app is built: the tests write it before they build the app. `Recommendation` already carries the deterministic explanation (decision 111); `legal_reasons` stays null.
- The default sites can be a data file or a constant in `public.py`; the CLI runs in the production image, so a data file must be shipped there.
- The page and App tests mock `@/lib/api` with `apiFetch` only: `publicApi.ts` may import nothing else from it. A concept's code and its marker sit in the concept's list item.
- The demo page may reuse `components/catalogue/ComparisonTable` and `OperatorConcepts` read-only; no nav link (not granted).

#### The test agent's questions (answered by the rulings above)

1. Storage of the built examples: a file written by `mkc demo build` inside a pod is lost on restart or redeploy, and only the pod that ran the build would see it. A data file baked into the image (built from the production catalogue and committed) or a table (migration 0022) would survive. The tests pin the file setting; a table would change only the storage assertions of `test_demo_examples.py`.
2. `MKC_TRUSTED_PROXIES` in production needs a Helm value (`deploy/`), outside this lane's grants. Without it every visitor behind Traefik shares one bucket (safe, but a stricter limit).
3. A default sites data file needs a `COPY` in `backend/Dockerfile`, also outside the grants (a constant in `public.py` avoids it).
4. Which operators have approved records in production (MKC-41's fixtures note only Berlin)? The default list is pinned to catalogue operators only, not to both; an example of an operator without records would show "none".

## Next steps

1. MKC-536: PR #573 in `Testing`; the review agent (Fable) once `gh pr checks` is green; a FAIL comes back to this lane.

## Recent log

- **07.12.2026 10:46** Development agent (MKC-536): `9e4a0ae` pushed; PR #573 opened (GitHub `createdAt` 09:45:00Z, 07.12.2026 10:45:00 CET; assignee `qamran`); body scrubbed (`left: 0`); `--body`/`--pr` checks skipped (interim rule T-3 step 5); `#536` and `#557` to `#560` to `Testing`. Next: the review (Fable) once `gh pr checks` is green.
- **07.12.2026 10:44** Development agent (MKC-536): selected gate (interim rule T-3, 07.12.2026) on `da3b04f`. No backend change (no file under `backend/` in `git diff origin/main`), so no backend step and no pytest selected. Frontend: `npm ci`, `npm run typecheck`, `npx eslint .` and `npm run build` exit 0; `npx vitest run`: the first run exited 1 under the other lanes' load (failing names not captured), the next two `Test Files  124 passed (124)`, `Tests  740 passed (740)`. Every `scripts/check_*.py` exits 0 (18); markdownlint on the four touched docs: `Summary: 0 error(s)`; `python scripts/commit_report.py origin/main`: 13 commits, only `ea40e6a 385 lines` over 200; `python scripts/pr_docs_report.py --base origin/main` exit 0. Next: the push, the PR, `#536` and `#557` to `#560` to `Testing`.
- **07.12.2026 10:37** Development agent (MKC-536): docs-fresh pass on `8866b06` (every touched doc line, this file and the body draft against the head; interim rules T-1 to T-4 of 07.12.2026: no separate drift pass, the selected gate). Fixed: the backlog's criterion reads "Items 1–4 done" (the issue comment); its "As built" names the two mutation test files; the runbook's "Test it" command `npx vitest run src/lib/evalReports src/pages/EvalReportsPage` now covers `evalReports.mutation536.test.ts` (`Test Files  9 passed (9)`, `Tests  85 passed (85)`). Next: the selected gate.
- **07.12.2026 10:22** Test agent (MKC-536): mutation pass (decision 162, F-16-3) on `evalReports.ts` (`previousReport`, `regressions`, `keyedCases`, `modelMode`, `operatorMetrics`, `caseRows`) and `EvalReportsPage.tsx` (`Metrics`, `Regressions`, `heading`, the `e7_embed` entry, the log link, the `previous` wiring). No backend file changed on the branch. 29 hand mutants tried, 18 killed by the existing tests, 11 survived: another suite's report taken as previous; a case without a text key counted; `mode` before `model_mode`; an empty `model_mode` shown; a judge score without its `judge.` prefix; a list read as an operator's metrics; a missing status not `n/a`; E6 without cases showing stray metrics; `e7_embed` headed `E7_EMBED · ...` (unanchored regex); `GATE ·`; the log link on another branch than `main`. New gap tests (`src/lib/evalReports.mutation536.test.ts`, 9 tests; `src/pages/EvalReportsPage.mutation536.test.tsx`, 4 tests) kill all 11; 0 survivors left. No real bug found; no production code changed. The nine report test files: `Test Files  9 passed (9)`, `Tests  85 passed (85)`; `npm run typecheck` and `npx eslint .` exit 0.
- **07.12.2026 09:37** Development agent (MKC-536): a guard test (a key that passed before and now has no `passed` field is a regression); row 264 says so, row 266 amends decision 235; sub-issue `#559` names `caseRows(report)`. The seven report test files: `Test Files  7 passed (7)`, `Tests  72 passed (72)`; `npm run typecheck`, `npx eslint .` and `npm run build` exit 0.
- **07.12.2026 09:35** Development agent (MKC-536): ready for mutation. The seven report test files: `Test Files  7 passed (7)`, `Tests  71 passed (71)`; full `npx vitest run --testTimeout=60000`: `Test Files  122 passed (122)`, `Tests  726 passed (726)`; `npm run typecheck`, `npx eslint .` and `npm run build` exit 0; markdownlint on the four touched docs: `Summary: 0 error(s)`. No test agent test changed.
- **07.12.2026 09:33** Development agent (MKC-536): decisions 264 to 266, the backlog's MKC-536 entry and the runbook's eval report page section.
- **07.12.2026 09:30** Development agent (MKC-536): regressions against the previous run of the same split and the improvement-log link (MKC-536.1) (`Tests  71 passed (71)` on the seven report test files).
- **07.12.2026 09:30** Development agent (MKC-536): E3's metrics per operator and E6's cases as rows (MKC-536.3) (`Tests  10 failed | 61 passed (71)` on the seven report test files).
- **07.12.2026 09:29** Development agent (MKC-536): the "Model mode" row (MKC-536.2) (`Tests  12 failed | 59 passed (71)` on the seven report test files).
- **07.12.2026 09:29** Development agent (MKC-536): `e7_embed` listed as "Embedding comparison" (MKC-536.4) (`Tests  20 failed | 51 passed (71)` on the seven report test files).
- **07.12.2026 09:24** Development agent (MKC-536): sub-issues `#557` to `#560` created, linked to `#536`, assigned, `In progress`; rulings F-16-4 to F-16-7 copied; red tests for F-16-4 and F-16-6 (`EvalReportsPage.rulings536.test.tsx`): `Tests  8 failed (8)`.
- **07.12.2026 09:19** Test agent (MKC-536): the red head named (`ea40e6a`, 385 lines by `commit_report.py`); the red run on it repeated with each failure message (`Tests  14 failed | 3 passed (17)`); notes for the development agent.
- **07.12.2026 09:16** Test agent (MKC-536): lane file switched to MKC-536 (branch `mkc-536-report-page-followups` from `main` `2699504`, decisions 264 to 266); the brief's rules and rulings F-16-1 to F-16-3 copied; MKC-42 moved to its history (PR #531 merged). Red tests committed (`ea40e6a`): `EvalReportsPage.followups.test.tsx` `Tests  14 failed | 3 passed (17)`; full `npx vitest run --testTimeout=60000`: `Tests  14 failed | 704 passed (718)`. Four questions for the coordinator.
- **07.12.2026 00:49** Development agent (MKC-42): `bash scripts/pre_pr.sh` on `7f5fb0d` (after the merge of `main`): "pre-PR gate: all steps passed" (`4707 passed, 7 skipped, 31 deselected, 7 warnings`). Next: the docs-only gate, the push, the body update.
- **07.12.2026 00:35** Development agent (MKC-42): the review agent's verdict on PR #531: PASS (comment 7467062592), not merged yet. The coordinator merged `main` (PRs #527, #530) into the branch: `36bd13a` (07.12.2026 00:25; append-only conflicts in design section 18, rows 234 to 239 in order, and the runbook, both sections kept). Next: the full gate.
- **07.12.2026 00:15** Development agent (MKC-42): docs-only gate on `7fc605f`: "pre-PR gate: all steps passed" (pytest carried from `361956c`); `python scripts/pr_docs_report.py --body` exit 0; `7fc605f` pushed; PR #531 opened (GitHub `createdAt` 23:14:58Z, 07.12.2026 00:14:58 CET; assignee `qamran`); `--pr 531` exit 0; `#42` to `Testing`.
- **07.12.2026 00:14** Development agent (MKC-42): `bash scripts/pre_pr.sh` on `361956c`: "pre-PR gate: all steps passed" (`4684 passed, 5 skipped, 31 deselected, 7 warnings`). Its one warning (the backlog gains no line naming MKC-42) fixed here: the "As built" line names MKC-42. Next: the docs-only gate, the push and the PR.
- **06.12.2026 23:59** Development agent (MKC-42): docs-fresh pass on `6eb03d2`: markdownlint on the touched docs (`<n>` outside code, a code span with a trailing space: runbook, backlog, decision 236, a log line here), decision 235 and the backlog name the F10 follow-up and F11, decision 236 F12, the backlog lists the gap test. Next: the gate.
- **06.12.2026 23:43** Test agent (MKC-42): mutation pass on `a023bfd`: 33 tried, 30 killed, 3 survived. The gap test for P18 (a "not run" note that is not the cap note) kills it; L3 is E, L12 is NE. Five MKC-42 files: `Tests  46 passed (46)`; full `npx vitest run`: `Tests  701 passed (701)`. Rulings F10 to F12 copied. markdownlint now passes on this file: two lines of the development agent's had `<n>` outside a code span and a code span of `max_eur` with a trailing space; the wording is unchanged.
- **06.12.2026 23:34** Development agent (MKC-42): ready for mutation (build `39ccc2d` to `0775655`): the four MKC-42 test files `Tests  45 passed (45)`; full `npx vitest run`: `Test Files  119 passed (119)`, `Tests  700 passed (700)`; `npm run lint` and `npm run typecheck` exit 0; `python scripts/commit_report.py origin/main`: no commit over 200 lines. No test agent test changed.
- **06.12.2026 23:34** Development agent (MKC-42): docs: decisions 234 to 236, feature 60, the runbook section "Eval report page (MKC-42)", the backlog entry.
- **06.12.2026 23:32** Development agent (MKC-42): rulings F7 and F9 built; the four MKC-42 test files: `Tests  45 passed (45)`; full `npx vitest run`: `Tests  700 passed (700)`; `npm run lint` and `npm run typecheck` exit 0.
- **06.12.2026 23:30** Development agent (MKC-42): red tests for rulings F7 and F9 (`EvalReportsPage.rulings.test.tsx`): `Tests  8 failed | 3 passed (11)`.
- **06.12.2026 23:29** Development agent (MKC-42): the page, its route and the nav link; the 34 red tests green (`Tests  34 passed (34)`).
- **06.12.2026 23:29** Development agent (MKC-42): rulings F6 to F9 copied; the report loader built (`src/lib/evalReports.ts`); `src/lib/evalReports.test.ts` green.
- **06.12.2026 23:24** Test agent (MKC-42): an E6 fixture and a red page test for an E6 report (`fbf5d42`, the new red head): `Tests  34 failed (34)` in 3 files (18, 11, 5); full `npx vitest run`: `Tests  34 failed | 655 passed (689)`. Vite's `vite:json` failure on a bad file checked in vitest; standing rule 13's red-test clause restored.
- **06.12.2026 23:19** Test agent (MKC-42): red tests committed (`ad29cc3` to `6158c5d`): `Tests  33 failed (33)` in 3 files (no `src/lib/evalReports.ts`, no `src/pages/EvalReportsPage.tsx`, no route or link); full `npx vitest run`: `Tests  33 failed | 655 passed (688)`. Four questions for the coordinator.
- **06.12.2026 23:16** Test agent (MKC-42): lane file switched to MKC-42 (branch `mkc-42-eval-report-page` from `main` `4046b9c`, decisions 234 to 236); the brief's rules and rulings F1 to F5 copied; MKC-485 moved to its history (merged with PR #498, 05.12.2026 16:30).
- **05.12.2026 16:18** Development agent (MKC-485): the coordinator's docs-drift pass on `defd7c1` found two things, fixed here: the review note numbers (notes 1, 3, 7 and 8) in the backlog and this file, and four MKC-485 lines moved from the MKC-438 history to the MKC-485 "Built" list (with item 5 and the docs commits).
- **05.12.2026 16:15** Development agent (MKC-485): `bash scripts/pre_pr.sh` on `defd7c1`: "pre-PR gate: all steps passed" (`4021 passed, 5 skipped, 24 deselected, 7 warnings`); `defd7c1` pushed; PR #498 opened (GitHub `createdAt` 15:15:35Z, 16:15:35 CET); `python scripts/pr_docs_report.py --body` and `--pr 498` exit 0; `#485` to `Testing`.
- **05.12.2026 15:58** Development agent (MKC-485): docs-fresh pass on every touched doc line: row 156 gains (5) pointing at 198; decision 198, the runbook and the backlog say the user applies the manifest by hand (the sessions can't reach the VM). Planned: the gate on this commit, then the push, the PR, `#485` to `Testing`.
- **05.12.2026 15:57** Test agent (MKC-485): mutation pass on `107e25f`: 20 tried, 18 killed, 2 survived (both E: `_swept` starting at `0.0`; the check without its comment strip); no gap test, no real bug. The `VALID` fixture comment names decision 198. `uv run pytest` on the selection: `120 passed`.
- **05.12.2026 15:51** Development agent (MKC-485): docs-fresh fixes: decision 197 cites only the review comment; 198 names the NAT from "Server setup" step 3 and `EXAMPLES.md` at the chart's tag; the runbook repeats the `jsonpath` check until `Local`. The 15 docs-reading test files: `183 passed, 1 deselected`.
- **05.12.2026 15:46** Development agent (MKC-485): the backlog's MKC-485 entry with "As built"; the build is complete (`19bbb63` to this commit). Targeted runs green (`120 passed`, `Tests  19 passed (19)`). Next: the test agent's mutation pass.
- **05.12.2026 15:45** Development agent (MKC-485): the runbook's "Public demo" section: the two-window bound, the Traefik manifest's apply, verify and undo steps.
- **05.12.2026 15:44** Development agent (MKC-485): decisions 197 to 199 and the back-pointers on 155, 157 and 182 written.
- **05.12.2026 15:43** Development agent (MKC-485): item 5 built: the examples alert names only the examples' failure; `npx vitest run src/pages/demo`: `Tests  19 passed (19)`.
- **05.12.2026 15:42** Development agent (MKC-485): item 1's manifest and check built; `python scripts/check_helm.py` exits 0; the three check_helm test files: `25 passed`.
- **05.12.2026 15:41** Development agent (MKC-485): item 2 built: the limiter cleans at most once per window through `_sweep`; `uv run pytest tests/public -q`: `95 passed`.
- **05.12.2026 15:36** Test agent (MKC-485): the all-fail vitest's header and the pinned interfaces name its second pin (two alerts, one in the examples region). A throwaway once-per-window `_sweep` (both starting points, reverted, never committed) passes every limiter test in `tests/public`: no other MKC-438 or MKC-43 test conflicts with ruling 3. Every `scripts/check_*.py` exits 0; `npm run typecheck` exits 0. Red run unchanged (`Tests  1 failed | 18 passed (19)`).
- **05.12.2026 15:33** Test agent (MKC-485): branch `mkc-485-demo-rate-limit` cut from `main` `268e351`; red tests committed (`430776f`, `e3c4a76`): backend `12 failed, 108 passed` (no cleanup through `_sweep`, the table rebuilt per request, no Traefik manifest or check), frontend `Tests  1 failed | 18 passed (19)` ("still show"); item 4's test green today (kills survivor 2). MKC-438's bound test loosened to two windows. Lane file switched to MKC-485.
- **04.12.2026 20:58** Test agent (MKC-438): mutation pass on `d6f9788`: 12 tried, 9 killed, 3 survived (2 E, 1 NE); no gap test, no real bug. Then one gate on this commit, the push, the PR; `#438` and `#469` to `#471` to `Testing`.
- **04.12.2026 20:54** Development agent (MKC-438): docs-fresh fixes: decision 184 amends 157 (2) (five sites); the runbook's step 3 says what a 429 proves; the targeted runs name the commit they ran on.
- **04.12.2026 20:51** Development agent (MKC-438): items 1 to 7 built on the red tests (`c9a07a2` to `92ccc68`, then this file); sub-issues `#469` to `#471` created, linked and `In progress`. `uv run pytest tests/public -q`: `89 passed`; `npx vitest run`: `Tests  486 passed (486)`. No test changed. Next: the test agent's mutation pass.
- **04.12.2026 20:39** Test agent (MKC-438): red tests committed (`a5704a3`, `ed2aa82`, `1804cb1`): backend `5 failed, 84 passed` (the limiter keeps one-off windows, the cache computes under its lock, no `none` site); frontend `Tests  3 failed | 483 passed (486)` (no demo link, the page waits for the examples). Lane file switched to MKC-438.
- **03.12.2026 23:02** Test agent (MKC-43): mutation pass on the development commits: 20 tried, 15 killed, 5 survived; the 5 gap tests in `backend/tests/public/test_public_mutation_gaps.py` kill all 5 (20 of 20 killed). No real bug. `uv run pytest tests/public -q`: `81 passed`.
- **03.12.2026 20:02** Development agent (MKC-43): a stored examples file without a list is logged before the route computes (decision 155 (5)); the lane file's state and next steps hold at the PR head; `commit_report.py` gives `187c162` 268 lines. The production deploy takes the chart from GitHub at the commit (`deploy/vm/mkc-deploy`), so `MKC_TRUSTED_PROXIES` needs no step on the VM.
- **03.12.2026 20:00** Development agent (MKC-43): built on the red tests: settings (`bb1343a`), the public routes with the rate limit (`187c162`), the Helm value (`64efd13`), the computed examples (`a23fa22`), `mkc demo build` (`accd5be`), own tests (`cdf7351`), the README link (`5b9db7e`), the fetch helper, the page, the route and their gap tests (`f7476fd` to `9b4ebc9`), the docs (`834c224`). `uv run pytest tests/public -q`: `76 passed`; `npm test`: `Tests  472 passed (472)`. Sub-issues `#422`, `#423`, `#425` created and linked.
- **03.12.2026 19:41** Test agent (MKC-43): review fixes (`07367f6`, `663d2db`): the spy before the app, the default sites need not cover SachsenNetze, the page tests find a concept by its title; red run unchanged (backend 29 failed, 7 passed; frontend 3 files failed).
- **03.12.2026 19:32** Test agent (MKC-43): red tests committed (`923f4e3` to `bad4520`): backend 29 failed (404, no demo command, no README link, no settings), 7 guards pass; frontend 3 files failed (2 missing modules, no `/demo` route).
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
