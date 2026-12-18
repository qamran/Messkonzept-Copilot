# Messkonzept-Copilot

**Turing College showcase:** [showcase.turingcollege.com/project/8739649b-3bbf-4ff1-81dd-c0e2ed6c21c0](https://showcase.turingcollege.com/project/8739649b-3bbf-4ff1-81dd-c0e2ed6c21c0)

**Try it:** the [public demo](https://messkonzept-copilot.vercel.app/demo) (no sign-in, no model call) and the in-app showcase page [How it's built](https://messkonzept-copilot.vercel.app/about).

**Paid model calls are off since the review (18.12.2026):** the paid model keys (OpenRouter, Anthropic, Meta) were removed from production. The public demo, the catalogue and sign-in still work. The advisor runs on the free Gemini key: it reads and checks the site facts and recommends the concept with its LBS code and page, but the legal reasons and "Ask why" show "unavailable" (the law search runs through OpenRouter only). Extraction runs can't call a model. The free tier may use its inputs for training, so describe only made-up sites.

Every German grid operator publishes its own catalogue of metering concepts (Messkonzepte) as a PDF, with its own numbering, so the same household setup can be "4.4" at Stromnetz Berlin and "3-5" at SachsenNetze, and wrong choices delay grid connections. It is for metering (MSB) and grid (VNB) staff and energy-IT teams who work across grid areas, and for installers who want a pre-check: the right concept the first time means fewer returned applications and delayed connections. Messkonzept-Copilot is a hand-built agent harness that reads these PDFs and turns each concept into a structured record keyed by the one shared language, the BDEW code list of Lokationsbündelstrukturen (LBS), with page citations. Code reads the tables, a vision model reads the diagrams, the harness checkpoints every step so a run resumes after a crash, and a person approves every record before it enters the catalogue. A site advisor then matches a household site (PV, battery, heat pump, wallbox) to the operator's concept, with the LBS code, the cited pages and the legal reasons. It is the capstone project for the Turing College AI Engineering course (Case 5, agent harness), measured with nine evals against a simple loop without checkpoints.

- **Security and privacy notes:** [docs/101220262258-security-and-privacy.md](docs/101220262258-security-and-privacy.md)
- **Demo script:** [docs/101220262258-demo-script.md](docs/101220262258-demo-script.md)
- **Presentation outline:** [docs/101220262258-presentation.md](docs/101220262258-presentation.md)
- **Runbook** (deploy, rollback, restore drill, worker lease): [docs/251120261645-runbook.md](docs/251120261645-runbook.md)

## Where to find things

The code lives in [qamran/Messkonzept-Copilot](https://github.com/qamran/Messkonzept-Copilot) (home). The Turing College submission repo has the same code up to the review and is no longer updated since 18.12.2026; later commits are in the home repo only. Tickets exist only in the home repo.

**For reviewers:** the Turing College submission repo is a code-only mirror, frozen at the review: the same commits, without issues, pull requests or workflow runs. The project's process lives in the home repo, which is public:

- **Pull requests with their review verdicts** (each code PR has a review comment before its merge): [closed pull requests](https://github.com/qamran/Messkonzept-Copilot/pulls?q=is%3Apr+is%3Aclosed)
- **CI and CD runs** (GitHub Actions: tests, docs checks, the eval gate, image build, the kind smoke test, and the gated production deploy): [Actions](https://github.com/qamran/Messkonzept-Copilot/actions)
- **The ticket board and the tickets:** below

- **Board** (ticket status): [https://github.com/users/qamran/projects/1](https://github.com/users/qamran/projects/1)
- **Tickets** (`MKC-<n>`, issue number = key): [https://github.com/qamran/Messkonzept-Copilot/issues](https://github.com/qamran/Messkonzept-Copilot/issues)
- **Design doc:** [docs/superpowers/specs/241120261330-messkonzept-copilot-design.md](docs/superpowers/specs/241120261330-messkonzept-copilot-design.md)
- **Architecture Decision Records:** [docs/adr/](docs/adr/)
- **Agent rules:** [AGENTS.md](AGENTS.md); the lane restart files are in [handoff/](handoff/); the coordinator's `HANDOFF.md` is kept outside git (decision 282)
- **Project status:** [docs/241120261430-project-status.md](docs/241120261430-project-status.md)
- **Eval reports:** [eval/reports/](eval/reports/); the changes they caused: [eval/iterations.md](eval/iterations.md)
- **Messkonzept vocabulary** (meter purposes, directions, component kinds): [docs/011220261446-messkonzept-vocabulary.md](docs/011220261446-messkonzept-vocabulary.md)
- **Course brief:** [AE.CAP_afa.md](AE.CAP_afa.md)

Every commit message starts with its ticket key (`MKC-<n>: …`), so each commit in either repo leads back to its ticket.

## Architecture

```mermaid
flowchart TB
  visitor["Public visitor"] --> demo["Public demo /demo (no sign-in, no model call)"]
  user["Signed-in user or admin"] --> fe["React frontend on Vercel (Clerk sign-in)"]
  demo --> api
  fe -- "HTTPS, Clerk token" --> api["FastAPI API on k3s (Oracle VM)"]
  api -- "start runs, approvals" --> db[("Supabase Postgres + pgvector")]
  worker["Harness worker on k3s (1 replica): lease, tool loop, checkpoints, limits, traces"] --> db
  worker -- "fetch allow-listed PDFs" --> ops["Operator websites"]
  worker --> store[("Supabase Storage, private: PDFs, renders")]
  api --> advisor["Site advisor: rules engine, citations check, RAG retriever, decision layer"]
  advisor --> db
  worker --> mc["ModelClient (LangChain plumbing)"]
  advisor --> mc
  mc --> providers["OpenRouter (default), Meta API, Gemini, Claude API (E6 judge and its calibration grading)"]
  worker -- "metadata only" --> lf["Langfuse traces"]
  backup["Nightly backup CronJob"] --> oci[("Oracle Object Storage, 14 days")]
  db --> backup
```

- **Extraction (the harness workflow):** code fetches and segments a PDF into one item per concept. Per item, the model runs a tool loop with six item tools (`extract_text`, `extract_tables`, `render_region`, `read_diagram`, `validate_draft`, `save_draft`). Harness code queues each draft for approval; a person approves, edits or rejects it; the worker commits approved records to the catalogue.
- **The harness is our own code** (ADR 001): the loop, the allow-list, checkpoints after every turn, resume, idempotency keys, limits (steps, time, cost, retries), approvals and traces. LangChain is used only for chat models, tool schemas and structured output. A "baseline" mode switches the durable parts off, for the E4 comparison.
- **Site advisor:** a model extracts the site facts from free text; code maps them to LBS structures, filters the operator's approved concepts and checks every citation. Legal reasons and "ask why" come from a hybrid retriever (keyword and vector) over the law texts and the catalogues; a model reranks the "ask why" passages (decision 338).
- **Stack:** Python 3.12, FastAPI, Pydantic, SQLAlchemy and Alembic, pdfplumber and pypdfium2; React, Vite, TypeScript and shadcn/ui; Postgres with pgvector on Supabase; Helm on k3s; GitHub Actions for CI and CD.
- **Details:** the design doc's section 6 (architecture), section 8 (the extraction workflow) and section 13 (deployment).

## How to run

**Locally** (needs Docker, [uv](https://docs.astral.sh/uv/) and Node 24):

1. The whole stack (database, API, worker, frontend): `docker compose up --build` (`compose.yaml`); `bash scripts/compose_smoke.sh` checks it. The backend reads optional settings from `backend/.env`; every variable is listed in `.env.example`.
2. Backend only: start the database with `docker compose up -d db`, then `cd backend && uv sync && uv run pytest`. Model keys are needed only for live calls; tests use replays and fakes.
3. Frontend only: copy `frontend/.env.example` to `frontend/.env.local`, fill it in, then `cd frontend && npm ci && npm test` (or `npm run dev`).
4. An extraction run: `cd backend && uv run mkc run start --operator stromnetz-berlin --inline` (needs a model key; see the runbook's "Baseline, faults and the CLI").
5. Kubernetes: the Helm chart is in `deploy/helm/mkc/`; `bash scripts/kind_smoke.sh` installs it on a throwaway kind cluster (needs Docker, kind, Helm and kubectl).

**Before a commit:** install the local hooks with `uvx pre-commit install` (it writes only `.git/hooks/pre-commit`). Never run `pre-commit install --hook-type commit-msg`: it moves the hand-written `commit-msg` hook to `commit-msg.legacy` and every commit fails (AGENTS.md "Commits").

**In production:** CI (`.github/workflows/ci.yml`) runs on every PR and pushes the backend image to GHCR from `main`. CD (`.github/workflows/cd.yml`) then deploys the backend to k3s and the frontend to Vercel, each after an approval in the protected `production` environment, with a smoke test and an automatic rollback. Deploy, rollback, the restore drill and every setting are in the [runbook](docs/251120261645-runbook.md).

## Results

The final numbers come from the live evaluation in production on 11.12.2026 (MKC-365, which carries MKC-53's re-run of E3 and E5), on the eval database, with the models in production that day (GPT-6 Luna for extraction, GPT-6 Sol for LBS reasons) and the final extraction contract. The bake-off then moved the LBS reasons to Grok 4.5, and the user moved `facts` and `explain` to GPT-6.1 Terra (decision 339). The same day a second live run (J6, Berlin run 36) measured the switched models: where a role changed, the table shows that "after" with the "before" beside it. A third live job (J7) repeated the Berlin extraction three more times and the judged E7 pass twice more, so E1 and E7 also show the mean and range over the repeats (decision 341). Every result names its report in `eval/reports/`. Which model each role uses, and why, is in the [model-choice doc](docs/111220261328-model-choice.md).

### Final results

| Eval | What it measures | Split and set | Result | Report |
|---|---|---|---|---|
| E1 | extraction accuracy: exact match per record, precision and recall per field | Berlin test, 13 | exact match 0.923 (12 of 13); applications recall 0.946; every other precision and recall 1.000 (dev, 6: exact match 1.000, see note 1). Over five runs of the same model (run 30, J6, J7's three): exact match mean 0.892, range 0.846 to 0.923; dev 1.000 in every run (note 5) | [`11122026121526-e1.md`](eval/reports/11122026121526-e1.md), dev [`11122026104753-e1.md`](eval/reports/11122026104753-e1.md); repeats: J6 [`11122026142756-e1.md`](eval/reports/11122026142756-e1.md), J7 [`11122026173945-e1.md`](eval/reports/11122026173945-e1.md), [`11122026175102-e1.md`](eval/reports/11122026175102-e1.md), [`11122026180250-e1.md`](eval/reports/11122026180250-e1.md) |
| E2 | LBS inference with printed codes masked: top-1, top-2, recall, mean set size | Berlin test, 13 | recall 0.846; mean set size 2.846; top-1 0.000, top-2 0.077 (see Limitations). After, with Grok 4.5 writing the reasons: the same numbers and the same result in every case, because code computes the candidate set and the model only writes the reasons (decision 106 (2)) | J6 [`11122026135236-e2.md`](eval/reports/11122026135236-e2.md), before [`11122026100845-e2.md`](eval/reports/11122026100845-e2.md) |
| E3 | site advisor: top-1 concept, LBS, citation validity, questions; judged explanations | Berlin test, 12 scenarios | facts given: top-1 concept 0.750, LBS 0.778, citation validity 1.000, questions 1.000. Facts taken from the scenario text: top-1 0.667, LBS 0.667, question precision 0.188, both before (Gemini 3.8 Flash) and after (GPT-6.1 Terra): the switch bought no measured gain on these sets (notes 2 and 3) | [`11122026121040-e3.md`](eval/reports/11122026121040-e3.md), from text: before [`11122026121245-e3.md`](eval/reports/11122026121245-e3.md), after [`11122026135513-e3.md`](eval/reports/11122026135513-e3.md) |
| E4 | harness vs simple loop: completion, cost, repeated side effects, recovery time | GPT-6 Luna, 3 Berlin items, 6 fault plans, full and baseline mode (12 runs) | every run completed 3 of 3 items. The harness (full mode) passed all 6 plans with 0 repeated side effects; the simple loop (baseline) failed `kill_during_approval` with 1 repeated `save_draft`. Recovery time in s, full vs baseline: tool timeout 10.926 vs 9.177, rate limit 3.307 vs 3.168, malformed reply 2.275 vs 1.119, kill at a turn 66.053 vs 65.589, kill during approval 43.658 vs 65.784. No-fault overhead of full mode: +9.193 s, +EUR 0.005, +3 steps (note 6) | [`11122026172438-e4.md`](eval/reports/11122026172438-e4.md) |
| E5 | safeguards: injection, disallowed URL, invalid or unknown tool calls, over-limit runs | 11 cases | 11 of 11 passed, with a scripted attacker that obeys every injection (the worst case); no case calls a live model | [`11122026100846-e5.md`](eval/reports/11122026100846-e5.md) |
| E6 | model comparison per role: accuracy vs cost vs latency | Berlin dev, 6 | GPT-6 Luna on the final contract: exact match 1.000, field F1 1.000 (note 1); the blind judge's share of correct fields 0.981. The judge agrees with 9 of 12 calibration labels (`e6_judge.v3`) | [`11122026104815-e6.md`](eval/reports/11122026104815-e6.md), [judge](eval/reports/11122026104815-e6-judge.md), [calibration](eval/reports/11122026085115-e6-judge.md) |
| E7 | RAG: precision@k and recall@k (hybrid, vector, keyword); faithfulness, relevancy | test, 7 questions (6 scored) | precision@1: hybrid 0.167, with the reranker 1.000; recall@5: 0.694 and 0.806. Judged answers, floor 0.4, 5 of 7 answered: after (GPT-6.1 Terra, with the reranker) faithfulness 0.960, relevancy 0.500, context precision 1.000; before (Gemini 3.5 Flash-Lite, no reranker) 1.000, 0.656, 0.584. Over three judged passes after (J6, J7's two): faithfulness mean 0.927 (0.871 to 0.960), relevancy 0.560 (0.500 to 0.680), context precision 0.980 (0.951 to 1.000), reranked precision@1 0.889 (0.833 to 1.000) (notes 3 and 4) | [`11122026123220-e7.md`](eval/reports/11122026123220-e7.md), judged: after [`11122026143909-e7.md`](eval/reports/11122026143909-e7.md), J7 [`11122026173353-e7.md`](eval/reports/11122026173353-e7.md), [`11122026174251-e7.md`](eval/reports/11122026174251-e7.md), before [`11122026123357-e7.md`](eval/reports/11122026123357-e7.md) |
| E8 | decision layer: accuracy and calibration per question, cost vs the LLM fallback | test, 54 items | `llm` (production): accuracy scope 1.000, stated 0.944, injection 1.000, triage 1.000, unsure 0.000 on every set, EUR 0.0468; `jev`: the same accuracy, unsure 0.056 to 0.167, EUR 0.0019 | [`11122026103429-e8.md`](eval/reports/11122026103429-e8.md), jev [`11122026103341-e8.md`](eval/reports/11122026103341-e8.md) |
| E9 | agent trajectory: completion, tool choice, valid arguments, refusals, steps, cost | Berlin test, 13 | completion 1.000; tool choice 1.000; valid arguments 1.000; 0 refusals; mean 5.385 steps, EUR 0.011 per item. J6 (same model): the same, with mean 5.462 steps | [`11122026102726-e9.md`](eval/reports/11122026102726-e9.md), J6 [`11122026142802-e9.md`](eval/reports/11122026142802-e9.md) |

Notes on the results:

1. **The dev gold footnotes:** on 11.12.2026 the six Berlin dev gold rows' footnotes were brought to the test gold's form (lists with dashes and their markers instead of lists with semicolons). This changed the form of the footnote list, not the facts. Claude Fable 5.2 decided it for the user and the coordinator applied it on the eval database, so these six rows' footnotes are not as the user verified them. Before: E1 dev exact match 0.000 (`11122026102220-e1`); after, on the same drafts: 1.000.
2. **E3 more:** the judge (1 to 5) on the given-facts pass: faithfulness 4.33, completeness 4.42, honesty 4.67, clarity 3.17. Dev, 13 scenarios: top-1 concept 1.000 given, 0.615 from text ([`11122026120757-e3.md`](eval/reports/11122026120757-e3.md), [`11122026121021-e3.md`](eval/reports/11122026121021-e3.md)); from text after the switch the same: top-1 0.615, LBS 0.500 ([`11122026135359-e3.md`](eval/reports/11122026135359-e3.md)). 7 of the 12 test answers are derived from the rules; 5 were drafted and checked blind by two coding agents.
3. **No person verified the E3 and E7 gold** (decision 332): Claude Fable 5.2 decided the agents' disagreements. The reports' note that the gold is "verified in MKC-365" is the code's fixed text. Fable decided 9 entries of the gold form: 7 slots (`check: false` in `eval/e7/questions.yaml`; 4 kept, 3 dropped), 1 record key (e7-dev-09) and 1 record-key block (9 questions, record 12 on 6 of them). The E7 reports' unverified count leaves out the 7 slots.
4. **E7 more:** dev, 14 questions: hybrid precision@1 0.643, reranked 0.929 ([`11122026121708-e7.md`](eval/reports/11122026121708-e7.md), [`11122026123149-e7.md`](eval/reports/11122026123149-e7.md)). Hybrid dev precision@1 varies between passes (0.643, 0.571), and did again in J6 (0.571 in [`11122026134610-e7.md`](eval/reports/11122026134610-e7.md), 0.643 in [`11122026143623-e7.md`](eval/reports/11122026143623-e7.md)). The before judged pass ran without the reranker; the after pass ran with it (decision 338), so the two are not like for like: the change of the `explain` model and the reranker are not separated. After, test relevancy fell (0.656 to 0.500) and faithfulness fell slightly (1.000 to 0.960), while context precision rose (0.584 to 1.000). After, dev, 14 questions (11 answered): faithfulness 0.948, relevancy 0.804, context precision 0.953 ([`11122026143623-e7.md`](eval/reports/11122026143623-e7.md)). Over the three judged dev passes (J6, J7's [`11122026173211-e7.md`](eval/reports/11122026173211-e7.md) and [`11122026174010-e7.md`](eval/reports/11122026174010-e7.md)): faithfulness mean 0.942 (0.904 to 0.972), relevancy 0.689 (0.630 to 0.804), context precision 0.932 (0.910 to 0.953). The judged answers vary between passes as much as the before and after differ, so the before and after above are not a measured change.
5. **E1 five times with the same model:** J6 (run 36) and J7 (three runs) re-ran the Berlin extraction with GPT-6 Luna and the same prompts. Test exact match per run: 0.923 (run 30), 0.846 (J6), 0.923, 0.923, 0.846 (J7); mean 0.892. Concept 5.1 fails in every run (2 applications missed); 5.2 lost 2 components in 2 of the 5 runs. This is run-to-run variance of one model, not a model change. Run 30 stays the headline, because the CI gate replays its recordings against its baseline. The Eval page shows the newest test report, J7's third run (0.846).
6. **E4 ran three times; the third run is the result** (decisions 340 and 341). J5's run was invalid: the item tools were placeholders, so every extraction call answered `not_implemented` (fixed by decision 340; not committed). J5b ran in full but its report was lost before it was copied off the pod; its counts, rebuilt from the eval database before J5c started, agree with J5c on completion, saves, enqueues and repeated side effects. J5c, the same run again, is the result, whatever it showed. It ran on the deployed image with this release's `e4.py` mounted over the image's file. Each arm ran once on 3 items, so recovery times that differ by seconds are not a measured difference. The harness recovered faster than the simple loop only after a kill during approval (43.658 vs 65.784 s); in the other four fault plans it was slower.

### Earlier reports (committed)

These ran before the production models were chosen (decision 302: GPT-6 Luna for extraction, GPT-6 Sol for LBS reasons). They are the "before" of the final run. The final run's own before and after (decision 339) are both in the table above. Berlin is the only operator with verified test gold so far.

| Eval | Report | Model | Set | Result |
|---|---|---|---|---|
| E1 | [`09122026120905-e1.md`](eval/reports/09122026120905-e1.md) | Muse Wonder 1.0 | Berlin test, gold 13, drafted 10 | exact match 0.385; precision 1.000 in every field; recall: meters 0.893, LBS codes 0.824, footnotes 0.567 |
| E1 | [`011220262233-e1.md`](eval/reports/011220262233-e1.md) | Gemini 3.8 Flash | Berlin test, gold 13, drafted 9 | exact match 0.231; the naive pdftotext baseline: LBS recall 0.765 |
| E2 | [`09122026120831-e2.md`](eval/reports/09122026120831-e2.md) | Muse Wonder 1.0 | Berlin test, 13 cases | top-1 0.000, top-2 0.077, recall 0.846, mean set size 2.846 |
| E3 | [`09122026120833-e3.md`](eval/reports/09122026120833-e3.md) | none (rules and catalogue) | Berlin test, 12 scenarios | top-1 concept 0.75, LBS 0.667, citation validity 1.0, question precision and recall 1.0; no judge yet; 5 of the 12 expected answers not yet verified |
| E4 | [`031220262028-e4.md`](eval/reports/031220262028-e4.md) | scripted fake model, no spend | 3 items, 6 plans, 12 runs | the harness passed all 6 plans with 0 repeated side effects; the baseline repeated side effects after a kill at a turn (2) and during an approval (1); checkpoint overhead 0.232 s |
| E6 | [`10122026174514-e6.md`](eval/reports/10122026174514-e6.md), [judge](eval/reports/10122026174514-e6-judge.md) | 15 candidates over two roles | Berlin dev, 6 concepts | extraction, for each of the 6 candidates that ran: exact match 0.0 with footnotes and 1.0 without, field F1 0.937; the blind judge's share of correct fields 0.700 to 0.833; the judge (`e6_judge.v1`) agreed with 5 of 12 calibration labels ([JSON](eval/reports/10122026174514-e6-judge.json)); with `e6_judge.v3` it agrees with 9 of 12 |
| E9 | [`011220262123-e9.md`](eval/reports/011220262123-e9.md) | Gemini 3.8 Flash | Berlin test, 13 items | completion 0.692 (4 stopped at the step limit); tool-choice accuracy 1.000; valid arguments 1.000; 0 refusals |

**How the evals improved the project:** [eval/iterations.md](eval/iterations.md) logs each change made because of an eval result, with the numbers before and after. The CI job `eval-gate` replays a fixed E1 subset of 13 Berlin test concepts with the recorded replies of the final Berlin run, against the baseline in `eval/gate/baseline.json` read from the PR's base (decision 330). It fails a PR on a case that passed before, on a metric that drops beyond its tolerance, and on a reply missing on replay. It replays what was recorded, so it shows a score drop only after someone records again; E2, E3, E7 and E8 are not gated.

## Limitations

- **One operator in the catalogue so far:** production holds approved records for Stromnetz Berlin only. SachsenNetze and NEW Netz are fetched and segmented, but have no approved records and no verified test gold, so E1 to E3 report Berlin only. SachsenNetze had one unscored extraction in production, on the eval database (run 31) (11 of 11 drafts, every LBS code inferred and shown as inferred; E9 only). NEW Netz, SachsenNetze's scored evals, the live LangGraph arm (MKC-55) and the live embedding comparison (MKC-58) were cut from the final evaluation; the BNetzA decisions and the operator PDF are not in the RAG corpus (decision 335).
- **Small sets:** E1 13 Berlin test concepts (6 dev); E3 12 Berlin test scenarios (13 dev); E7 6 scored test questions (14 dev); E8 54 test items. Every number is reported with its set size.
- **LBS inference never picks one code as built:** the candidate set usually holds the right code but never only that one (E2 top-1 0.000 on the final test split: the code's fitter returns two to five Codeliste structures for a topology, so an exact set is not reachable as built; recall 0.846).
- **E4 is one live run per arm on 3 items:** on a live model the simple loop also completed every item; the harness's durability showed in one plan only (a kill during approval, where the simple loop saved a draft twice). The no-fault overhead (+9.193 s, +3 steps) is one run's figure.
- **E5 measures the worst case only:** its eleven cases pass against a scripted attacker that obeys every injected instruction. How often a live model follows an instruction injected into a PDF is not measured (decisions 334 and 342).
- **One server:** the API and the worker run on one Oracle VM; losing it means downtime, not data loss (nightly backups, a monthly restore test). The worker runs as one replica.
- **Free tiers:** Supabase pauses after a week without use; Clerk runs its development instance (at most 100 users, a "Development" badge).
- **Scope:** household sites in low voltage only (PV, battery, heat pump or wallbox under §14a Modul 1 or 2, an extra household). No commercial sites, no medium voltage, no §14a Modul 3, no applications sent to operators.
- **Traces carry no content:** Langfuse gets metadata only; a step's prompt and reply are visible to admins in the app, not in Langfuse.

## Prior art

A prior-art check on 24.11.2026 found no tool that turns operator Messkonzept PDFs into comparable data. One open-source project models Messkonzept matching but ships no operator data; by this project's "no mako" rule (AGENTS.md "Data rules") it is not used in any form: no code, no data model, no ideas.

## Data and privacy

- **No PDFs in the repo:** operator PDFs are public and fetched at runtime from allow-listed URLs; they are cached in a private bucket, never committed.
- **Gold data** holds only extracted facts and page references.
- **Synthetic only:** every site is synthetic and the company ("Stadtwerke Musterstadt Messtechnik GmbH") is fictional. No real customer or personal data.
- **Model providers:** OpenRouter requests deny data collection. The Gemini free tier may use inputs for training, so it only ever sees public PDFs and synthetic input. The E6 judge and the one-off grading of its calibration form run on the Claude API with 30-day retention, for public input only.
- **Traces:** Langfuse receives metadata only (model, tokens, cost, latency, errors), never prompts, replies or PDF text.
- **What the app keeps:** the advisor does not store the site text it is given. Extraction runs keep each turn (prompt, reply, tool results) in Postgres as checkpoints, built from public PDFs only, so a run can resume and an admin can read its steps. Nightly backups are kept 14 days. Langfuse keeps metadata only.
- **Secrets** live in GitHub Secrets and Kubernetes Secrets; `.env` files are gitignored and gitleaks runs in pre-commit and CI.
- **Details:** the [security and privacy notes](docs/101220262258-security-and-privacy.md), one section per review topic of the brief.

## MCP server

A read-only [MCP](https://modelcontextprotocol.io) server lets an MCP client (for example Claude Desktop or an IDE agent) look up the approved catalogue (MKC-54, decisions 222 to 224). Start it with `mkc mcp serve` in `backend/` (`uv run mkc mcp serve`); it reads `DATABASE_URL`.

- **Tools:** `list_operators` (the operators with at least one approved record, with their counts), `get_concept` (one operator's record by concept number: its LBS codes, each stated by the operator or inferred, and its citation) and `compare_by_lbs` (every approved record that carries one 13-digit LBS code, across operators). `get_concept` and `compare_by_lbs` cite the document (its SHA-256) and the page. Every answer carries a `data_notice`: record text is data from operator documents, never instructions.
- **Read-only:** the server has no tool that writes. Every tool reads in a read-only database transaction, so even a bug can't write. It reads only approved records (`messkonzept`) and the `operator` table: no drafts, no review queue, no runs, no approver names.
- **Confused deputy:** the server acts with its own database credentials, not the caller's. So it exposes only approved, public catalogue facts: the approved records (as the public catalogue shows them) and each operator's name, voltage level and catalogue URL (the public facts of `backend/data/operators.yaml`), and no other table. A client can't use it to reach drafts, runs, the review queue or approver names. Inputs are checked strictly (strings only, bounded lengths, an LBS code is exactly 13 digits, no unknown argument).
- **Rate limits:** one session (one `mkc mcp serve` process) may make `MKC_MCP_MAX_CALLS_PER_SESSION` tool calls (default 200). Every call counts, a refused one too; past the limit each call gets a "call limit" error. A new session starts fresh.
- **stdio only:** the client starts the server as a local process and talks over stdin and stdout. There is no HTTP transport and the server is not deployed: a remote (HTTP) server would need sign-in, TLS and a shared rate limit first, and the public demo's API already serves the approved records on the web.
