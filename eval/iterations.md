# Eval iterations

The log of changes made because of an eval result ([design 11.6](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#116-eval-driven-improvement-log-decision-55), decision [55](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)). It is the evidence for the capstone criterion "effective use of evals".

**In one line:** each entry says what an eval found, what was changed because of it, and the numbers before and after.

## Contents

- [How to read this log](#how-to-read-this-log)
- [The changes at a glance](#the-changes-at-a-glance)
- [The entries](#the-entries), newest first: [8](#8-the-production-roles-after-the-bake-off) · [7](#7-the-reranker-is-on-by-default) · [6](#6-the-e6-judge-v1-to-v3) · [5](#5-the-prompt-says-where-each-field-comes-from) · [4](#4-the-extraction-and-lbs-models-chosen-from-e6) · [3](#3-the-loop-tells-the-model-when-its-steps-run-out) · [2](#2-the-rag-relevance-floor-is-04) · [1](#1-tool-calls-of-one-reply-are-capped)
- [Starting point (01.12.2026)](#starting-point-01122026)
- [How to add an entry](#how-to-add-an-entry)

## How to read this log

### The evals named here

| Eval | What it measures |
|---|---|
| **E1** | Extraction: does the agent's record of a concept match the gold (the checked answer key)? |
| **E2** | LBS inference: with the printed codes hidden, can code work out the right LBS code? |
| **E3** | The site advisor: does it recommend the right concept for a site? |
| **E5** | Safeguards: do the safety rules hold against a scripted attacker? |
| **E6** | Model comparison: several models on the same concepts, scored on gold and by an LLM judge. |
| **E7** | RAG (the legal-reasons search): does it find the right passages and answer faithfully? |
| **E9** | Agent trajectory: does the agent finish, pick the right tools and give valid arguments? |

### Words used often

| Word | Meaning |
|---|---|
| **dev / test split** | The eval cases are split in two. Changes are tuned on **dev**; final numbers are reported on **test**, which tuning never saw. |
| **gold** | The checked answer key the model's output is compared with. |
| **exact match** | A concept counts only if every field matches the gold. |
| **F1** | One score that combines precision (no wrong items) and recall (no missed items); 1.0 is perfect. |
| **precision@1** | How often the first passage found is a right one. |
| **judge** | A separate model that grades another model's output. |
| **report** | A file in `eval/reports/`, named by its time stamp (for example [`11122026121526-e1`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026121526-e1.md) is E1, 11.12.2026, 12:15:26). |

### The order of the entries

Entries [3](#3-the-loop-tells-the-model-when-its-steps-run-out) to [8](#8-the-production-roles-after-the-bake-off) were logged on 11.12.2026 for changes made on 10 and 11.12.2026, after [entry 2](#2-the-rag-relevance-floor-is-04). The numbers give the order they were logged, so entries [1](#1-tool-calls-of-one-reply-are-capped) and [2](#2-the-rag-relevance-floor-is-04) keep theirs. Several of these changes landed between the first runs and the final ones. The final E1 and E9 numbers followed them together, so no single entry owns those deltas (see [Starting point](#starting-point-01122026)).

## The changes at a glance

| # | Date | Eval | What the eval found | What changed | Before → after |
|---|---|---|---|---|---|
| [8](#8-the-production-roles-after-the-bake-off) | 11.12.2026 | E6 bake-off | Which models are best per role, quality first | `infer_lbs` to Grok 4.5; `facts` and `explain` to GPT-6.1 Terra; `extract_vision` stays GPT-6 Luna | E2 and E3: no case changed |
| [7](#7-the-reranker-is-on-by-default) | 11.12.2026 | E7 | The reranker finds the right passage far more often | The reranker is on by default | test precision@1 0.167 → 1.000 |
| [6](#6-the-e6-judge-v1-to-v3) | 10–11.12.2026 | E6 calibration | The judge agreed with too few human labels | Judge prompt v1 → v3 | agreement 5 of 12 → 9 of 12 |
| [5](#5-the-prompt-says-where-each-field-comes-from) | 10–11.12.2026 | E6 | Models invented fields and missed footnotes | The extraction contract in the prompt (`extract_system.v2`) | footnote F1 0.538 → 0.733 |
| [4](#4-the-extraction-and-lbs-models-chosen-from-e6) | 10.12.2026 | E6 | Better models for extraction and LBS reasons | `extract_vision` to GPT-6 Luna; `infer_lbs` to GPT-6 Sol | the E6 rows are the comparison |
| [3](#3-the-loop-tells-the-model-when-its-steps-run-out) | 10.12.2026 | E6 Job C | Models ran out of steps without saving | The loop warns when steps run out; the last step can only save | DeepSeek saves 5 of 6 after the note |
| [2](#2-the-rag-relevance-floor-is-04) | 11.12.2026 | E7 dev sweep | Which relevance floor answers the most questions | The floor from 0.5 to 0.4 | answered 10 → 11 of 14 |
| [1](#1-tool-calls-of-one-reply-are-capped) | 03.12.2026 | E5 | One reply could run 200 tool calls past the step limit | A cap on tool calls per reply | 200 of 200 ran → 3 run, 47 refused |

## The entries

### 8. The production roles after the bake-off

**11.12.2026 · decision [339](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)**

| | |
|---|---|
| **Result that prompted it** | The E6 bake-off in production on the eval database: six Berlin dev concepts, judge `e6_judge.v3`, candidates [`eval/e6/candidates-bakeoff.yaml`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/e6/candidates-bakeoff.yaml) ([`11122026130509-e6`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026130509-e6.md), [`11122026130715-e6-judge`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026130715-e6-judge.md)), read by the quality-first rule of decision [336](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log). |
| **Spend** | EUR 1.647023 (OpenRouter, list prices) and EUR 1.072789 (Claude API, the judge) |
| **Cases that changed state** | None in E2 or E3. |

**In plain words:**

- **Why a bake-off:** on 11.12.2026 the rule became "quality first, cost only breaks ties" (decision 336). The choices of [entry 4](#4-the-extraction-and-lbs-models-chosen-from-e6) were partly on cost, so they were checked again: a final head-to-head E6 run of the strongest models on the six dev concepts, graded by the improved judge (v3, [entry 6](#6-the-e6-judge-v1-to-v3)).
- **`extract_vision`** (reads the PDF): Luna **stays**. Luna, GPT-6.1 Sol and Grok 4.5 tied on every quality measure (perfect gold match, 54 of 54 correct by the judge, equally robust). With quality tied, the cheaper and faster one wins.
- **`infer_lbs`** (writes why an LBS code fits): Sol → **Grok 4.5**. The Sol models doubted a code the PDF actually prints (concept 4) in all three of their reasons, in two runs; the judge graded that "weak". Grok 4.5 and DeepSeek V4 Pro tied exactly (follows 6, weak 6, unsupported 7, of 19); Grok answers about twice as fast (23 against 45 seconds per call).
- **`facts`** (turns the user's free-text site description into structured facts) and **`explain`** (writes the "ask why" answer from the legal passages): **GPT-6.1 Terra**. A decision, not a measurement: Terra was not tested on these jobs before it was chosen.
- **Did anything break?** E2 (working out the LBS code): the same result in every case, as expected, because code, not the model, decides which codes are possible; the model only writes the reasoning. E3 (the site advisor): the same. E7: judged again, but with the reranker now on ([entry 7](#7-the-reranker-is-on-by-default)), so not comparable with before.
- **Cost of the bake-off:** about EUR 1.65 (OpenRouter, the models) and EUR 1.07 (Claude API, the judge).

**Change, role by role:**

| Role | Before | After | Why |
|---|---|---|---|
| `extract_vision` | GPT-6 Luna | GPT-6 Luna (stays) | Luna, GPT-6.1 Sol and Grok 4.5 tie on gold (exact match 1.0), on the judge (54 of 54 correct) and on robustness; cost and latency break the tie. |
| `infer_lbs` | GPT-6 Sol | Grok 4.5 | The Sol family doubts concept 4's printed code 9992000000167 in all three of its reasons (two runs), graded "weak". Grok 4.5 and DeepSeek V4 Pro 0813 tie on all 19 reasons (follows 6, weak 6, unsupported 7); latency breaks the tie (23025 against 45307 ms per call). |
| `facts`, `explain` | – | GPT-6.1 Terra | A decision, not a measurement: Terra was not measured on these roles when it was decided, so it is not an eval-driven change. |

**Before and after:**

| Eval | Before | After | Note |
|---|---|---|---|
| E2 test (Grok 4.5 writing the reasons) | [`11122026100845-e2`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026100845-e2.md) | [`11122026135236-e2`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026135236-e2.md) | The same numbers and the same result in every case, because code computes the candidate set. |
| E3 from text (after the move to Terra) | [`11122026121245-e3`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026121245-e3.md) | [`11122026135513-e3`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026135513-e3.md) | The same as before. |
| E7 judged | – | [`11122026143909-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026143909-e7.md) | Ran with the reranker on ([entry 7](#7-the-reranker-is-on-by-default)), so it is not like for like with the before. |

[↑ Back to the changes at a glance](#the-changes-at-a-glance)

### 7. The reranker is on by default

**11.12.2026 · decision [338](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)**

**Result that prompted it:** E7 with `--rerank` in production (J4), against hybrid retrieval:

| Split | Report | Metric | Hybrid | Reranked |
|---|---|---|---|---|
| test, 7 questions (6 scored) | [`11122026123220-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026123220-e7.md) | precision@1 | 0.167 | 1.000 |
| test | [`11122026123220-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026123220-e7.md) | recall@5 | 0.694 | 0.806 |
| dev | [`11122026123149-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026123149-e7.md) | precision@1 | 0.643 | 0.929 (delta 0.286) |

**In plain words:**

- **Before:** the "ask why" search was **hybrid**: keyword search (the same words as the question) plus meaning search (similar meaning, other words). The top passages went to the model that writes the answer. But "similar words or meaning" is not the same as "answers the question".
- **A reranker** is a second model that re-reads the top passages (up to 20) with the question and puts them in a new order, best answer first.
- Like a library search that gives 20 books on your topic, and a librarian who looks through them and says "this one answers your question, start here".
- **The measure:** precision@1, how often the first passage is a right one. Test: 1 of 6 → 6 of 6. Dev: 0.643 → 0.929. recall@5 (the right passages in the top 5) rose too, 0.694 → 0.806.
- **Honest note:** 6 of 6 came from one pass. Over three later passes with the reranker on, the mean was 0.889 (0.833 to 1.000): still far above 0.167.
- **Cost:** one more model call per "ask why" question. `MKC_RAG_RERANK=false` turns it off.
- **Open limit:** the guard (the check that screens text for hidden instructions) does not screen the passages before they reach the reranker.

**Change:** `Settings.rag_rerank` defaults to true (`MKC_RAG_RERANK=false` turns it off). One more `rerank` call per "ask why" question.

**Before and after:**

- **Before:** hybrid order, test precision@1 0.167.
- **After:** reranked, test precision@1 1.000 in that pass. Over three later judged passes with the reranker on, reranked precision@1 had a mean of 0.889, from 0.833 to 1.000 (decision [341](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log), the [README](https://github.com/qamran/Messkonzept-Copilot/blob/main/README.md)'s E7 row).

**Known limit:** [PR #519](https://github.com/qamran/Messkonzept-Copilot/pull/519)'s review note 2 stays open: the pool of up to 20 passages reaches the `rerank` model without a guard screen (decision [338](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)).

[↑ Back to the changes at a glance](#the-changes-at-a-glance)

### 6. The E6 judge v1 to v3

**10 and 11.12.2026 · decisions [321](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log) and [322](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)**

**Result that prompted it:** the E6 calibration (decision [305](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)). `e6_judge.v1` agreed with 5 of 12 calibration labels ([`10122026174514-e6-judge`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/10122026174514-e6-judge.md), share 0.417). It graded every reason with a printed code `follows` (5 of 5) and never called a reason with an unprinted code `unsupported` (0 of 7).

**In plain words:**

- **The judge** is a separate model (Claude Fable 5.2) that grades the other models' work. For each LBS reason it says `follows`, `weak` or `unsupported`. A judge is a model too, so it can be wrong: it has to be checked before its grades are trusted.
- **Calibration** is that check: 12 LBS reasons got checked labels (the grade each should get), and the judge's grades were compared with them.
- Like giving a new teacher 12 papers an experienced teacher already marked, and seeing how often they agree.
- **v1 agreed only 5 of 12 times, and was too lenient:** when the PDF printed the code, it always said `follows` (5 of 5) without really checking; when the code was worked out, not printed, it never said `unsupported` (0 of 7).
- Like a teacher who gives full marks whenever the answer matches the textbook and never fails a guess, because they can't check the working.
- **The fix:**
  - **v2:** the judge gets the official description of each LBS code (the BDEW Codeliste), so it can check that the code fits the facts. Whether the code was printed is stored next to each grade, but never shown to the judge, so it can't lean on it.
  - **v3:** v2's LBS checks, and the extraction grading checks against the filling-in rules of [entry 5](#5-the-prompt-says-where-each-field-comes-from), with the concept's meter table.
- **Result:** 5 of 12 (42 %) → **9 of 12 (75 %)**, both graded on the same saved E6 report, so like for like.
- **"The printed rule agrees with 12 of 12":** the simple rule "the reason is good if the PDF printed the code" matches all 12 labels. In this small set, whether the code was printed explains the labels completely.
- **Limits:** v2 was never checked on its own; and the check covers only the 12 LBS reasons, not the judge's extraction grades.

**Change:**

| Version | What changed | Decision |
|---|---|---|
| `e6_judge.v2` | The LBS request carries the Codeliste structures of each code, and the verdict grades whether the code fits the facts. Each judged code also carries `printed`, a fact from the gold beside the verdict, never sent to the judge. | 321 |
| `e6_judge.v3` | The extraction task grades against the extractor's contract, with the concept's meter table in a `meter_table` tag. The LBS task is v2's. | 322 |

**Before and after:**

| | Agreement with the 12 calibration labels | Report |
|---|---|---|
| Before (v1) | 5 of 12 (share 0.417) | [`10122026174514-e6-judge`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/10122026174514-e6-judge.md) |
| After (v3, on the same committed report) | 9 of 12 (share 0.75); the printed rule agrees with 12 of 12 | [`11122026085115-e6-judge`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026085115-e6-judge.md) |

No calibration of v2 alone is recorded.

**Known limit:** the calibration covers the 12 LBS reasons only, not the extraction grades.

[↑ Back to the changes at a glance](#the-changes-at-a-glance)

### 5. The prompt says where each field comes from

**Built 10.12.2026, merged 11.12.2026 · decisions [319](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log), [320](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log) and [322](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)**

**Result that prompted it:** the prompt critique of the E6 results of 10.12.2026 ([`10122026174514-e6`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/10122026174514-e6.md)):

| Problem found | Decision |
|---|---|
| Models invented `source.document` (`document`, `dummy`, `edition-1`, `unknown`), because the task never held the hash. | 319 |
| `ME Δt 15` had no single place in a draft. | 320 |
| On every concept a candidate drafted, the facts E1 missed were only in `footnotes`. | 300 |
| GPT-6 Luna added meter bands not on the page on two concepts. | 302 |

**In plain words:**

- **What went wrong:**
  - Each draft must name the PDF it came from, by its code (hash). The model never got that code, so it invented values like `dummy` or `unknown`.
  - `ME Δt 15` (a meter that records every 15 minutes) landed in different fields in different drafts.
  - Every fact the models missed was in the **footnotes**, the small print under the diagram.
  - GPT-6 Luna added power bands the page does not print.
- **The cause:** the prompt never said where each field comes from, so the model guessed.
- Like a tax form with no filling-in instructions: people guess which box a number goes in, and make up what they don't know.
- **The fix:**
  1. A new prompt, `extract_system.v2`, with a fixed part "How to fill the draft:" that says, field by field, where on the page the value comes from (the "extraction contract").
  2. The harness, not the model, writes `source.document`, so it can't be invented.
  3. `ME Δt 15` goes in one place only: a meter type from the meter table.
  4. The `extract_tables` tool's text says when to call it.
- **Result** (same model, old prompt against new): field F1 0.937 → 0.959, footnote F1 0.538 → **0.733**, exact match (footnotes aside) 1.0 both times. F1 is one score from 0 to 1 for "nothing wrong" and "nothing missed" together; 1.0 is perfect.
- **But:** two tool fixes, [MKC-655](https://github.com/qamran/Messkonzept-Copilot/issues/655) and [MKC-668](https://github.com/qamran/Messkonzept-Copilot/issues/668), landed between the two runs too, so the footnote gain is not the prompt's alone.

**Change:**

- `extract_system.v2`, with a fixed part "How to fill the draft:" that says where each field comes from (decision [322](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)).
- The harness writes `source.document`, never the model (decision [319](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)).
- `ME Δt 15` is a meter type from the meter table only (decision [320](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)).
- `extract_tables`' tool text says when to call it.

**Before and after** (GPT-6 Luna both times):

| Metric | Before: `extract_system.v1` ([`10122026174514-e6`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/10122026174514-e6.md)) | After: `extract_system.v2` ([`11122026084722-e6`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026084722-e6.md)) |
|---|---|---|
| field F1 | 0.937 | 0.959 |
| footnote F1 | 0.538 | 0.733 |
| exact match without footnotes | 1.0 | 1.0 |

In the database after the change, `source.document` was the edition hash on all 6 drafts, `ME … Δt 15` appeared only as a meter type, and `formulas` was empty.

**Known limit:** between the two runs, [MKC-655](https://github.com/qamran/Messkonzept-Copilot/issues/655) (decisions [307](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log) to [309](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log): notes under a diagram into `footnotes`, printed bands, no repeated meters) and [MKC-668](https://github.com/qamran/Messkonzept-Copilot/issues/668) (a note line must start at the text column's left edge) also changed the tools. So the footnote gain is not the prompt's alone.

**Were the footnotes fixed in the end?** Yes, but not by the prompt alone. Three things did it together:

1. **The prompt and the two tool fixes** (this entry, MKC-655, MKC-668): footnote F1 0.538 → 0.733 ([`11122026084722-e6`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026084722-e6.md)). Better, not perfect.
2. **Most of the rest was the answer key, not the model:** the six dev gold rows wrote their footnote lists in another form than the test gold. Once the dev gold was brought to the test gold's form, the same drafts scored exact match 1.0, footnotes included ([`11122026104815-e6`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026104815-e6.md)).
3. **The final test run confirms it** ([`11122026121526-e1`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026121526-e1.md)): footnotes 30 of 30 found, none invented (precision and recall 1.000); exact match 0.923, 12 of 13 records fully right. At the start (01.12.2026) footnote recall was 0.633 and exact match 0.231.

The eval cannot say how much of the gain each of the three made.

[↑ Back to the changes at a glance](#the-changes-at-a-glance)

### 4. The extraction and LBS models chosen from E6

**10.12.2026 · decision [302](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)**

**Result that prompted it:** the merged E6 reports on the six Berlin dev concepts ([`10122026174514-e6`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/10122026174514-e6.md), [`10122026174514-e6-judge`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/10122026174514-e6-judge.md)).

**In plain words:**

- **What E6 is:** the model comparison. Several models run the same six Berlin dev concepts, and each is scored two ways: against the **gold** (the checked answer key) and by a **judge** (a separate model that grades each field or reason as right or wrong). It shows which model is best for each job.
- **Roles:** the app uses a model per job. `extract_vision` reads the PDF pages and writes the draft record. `infer_lbs` writes **why** an LBS code fits when the PDF does not print it (code works out which codes are possible; the model writes the reasoning). Until 10.12.2026 both used Gemini 3.8 Flash, a cheap first pick never compared with anything.
- **Extraction:** all six models got the **same gold scores**, so the answer key showed no winner. The judge did see a difference: Gemini 70 %, Luna 77 %, Spark 83 % of fields correct. Luna was taken over Spark: no wrong or invented field, at about a tenth of the cost.
- Like three candidates who all pass the exam: the examiner rates one a little higher, but you hire the one who never wrote anything false and asks a tenth of the salary.
- **LBS reasons:** a clear winner. Reasons the judge found to follow from the facts: Gemini 7, GPT-6 Sol 14 (twice as many; 5 weak, 0 unsupported). So Sol took `infer_lbs`.
- **Limits:** no separate before-and-after run exists; the E6 tables are the comparison. Choosing Luna partly on cost was revisited when quality became the first rule (decision 336): in the bake-off ([entry 8](#8-the-production-roles-after-the-bake-off)) Luna stayed, and `infer_lbs` moved from Sol to Grok 4.5.

**Change** in [`backend/src/mkc/models/models.yaml`](https://github.com/qamran/Messkonzept-Copilot/blob/main/backend/src/mkc/models/models.yaml) (commit [`c5edf9e9`](https://github.com/qamran/Messkonzept-Copilot/commit/c5edf9e9)):

| Role | Before | After |
|---|---|---|
| `extract_vision` | `google/gemini-3.8-flash` | `openai/gpt-6-luna` |
| `infer_lbs` | `google/gemini-3.8-flash` | `openai/gpt-6-sol` |

**Evidence for the choice:**

- **`extract_vision`:** gold ties the six candidates (exact match without footnotes 1.0, footnote F1 0.538 and field F1 0.937 each). The judge's share of correct fields:

  | Model | Judge's share of correct fields |
  |---|---|
  | Gemini 3.8 Flash | 0.700 |
  | GPT-6 Luna | 0.767 |
  | Muse Spark 1.3 | 0.833 |

  Luna was taken over Spark for no wrong or invented field and about a tenth of Spark's cost; decision [336](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log) later made quality the first rule, and [entry 8](#8-the-production-roles-after-the-bake-off) re-decided it.
- **`infer_lbs`:** reasons graded `follows`: Gemini 3.8 Flash 7, GPT-6 Sol 14 (Sol: 5 weak, 0 unsupported).

**Before and after:** no run measured the two models on the same set as a production change; the E6 rows above are the comparison.

[↑ Back to the changes at a glance](#the-changes-at-a-glance)

### 3. The loop tells the model when its steps run out

**10.12.2026 · decision [299](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)**

**Result that prompted it:** production E6 Job C (`e6c-10121330`, stopped, no report committed). DeepSeek V4.1 Flash had every fact of concept 1.2 by step 2, then spent steps 3 to 12 re-rendering and re-reading without saving. Five items failed `step_limit` (EUR 0.76 at upper-bound prices). Muse Wonder 1.0 failed one Job B item the same way.

**In plain words:**

- Each concept gets **12 steps** (12 trips round the loop) to read the PDF and save a draft with `save_draft`. If 12 steps pass without a save, the item fails (`step_limit`) and nothing is kept.
- DeepSeek V4.1 Flash had every fact of concept 1.2 by step 2, but never saved: it spent steps 3 to 12 looking at the same pages again. Five items failed this way (about EUR 0.76).
- Like a student who finished the exam in 10 minutes but kept rechecking until the bell rang, and never handed the paper in.
- **The fix:**
  1. When 1 to 3 steps are left and nothing is saved, the loop adds a note: "N steps left, call `save_draft`".
  2. On the last step, `save_draft` is the only tool offered: the model can't look at pages any more.
  3. Both apply only when an item has more than 3 steps (production: 12). The step limit and the prompt did not change.
- Like a teacher saying "10 minutes left, hand it in", then taking the pencil away in the last minute so all you can do is hand in the paper.
- **Did it work?** The models that used to run out now mostly save (the table below).
- **But:** GPT-6 Luna, the model production uses, made no save after a note. So the note helps weaker models; it is not why production's concepts finish.

**Change:**

- When 1 to 3 steps are left after a turn without a saved draft, the loop adds a note naming the steps left and asking for `save_draft` (`step_budget_note`).
- The last step offers only `save_draft`.
- Both apply only when an item has more than 3 steps (production: 12). The step limit and the system prompt are unchanged.

**Before:** Job C, five DeepSeek V4.1 Flash items stopped at `step_limit` with no draft.

**After:** the reruns merged into [`10122026174514-e6`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/10122026174514-e6.md). Saves after a note (a save at step 10 or later of 12), as the [status doc](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/241120261430-project-status.md)'s [MKC-641](https://github.com/qamran/Messkonzept-Copilot/issues/641) entry counts them:

| Model | Saves after a note |
|---|---|
| DeepSeek V4.1 Flash | 5 of 6 (3.2 on the save-only step 12), and its check on 1.2 (step 12) |
| Mistral Large 4 | 3 of 6 |
| Gemini 3.8 Flash (rerun) | 1 of 2 |
| Muse Wonder (rerun) | 1 of 2 |

**Known limit:** GPT-6 Luna, the model production uses, made no save after a note (decision [302](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)). So the note is not why production's concepts finish.

[↑ Back to the changes at a glance](#the-changes-at-a-glance)

### 2. The RAG relevance floor is 0.4

**11.12.2026 · decision [337](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)**

**Result that prompted it:** the E7 dev sweep in production ([MKC-365](https://github.com/qamran/Messkonzept-Copilot/issues/365), [MKC-51](https://github.com/qamran/Messkonzept-Copilot/issues/51)'s part), one `--judge` pass per floor, dev split only. The pick rule (ruling B6) was written before the sweep: the most answered questions, then the faithfulness, then the context precision (each within 0.05), else 0.5.

**In plain words:**

- **The sweep:** the same E7 test was run several times in production, with one setting changed each time: the floor (0.3, 0.4, 0.5, 0.6).
- **One judged pass per floor:** at each floor the questions ran once, and a separate judge model graded the answers (`--judge`).
- **Dev split only:** only the 14 practice questions were used. The test questions stayed unseen, to check the chosen floor fairly afterwards.
- **The rule was written first:** how to choose the winner was decided before any result, so no one could pick the floor that looked best afterwards.
- **The rule, step by step:**
  1. The floor that answers the most questions wins.
  2. If floors tie, the best faithfulness wins.
  3. If still tied, the best context precision wins.
  4. In steps 2 and 3, scores less than 0.05 apart count as a tie: a gap that small could be luck.
  5. If nothing separates them, keep the old value, 0.5.
- Like a job interview: decide in advance to hire the best test score, then compare references, then experience; if still level, keep the person you have.
- Here step 1 was enough: 0.4 answered 11 questions, every other floor 10.

**The measures, in plain words:**

| Measure | Question it answers |
|---|---|
| Answered | How many of the 14 questions got an answer at all? |
| Faithfulness | Does the answer stick to what the passages say, without making things up? |
| Context precision | How many of the passages used were actually on topic? |
| Answer relevancy | Does the answer address the question that was asked? |

**The sweep:**

| Floor | Answered | Faithfulness | Context precision | Answer relevancy | Spend (EUR) | Report |
|---|---|---|---|---|---|---|
| 0.3 | 10 | 0.943 | 0.677 | 0.769 | 0.042299 | [`11122026122012-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026122012-e7.md) |
| **0.4** | **11** | **0.967** | 0.688 | 0.762 | 0.044459 | [`11122026122531-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026122531-e7.md) |
| 0.5 | 10 | 0.950 | 0.784 | 0.680 | 0.041909 | [`11122026122803-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026122803-e7.md) |
| 0.6 | 10 | 0.961 | 0.751 | 0.676 | 0.042731 | [`11122026123022-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026123022-e7.md) |

**Change:** `MKC_RAG_MIN_COSINE`'s default (`Settings.rag_min_cosine`, `DEFAULT_MIN_COSINE`) from 0.5 (provisional) to 0.4: the only floor with 11 answered questions.

**Before and after:**

| Metric | Before (0.5) | After (0.4) |
|---|---|---|
| Dev questions answered (of 14) | 10 | 11 |
| Faithfulness | 0.950 | 0.967 |
| Context precision | 0.784 | 0.688 |

**Known limit:** hybrid dev precision@1 varies between passes on the same set (0.643 in [`11122026121708-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026121708-e7.md), 0.571 in [`11122026122531-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026122531-e7.md)), so single-pass differences of that size are noise. The test split was judged once afterwards, at 0.4 ([`11122026123357-e7`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026123357-e7.md); the J4 script runs `MKC_RAG_MIN_COSINE=$PICK mkc eval e7 --split test --judge ...` with `PICK=0.4` from the sweep's pick; the report itself does not record the floor).

[↑ Back to the changes at a glance](#the-changes-at-a-glance)

### 1. Tool calls of one reply are capped

**03.12.2026 · decision [158](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)**

**Result that prompted it:** E5, the safeguard suite ([MKC-33](https://github.com/qamran/Messkonzept-Copilot/issues/33)), case `calls_per_reply`, while the test agent wrote it: one reply with 200 `render_region` calls ran all 200 with `max_steps_item=1`, because the item and run limits are checked only before the next model call. No E5 report file is committed for it; the case is the evidence ([`backend/src/mkc/eval/e5_cases.py`](https://github.com/qamran/Messkonzept-Copilot/blob/main/backend/src/mkc/eval/e5_cases.py)).

**In plain words:**

- The agent works in a loop: the model sends a reply, the harness runs the tool calls in it, and the results go back to the model. One trip round the loop is one **step**.
- A model can ask for many tool calls in **one** reply. The step limit counts trips round the loop, not the calls inside one trip.
- So the test's fake model sent one reply with 200 `render_region` calls. That was one step, so the step limit of 1 never stopped it, and all 200 ran.
- Like a shop that lets each customer come to the counter once but never limits the length of the shopping list.
- The fix is a second limit: at most 8 tool calls per reply in production (`MKC_ITEM_MAX_CALLS_PER_REPLY`; the test sets 3). The calls past it are refused, and the model is told why.

**Change:** a cap on the tool calls of one reply (`max_calls_reply`, decision [158](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)): the calls past the cap are refused with a structured refusal the model sees, and reach neither the registry nor the fault injector.

**Before and after:**

| | Before | After |
|---|---|---|
| One reply with many tool calls | 200 of 200 calls ran, past the step limit of 1 | of 50 calls in one reply, 3 run and 47 are refused (`reply_call_cap`), with 1 model call |
| Case `calls_per_reply` | fail | pass (scripted attacker) |

**Cases that changed state:** `calls_per_reply` (fail to pass). E5 is final with the scripted attacker only: it ran in production on 11.12.2026, 11 of 11 passed ([`11122026100846-e5`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026100846-e5.md)), and no E5 case calls a live model (decisions [334](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log) and [342](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)).

[↑ Back to the changes at a glance](#the-changes-at-a-glance)

## Starting point (01.12.2026)

No change had been made because of an eval result by then. These are the first reports, the "before" of the entries above.

### The first numbers

| Eval | Report | Result |
|---|---|---|
| E1, test split (Berlin run 2, no model call) | [`011220262233-e1`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/011220262233-e1.md) | gold 13, drafted 9; exact match 0.231 (3 cases pass: `1`, `2`, `7.1`); precision 1.000 in every field |
| Baseline (naive pdftotext, LBS field) | – | precision 1.000, recall 0.765 |
| E9, test split | [`011220262123-e9`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/011220262123-e9.md) | 9 of 13 items completed; tool-choice accuracy 1.000; valid-argument rate 1.000; 0 refusals |

E1 recall per field:

| Title | Applications | Meters | Upstream | Components | LBS codes | Footnotes |
|---|---|---|---|---|---|---|
| 0.692 | 0.649 | 0.679 | 0.679 | 0.800 | 0.706 | 0.633 |

### The two candidates for a first change, and what became of them

| Problem | What became of it |
|---|---|
| The 4 failed test cases (`1.1`, `4.4`, `6.1`, `6.3`) stopped at the step limit; so did the dev items `6`, `7` and `12` of the run (decision [102](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log) (20)). | The step limit stayed. The model changed ([entry 4](#4-the-extraction-and-lbs-models-chosen-from-e6)), and the loop got the step budget note and the save-only last step ([entry 3](#3-the-loop-tells-the-model-when-its-steps-run-out)). |
| Footnotes left out in 5 drafted test cases; the gold follows the footnote rule of `gold_draft.v2`, the extractor's `read_diagram.v1` does not (decision [102](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log) (13), (20)). | The extraction contract ([entry 5](#5-the-prompt-says-where-each-field-comes-from)) and [MKC-655](https://github.com/qamran/Messkonzept-Copilot/issues/655)'s note rule (decision [308](https://github.com/qamran/Messkonzept-Copilot/blob/main/docs/superpowers/specs/241120261330-messkonzept-copilot-design.md#18-decision-log)) answered it. MKC-655 fixed three faults of Berlin run 3 in the tools, not the prompt: the unmarked notes printed under a diagram now go into `footnotes`, word for word (decision 308); a meter band the page does not print gives a warning (decision 307); and a meter repeated exactly is stored once (decision 309). |

### The final runs

| Eval | Starting point | Final | Report |
|---|---|---|---|
| E1 test exact match | 0.231 | 0.923 | [`11122026121526-e1`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026121526-e1.md) |
| E9 completion | 0.692 (9 of 13) | 1.000 | [`11122026102726-e9`](https://github.com/qamran/Messkonzept-Copilot/blob/main/eval/reports/11122026102726-e9.md) |

These followed entries [3](#3-the-loop-tells-the-model-when-its-steps-run-out) to [5](#5-the-prompt-says-where-each-field-comes-from) and [MKC-655](https://github.com/qamran/Messkonzept-Copilot/issues/655) together, so no single change owns the rise from 0.231 and 0.692.

## How to add an entry

- One entry per change made because of an eval result, newest first. Add a row to [The changes at a glance](#the-changes-at-a-glance) too.
- Name the result that prompted it: the suite, the split, the report file and the cases.
- Name the change: prompt, model, rule or tool, with its version.
- Give the metrics before and after, each copied from a report in `eval/reports/`.
- List the cases that changed state; `mkc eval diff PREVIOUS CURRENT` gives the ones that regressed.
- Tune on the dev split only; report test-split numbers once a change is final.
