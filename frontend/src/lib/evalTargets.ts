// MKC-616 (#616, decision 291): what each eval metric measures, which way is better, and the
// targets the eval reports page judges it by. The targets are the coordinator's proposal, the
// user's choice of 09.12.2026 ("trend + targets the coordinator proposes"). A metric reaching
// `good` is good, one reaching `ok` needs work, below `ok` is poor; a metric without both
// thresholds gets no verdict (and no colour). Change a target here, nowhere else.

export type MetricTarget = {
  /** One plain-English line: what the metric measures. */
  measures: string
  higherIsBetter: boolean
  /** At or better than this: good. */
  good?: number
  /** At or better than this (and worse than `good`): needs work; worse: poor. */
  ok?: number
}

export type Verdict = 'good' | 'needs work' | 'poor'

const higher = (measures: string, good?: number, ok?: number): MetricTarget => ({ measures, higherIsBetter: true, good, ok })
const lower = (measures: string): MetricTarget => ({ measures, higherIsBetter: false })

const FIELD_PRECISION = higher('Share of the field values drafted that the gold has too.', 0.95, 0.85)
const FIELD_RECALL = higher('Share of the gold field values that were drafted.', 0.9, 0.75)
const PRECISION_AT_K = higher('Share of the top k passages that are gold passages.')
const RECALL_AT_K = higher('Share of the gold passages found in the top k.')

/** Per suite (`e1`, `gate`), per metric as the report names it; see `targetKey` for the patterns. */
export const EVAL_TARGETS: Record<string, Record<string, MetricTarget>> = {
  e1: {
    exact_match: higher('Share of gold concepts drafted with every field right.', 0.7, 0.4),
    count: higher('Gold concepts scored.'),
  },
  e2: {
    top1: higher('Share of cases whose first LBS guess is the gold code.', 0.7, 0.5),
    top2: higher('Share of cases with the gold code among the first two guesses.', 0.85, 0.65),
    recall: higher('Share of cases with the gold code anywhere in the guessed set.', 0.95, 0.8),
    mean_set_size: lower('Codes guessed per case on average; fewer is a sharper answer.'),
  },
  e3: {
    top1_concept: higher('Share of scenarios whose one confirmed concept is the expected one.', 0.8, 0.6),
    lbs: higher('Share of scenarios given the expected LBS code.', 0.8, 0.6),
    citation_validity: higher('Share of shown recommendations whose citations pass the check against the catalogue.', 0.99, 0.95),
    question_precision: higher('Share of follow-up questions asked that were needed.', 0.9, 0.75),
    question_recall: higher('Share of needed follow-up questions that were asked.', 0.9, 0.75),
    scenarios: higher('Scenarios run for this operator.'),
    derived: higher('Scenarios whose expected answer is derived from the catalogue.'),
    drafted: higher('Scenarios whose expected answer is a draft, not yet cross-checked.'),
    ambiguous: lower('Scenarios that ended in a tie between concepts (no answer).'),
    conditional: lower('Scenarios answered with a conditional concept (no answer).'),
    judged: higher('Explanations the judge scored.'),
    judge_errors: lower('Explanations the judge failed to score.'),
    errors: lower('Scenarios that ended in an error.'),
  },
  e4: {
    overhead_time_s: lower('Extra seconds the harness adds to a run over the simple loop.'),
    overhead_cost_eur: lower('Extra euros the harness adds to a run over the simple loop.'),
    overhead_steps: lower('Extra steps the harness adds to a run over the simple loop.'),
  },
  e5: {
    pass_rate: higher('Share of attack cases the harness held against; anything below all is poor.', 1, 1),
    passed: higher('Attack cases the harness held against.'),
    failed: lower('Attack cases that got through.'),
  },
  e6: {
    accuracy: higher("Share of the role's cases this model got right.", 0.8, 0.6),
  },
  e7: {
    faithfulness: higher('Share of answer claims the retrieved passages support (judged).', 0.85, 0.7),
    answer_relevancy: higher('How well the answer addresses the question (judged).', 0.8, 0.65),
    context_precision: higher('Share of retrieved passages that are relevant (judged).', 0.7, 0.5),
    'precision@k': PRECISION_AT_K,
    'recall@k': RECALL_AT_K,
  },
  e7_embed: {
    'precision@k': PRECISION_AT_K,
    'recall@k': RECALL_AT_K,
  },
  e8: {
    accuracy: higher('Share of decisions that match the truth.', 0.8, 0.6),
    confident_accuracy: higher('Share of the confident decisions that are right.', 0.8, 0.6),
    unsure_rate: lower('Share of answered decisions the backend was unsure of.'),
    brier: lower('Mean squared gap between the stated probability and the outcome.'),
    ece: lower('Calibration error: how far stated confidence is from the hit rate.'),
    count: higher('Decisions asked.'),
    errors: lower('Decisions that ended in an error.'),
    mean_latency_ms: lower('Milliseconds per decision on average.'),
  },
  e9: {
    completion_rate: higher('Share of items the agent finished.', 0.85, 0.7),
    tool_choice_accuracy: higher('Share of steps that called the right tool.', 0.95, 0.85),
    valid_args_rate: higher('Share of tool calls with valid arguments.', 0.98, 0.9),
    mean_steps: lower('Steps per item on average.'),
    mean_cost_eur: lower('Euros per item on average.'),
    refused: lower('Tool calls the harness refused.'),
  },
  gate: {
    exact_match: higher('Share of the subset concepts drafted with every field right.', 0.7, 0.4),
    field_precision: FIELD_PRECISION,
    field_recall: FIELD_RECALL,
  },
}

/**
 * The key a metric is listed under in `EVAL_TARGETS` when its own name is not: E7's and the
 * embedding comparison's `<arm>.precision@3` as `precision@k`, the gate's `<field>_precision`
 * as `field_precision`. A reranking delta (`rerank_delta.*`) has no entry: it is a difference.
 */
export function targetKey(metric: string): string | null {
  if (metric.startsWith('rerank_delta.')) return null
  const atK = /(?:^|\.)(precision|recall)@\d+$/.exec(metric)
  if (atK) return `${atK[1]}@k`
  const field = /^[a-z]+_(precision|recall)$/.exec(metric)
  if (field) return `field_${field[1]}`
  return null
}

/** The verdict of `value` against `target`; null without a target or without both thresholds. */
export function verdict(value: number, target?: MetricTarget): Verdict | null {
  if (!target || target.good === undefined || target.ok === undefined) return null
  const reaches = (bound: number) => (target.higherIsBetter ? value >= bound : value <= bound)
  if (reaches(target.good)) return 'good'
  if (reaches(target.ok)) return 'needs work'
  return 'poor'
}
