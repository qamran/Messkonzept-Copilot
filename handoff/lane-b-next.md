# Lane B (next): rule review page

**Last updated:** 04.12.2026, 09:35

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md`. Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-307` (pipelined behind `MKC-37`, PR #306)
- **Branch and worktree:** `mkc-307-rule-review-page` in `mkc-lanes/lane-b-next`, cut from `mkc-37-rule-matching` `74fd0f9` (pipelining rule, AGENTS.md "Parallel lanes")
- **Owns:** lane B's advisor UI files (`frontend/src/pages/AdvisorRulesPage*`, `frontend/src/lib/advisor*`)
- **Decision numbers:** lane B's block in the status doc

## In progress

- `MKC-307` (`#307`): PR #308 open. The test agent's mutation pass is done (105 tried, 102 killed, 3 survived, all equivalent). The review of PR #308 was FAIL with two doc findings (the backlog's "As built" note and this section); both are fixed, and so is the review note on `aria-controls` (`AdvisorRulesPage.aria.test.tsx`). The fixes are pushed; #307 is `Testing` after each push and waits for the re-review. No sub-issues: the ticket is one page, built in small commits.
- Coordinator ruling on the conflicting MKC-37 tests: they may be updated to the new flow (click "Edit", open the picker or the machine section first) when each keeps proving what it proved; every change gets a reason in the PR body.

### Red tests (test agent)

New files in `frontend/src/pages/`:

- `AdvisorRulesPage.fixtures.ts`: 3 `needs_review` rows (distinct ids, titles, quotes, pages, reasons), 1 derived, 2 `machine_verified`, 4 LBS options; `serve()` answers by rule id (verify and `/review`); `verifyPosts()`; `expectHidden()` (not in the DOM, or not visible: `hidden`, `display: none`, a closed `<details>`; checked once in a throwaway test, not committed).
- `AdvisorRulesPage.oneAtATime.test.tsx`: `lists the rules to review with their status`; `opens the first rule only and shows "1 of 3"`; `opens another rule from the list and moves the progress`; `marks a verified rule as verified in the list`; `shows the quote with its page, the reason and the condition sentence, in that order`; `writes the condition sentence for the rule that is open`.
- `AdvisorRulesPage.edit.test.tsx`: `hides the form fields until "Edit"`; `"Verify" accepts the rule as drafted, without opening the form`; `shows only the selected LBS codes until the picker opens`; `filters the LBS picker by its search field`; `sends the corrections made in edit mode, with the same API call`.
- `AdvisorRulesPage.machine.test.tsx`: `collapses the machine-verified rows by default`; `shows the rows with "Send to review" when expanded`; `sends a row to review with the same API call and adds it to the list`.

### Pinned contract (also in each file's header comment)

- A list named "Rules to review" with one item per `needs_review` row; each item has a button whose name starts with the rule's title, and the status in words ("needs review", then "verified").
- Progress `<i> of <n>` in one element.
- Only the open rule is a `region`, named by its title; the first opens on load; a list button opens another.
- Open rule, in this order: the quote with `page <n>`, the checker's reason, the condition sentence (one element with each set condition's label and value and the LBS codes, nothing for unset conditions).
- Buttons "Verify" (posts the rule as drafted) and "Edit"; no form field before "Edit". In edit mode the MKC-37 field labels stay, and exactly one button whose name holds "verify" sends the edited `RuleBody`.
- LBS: selected codes as chips with `Remove <code>`; other codes not shown until "Add LBS code"; the picker has a field labelled "Search …"; options are checkboxes or options named `<code> <Bezeichnung>`. The picker may render in a portal.
- Meters and components: groups "Required meters", "Excluded meters", "Required components", "Excluded components"; toggles (checkbox, switch or pressed button) named from the purpose or the kind's code.
- Machine section: a toggle button named with "Checked by two models", `aria-expanded`, collapsed on load; rows keep `Send to review: <title>`.
- API calls unchanged: POST `/api/advisor/rules/<id>` with `RuleBody`; POST `/api/advisor/rules/<id>/review` with `{ method: 'POST' }`.

### Existing MKC-37 tests that conflicted with the new design (resolved)

The coordinator ruled that they may move to the new flow when each keeps proving what it proved. Each change only adds clicks before its assertions; the reasons are in the PR #308 body.

- `AdvisorRulesPage.test.tsx`: `shows the rule as a form, not as JSON` and `sends the corrections made in the form` click "Edit" and "Add LBS code" first (the first also checks for JSON in the read view). `shows the provenance: sources, both models and the citation` is unchanged: the provenance stays on the open rule as one small line.
- `AdvisorRulesPage.review.test.tsx`: `lists a machine-verified row with a send button, not as a form`, `moves the row into a review form that names who sent it, then verifies it` and `shows a failed send with its status` open "Checked by two models" first (it always starts collapsed); the second also clicks "Edit" before its `Battery inverter` check.
- `AdvisorRulesPage.mutants.test.tsx`: `sends yes as true and no as false` clicks "Edit" first.
- Unchanged: `lists only the rows that need review` and `says so when no row needs review` (only the open rule is a region).

