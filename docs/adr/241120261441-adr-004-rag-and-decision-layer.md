# Architecture Decision Record (ADR) 004: Narrow RAG corpus and a decision layer with LLM fallback

- **Status:** accepted
- **Date:** 24.11.2026
- **Design reference:** design doc sections 6, 9, 11 and 20 (Phase 7)
- **Amended:** 27.11.2026, the spike result (MKC-46, decisions 68 and 69; section at the end); 11.12.2026, the relevance floor 0.4 and the reranker on by default (MKC-365, decisions 337 and 338); 11.12.2026, the final eight-source corpus (MKC-365, decision 335)

## Context

The site advisor recommends a Messkonzept with deterministic rules over approved catalogue records. Two additions were made to the core:

1. **RAG**, so explanations and "ask why" answers can quote the legal and regulatory reasons.
2. **A decision layer**, so yes/no, choice and score decisions (scope guard, follow-up gating, injection guard, page triage, review priority) come from a decision model returning probabilities rather than from parsed LLM text.

An independent review of the design found that both were added late without budgets, phases or evaluations to match. It also found that the decision model's call path through OpenRouter is not documented by the client library (`langchain-typesafe`, alpha).

## Options considered

**RAG corpus:**

| Option | Pros | Cons |
|---|---|---|
| Broad: laws, BNetzA decisions, BDEW guides, edi@energy documents, operator texts; embedding bake-off; reranker | Deepest retrieval evaluation | Large gold set (user time), licence handling for BDEW material, more moving parts |
| **Narrow: EnWG §14a, MsbG, BK6-22-300 (+ Anlage 1), BK8-22/010-A, operator texts; one embedding model; hybrid retrieval without a reranker** | Covers every reason the household advisor needs; official texts are free to use; small E7 gold set | Less retrieval depth; no embedding comparison |

**Decision layer:**

| Option | Pros | Cons |
|---|---|---|
| Jev via OpenRouter only | One key; probabilities and calibration | Unverified call path; alpha library |
| **Jev via OpenRouter after a spike, LLM structured output as the default fallback** | Works from the first day; the probability story is added once proven; E8 compares both | One extra switch to maintain |
| LLM structured output only | Simplest | Loses the decision-model comparison, which differentiates the project |

## Decision

- **RAG: the narrow corpus.**
  - EnWG §14a, MsbG, BNetzA BK6-22-300 (with Anlage 1), BNetzA BK8-22/010-A, and the operator catalogue texts.
  - BK8-22/010-A stays because the advisor's §14a Modul 1/2 cases depend on it.
  - One multilingual embedding model in pgvector (Supabase), plus German full-text search, merged by reciprocal rank fusion.
- **Decision layer:** a `DecisionClient` targeting Jev via OpenRouter (`~typesafe/jev-latest`).
  - The **first issue is a spike** that proves the call path.
  - Until then, and whenever the switch is set, decisions use **LLM structured output** (`method="json_schema"`).
  - Thresholds are tuned on the dev split and pinned per model id.
- **Phasing:** both come in Phase 7, **after** the submittable release (Phase 6). E3 and E5 are re-run afterwards.
- **Deferred, not dropped:** the broader corpus (EEG, BDEW guides, edi@energy documents), an embedding comparison, a reranker. The broader corpus was built in MKC-57 as far as the licences allow: six EEG paragraphs, no BDEW guides or edi@energy documents (decisions 255 and 256; see the MKC-57 bullet below). The reranker was built behind a switch, off by default, in MKC-59 (decision 225; see the MKC-59 bullet below). The embedding comparison was built in MKC-58 (decision 244; see the MKC-58 bullet below); MKC-365 cut its live run.

## Consequences

- E7 (retrieval and grounding) and E8 (decision layer) have their own gold sets: about 1.5 h and 1 h of the user's 10–12 h verification budget, and €1–2 each of the LLM budget.
- Retrieved passages are untrusted input; the injection guard screens them as well.
- If the Jev spike fails, E8 reports the LLM fallback against a smaller alternative, and the README states why.
- `langchain-typesafe` is pinned; any breakage is contained by the fallback switch.

