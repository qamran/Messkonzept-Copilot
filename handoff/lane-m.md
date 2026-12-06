# Lane M: MCP server (wave 14: MKC-54 read-only MCP server for the catalogue)

**Last updated:** 06.12.2026, 15:24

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
9. Board: each agent moves only its own ticket and sub-issues; everything assigned to `qamran`. Board helper: `bash C:/Users/qamra/AppData/Local/Temp/claude/s/847076706189/scratchpad/board.sh <issue> "<Status>"`.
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

## In progress

### MKC-54 (`#54`, `In progress`)

- **Scope:** feature 76. Success criteria: the tools `list_operators`, `get_concept`, `compare_by_lbs`, read-only; security notes (confused deputy, rate limits) in the README; tested with an MCP client.
#### Red tests (MKC-54, test agent)

- **Red head:** `51b9622` (red commits `e6a9673`, `e0afd73`, `51b9622`). `e6a9673` has 452 insertions (over 200 lines: disclose in the PR body).
- **Command:** from `backend/`, `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_m uv run pytest tests/mcp_server -q -p no:cacheprovider`: `49 failed, 1 passed in 5.26s`. `uv run ruff check` and `ruff format --check` on `tests/mcp_server` pass.
- **Database:** "against `mkc_lane_m`" (M6) is read as "against the Postgres server in `DATABASE_URL`": the root `db_url` fixture makes a throwaway `mkc_test_<random>` database there, `engine` migrates and empties it, and the stdio test passes its URL to the server subprocess. The lane database itself is never seeded or emptied (CI has no `mkc_lane_m`).
- **Red on `mkc.mcp_server` missing (36):** `test_catalogue_tools.py` (34: outputs, citations, data notice, only committed records, strict inputs, read-only sessions, tables read) and `test_limits_and_cli.py`'s two `CallLimit` tests.
- **Red on the `mcp` SDK missing (4):** `test_stdio_server.py` (`ModuleNotFoundError: No module named 'mcp'`); once `mcp` is a dependency they fail on the missing `mcp serve` command.
- **Red on the setting missing (4):** `mcp_max_calls_per_session` (default, environment, positive: `extra_forbidden` or no attribute).
- **Red on the CLI (2):** `No such command 'mcp'`.
- **Red on the README (3):** its last `## ` heading is "Where to find things", not "MCP server".
- **Green guard (1):** `test_readme_section.py::test_check_readme_still_passes`.

#### Interfaces the tests assume (the development agent may rename one with a reason in the PR body)

- `mkc.mcp_server.catalogue` (imports no `mcp`): `list_operators(engine)`, `get_concept(engine, operator_id, number)`, `compare_by_lbs(engine, code)`, `read_only_session(engine)` (a context manager yielding a `Session` in a read-only transaction; every tool reads through it), `InvalidInput` (a `ValueError`), `ConceptNotFound` (a `LookupError`).
- Outputs: `list_operators` → `{"operators": [{"id", "name", "voltage_level", "url", "concepts"}]}`, every `operator` row sorted by id, `concepts` = its committed records (by the body's `operator`). `get_concept` → `{"operator_id", "number", "title", "lbs": [{"code", "provenance", "condition"}], "citation": {"document", "page"}, "data_notice"}`. `compare_by_lbs` → `{"code", "concepts": [{"operator_id", "number", "title", "provenance", "condition", "citation"}], "data_notice"}`, sorted by operator id, then number. `citation.document` is the `document_hash` column, `page` the body's `source.page`; `data_notice` names "data" and "instruction"; `approved_by` is never sent.
- `mkc.mcp_server.limits`: `CallLimit(max_calls).spend()` raises `CallLimitExceeded` from call `max_calls + 1` on.
- Setting `mcp_max_calls_per_session` (env `MKC_MCP_MAX_CALLS_PER_SESSION`), a positive int; `.env.example` gets the line (`test_config.py` reads the file as it is).
- CLI: `mkc mcp serve`, no `--transport`, `--host` or `--port`. The stdio test starts `python -c "from mkc.cli import app; app()" mcp serve` with `cwd=backend/`.
- Over MCP: exactly the three tools; every string input has `maxLength` in its schema (`code`: 13); an int code, an unknown argument and a missing one are tool errors (FastMCP ignores extra arguments by default: forbid them); every call counts toward the limit, a refused one too; the error past the limit names "limit".

## Next steps

1. Development agent: build `mkc.mcp_server` and `mkc mcp serve` until the tests are green; add `mcp` to `backend/pyproject.toml`; then "ready for mutation" (M8).

## Recent log

- **06.12.2026 15:24** Red tests fixed for `mcp` 2.3.0 (the latest stable; snake-case fields with a 1.x fallback) after a trial run with `uv run --with mcp` (no dependency added); the tables test asserts that SELECTs were captured (test agent).
- **06.12.2026 15:19** Red head `51b9622`: `49 failed, 1 passed in 5.26s` on `tests/mcp_server` (test agent); the development agent is next.
- **06.12.2026 15:18** Red tests 3 of 3 committed: `test_stdio_server.py` (the server over stdio with the SDK client; test agent).
- **06.12.2026 15:18** Red tests 2 of 3 committed: `test_limits_and_cli.py` (call limit, its setting, `mkc mcp serve`) and `test_readme_section.py` (the README's last section; test agent).
- **06.12.2026 15:18** Red tests 1 of 3 committed: `backend/tests/mcp_server/conftest.py` (seeding) and `test_catalogue_tools.py` (the three tools in process, inputs, read-only sessions; test agent).
- **06.12.2026 15:18** Lane M started: this file made from `handoff/TEMPLATE.md` with the brief's rules and rulings M1–M8 (test agent).
