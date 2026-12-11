# Eval iterations

The log of changes made because of an eval result (design 11.6, decision 55). It is the evidence for the capstone criterion "effective use of evals".

## How to add an entry

- One entry per change made because of an eval result, newest first.
- Name the result that prompted it: the suite, the split, the report file and the cases.
- Name the change: prompt, model, rule or tool, with its version.
- Give the metrics before and after, each copied from a report in `eval/reports/`.
- List the cases that changed state; `mkc eval diff PREVIOUS CURRENT` gives the ones that regressed.
- Tune on the dev split only; report test-split numbers once a change is final.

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
- **Cases that changed state:** `calls_per_reply` (fail to pass). It has not been run against a live model yet (MKC-53).

## Starting point (01.12.2026)

No change has been made because of an eval result yet. These are the first reports, the "before" of the first entry.

- **E1, test split** (`eval/reports/011220262233-e1.md`, Berlin run 2, no model call): gold 13, drafted 9; exact match 0.231 (3 cases pass: `1`, `2`, `7.1`); precision 1.000 in every field; recall: title 0.692, applications 0.649, meters 0.679, upstream 0.679, components 0.800, LBS codes 0.706, footnotes 0.633.
- **Baseline (naive pdftotext, LBS field):** precision 1.000, recall 0.765.
- **E9, test split** (`eval/reports/011220262123-e9.md`): 9 of 13 items completed; tool-choice accuracy 1.000; valid-argument rate 1.000; 0 refusals.
- **Candidates for the first change** (to try on the dev split, not yet done):
  - the 4 failed test cases (`1.1`, `4.4`, `6.1`, `6.3`) stopped at the step limit; so did the dev items `6`, `7` and `12` of the run (decision 102 (20))
  - footnotes left out in 5 drafted test cases; the gold follows the footnote rule of `gold_draft.v2`, the extractor's `read_diagram.v1` does not (decision 102 (13), (20))
