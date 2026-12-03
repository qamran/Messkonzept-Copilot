# Lane F: Catalogue, comparison view and public demo

**Last updated:** 03.12.2026, 19:42

Only this lane's agents write this file; the coordinator keeps `HANDOFF.md`. Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-41` (catalogue and comparison view, feature 59; done, PR #330), `MKC-43` (public read-only demo, feature 61; wave 11)
- **Branch and worktree:** `mkc-43-public-demo` in `mkc-lanes/lane-f`, cut from `main` `1371dae`; lane DB `mkc_lane_f`
- **Owns (MKC-43 grants):** `backend/src/mkc/api/public.py`; one `include_router` line in `backend/src/mkc/api/app.py`; one append block in `backend/src/mkc/config.py` and `.env.example` (rate limit and its settings); one `mkc demo` block at the end of `backend/src/mkc/cli.py`; `frontend/src/pages/demo/`, a public fetch helper `frontend/src/lib/publicApi.ts`, one route block in `frontend/src/App.tsx`; one README line; tests in `backend/tests/public/` and the frontend tests. Read-only: `mkc/advisor/`, `mkc/api/catalogue.py`.
- **Decision numbers:** 155 to 157 (MKC-43); MKC-41 used 118 and 119, 120 not used
- **Status doc:** never edited by a lane (decision 142); the lane's state and its facts for the coordinator's status-doc section go in this file

## In progress

### MKC-43 (`#43`, public read-only demo)

- **State:** the test agent's red tests are committed (`923f4e3` to `663d2db`; the lane file in `456fdad` and the commit after `663d2db`), not pushed. Next: the development agent (sub-issues, build, gate, PR).

#### Coordinator rulings (03.12.2026)

1. Visitors use the demo without signing in, at zero LLM cost. Public API routes under one prefix (`/api/public/...`) in a new `backend/src/mkc/api/public.py`: the catalogue (approved records only, read-only), the comparison view's data, precomputed advisor examples, and nothing that writes. The ticket's named tests: `test_public_routes_make_no_model_calls` (a ModelClient/EmbeddingClient/DecisionClient spy: zero calls across every public route), `test_public_routes_rate_limited` (a per-client limit, 429 after it; the limit from a setting; read the client address safely behind the Traefik proxy), `test_public_routes_are_read_only` (no POST/PUT/PATCH/DELETE under the prefix; no DB write).
2. Precomputed advisor examples: a fixed list of example sites whose results come from the deterministic matching (rule table, catalogue, citations) with no model call, stored in a table or a data file and served as they are. A CLI command (one `mkc demo ...` block in `cli.py`) builds them with no model call; the coordinator runs it in production after the deploy. No explanation text that would need a model.
3. Frontend: public pages without sign-in (e.g. `/demo`), showing the catalogue, the comparison, the examples and a "how it works" panel (the pipeline: fetch, extract, human approval, catalogue, advisor; plain English). One route block in the router, a new `frontend/src/pages/demo/` folder, a public fetch helper that sends no token.
4. README: one line linking the demo (the success criterion); check `scripts/check_readme.py` still passes.
5. Grants: `mkc/api/public.py`, one `include_router` line in `app.py`, an append block in `config.py`/`.env.example` (rate limit), the `mkc demo` CLI block, the frontend files above, one README line, tests in `backend/tests/api/` (or a new `backend/tests/public/`) and frontend tests. Read-only use of `mkc/advisor/` and `mkc/api/catalogue.py`. Decisions 155 to 157. A migration (a table for the examples) only with the coordinator's go; a data file is preferred.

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

Red run (03.12.2026, 19:39, on `663d2db`; `DATABASE_URL=postgresql://mkc:mkc@127.0.0.1:5433/mkc_lane_f`):

- `uv run pytest tests/public --collect-only -q`: `36 tests collected` (routes 16, rate limit 11, examples 7, README 2).
- `uv run pytest tests/public -q`: `29 failed, 7 passed in 10.38s`. Reasons: the routes give 404 (no `/api/public` router; `public_paths` is empty); `mkc demo build` exits 2 (no `demo` command); the README has no demo link; the settings `public_rate_limit_per_minute` and `trusted_proxies` do not exist. The 7 passing: `test_check_readme_still_passes`, `test_no_admin_route_is_public`, `test_the_write_detector_sees_a_seed`, `test_the_model_spy_sees_a_client_being_built`, `test_the_spy_and_detector_stay_silent_on_the_signed_in_catalogue`, `test_the_signed_in_catalogue_still_needs_a_token` (2).
- `npx vitest run`: `Test Files  3 failed | 86 passed (89)`, `Tests  1 failed | 449 passed (450)`. Reasons: `Failed to resolve import "./publicApi"`, `Failed to resolve import "./DemoPage"`, `Unable to find role="heading" and name /demo/i`.
- `ruff check` and `ruff format --check` on `tests/public` pass; `mypy` reports nothing in `tests/public`; `eslint` on the new frontend files passes; `tsc -b` reports only the two missing modules.
- Not run against a throwaway implementation: writing a stub into the worktree was refused (the test agent writes no production code), so satisfiability rests on reading the code.
- `python scripts/commit_report.py origin/main`: over 200 lines, to disclose in the PR: `923f4e3` 291 lines and `d1a7310` 219 lines (test files).

