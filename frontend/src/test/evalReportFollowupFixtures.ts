// MKC-536 report fixtures (test agent): the shapes the MKC-42 fixtures do not cover. E3 with
// the real `metrics` of `e3._metrics` (nested per operator, `judge` null or an object, the
// advisor's `mode`), and `e7_embed` (`e7_embed_report`, MKC-58). The MKC-42 fixtures in
// `evalReportFixtures.ts` stay unchanged.

import type { ReportFixture } from '@/test/evalReportFixtures'

/** E3 (`e3_report`): `metrics` per operator, `mode` from the settings' model mode. */
export const E3_REAL: ReportFixture = {
  file: '051220261400-e3.json',
  report: {
    suite: 'e3',
    split: 'test',
    mode: 'replay',
    models: ['openrouter:vendor/judge-model'],
    prompt_versions: ['e3_judge.v1'],
    spend_eur: '0.001200',
    set_sizes: { 'stromnetz-berlin': 12, sachsennetze: 5 },
    metrics: {
      'stromnetz-berlin': {
        scenarios: 12,
        derived: 8,
        drafted: 4,
        top1_concept: 0.75,
        ambiguous: 1,
        conditional: 0,
        lbs: 0.9166666666666666,
        citation_validity: 1.0,
        question_precision: null,
        question_recall: 0.5,
        judge: null,
        judged: 0,
        judge_errors: 0,
        errors: 0,
      },
      sachsennetze: {
        scenarios: 5,
        derived: 5,
        drafted: 0,
        top1_concept: 0.4,
        ambiguous: 0,
        conditional: 1,
        lbs: 0.6,
        citation_validity: 0.8,
        question_precision: 0.25,
        question_recall: 0.125,
        judge: { faithfulness: 4.2, completeness: 3.6, honesty: 5, clarity: 4 },
        judged: 5,
        judge_errors: 0,
        errors: 0,
      },
    },
    notes: [],
    not_run: [],
    not_run_counts: {},
    cases: [{ key: 'stromnetz-berlin:scenario-01', passed: true, source: 'derived', expected: 'A1', top1: 'A1', status: 'ok', error: null }],
  },
}

/** e7_embed (`e7_embed_report`, MKC-58): each embedding model's metrics side by side. */
export const E7_EMBED: ReportFixture = {
  file: '061220260930-e7_embed.json',
  report: {
    suite: 'e7_embed',
    split: 'dev',
    k_values: [1, 5],
    embedding_models: ['openrouter:vendor/embed-a', 'openrouter:vendor/embed-b'],
    models: ['openrouter:vendor/embed-a', 'openrouter:vendor/embed-b'],
    prompt_versions: [],
    spend_eur: null,
    set_sizes: { questions: 30, scored: 28 },
    corpus_chunks: 412,
    gold_unverified: 0,
    notes: ['Embedding-model comparison (MKC-58).'],
    metrics: {
      'openrouter:vendor/embed-a.precision@1': 0.5,
      'openrouter:vendor/embed-a.recall@5': 0.8125,
      'openrouter:vendor/embed-b.precision@1': 0.25,
      'openrouter:vendor/embed-b.recall@5': 0.6,
    },
    cases: [{ key: 'q01', 'openrouter:vendor/embed-a recall@5': 1.0, 'openrouter:vendor/embed-b recall@5': 0.0 }],
  },
}
