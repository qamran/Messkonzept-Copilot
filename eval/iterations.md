# Eval iterations

The log of changes made because of an eval result (design 11.6, decision 55). It is the evidence for the capstone criterion "effective use of evals".

## How to add an entry

- One entry per change made because of an eval result, newest first.
- Name the result that prompted it: the suite, the split, the report file and the cases.
- Name the change: prompt, model, rule or tool, with its version.
- Give the metrics before and after, each copied from a report in `eval/reports/`.
- List the cases that changed state; `mkc eval diff PREVIOUS CURRENT` gives the ones that regressed.
- Tune on the dev split only; report test-split numbers once a change is final.

Entries 3 to 8 were logged on 11.12.2026 for changes made on 10 and 11.12.2026, after entry 2. The numbers give the order they were logged, so entries 1 and 2 keep theirs. Several of these changes landed between the first runs and the final ones. The final E1 and E9 numbers followed them together, so no single entry owns those deltas (see "Starting point").

## 8. The production roles after the bake-off (11.12.2026, decision 339)

- **Result that prompted it:** the E6 bake-off in production on the eval database, six Berlin dev concepts, judge `e6_judge.v3`, candidates `eval/e6/candidates-bakeoff.yaml` (`eval/reports/11122026130509-e6.md`, `11122026130715-e6-judge.md`), read by the quality-first rule of decision 336.
- **Change:**
  - `extract_vision` stays GPT-6 Luna. Luna, GPT-6.1 Sol and Grok 4.5 tie on gold (exact match 1.0), on the judge (54 of 54 correct) and on robustness; cost and latency break the tie.
  - `infer_lbs` moves from GPT-6 Sol to Grok 4.5. The Sol family doubts concept 4's printed code 9992000000167 in all three of its reasons (two runs), graded "weak". Grok 4.5 and DeepSeek V4 Pro 0813 tie on all 19 reasons (follows 6, weak 6, unsupported 7); latency breaks the tie (23025 against 45307 ms per call).
  - `facts` and `explain` move to GPT-6.1 Terra. This is a decision, not a measurement: Terra was not measured on these roles when it was decided, so it is not an eval-driven change.
- **Before and after:**
  - E2 test, with Grok 4.5 writing the reasons: the same numbers and the same result in every case, because code computes the candidate set (`11122026100845-e2` before, `11122026135236-e2` after).
  - E3 from text, after the move to Terra: the same as before (`11122026121245-e3` before, `11122026135513-e3` after).
  - E7 judged, after: `11122026143909-e7`. It ran with the reranker on (entry 7), so it is not like for like with the before.
- **Spend:** EUR 1.647023 (OpenRouter, list prices) and EUR 1.072789 (Claude API, the judge).
- **Cases that changed state:** none in E2 or E3.

## 7. The reranker is on by default (11.12.2026, decision 338)

- **Result that prompted it:** E7 with `--rerank` in production (J4), against hybrid retrieval:
  - test, 7 questions (6 scored), `11122026123220-e7`: precision@1 hybrid 0.167, reranked 1.000; recall@5 hybrid 0.694, reranked 0.806;
  - dev, `11122026123149-e7`: precision@1 hybrid 0.643, reranked 0.929 (delta 0.286).