### Manual checks (not unit-testable; the coordinator does them with the user after the merge)

- At 1280×800, open `/advisor/rules`: the first needs-review rule shows the quote with its page, "Why it needs review: …" and the "Drafted rule" sentence, plus "Verify" and "Edit", without scrolling. (The app frame for this route is `max-w-4xl`; the list takes 13rem on the left from the `md` breakpoint.)
- At phone width (about 375 px): the list stacks above the open rule, nothing scrolls sideways; "Edit" shows the selects two per row; the LBS chips and toggles wrap.
- Keyboard: Tab reaches the list buttons, previous and next, "Verify", "Edit", "Add LBS code", the search field and the toggles, each with a visible focus ring.
- The user reviews the 5 needs-review rows on the new page.

### Mutation pass (test agent, 02.12.2026)

One mutant at a time on `638a372`, each reverted before the next; none committed (runner in the scratchpad, `git status` clean after it). Command per mutant: `npx vitest run src/lib/advisorRules src/pages/AdvisorRulesPage --bail 1`. Scope: `AdvisorRulesPage.tsx` (50), `AdvisorRulesPage.form.tsx` (33), `conditionSentence` and `needsSentence` in `advisorRules.ts` (22).

- First run: `tried 105, killed 76, survived 29`.
- Gap tests (test-only): `AdvisorRulesPage.gaps.test.tsx` (8 tests) and `AdvisorRulesPage.form.gaps.test.tsx` (4 tests). The 29 survivors again: `tried 29, killed 26, survived 3`.
- Final: 105 tried, 102 killed, 3 survived (all equivalent).

Real gaps found and killed: previous and next (disabled at the ends, the step direction; P7 to P10); a verify from edit mode closes the form (P11); a retry clears the old error (P12) and a failed verify frees the buttons (P13); "Cancel" drops the edits and closes the form (P16, P17); the needs sentence in the read view (P25); `aria-current` on the open rule (P28); no machine section without machine rows (P33); the machine section closes again (P41); a sent row opens (P42); switching rules leaves edit mode (`key`, P45); "Any" sends null for feed-in and battery inverter (F7, F8); the module select shows the drafted module (F10); the controllable-consumer select writes `sve` (F14); the picker searches names, in any case, and trims (F18, F30), closes again (F21), says "No code matches" (F31); a chip shows its Bezeichnung (F25); "Excluded meters" and "Required components" write their own fields (F26, F28).

Survivors (verdicts, all E):

- P18 `AdvisorRulesPage.tsx:150`, read-view Verify sends `body` instead of `bodyOf(row)`: outside edit mode `body` always equals `bodyOf(row)` (initial state, reset on "Cancel", and a verify replaces the row with the posted body).
- P24 `AdvisorRulesPage.tsx:185`, `conditionSentence(body)` instead of `conditionSentence(row)`: the same reason.
- F19 `AdvisorRulesPage.form.tsx:92`, `!term ||` removed: every string includes `''`, so an empty search still shows every code.

The development agent's change to my red test `shows the quote with its page, the reason and the condition sentence, in that order` holds: the fixture reason says "on page 6", so `getByText` threw on any markup. The new assertion (exactly one element other than the reason holds "page 6") still proves the page is shown; P21 (`page {citation.page}` to `page 1`) is killed by it. Like the original, it does not tie the page to the quote's element; the order check ties quote, reason and sentence.

## Next steps

1. Re-review of PR #308 once `gh pr checks 308` is green.
2. Done: the test agent's mutation pass (above).
3. After the merge: the coordinator does the manual checks above with the user.

## Recent log

