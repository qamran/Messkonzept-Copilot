# Eval iterations

The log of changes made because of an eval result (design 11.6, decision 55). It is the evidence for the capstone criterion "effective use of evals".

## How to add an entry

- One entry per change made because of an eval result, newest first.
- Name the result that prompted it: the suite, the split, the report file and the cases.
- Name the change: prompt, model, rule or tool, with its version.
- Give the metrics before and after, each copied from a report in `eval/reports/`.
- List the cases that changed state; `mkc eval diff PREVIOUS CURRENT` gives the ones that regressed.
- Tune on the dev split only; report test-split numbers once a change is final.

## Starting point (01.12.2026)

No change has been made because of an eval result yet. These are the first reports, the "before" of the first entry.

- **E1, test split** (`eval/reports/011220262210-e1.md`, Berlin run 2, no model call): gold 13, drafted 9; exact match 0.231 (3 cases pass: `1`, `2`, `7.1`); precision 1.000 in every field; recall: title 0.692, applications 0.649, meters 0.679, upstream 0.679, components 0.800, LBS codes 0.706, footnotes 0.633.
- **Baseline (naive pdftotext, LBS field):** precision 1.000, recall 0.765.
- **E9, test split** (`eval/reports/011220262123-e9.md`): 9 of 13 items completed; tool-choice accuracy 1.000; valid-argument rate 1.000; 0 refusals.
- **Candidates for the first change** (to try on the dev split, not yet done):
  - the 4 failed test cases (`1.1`, `4.4`, `6.1`, `6.3`) stopped at the step limit; so did the dev items `6`, `7` and `12` of the run (decision 102 (20))
  - footnotes left out in 5 drafted test cases; the gold follows the footnote rule of `gold_draft.v2`, the extractor's `read_diagram.v1` does not (decision 102 (13), (20))