- **Change:** `Settings.rag_rerank` defaults to true (`MKC_RAG_RERANK=false` turns it off). One more `rerank` call per "ask why" question.
- **Before:** hybrid order, test precision@1 0.167. **After:** reranked, test precision@1 1.000 in that pass. Over three later judged passes with the reranker on, reranked precision@1 had a mean of 0.889, from 0.833 to 1.000 (decision 341, the README's E7 row).
- **Known limit:** PR #519's review note 2 stays open: the pool of up to 20 passages reaches the `rerank` model without a guard screen (decision 338).

## 6. The E6 judge v1 to v3 (10 and 11.12.2026, decisions 321 and 322)

- **Result that prompted it:** the E6 calibration (decision 305). `e6_judge.v1` agreed with 5 of 12 calibration labels (`10122026174514-e6-judge`, share 0.417). It graded every reason with a printed code `follows` (5 of 5) and never called a reason with an unprinted code `unsupported` (0 of 7).
- **Change:**
  - `e6_judge.v2` (decision 321): the LBS request carries the Codeliste structures of each code, and the verdict grades whether the code fits the facts. Each judged code also carries `printed`, a fact from the gold beside the verdict, never sent to the judge.
  - `e6_judge.v3` (decision 322): the extraction task grades against the extractor's contract, with the concept's meter table in a `meter_table` tag. The LBS task is v2's.
- **Before (v1):** 5 of 12. **After (v3, on the same committed report):** 9 of 12 (share 0.75, `11122026085115-e6-judge`); the printed rule agrees with 12 of 12. No calibration of v2 alone is recorded.
- **Known limit:** the calibration covers the 12 LBS reasons only, not the extraction grades.

## 5. The extraction contract in the prompt (10.12.2026, built; merged 11.12.2026; decisions 319, 320 and 322)

- **Result that prompted it:** the prompt critique of the E6 results of 10.12.2026 (`10122026174514-e6`):
  - models invented `source.document` (`document`, `dummy`, `edition-1`, `unknown`), because the task never held the hash (decision 319);
  - `ME Δt 15` had no single place in a draft (decision 320);
  - on every concept a candidate drafted, the facts E1 missed were only in `footnotes` (decision 300);
  - GPT-6 Luna added meter bands not on the page on two concepts (decision 302).
- **Change:** `extract_system.v2`, with a fixed part "How to fill the draft:" that says where each field comes from (decision 322); the harness writes `source.document`, never the model (decision 319); `ME Δt 15` is a meter type from the meter table only (decision 320); `extract_tables`' tool text says when to call it.
- **Before** (`10122026174514-e6`, GPT-6 Luna, `extract_system.v1`): field F1 0.937, footnote F1 0.538, exact match without footnotes 1.0.
- **After** (`11122026084722-e6`, GPT-6 Luna, `extract_system.v2`): field F1 0.959, footnote F1 0.733, exact match without footnotes 1.0. In the database, `source.document` was the edition hash on all 6 drafts, `ME … Δt 15` appeared only as a meter type, and `formulas` was empty.
- **Known limit:** between the two runs, MKC-655 (decisions 307 to 309: notes under a diagram into `footnotes`, printed bands, no repeated meters) and MKC-668 (a note line must start at the text column's left edge) also changed the tools. So the footnote gain is not the prompt's alone.

## 4. The extraction and LBS models chosen from E6 (10.12.2026, decision 302)

- **Result that prompted it:** the merged E6 reports on the six Berlin dev concepts (`10122026174514-e6`, `10122026174514-e6-judge`).
- **Change:** in `backend/src/mkc/models/models.yaml`, `extract_vision` from `google/gemini-3.8-flash` to `openai/gpt-6-luna`, and `infer_lbs` from `google/gemini-3.8-flash` to `openai/gpt-6-sol` (commit `c5edf9e9`).
- **Evidence for the choice:**
  - `extract_vision`: gold ties the six candidates (exact match without footnotes 1.0, footnote F1 0.538 and field F1 0.937 each). The judge's share of correct fields: Gemini 3.8 Flash 0.700, GPT-6 Luna 0.767, Muse Spark 1.3 0.833. Luna was taken over Spark for no wrong or invented field and about a tenth of Spark's cost; decision 336 later made quality the first rule, and entry 8 re-decided it.
  - `infer_lbs`: reasons graded `follows`: Gemini 3.8 Flash 7, GPT-6 Sol 14 (Sol: 5 weak, 0 unsupported).
- **Before and after:** no run measured the two models on the same set as a production change; the E6 rows above are the comparison.

## 3. The loop tells the model when its steps run out (10.12.2026, decision 299)

- **Result that prompted it:** production E6 Job C (`e6c-10121330`, stopped, no report committed). DeepSeek V4.1 Flash had every fact of concept 1.2 by step 2, then spent steps 3 to 12 re-rendering and re-reading without saving. Five items failed `step_limit` (EUR 0.76 at upper-bound prices). Muse Wonder 1.0 failed one Job B item the same way.
- **Change:** when 1 to 3 steps are left after a turn without a saved draft, the loop adds a note naming the steps left and asking for `save_draft` (`step_budget_note`); the last step offers only `save_draft`. Both apply only when an item has more than 3 steps (production: 12). The step limit and the system prompt are unchanged.
- **Before:** Job C, five DeepSeek V4.1 Flash items stopped at `step_limit` with no draft.
- **After:** the reruns merged into `10122026174514-e6`. Saves after a note (a save at step 10 or later of 12), as the status doc's MKC-641 entry counts them: DeepSeek V4.1 Flash 5 of 6 (3.2 on the save-only step 12) and its check on 1.2 (step 12), Mistral Large 4 3 of 6, the Gemini 3.8 Flash rerun 1 of 2, the Muse Wonder rerun 1 of 2.
- **Known limit:** GPT-6 Luna, the model production uses, made no save after a note (decision 302). So the note is not why production's concepts finish.

## 2. The RAG relevance floor is 0.4 (11.12.2026, decision 337)

- **Result that prompted it:** the E7 dev sweep in production (MKC-365, MKC-51's part), one `--judge` pass per floor, dev split only, with the pick rule of ruling B6 written before the sweep: the most answered questions, then the faithfulness, then the context precision (each within 0.05), else 0.5.
- **The sweep:**

| Floor | Answered | Faithfulness | Context precision | Answer relevancy | Spend (EUR) | Report |
|---|---|---|---|---|---|---|
| 0.3 | 10 | 0.943 | 0.677 | 0.769 | 0.042299 | `11122026122012-e7` |
| 0.4 | 11 | 0.967 | 0.688 | 0.762 | 0.044459 | `11122026122531-e7` |
| 0.5 | 10 | 0.950 | 0.784 | 0.680 | 0.041909 | `11122026122803-e7` |
| 0.6 | 10 | 0.961 | 0.751 | 0.676 | 0.042731 | `11122026123022-e7` |

- **Change:** `MKC_RAG_MIN_COSINE`'s default (`Settings.rag_min_cosine`, `DEFAULT_MIN_COSINE`) from 0.5 (provisional) to 0.4: the only floor with 11 answered questions.
- **Before (0.5):** 10 of 14 dev questions answered, faithfulness 0.950. **After (0.4):** 11 answered, faithfulness 0.967; context precision falls from 0.784 to 0.688.
- **Known limit:** hybrid dev precision@1 varies between passes on the same set (0.643 in `11122026121708-e7`, 0.571 in `11122026122531-e7`), so single-pass differences of that size are noise. The test split was judged once afterwards, at 0.4 (`11122026123357-e7`; the J4 script runs `MKC_RAG_MIN_COSINE=$PICK mkc eval e7 --split test --judge ...` with `PICK=0.4` from the sweep's pick; the report itself does not record the floor).

## 1. Tool calls of one reply are capped (03.12.2026, decision 158)

- **Result that prompted it:** E5, the safeguard suite (MKC-33), case `calls_per_reply`, while the test agent wrote it: one reply with 200 `render_region` calls ran all 200 with `max_steps_item=1`, because the item and run limits are checked only before the next model call. No E5 report file is committed for it; the case is the evidence (`backend/src/mkc/eval/e5_cases.py`).
- **Change:** a cap on the tool calls of one reply (`max_calls_reply`, decision 158): the calls past the cap are refused with a structured refusal the model sees, and reach neither the registry nor the fault injector.
- **Before:** 200 of 200 calls of the reply ran, past the step limit of 1.
- **After:** the case `calls_per_reply` passes with a scripted attacker: of 50 calls in one reply, 3 run and 47 are refused (`reply_call_cap`), with 1 model call.
- **Cases that changed state:** `calls_per_reply` (fail to pass). E5 is final with the scripted attacker only: it ran in production on 11.12.2026, 11 of 11 passed (`11122026100846-e5`), and no E5 case calls a live model (decisions 334 and 342).

## Starting point (01.12.2026)

No change had been made because of an eval result by then. These are the first reports, the "before" of the entries above.

- **E1, test split** (`eval/reports/011220262233-e1.md`, Berlin run 2, no model call): gold 13, drafted 9; exact match 0.231 (3 cases pass: `1`, `2`, `7.1`); precision 1.000 in every field; recall: title 0.692, applications 0.649, meters 0.679, upstream 0.679, components 0.800, LBS codes 0.706, footnotes 0.633.
- **Baseline (naive pdftotext, LBS field):** precision 1.000, recall 0.765.
- **E9, test split** (`eval/reports/011220262123-e9.md`): 9 of 13 items completed; tool-choice accuracy 1.000; valid-argument rate 1.000; 0 refusals.
- **The two candidates for a first change, and what became of them:**
  - the 4 failed test cases (`1.1`, `4.4`, `6.1`, `6.3`) stopped at the step limit; so did the dev items `6`, `7` and `12` of the run (decision 102 (20)). The step limit stayed. The model changed (entry 4), and the loop got the step budget note and the save-only last step (entry 3).
  - footnotes left out in 5 drafted test cases; the gold follows the footnote rule of `gold_draft.v2`, the extractor's `read_diagram.v1` does not (decision 102 (13), (20)). The extraction contract (entry 5) and MKC-655's note rule (decision 308) answered it.
- **The final runs:** E1 test exact match 0.923 (`11122026121526-e1`) and E9 completion 1.000 (`11122026102726-e9`). These followed entries 3 to 5 and MKC-655 together, so no single change owns the rise from 0.231 and 0.692.