#### Pinned interfaces

- `mkc.api.public`, included by `create_app`; routes under `/api/public`, GET only, no sign-in: `GET /api/public/catalogue` and `GET /api/public/comparison` (the same JSON as `GET /api/catalogue` and `GET /api/catalogue/comparison`), `GET /api/public/examples` (`{"examples": [...]}`, an empty list before the first build). No path parameters under the prefix.
- Settings (environment, appended to `config.py`): `public_rate_limit_per_minute` (`MKC_PUBLIC_RATE_LIMIT_PER_MINUTE`, a positive default), `trusted_proxies` (`MKC_TRUSTED_PROXIES`, comma-separated addresses or CIDR ranges, default empty), `demo_examples_file` (`MKC_DEMO_EXAMPLES_FILE`). The limiter reads the limit from the `Settings` given to `create_app`, keeps its counter per app and per client over all public routes, answers 429 over it, and leaves every other route alone.
- Client address: the TCP peer; only a peer inside `trusted_proxies` makes the app read `X-Forwarded-For`, from the right, taking the first address that is not a trusted proxy.
- `mkc demo build [--sites FILE]`: a YAML list of `{id, title, facts}`; writes `{"examples": [{id, title, facts, recommendation}]}` to `demo_examples_file`; `recommendation` is `recommend_site(session, facts)` as JSON; exit 0, or 2 for a bad sites file (nothing written); no model client, no DB write. Without `--sites`: the shipped default list (at least 3, unique ids, catalogue operators only, fixed).
- Frontend: `src/lib/publicApi.ts` exports `publicFetch(path)`, `fetchPublicCatalogue()`, `fetchPublicComparison()`, `fetchPublicExamples()` (the `examples` array) and the type `DemoExample`; `src/pages/demo/DemoPage.tsx` exports `DemoPage` (no props); the route `/demo` in `App.tsx`, outside `RequireAdmin`.
- README: a Markdown link to `https://messkonzept-copilot.vercel.app/demo`.

#### For the development agent

- `mkc.api.catalogue` is read-only for this lane: reuse its record reading and response models, do not edit it.
- uvicorn runs without `--forwarded-allow-ips` (`backend/Dockerfile`), so `request.client.host` is the Traefik pod. The k3s pod range is `10.42.0.0/16`. `TestClient(app, client=(host, port))` sets the peer.
- Keep the limiter state inside `create_app` (a router factory such as `runs_page.build_router(settings)`), not module-global: the tests build many apps.
- The examples route may read the file when called or when the app is built: the tests write it before they build the app. `Recommendation` already carries the deterministic explanation (decision 111); `legal_reasons` stays null.
- The default sites can be a data file or a constant in `public.py`; the CLI runs in the production image, so a data file must be shipped there.
- The page and App tests mock `@/lib/api` with `apiFetch` only: `publicApi.ts` may import nothing else from it. A concept's code and its marker sit in the concept's list item.
- The demo page may reuse `components/catalogue/ComparisonTable` and `OperatorConcepts` read-only; no nav link (not granted).

#### Open questions for the coordinator

1. Storage of the built examples: a file written by `mkc demo build` inside a pod is lost on restart or redeploy, and only the pod that ran the build would see it. A data file baked into the image (built from the production catalogue and committed) or a table (migration 0022) would survive. The tests pin the file setting; a table would change only the storage assertions of `test_demo_examples.py`.
2. `MKC_TRUSTED_PROXIES` in production needs a Helm value (`deploy/`), outside this lane's grants. Without it every visitor behind Traefik shares one bucket (safe, but a stricter limit).
3. A default sites data file needs a `COPY` in `backend/Dockerfile`, also outside the grants (a constant in `public.py` avoids it).
4. Which operators have approved records in production (MKC-41's fixtures note only Berlin)? The default list is pinned to catalogue operators only, not to both; an example of an operator without records would show "none".

## Next steps

1. Development agent: sub-issues, build `mkc/api/public.py`, the settings, the `mkc demo` block, the frontend, the README line; decisions 155 to 157; gate and PR.
2. Test agent: mutation pass (at most 20 mutants) after the build.

## Recent log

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
