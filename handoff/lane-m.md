# Lane M: MCP server (wave 14: MKC-54 read-only MCP server for the catalogue)

**Last updated:** 06.12.2026, 23:06

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md` (decision 61). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-54` (#54, read-only MCP server for the catalogue; wave 14, coordinator issue MKC-511 #511)
- **Branch and worktree:** `mkc-54-mcp-server` in `mkc-lanes/lane-m`, cut from `main` `6fa24d6`; lane DB `mkc_lane_m` (migrated to `0021`)
- **Owns (ruling M7):** `backend/src/mkc/mcp_server/`, the `mcp` sub-app at the end of `backend/src/mkc/cli.py`, `backend/pyproject.toml`/`backend/uv.lock` for `mcp` only, the README's last section "MCP server", new tests (`backend/tests/mcp_server/`), one config block (`config.py`, `.env.example`), the runbook (append), design section 18 rows from 222, the backlog's MKC-54 entry and a lane M row in its lane table, this file
- **Decision numbers:** 222–224 (design section 18); unused ones are marked "not used"
- **Status doc:** never edited by a lane (decision 142); facts for the coordinator go in a section "For the status doc (MKC-54)" under MKC-54 (the development agent adds it)

## Coordinator rulings (lane brief MKC-54, 06.12.2026)

Rules for all lanes (`AGENTS.md` wins on anything not said here):

1. Read `AGENTS.md`, this file, the ticket (`gh issue view 54 -R qamran/Messkonzept-Copilot`) and the design rows it names.
2. This file is the lane's only restart file. Its header names the current ticket. Copy the brief's rules and the lane's rulings into it. Update it in every commit; times from `date` just before the commit, never estimated; numbers copied from tool output.
3. Never edit `HANDOFF.md`, the status doc (`docs/241120261430-project-status.md`), another lane's package or another lane's file.
4. No live model calls. No migration (head `0021`). No new dependency beyond the granted one (`mcp`, M2); another one goes to the coordinator first.
5. Commits: `MKC-54: <summary>`, short body, then `Refs: qamran/Messkonzept-Copilot#<issue or sub-issue>` directly above the `Co-Authored-By:` and `Claude-Session:` lines (no blank line between them). Check the owner is `qamran/`. Atomic, under 200 lines where possible (a bigger one is disclosed in the PR body).
6. Hook trap: never run `pre-commit install` (any `--hook-type commit-msg`). If a commit fails on the hook, stop and tell the coordinator. Never `--no-verify`.
7. Tests: from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_m uv run pytest <paths> -q -p no:cacheprovider`. Only the tests needed; the full suite runs in the gate. Never set `PRE_PR_FULL=1`.
8. Never run `bash scripts/pre_pr.sh` until the coordinator grants the gate slot (a docs-only gate needs no slot).
9. Board: each agent moves only its own ticket and sub-issues; everything assigned to `qamran`. Board helper: the coordinator's board helper (scratchpad `board.sh`).
10. Questions go to the coordinator in the final report; never ask the user.
11. Docs: plain English, short sentences. A changed decision updates design section 18 (this lane's block), the matching ADR if any, the runbook if the behaviour it describes changes, and the backlog's entry for the ticket (its criteria in step with the amended issue).
12. Shared files this wave (append-only, one block per lane with a comment naming the ticket): `config.py` and `.env.example` (one block each); `cli.py` (lane M appends an `mcp` sub-app at the end of the file, never sharing a last line with another command). The coordinator resolves the expected text conflicts at merge time (decision 200 (4)).

Role order (decision 162): test agent (red tests), then the development agent (sub-issues only if the ticket has more than one separable item, build, docs, "ready for mutation"), then the test agent's mutation pass (M8), then the development agent with the gate slot (docs-fresh pass, gate, PR).

Lane M rulings:

- **M1.** A new package `backend/src/mkc/mcp_server/` (not `mkc/mcp`, to keep `import mcp` unambiguous) with the three tools `list_operators`, `get_concept`, `compare_by_lbs`. Read-only: they read only committed catalogue records (`messkonzept`, lane A's schema, read only) and the operator table; every session is a read-only transaction (`SET TRANSACTION READ ONLY` or the engine's equivalent), with a test that a write fails.
- **M2.** Dependency granted: the official MCP Python SDK (`mcp` on PyPI), latest stable, in `backend/pyproject.toml`; say so in the PR. The coordinator runs `uv lock` after any update from `main`.
- **M3.** Transport: stdio only (`mkc mcp serve`, a new sub-app appended at the end of `cli.py`). Not deployed: no Helm, Compose or Dockerfile change in this ticket. A remote (HTTP) transport is out of scope; the README notes say why.
- **M4.** Inputs are checked (strict types, bounded lengths, an LBS code is 13 digits); outputs carry the record's citation (document, page) and mark record text as data. A simple per-session call limit (a setting) stands for the rate limit; a test proves it.
- **M5.** README: one new section at the end ("MCP server", security notes: confused deputy (the server acts with its own DB credentials, so it exposes only approved, public catalogue facts and no other table), rate limits, read-only, stdio only). Keep `scripts/check_readme.py` green.
- **M6.** "Tested with an MCP client": a test starts the server over stdio as a subprocess against `mkc_lane_m` (seeded in the test) and calls the three tools with the SDK's client.
- **M7.** Grants: the new package, the `mcp` sub-app in `cli.py`, `pyproject.toml`/`uv.lock` for `mcp`, the README section, new tests, one config block, the runbook (append), design rows from 222, the backlog's MKC-54 entry, a new lane row in the backlog's lane table (lane M), the lane file `handoff/lane-m.md`.
- **M8.** Mutation pass: about 20 mutants.

Coordinator answers to the test agent's questions (06.12.2026):

- **M9.** The stdio test uses the repo's throwaway `mkc_test_*` database and passes its URL to the subprocess: correct (CI has no lane DB).
- **M10.** `list_operators` lists only operators with at least one committed record, the same as `/api/catalogue` (MKC-41), so the server exposes nothing the public catalogue doesn't. The test agent's test changes for this, with this ruling as the reason in the PR body.
- **M11.** Confirmed: refused calls count toward the per-session limit, and unknown arguments are tool errors.
- **M12.** `get_concept` when one operator has the same concept number in several documents: return the record of the newest committed document (by commit time), and add `other_versions` (a count). A red test first.
- **M13.** A committed record whose stored body is invalid (decision 141): left out of `list_operators` counts and `compare_by_lbs`; `get_concept` returns a structured tool error saying the record is invalid (no body sent). A red test first.
- **M14.** The `data_notice` field is accepted.

Coordinator rulings after the build (06.12.2026):

- **M15.** The sort-order test fix (`compare_by_lbs` by operator id, then number) is confirmed.
- **M16.** The development agent's choices are accepted: every version is listed in `compare_by_lbs` with its own citation; an invalid newest record is an error even if an older valid one exists; an operator without an `operator` row is listed with null details.
- **M17.** `mcp` stays a main dependency (the image scan covers it; the server is not deployed); the development agent records it in the design row at gate time.
- **M18.** `other_versions` counts every committed record of the same (operator, number), valid or not (it tells the client how many versions exist; the newest is served). Recorded in decision 224; pinned by `test_versions_and_invalid.py::test_other_versions_counts_an_invalid_older_record_too` (passes; a sabotage counting only valid records turns it red). Design section 19's line "12. MCP" now says the server is built (coordinator grant).

## In progress

### MKC-54 (`#54`, `Testing`)

- **Scope:** feature 76. Success criteria: the tools `list_operators`, `get_concept`, `compare_by_lbs`, read-only; security notes (confused deputy, rate limits) in the README; tested with an MCP client.
- **Sub-issues:** none (development agent). The three criteria are one item: the MCP client test calls the three tools, and the README notes describe the same server, so no part can be built, reviewed or merged apart.
- **Dependency:** `mcp==2.3.0` (latest stable on PyPI on 06.12.2026, ruling M2), added with `uv add` in `backend`.

#### Red tests (MKC-54, test agent)

- **Red head:** `cf1dfa7` (red commits `e6a9673`, `e0afd73`, `51b9622`, `cf1dfa7`). `e6a9673` has 452 insertions (over 200 lines: disclose in the PR body).
- **Command:** from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_m uv run pytest tests/mcp_server -q -p no:cacheprovider`: `49 failed, 1 passed in 4.73s` at `cf1dfa7`. `uv run ruff check` (`All checks passed!`) and `ruff format --check` (`6 files already formatted`) on `tests/mcp_server`.
- **Database:** "against `mkc_lane_m`" (M6) is read as "against the Postgres server in `DATABASE_URL`": the root `db_url` fixture makes a throwaway `mkc_test_<random>` database there, `engine` migrates and empties it, and the stdio test passes its URL to the server subprocess. The lane database itself is never seeded or emptied (CI has no `mkc_lane_m`).
- **Red on `mkc.mcp_server` missing (36):** `test_catalogue_tools.py` (34: outputs, citations, data notice, only committed records, strict inputs, read-only sessions, tables read) and `test_limits_and_cli.py`'s two `CallLimit` tests.
- **Red on the `mcp` SDK missing (4):** `test_stdio_server.py` (`ModuleNotFoundError: No module named 'mcp'`). A trial with `uv run --with mcp` (mcp 2.3.0, nothing added to `pyproject.toml` or `uv.lock`): the first test fails fast with `mcp.shared.exceptions.MCPError: Connection closed` (`1 failed in 7.62s`), as the server process exits on the missing `mcp` command.
- **SDK checked (scratch toy server, mcp 2.3.0):** `FastMCP` is now `mcp.server.mcpserver.MCPServer`; the fields are snake case (`is_error`, `structured_content`, `input_schema`; the tests fall back to 1.x camel case); `Field(min_length=13, max_length=13, pattern=...)` puts `maxLength` in the schema; an int code and a missing argument are tool errors; an unknown argument is **ignored** by default (the tests want an error: forbid extras); an unexpected exception reaches the client only as `Error executing tool <name>` without its message (the limit error must name "limit": raise the SDK's `ToolError`); a call refused on its arguments never reaches the tool function, so counting it toward the limit needs a count outside the function.
- **Read-only probe checked (scratch, `mkc_lane_m`, reads only):** the `statements` fixture records `off` for a plain session and `on` after `SET TRANSACTION READ ONLY` and with `execution_options(postgresql_readonly=True)`; the outer result stays readable.
- **Red on the setting missing (4):** `mcp_max_calls_per_session`: 2 `AttributeError` (default, environment), 2 `ValidationError` `extra_forbidden` (positive, 0 and -1).
- **Red on the CLI (2):** `No such command 'mcp'`.
- **Red on the README (3):** its last level-2 heading is "Where to find things", not "MCP server".
- **Green guard (1):** `test_readme_section.py::test_check_readme_still_passes`.

#### Interfaces the tests assume (the development agent may rename one with a reason in the PR body)

- `mkc.mcp_server.catalogue` (imports no `mcp`): `list_operators(engine)`, `get_concept(engine, operator_id, number)`, `compare_by_lbs(engine, code)`, `read_only_session(engine)` (a context manager yielding a `Session` in a read-only transaction; every tool reads through it), `InvalidInput` (a `ValueError`), `ConceptNotFound` (a `LookupError`).
- Outputs: `list_operators` → `{"operators": [{"id", "name", "voltage_level", "url", "concepts"}], "data_notice"}`, the operators with at least one committed record (by the body's `operator`; ruling M10), sorted by id, `concepts` = their committed records; name, voltage level and url are `None` without an `operator` row. As built (development agent): `get_concept` also returns `other_versions` (M12); `InvalidRecord` (a `LookupError`) for an invalid stored body (M13). `get_concept` → `{"operator_id", "number", "title", "lbs": [{"code", "provenance", "condition"}], "citation": {"document", "page"}, "data_notice"}`. `compare_by_lbs` → `{"code", "concepts": [{"operator_id", "number", "title", "provenance", "condition", "citation"}], "data_notice"}`, sorted by operator id, then number. `citation.document` is the `document_hash` column, `page` the body's `source.page`; `data_notice` names "data" and "instruction"; `approved_by` is never sent.
- `mkc.mcp_server.limits`: `CallLimit(max_calls).spend()` raises `CallLimitExceeded` from call `max_calls + 1` on.
- Setting `mcp_max_calls_per_session` (env `MKC_MCP_MAX_CALLS_PER_SESSION`), a positive int; `.env.example` gets the line (`test_config.py` reads the file as it is).
- CLI: `mkc mcp serve`, no `--transport`, `--host` or `--port`. The stdio test starts `python -c "from mkc.cli import app; app()" mcp serve` with `cwd=backend/`.
- Over MCP: exactly the three tools; every string input has `maxLength` in its schema (`code`: 13); an int code, an unknown argument and a missing one are tool errors (the SDK ignores them by default: forbid them); every call counts toward the limit, a refused one too; the error past the limit names "limit".

#### Test changes by the development agent (reasons for the PR body)

- `conftest.py`, `test_catalogue_tools.py::test_list_operators_lists_every_operator_with_a_committed_record_and_its_count` (renamed from `..._every_operator_row_with_its_committed_count`), `test_stdio_server.py::test_the_three_tools_answer_with_citations_over_stdio`: `list_operators` lists only operators with a committed record (ruling M10), so the operator row without one (`QUIET`) is not listed; a new `LISTED` constant names the listed operators.
- `test_catalogue_tools.py::test_compare_by_lbs_lists_each_concept_with_its_own_provenance_and_citation`, `test_stdio_server.py::test_the_three_tools_answer_with_citations_over_stdio` (and the development agent's own M13 test): the expected order of `CODE_A`'s two concepts (Berlin first) contradicted the order the tests and this file state ("sorted by operator id, then number"): `sachsennetze` < `stromnetz-berlin`, so SachsenNetze 3-5 comes first. The assertions follow the stated rule; confirmed by ruling M15.
- New red tests `test_versions_and_invalid.py` (development agent): rulings M10 (an operator without an `operator` row is listed with no details), M12 (newest document by commit time, `other_versions`) and M13 (an invalid stored body is left out and `get_concept` raises `InvalidRecord`).

#### Built (development agent)

- `backend/src/mkc/mcp_server/`: `catalogue.py` (the three tools, `read_only_session`, input checks, M10/M12/M13), `limits.py` (`CallLimit`), `server.py` (`CatalogueServer`, a `MCPServer` subclass whose `call_tool` spends the limit first, then refuses unknown arguments; `build_server`, `serve`).
- `mkc mcp serve` appended at the end of `backend/src/mkc/cli.py`; the setting `mcp_max_calls_per_session` (default 200) in `config.py` and `.env.example`.
- Docs: README section "MCP server" (the last section), runbook "MCP server (MKC-54)" (appended), design rows 222–224 (all used), the backlog's lane M row (the MKC-54 entry already matches the issue).
- Commits over 200 lines (disclose in the PR body; the gate's list): `e6a9673` (452 lines, the test agent's red tests), `f6bf4e6` (240 lines, the new red tests), `43e440f` (217 lines, the catalogue module), `5fc83eb` (254 lines: the mutation pass's gap tests, 229 lines in one new test file, and the lane file).

- **Ready for mutation** (development agent): `59 passed in 22.50s` on `tests/mcp_server` (the lane command); `1037 passed in 387.95s` on `tests/*.py tests/catalogue tests/mcp_server tests/eval/test_eval_cli.py tests/advisor/test_rules_cli.py`; `uv run mypy` `Success: no issues found in 137 source files`; ruff and `ruff format --check` clean; `check_readme`, `check_runbook`, `check_lanes`, `check_agents` exit 0.
- **Gaps for the mutation pass (closed by the mutation pass below):** no test pins the schemas' `additionalProperties: false`, or that a call to an unknown tool name counts toward the limit (decision 223 states both).

### For the status doc (MKC-54)

- MKC-54 (lane M, wave 14): read-only MCP server `mkc mcp serve` (stdio only, not deployed) with `list_operators`, `get_concept`, `compare_by_lbs`; read-only transactions; per-session call limit `MKC_MCP_MAX_CALLS_PER_SESSION` (200); new dependency `mcp==2.3.0`; decisions 222–224; no live call, no spend, no migration.

#### Mutation pass (MKC-54, test agent)

- **Base:** `30c0169`; mutants applied by hand to `backend/src/mkc/mcp_server/` one at a time, the lane command run on `tests/mcp_server`, then `git checkout -- <file>`; no mutant committed; `git diff 30c01690 -- backend/src` empty.
- **Tried 27, killed 15 by the first suite, survived 12; all 12 killed by the gap tests (0 left).**
- **Killed by the first suite (15):** no `SET TRANSACTION READ ONLY`; empty string accepted; `\d` for `[0-9]`; `match` for `fullmatch`; invalid records counted; operators unsorted; newest by id only; `other_versions` off by one; operator filter dropped; operator fallback of an invalid body dropped; body's `source.document` as citation; `data_notice` dropped from `compare_by_lbs`; `CallLimit` `>=` for `>`; unknown-argument check off; limit error text without "limit".
- **Survived, then killed by a gap test (12), all accepted as gaps that matter:** `_text` `>=` for `>` (bound off by one); newest among valid records only (ruling M16); `compare_by_lbs` sort number before operator; sort without the document; `CallLimit(0)` allowed; the `additionalProperties: false` loop removed; `spend()` only for known tools (unknown tool name not counted); `spend()` after the unknown-argument check; `InvalidRecord` not turned into a `ToolError` (the client gets the SDK's generic text, not the M13 message); `read_only_hint=False`; `operator_id` schema `maxLength` 10 000; the code's `pattern` removed from the schema.
- **Gap tests (new file `backend/tests/mcp_server/test_mutation_gaps.py`, 17 tests, the server in process with the SDK's `mcp.Client`):** schemas (`additionalProperties: false`, min and max lengths, pattern), read-only annotations, a refused call (unknown tool, unknown argument, bad value) uses up a call at limit 1, the unknown argument is named, `list_operators` with no arguments sent, the catalogue's error messages over MCP, ruling M16, the 64/65 and 32/33 bounds, `CallLimit(0)` and `(-1)`, the two sort orders. Each re-applied survivor turns one of them red.
- **Probe, no bug:** a call with no `arguments` reaches `call_tool` as `{}` (the SDK passes `params.arguments or {}`), so `set(arguments)` is safe; pinned by a gap test.
- **Question for the coordinator (answered by ruling M18):** an invalid older version under a valid newest one counts in `other_versions`; now pinned by `test_other_versions_counts_an_invalid_older_record_too`.
- **After the pass:** `76 passed in 24.63s` on `tests/mcp_server` (the lane command); `ruff check` `All checks passed!` and `ruff format --check` `8 files already formatted` on `tests/mcp_server`.

- **Gate and PR (development agent):** gate on `ad3dce2`: `pre-PR gate: all steps passed`, pytest `4305 passed, 5 skipped, 24 deselected, 7 warnings in 713.80s` (the first gate on `9b5d80e` failed only on markdownlint in this file). Pushed; PR opened 06.12.2026 16:32 (GitHub `createdAt` 15:32:22Z), assignee `qamran`; #54 set to `Testing`.
- **Gate after the docs-drift fixes (development agent):** full gate on `ff9cdc3`: `pre-PR gate: all steps passed`, pytest `4306 passed, 5 skipped, 24 deselected, 7 warnings in 699.55s` (one more test: `test_server_instructions.py`).

## Next steps

1. The coordinator: docs-drift pass, then the review agent once `gh pr checks` is green.

## Recent log

- **06.12.2026 23:06** MKC-526: rule 9 names the coordinator's board helper (scratchpad `board.sh`), no local path (lane agent).
- **06.12.2026 17:18** The coordinator merged `main` (`77b7d25`, PR #517, MKC-60) into this branch as `15a1b206` (decision 200 (4); the only conflict, design section 18, kept both sides in number order: 222–224, then 228–230); a full gate follows (development agent).
- **06.12.2026 17:02** Full gate on `ff9cdc3` passed: pytest `4306 passed, 5 skipped, 24 deselected, 7 warnings in 699.55s`; next a docs-only gate on this commit, the push and the PR #516 body update (development agent).
- **06.12.2026 16:38** Docs-drift fixes: `INSTRUCTIONS` and the README say `get_concept` and `compare_by_lbs` cite, every answer carries `data_notice`; decision 224 (1): `list_operators` counts every valid committed record; this file: the over-200 list is the gate's (`b512bf3` has 172 lines, `5fc83eb` 254), the 16:03 log line says 254, the ready-for-mutation notes moved out of "For the status doc"; `78 passed in 23.51s` on `tests/mcp_server`; the gate waits for the slot (development agent).
- **06.12.2026 16:38** Docs-drift pass on PR #516 (coordinator): red test `test_server_instructions.py` (the server instructions claim every answer cites; `list_operators` cites nothing): `1 failed` (development agent).
- **06.12.2026 16:32** Gate on `ad3dce2` passed (pytest `4305 passed, 5 skipped, 24 deselected, 7 warnings in 713.80s`); pushed; PR opened 16:32 (`createdAt` 15:32:22Z); #54 to `Testing` (development agent).
- **06.12.2026 16:19** Gate 1 on `9b5d80e` failed only on markdownlint (this file: MD032, MD022, MD038; pytest `4305 passed, 5 skipped, 24 deselected, 7 warnings`); fixed (development agent).
- **06.12.2026 16:05** Gate slot granted: ruling M18 added and pinned (`test_other_versions_counts_an_invalid_older_record_too` passes; a sabotage counting only valid records turns it red); decisions 222 (M17: `mcp` a main dependency) and 224 (M18) updated; design section 19 "12. MCP" says the server is built; docs-fresh pass: README and row 222 say the public demo serves the approved records (development agent).
- **06.12.2026 16:03** Mutation pass commit `5fc83eb` (254 lines; first written as 250, corrected by the development agent after the coordinator's docs-drift pass) added to the list of commits over 200 lines (test agent).
- **06.12.2026 16:03** Mutation pass done: 27 mutants tried, 15 killed, 12 survived, all 12 killed by 17 gap tests in `test_mutation_gaps.py`; `76 passed in 24.63s` on `tests/mcp_server`; rulings M15–M17 copied in; no bug found (test agent).
- **06.12.2026 15:44** Ready for mutation: `59 passed in 22.50s` on `tests/mcp_server`; neighbouring suites `1037 passed in 387.95s`; README and design row 222 say exactly which operator facts are sent (development agent).
- **06.12.2026 15:37** Docs written: README section "MCP server", runbook "MCP server (MKC-54)", design rows 222–224, the backlog's lane M row; `check_readme`, `check_runbook`, `check_lanes`, `check_handoff` and `check_agents` exit 0 (development agent).
- **06.12.2026 15:35** `mkc.mcp_server.server` and `mkc mcp serve` built: `3 failed, 56 passed in 23.02s` on `tests/mcp_server` (the 3: the README section, next); `mkc mcp serve` with empty stdin exits 0 and writes 0 bytes to stdout (development agent).
- **06.12.2026 15:33** `CallLimit` and the setting `mcp_max_calls_per_session` (default 200) with its `.env.example` block: `32 passed`, 2 failed (the CLI, next) on `test_limits_and_cli.py` and `tests/test_config.py` (development agent).
- **06.12.2026 15:33** `mkc.mcp_server.catalogue` built: `43 passed in 4.57s` on `test_catalogue_tools.py` and `test_versions_and_invalid.py`; mypy and ruff clean (development agent).
- **06.12.2026 15:33** `compare_by_lbs` order: the assertions follow the stated sort (operator id, then number); SachsenNetze 3-5 before Berlin 4.4 (development agent).
- **06.12.2026 15:29** Tests changed for ruling M10 and new red tests for M10, M12 and M13 (`test_versions_and_invalid.py`): `58 failed, 1 passed in 16.38s` on `tests/mcp_server` (development agent).
- **06.12.2026 15:28** Development agent started: rulings M9–M14 copied in; no sub-issues (one item); `mcp==2.3.0` added with `uv add` (ruling M2).
- **06.12.2026 15:25** Red head `cf1dfa7`: `49 failed, 1 passed in 4.73s` on `tests/mcp_server`; SDK and read-only probe findings recorded (test agent); the development agent is next.
- **06.12.2026 15:24** Red tests fixed for `mcp` 2.3.0 (the latest stable; snake-case fields with a 1.x fallback) after a trial run with `uv run --with mcp` (no dependency added); the tables test asserts that SELECTs were captured (test agent).
- **06.12.2026 15:19** Red head `51b9622`: `49 failed, 1 passed in 5.26s` on `tests/mcp_server` (test agent); the development agent is next.
- **06.12.2026 15:18** Red tests 3 of 3 committed: `test_stdio_server.py` (the server over stdio with the SDK client; test agent).
- **06.12.2026 15:18** Red tests 2 of 3 committed: `test_limits_and_cli.py` (call limit, its setting, `mkc mcp serve`) and `test_readme_section.py` (the README's last section; test agent).
- **06.12.2026 15:18** Red tests 1 of 3 committed: `backend/tests/mcp_server/conftest.py` (seeding) and `test_catalogue_tools.py` (the three tools in process, inputs, read-only sessions; test agent).
- **06.12.2026 15:18** Lane M started: this file made from `handoff/TEMPLATE.md` with the brief's rules and rulings M1–M8 (test agent).