- **04.12.2026 09:35** Lane G development agent (MKC-439 item 5): the one backspace byte (0x08) in the 02.12.2026 09:33 entry below is now the escape `\b` it meant (`/page 6\b/i`); nothing else in this file changed.
- **02.12.2026 10:28** Development agent: `bash scripts/pre_pr.sh` at `5f827a3`: `pre-PR gate: all steps passed` (`=== 2323 passed, 5 skipped, 24 deselected, 6 warnings in 248.86s (0:04:08) ====`; markdownlint `Summary: 0 error(s)`; commits over 200 lines: `1c4e6ff` 204, `635b209` 483). Pushed `8a8fa10..5f827a3`; PR #308 body updated to that head; #307 back to `Testing`. This entry's own commit gets a new gate run, named in the PR body.
- **02.12.2026 10:20** Development agent: docs-fresh pass over everything the branch touched. Corrected: this file's MKC-37 conflict section (was an open question; now the resolution, including `shows a failed send with its status`), the status doc's MKC-307 line ("always start collapsed", PR #308, mutation pass), the backlog's MKC-307 "Test" line (the gap, `aria-controls` and sentence tests; the MKC-37 tests also open the collapsed section). Older log entries stay as history.
- **02.12.2026 10:18** Development agent: review findings fixed: the backlog's MKC-307 "As built" note says the machine section always starts collapsed; the "In progress" section of this file brought to the current state.
- **02.12.2026 10:18** Development agent: `aria-controls` is set only while the rows or the picker are shown. CI `frontend` commands: lint and typecheck pass, `npm test`: `Test Files  45 passed (45)`, `Tests  228 passed (228)`, build `✓ built in 2.28s`.
- **02.12.2026 10:17** Development agent: review of PR #308 is FAIL (two doc findings); #307 back to `In progress`. Review note on `aria-controls`: red test `AdvisorRulesPage.aria.test.tsx` (a toggle names its target only while it is rendered): `Tests  2 failed (2)`.
- **02.12.2026 10:09** Test agent: mutation pass on `638a372`: first run `tried 105, killed 76, survived 29`; after the gap tests `tried 29, killed 26, survived 3` (all equivalent). `npx vitest run` (whole frontend): `Test Files  44 passed (44)`, `Tests  226 passed (226)`; `npm run lint` and `npm run typecheck` pass.

- **02.12.2026 09:55** Development agent: `bash scripts/pre_pr.sh` at `effdf14`: `pre-PR gate: all steps passed` (`=== 2323 passed, 5 skipped, 24 deselected`; markdownlint `Summary: 0 error(s)`; commits over 200 lines: `1c4e6ff` 204, `635b209` 483). Branch pushed; PR #308 opened 02.12.2026 09:55 (GitHub `created_at` 08:55:26Z), assigned to qamran and added to the board; #307 set to `Testing`.
- **02.12.2026 09:50** Development agent: the page no longer opens the machine section on load. CI `frontend` commands at this head: `npm run lint` and `npm run typecheck` pass, `npm test`: `Test Files  42 passed (42)`, `Tests  214 passed (214)`, `npm run build`: `✓ built in 2.41s`.
- **02.12.2026 09:50** Development agent: the machine section now always starts collapsed (the criterion says "collapsed by default"; the earlier open-on-load when nothing needs review is dropped). The three MKC-37 send-to-review tests open "Checked by two models" first; red against the open-on-load page (`Tests  3 failed (3)`).
- **02.12.2026 09:41** Development agent: `bash scripts/pre_pr.sh` failed only on `docs: markdownlint` (MD033, `<i>`, `<n>`, `<code>` placeholders outside code spans in the status doc, the backlog and this file); placeholders now in code spans.
- **02.12.2026 09:34** Development agent: MKC-307 line in the status doc (end of lane B's area) and an MKC-307 section in the backlog (after MKC-37). No API change, no new decision number. `npm run typecheck`, `npm run lint` and `npm run build` pass; `npx vitest run`: `Test Files  42 passed (42)`, `Tests  214 passed (214)`.
- **02.12.2026 09:33** Development agent: MKC-37 tests moved to the new flow, assertions kept: `shows the rule as a form, not as JSON` and `sends the corrections made in the form` click "Edit" and "Add LBS code" first (the first also checks no JSON in the read view); `sends yes as true and no as false` and `moves the row into a review form ...` click "Edit" first. Unchanged and green: the provenance test (provenance stays on the open rule), `lists a machine-verified row ...` and `shows a failed send ...` (the machine section opens on load when nothing needs review). Rule page and lib: `Test Files  9 passed (9)`, `Tests  42 passed (42)`.
- **02.12.2026 09:33** Development agent: one red test fixed. `shows the quote with its page, the reason and the condition sentence, in that order` used `getByText(/page 6\b/i)`, but FIRST's reason itself says "on page 6", so two elements match and `getByText` throws for any markup; it now asserts exactly one element other than the reason holds "page 6".
- **02.12.2026 09:33** Development agent: `AdvisorRulesPage.tsx` rebuilt: "Rules to review" list with status, `Rule <i> of <n>` with previous and next, the open rule as quote (with page), reason, condition sentence, "Verify" and "Edit", provenance as one small line; "Checked by two models" collapsed (open on load only when nothing needs review); a row sent to review opens.
- **02.12.2026 09:33** Development agent: edit mode in `AdvisorRulesPage.form.tsx` (MKC-37 field labels, selected LBS codes as chips with `Remove <code>`, "Add LBS code" opens a list with "Search LBS codes", meters and components as pill toggles).
- **02.12.2026 09:29** Development agent: `main` (`72cc8b5`) merged into the branch; #307 set to `In progress`. Sentence helpers `conditionSentence` and `needsSentence` in `frontend/src/lib/advisorRules.ts`, test first (`advisorRules.sentence.test.ts`: 5 red, then `Tests  5 passed (5)`).
- **02.12.2026 09:19** Test agent: red tests committed. `npx vitest run` of the three new files: `Test Files  3 failed (3)`, `Tests  14 failed (14)`; every failure is missing behaviour (no "Rules to review" list, no "Edit" button, form fields shown, no "Checked by two models" toggle, no "1 of 3"), no import or syntax error. The five existing rule-page and rule-lib files: `Test Files  5 passed (5)`, `Tests  23 passed (23)`. `npm run typecheck` and `npm run lint` pass.