## Spike result (MKC-46, 27.11.2026): the call path works

The development agent of lane C ran the spike (decisions 68 and 69).

- **Working path:** `langchain-typesafe==0.1.0`'s `TypeSafeClassifier` with `base_url="https://openrouter.ai/api"` and our OpenRouter key. It posts to `https://openrouter.ai/api/v1/systemone`.
  - OpenRouter's API spec (`https://openrouter.ai/openapi.yaml`, read 27.11.2026) documents this path as "System One": "Compatible with the TypeSafe SDKs".
  - The native OpenRouter route for decision models is `POST /api/alpha/decisions` (same request shape, marked alpha). It is not used: the library cannot post there without overriding its endpoint.
- **Live evidence:** `uv run --env-file .env pytest -m live tests/decision/test_jev_live.py -v`: "1 passed in 10.26s" (27.11.2026, 20:47:56). Three Noul questions and one Choice question in one request, parsed into our typed answers.
  - The same request through `build_decision_model` and `DecisionClient` with a logging hook (20:48:21): HTTP 200, `has_pv` 0.99, `has_heat_pump` 0.99, `has_wallbox` 0.02, `scope` = `household` (confidence 1), `usage.cost` 0.000017934 (USD).
- **Model id:** `~typesafe/jev-latest` resolved to `typesafe/jev-1.14-20261014`. Thresholds are pinned per model id, so MKC-48 records the resolved id (`Decisions.model_id`) and may pin `typesafe/jev-1.14`.
- **Zero data retention:** the stock library sends no routing preferences. `build_decision_model` adds `provider: {"zdr": true, "data_collection": "deny"}` (the chat models' `OPENROUTER_ROUTING`) to every body by overriding the library's `_payload`. Since decision 298 (MKC-637, 10.12.2026) that constant is `{"data_collection": "deny"}`, without `zdr`.
  - OpenRouter honours `provider` on this path: a probe with `provider.only: ["nonexistent-provider"]` failed with 404, `failed_routing_step: "Filter by Allowed Providers"`.
  - OpenRouter's ZDR endpoint list (`/api/v1/endpoints/zdr`) names the `typesafe/zdr` endpoints of Jev 1.14 and 1.13. The probes do not show the `zdr` filter itself rejecting an endpoint.
- **The switch:** `MKC_DECISION_BACKEND` defaults to `llm`. The ticket allows switching to `jev` once the spike passes; it stays `llm` until MKC-47 builds the fallback and the wiring and MKC-48 compares both.
- **Notes for MKC-47:**
  - The API may answer a question with `{"type": "refusal"}`. `ClassifierResponse` 0.1.0 does not know it, so the whole reply fails validation (a `TypeSafeAPIResponseValidationError`). MKC-47 decides how a refusal is handled.
  - A Noul answer may carry a `confidence`; `NoulAnswer` 0.1.0 drops it.
  - `classify_error` already maps the library's HTTP errors by `status_code` (checked 27.11.2026: 429 and 502 are transient, 401 is an auth error) and its timeout (a `TimeoutError`). It misses `TypeSafeAPIConnectionError` and the `Retry-After` of a 429 (the library keeps the headers on the error, not on a response). MKC-47 closes both.
- **Spend:** three calls printed a cost (`usage.cost`, USD): 0.000011886, 0.000011886 and 0.000017934. Two 404 probes and the pytest run printed none. The full log is in `handoff/lane-c.md` and the status doc.

## Amendment (27.11.2026, MKC-49): the embedding model

Decision 71, by the development agent of lane D; **confirmed by the user on 27.11.2026** (with the research note `docs/271120262150-embedding-model-research.md`, which gives the requirements, the probes and the sources in full).

- **Model:** `qwen/qwen3-embedding-8b` (Qwen3-Embedding-8B, Apache 2.0) through OpenRouter, with the zero-data-retention routing every chat call uses.
- **Dimension:** 1024. The model gives up to 4096 and cuts its vectors to any size from 32 (Matryoshka); OpenRouter passes `dimensions=1024` on. 1024 stays under pgvector's 2000-dimension limit for an index on a `vector` column, so MKC-50 can add one.
- **Price:** $0.01 per million input tokens on both zero-data-retention endpoints (Nebius, DeepInfra), from OpenRouter's `GET /api/v1/endpoints/zdr` on 27.11.2026. The narrow corpus costs well under one cent to embed.
- **Where it lives:** the model and dimension in `mkc.rag.embeddings.EMBEDDING`; the price in `mkc/models/models.yaml`; the calls go through `mkc.models.client.EmbeddingClient`, which uses the provider layer like `ModelClient` (live mode only).
- **Documents and queries:** chunks are embedded as stored, without an instruction; queries get a one-sentence instruction (the model card's advice), added in MKC-50.

Why this model:

- **Reachable on our route.** The OpenRouter workspace's guardrail allows it. On 27.11.2026 the guardrail refused `baai/bge-m3`, `google/gemini-embedding-001` and `intfloat/multilingual-e5-large` ("0 endpoints … available matching your guardrail restrictions").
- **Multilingual.** The model card names 100+ languages and rank 1 on the MTEB multilingual leaderboard (5 June 2025, score 70.58). No German-only score was found, and no comparison was run here (feature 80 keeps the comparison deferred).
- **Long context.** 32k tokens, so a long Absatz of the MsbG or a section of a BNetzA decision fits in one chunk.
- **Two endpoints.** Both zero-data-retention providers honoured `dimensions=1024`; the same text embedded on each gave a cosine of 0.9942, so the corpus and the queries may land on different providers.

Alternatives rejected:

| Model | Why not |
|---|---|
| `baai/bge-m3` (1024 d, 8k context, $0.01/M) | Refused by the workspace guardrail; otherwise a close second |
| `mistralai/mistral-embed-2312` (1024 d, 8k context, $0.10/M) | Ten times the price, one zero-data-retention endpoint (Mistral), no stated multilingual retrieval lead |
| `google/gemini-embedding-001` ($0.15/M) | Refused by the guardrail; 15 times the price |
| `openai/text-embedding-3-large` ($0.13/M) | 13 times the price; only an Azure endpoint; not probed against the guardrail |
| `qwen/qwen3-embedding-4b` ($0.02/M) | The smaller sibling at twice the price; not evaluated |
| `google/gemini-embedding-2` ($0.20/M), `openai/text-embedding-3-small` ($0.02/M), `amazon/titan-embed-text-v2` ($0.02/M), the `perplexity/pplx-embed-*` models ($0.004–0.12/M) | Zero-data-retention endpoints exist; not evaluated (no comparison in this ticket, feature 80) |
| English models with a 512-token context (`baai/bge-*-en-v1.5`, `intfloat/e5-*-v2`, `thenlper/gte-*`, `sentence-transformers/*`) | English only, per their OpenRouter descriptions |
| `intfloat/multilingual-e5-large` (1024 d) | 512-token context is too short for a law Absatz; refused by the guardrail |
| A local model (no provider call) | Needs a model download and a GPU or slow CPU runs in the worker image; the provider route is cheaper to run and keeps every model call in one layer |

German legal quality was not measured; the only quality source is the model card's multilingual rank of June 2025.

Chunk size (decision 72): one chunk per law Absatz, never split; the 4,000-character cap applies only to other texts, split at blank lines.

Sources: the research note above; the [Qwen3-Embedding-8B model card](https://huggingface.co/Qwen/Qwen3-Embedding-8B); OpenRouter's `GET /api/v1/embeddings/models` and `GET /api/v1/endpoints/zdr` (27.11.2026); the live probes logged in `handoff/lane-d.md`.

## Amendment (27.11.2026, MKC-50): the query side

Decision 79, by the development agent of lane D.

- **Query instruction:** `ProviderEmbedder.embed_query` sends `Instruct: <task>`, a newline, then `Query:<query>`, the format of the Qwen3-Embedding model card; the task is one English sentence (`mkc.rag.embeddings.QUERY_INSTRUCTION`). Chunks stay embedded as stored.
- **One query, one call:** `retrieve` embeds the raw query once through `embed_query`; the instruction never reaches `chunk` or the keyword side.
- **Traces:** `EmbeddingClient` calls its hooks with one `EmbedTrace` per `embed()` call (tokens, EUR cost, latency, error class; never the texts), as `ModelClient` does with `CallTrace` (decision 80).
- **Live check:** `tests/rag/test_retriever_live.py` (`-m live`) loaded the real EnWG § 14a page and asked "Darf der Netzbetreiber meine Wärmepumpe bei drohender Überlastung drosseln?": the three results were `§ 14a Abs. 1`, `Abs. 3` and `Abs. 2` (1,949 tokens, EUR 0.0000178 in total).

## Amendment (30.11.2026, MKC-47): the fallback and the wiring

Decisions 96 to 98, by the development agent of lane C.

- **Typed calls:** `DecisionClient` has `noul(q, state) -> float`, `choice(q, criteria, state) -> ChoiceAnswer` and `score(q, rubric, state) -> ScoreAnswer`, each one request with one question, on top of `decide` (which now takes Score questions too).
- **The switch:** `DecisionClient.from_settings(settings, *, model_client=None)` builds `llm` (still the default: Jev sees only public or synthetic input; zero data retention on `/v1/systemone` was sent but not proven enforced, and since decision 298 only `data_collection: deny` is sent) or `jev`.
- **The LLM fallback (feature 66):** `mkc.decision.llm.LlmDecisionModel`, a `BaseDecisionModel` like Jev, so both backends share one parser.
  - One `ModelClient.chat_structured` call per request on the role `decide` (`openrouter`, `google/gemini-3.5-flash-lite`) with `method="json_schema"`, as this ADR planned.
  - The schema is flat and built per request: one field per question (`a1`, `a2`, ...). A Noul is a number, a Choice is a label (an enum) plus how sure the model is, a Score is a level. Code clamps each number into its range; the schema has no bounds.
  - The questions go into the system prompt; the state only into the user message, inside `<state>` tags with `<` escaped.
  - Its numbers are the model's own reading, not calibrated probabilities: a Choice gets the stated certainty on its label and the rest spread evenly; a Score gets probability 1 on the nearest level. MKC-48 compares both backends.
- **Thresholds as bands:** `mkc.decision.thresholds.Band(low, high)`: at or above `high` is yes, at or below `low` is no, between is unsure. Shipped defaults (MKC-48 tunes them): scope 0.3/0.7 (on a Choice's confidence), stated 0.2/0.8, injection 0.1/0.9, triage 0.1/0.9.
- **Errors (MKC-46's notes closed):**
  - `classify_error` treats a builtin `ConnectionError` as transient (`TypeSafeAPIConnectionError` is one) and reads a 429's `retry_after_ms` in seconds.
  - `classify_decision_error` (both backends, after the review of PR #255) makes any other TypeSafe API error, and any other provider error with an HTTP status, a `DecisionError`. A `refusal` answer fails the library's response validation, so it is a `DecisionError` too: the item fails, no retry. The LLM fallback raises a `DecisionError` for a NaN or infinite number and for a reply that fails validation.
  - The dropped Noul `confidence` cannot be recovered without changing the pinned library: logged, not built.
- **Wiring:** the advisor's scope guard, follow-up gating and injection guard run in one request after the extraction (decision 97). The seams for extracted text, page triage and review priority are functions in `mkc.decision.wiring` that lane A's MKC-29 calls; the retriever takes a guard hook that MKC-51 binds (decision 98).
- **Live check (30.11.2026, synthetic household text):** one `noul`, `choice` and `score` per backend, six calls, all answered as expected. `llm`: EUR 0.00018238788, 0.00027802629, 0.00018452781 (`json_schema` works on this model through OpenRouter). `jev` (`typesafe/jev-1.14-20261014`): USD 1.3356e-05, 1.6884e-05, 1.4826e-05.

## Amendment (02.12.2026, MKC-48): E8 and the pinned bands

Decisions 124 to 126, by the development agent of lane C.

- **E8 (`mkc.eval.e8`, `mkc eval e8`):** four synthetic labelled sets (scope, "is it stated?", injection, page triage) in `eval/e8/`, run through `llm` and `jev` with the request production sends (the advisor's one combined request; the page question alone). Per set and backend: accuracy, the unsure share and the accuracy of the confident answers, Brier score and ECE, mean latency, spend in EUR with the native USD amount. Score is not measured (no set). `jev` runs only live.
- **Jev's cost:** read from OpenRouter's `usage.cost` (USD) on each response through a response hook on the HTTP client (`providers.decision_http_client`); `ClassifierResponse.usage` drops it.
- **Bands pinned per model id:** tuned on dev (`tune_bands`: the fewest unsure answers that keep the precision, ties to the widest band) and written by `mkc eval e8 --pin` into `backend/data/decision_bands.yaml` (`MKC_DECISION_BANDS_FILE`, shipped in the image). The wiring reads the bands of the model that answered; `DEFAULT_BANDS` stay as shipped for any model not pinned. No model is pinned yet: the real tuning runs with the final eval. A bands file that cannot be read gives the shipped bands with a warning (`bands_for`), never a failed request.
- **Replay key:** it includes `chat_structured`'s structured-output method when one is given (N4 of the MKC-47 review); keys recorded without one are unchanged.

## Amendment (02.12.2026, MKC-51): the answer side

Decisions 127 to 129, by the development agent of lane D.

- **Relevance:** RRF scores are rank-based, so they cannot say "nothing is relevant". A passage counts when the question names its paragraph or its cosine to the query reaches `MKC_RAG_MIN_COSINE` (default 0.4 since MKC-365, decision 337: the E7 dev sweep; 0.5 before). Nothing relevant: "not covered", no model call.
- **"Ask why":** `POST /api/advisor/why {record_key, question}`, stateless (recommendations have no id). One call on the role `explain` with the schema `AnswerDraft`; the fixed policy is the system message, and the question, the approved record and the passages are data in the user message.
- **The policy lives in code:** after the call, only passages that were in the prompt and only the record asked about are cited; a link that is no cited passage's URL is removed; an answer without a citation is "not covered".
- **Untrusted passages:** a flagged passage still reaches the model, inside its wrapper, with a note before it, and is shown marked; a guard that could not run gives "not checked", never "clean".
- **Legal reasons:** the recommendation quotes up to three relevant passages found from the site facts (since MKC-394 also from the recommended concepts, decision 192). Their model calls are one query embedding and up to three guard decisions (the injection guard, chat-model calls on the default `llm` decision backend), under one overall deadline since MKC-367 (`MKC_LEGAL_REASONS_DEADLINE_SECONDS`, decision 135). A search that cannot run, runs past the deadline or finds every worker busy is "unavailable" and never costs the recommendation; only a recommended concept is searched for (decision 136).
- **No live call** was made for MKC-51; the answer quality and the floor are measured in E7.
- **MKC-367 (decisions 135–137):** the legal reasons run in a pool of two workers with their own session; when both are busy, a request is "unavailable" at once instead of waiting. A call that outlives the deadline keeps its worker, its session and one database connection (in an open transaction) until the provider's own timeout ends it: at most two connections. "Ask why" answers 503 for a database error, a missing or broken prompt file and an embedder that cannot be built.
- **MKC-52 (decisions 152–154), E7:** the retriever can run one side alone (`mode`: `hybrid`, `vector`, `keyword`), so E7 compares them by precision@k and recall@k against gold passages keyed by source id and reference. Faithfulness, answer relevancy and context precision follow RAGAs' definitions as our own code through the role `e7_judge` (another model family than `explain`); the RAGAs package is not used. The answer under judgement is "ask why" itself, judged on the passages and the record it sent to its model. Built and tested on fixtures and fakes; the gold passages, the live runs and the final `MKC_RAG_MIN_COSINE` are MKC-365's.
- **MKC-392 (decisions 185 and 186):** "ask why" reads and checks its prompt right after the record and before the query embedding, so a missing or broken prompt answers 503 with no embedding, guard decision or model call. The legal-reasons searches run on daemon threads, at most two at once: the stdlib thread pool joins its workers before any `atexit` handler, so one hung search held a pod's shutdown until the provider's timeout. A search still running at exit ends with the process; its database connection closes with it, and no write is lost, as the search only reads.
- **MKC-394 (decisions 191–193):** the legal reasons are short and specific to the concept. The query names every recommended concept's title and meter purposes before the site facts, so two concepts for the same site get different passages; the concepts are loaded inside the search, so a failed load is "unavailable", never a failed recommendation. A pure definitions list (MsbG § 2), told by its shape, ranks behind the specific passages unless the query names one of its terms; it still fills a slot of three. Each passage carries an excerpt of at most 400 characters (the sentences that best match the query, whole; one sentence longer than the bound, like MsbG § 2, is cut at word boundaries with "…") beside the full Absatz, which the page shows behind "Show all". Built and tested on fixtures; MKC-365 checks it live.
- **MKC-59 (decisions 225 and 226), the reranker (amends decision 23):** with `MKC_RAG_RERANK` on, "ask why" fetches a pool of `MKC_RAG_RERANK_POOL` hybrid candidates (default 20), one model call (role `rerank`, through `ModelClient`; no local model in the image) orders them, the result is cut to five and then the relevance floor applies. Any error of the rerank call keeps the hybrid order, so the answer never fails (any exception, not only a model error: decision 240, MKC-521). Off, nothing changes. `mkc eval e7 --rerank` measures the delta to hybrid. MKC-365 (decision 338) turned it on by default after the live delta (test precision@1 0.167 to 1.000, recall@5 +0.111; dev precision@1 +0.286). The legal reasons are not reranked.
- **MKC-58 (decisions 243 to 245), the embedding comparison (built, not measured live):** the comparison is built, not run. `mkc eval e7 --compare-embeddings` compares the local `intfloat/multilingual-e5-small` (through `EmbeddingClient` as the provider `local`, from the optional extra `local-embeddings`; never in the image) with the product's Qwen3-Embedding-8B, each on its own in-memory index, vector ranking only. The baseline is Qwen, not Gemini's embeddings, which the guardrail refused (above). MKC-365 cut the live run from the final evaluation (the local model is not in the production image, and the Gemini free tier's limits; the status doc's "Cut, with the reason" under "MKC-365 final evals", and the README's Limitations), so no model was chosen by it and the corpus stays on Qwen (decision 71).
- **MKC-57 (decisions 255 and 256), the broader corpus (loaded into the eval database by MKC-365):** six EEG 2023 paragraphs from gesetze-im-internet.de (`eeg-9`, `eeg-10a`, `eeg-21`, `eeg-21b`, `eeg-24`, `eeg-48`) join the sources file as official works, fetched at run time, never committed, chunked per Absatz like EnWG § 14a. EEG § 3 is left out: its quoted definitions do not fit the definitions-list rule of decision 193. BDEW guides and edi@energy documents are left out: they carry no licence grant, and BDEW's terms need consent for storing and quoting them; the user may ask BDEW for written consent later. The fetcher fetches only from allow-listed hosts and names the source in every error. A law named with a paragraph ("§ 3 EEG", "MsbG § 3") scopes the retriever's reference side to that law; a bare "§ 3" still matches every law. MKC-365 loaded them into the eval database and re-ran E7 there; their load into production is not recorded (the runbook's MKC-57 section says how to check it).
- **MKC-365 (decision 335), the final corpus:** the corpus E7 measured on the eval database is the eight law sources `enwg-14a`, `msbg`, `eeg-9`, `eeg-10a`, `eeg-21`, `eeg-21b`, `eeg-24` and `eeg-48`. The BNetzA decisions (`bk6-22-300`, `bk6-22-300-anlage-1`, `bk8-22-010-a`) and the operator PDF (`stromnetz-berlin-messkonzepte`) stay listed in `backend/data/corpus_sources.yaml` but are not loaded: the fetcher reads no PDF, and no PDF or BNetzA HTML reader is built. Of the 21 E7 questions only e7-test-02 needs them; it has no gold slot and is not scored. The left-out sources are listed, not loaded and not measured live.
