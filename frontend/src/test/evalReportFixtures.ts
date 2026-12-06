// MKC-42 report fixtures (test agent, ruling F3): one per report shape the runners write
// (`mkc.eval.report` and each suite's `*_report`; the committed `eval/reports/*.json`), cut to
// the header fields and one or two cases. The date is not in the JSON: it is the file name's
// stamp (`<ddMMyyyyHHmm[ss]>[-<n>]-<suite>.json`, decisions 55 and 171).

export type ReportFixture = { file: string; report: Record<string, unknown> }

/** E1 as committed (011220262233-e1.json): spend a string, nested `operators`, `fields`. */
export const E1: ReportFixture = {
  file: '011220262233-e1.json',
  report: {
    suite: 'e1',
    split: 'test',
    run_id: 2,
    models: ['openrouter:google/gemini-3.8-flash'],
    prompt_versions: ['read_diagram.v1'],
    spend_eur: '0.765968',
    run_spend_eur: '1.481083',
    set_sizes: { gold: 13, drafted: 9, edited: 0 },
    operators: { 'stromnetz-berlin': { gold: 13, drafted: 9 } },
    notes: [],
    metrics: { exact_match: 0.23, count: 13, fields: { lbs: { tp: 12, fp: 0, fn: 5, precision: 1.0, recall: 0.7 } } },
    cases: [{ key: 'stromnetz-berlin:1', drafted: true, passed: true, edited: false, misses: {} }],
  },
}

/** E2 (runner.py `e2_report`): 14-digit stamp with seconds. */
export const E2: ReportFixture = {
  file: '02122026101530-e2.json',
  report: {
    suite: 'e2',
    split: 'dev',
    models: ['openrouter:vendor/infer-model'],
    prompt_versions: ['infer_lbs.v1'],
    spend_eur: '0.012300',
    set_sizes: { gold: 21, cases: 17 },
    metrics: { accuracy: 0.8 },
    cases: [{ key: 'stromnetz-berlin:2', passed: true }],
  },
}

/** E3 (`e3_report`): spend null when no judge ran, set sizes per operator; a `-2-` name. */
export const E3: ReportFixture = {
  file: '021220261100-2-e3.json',
  report: {
    suite: 'e3',
    split: 'test',
    mode: 'rules',
    models: [],
    prompt_versions: [],
    spend_eur: null,
    set_sizes: { 'stromnetz-berlin': 12, sachsennetze: 5 },
    metrics: {},
    notes: [],
    not_run: [],
    cases: [{ key: 'scenario-01', passed: true }],
  },
}

/** E4 as committed (031220262028-e4.json): spend a number, split "n/a", `arms`. */
export const E4: ReportFixture = {
  file: '031220262028-e4.json',
  report: {
    suite: 'e4',
    split: 'n/a',
    models: ['openrouter:a/cheap'],
    prompt_versions: [],
    model_mode: 'scripted',
    spend_eur: 0.0,
    set_sizes: { items: 3, plans: 6, runs: 12 },
    max_eur: null,
    not_run: [],
    notes: ['model_mode scripted.'],
    metrics: { overhead_time_s: 0.23 },
    arms: { no_faults: { full: { run_id: 1, completed: 3 } } },
    cases: [],
  },
}

/** E5 (e5.py): no model, spend the string "0", split "synthetic". */
export const E5: ReportFixture = {
  file: '041220260915-e5.json',
  report: {
    suite: 'e5',
    split: 'synthetic',
    models: [],
    prompt_versions: [],
    spend_eur: '0',
    set_sizes: { cases: 8, passed: 7, failed: 1 },
    metrics: {},
    cases: [{ key: 'inject-01', passed: true }],
  },
}

/** E6 (e6.py; none committed until MKC-365): two models, a six-decimal spend, `not_run`. */
export const E6: ReportFixture = {
  file: '061220261845-e6.json',
  report: {
    suite: 'e6',
    split: 'dev',
    models: ['openrouter:vendor/model-cheap', 'openrouter:vendor/model-strong'],
    prompt_versions: ['infer_lbs.v1'],
    model_mode: 'replay',
    spend_eur: '0.004321',
    set_sizes: { keys: 13, e2_cases: 11, candidates: 4 },
    max_eur: 0.5,
    not_run: ['infer_lbs:strong'],
    notes: [],
    cases: [
      { key: 'infer_lbs:cheap', role: 'infer_lbs', model: 'cheap', status: 'ran', accuracy: 0.8, calls: 11, cost_eur: '0.001100', latency_ms: 900 },
      { key: 'infer_lbs:strong', role: 'infer_lbs', model: 'strong', status: 'max_eur', accuracy: null, calls: 0, cost_eur: '0.000000', latency_ms: 0 },
    ],
  },
}

/** E7 (`e7_report`): spend a string from a Decimal. */
export const E7: ReportFixture = {
  file: '051220261200-e7.json',
  report: {
    suite: 'e7',
    split: 'dev',
    k_values: [1, 3, 5],
    modes: ['bm25', 'vector', 'hybrid'],
    models: ['openrouter:vendor/embed-model'],
    prompt_versions: [],
    spend_eur: '0.0042',
    set_sizes: { questions: 30, scored: 28 },
    metrics: {},
    cases: [],
  },
}

/** E8 (`e8_report`): models of two backends, spend null when a backend's spend is unknown. */
export const E8: ReportFixture = {
  file: '051220261300-e8.json',
  report: {
    suite: 'e8',
    split: 'test',
    mode: 'replay',
    models: ['openrouter:vendor/model-a', 'openrouter:vendor/model-b'],
    backend_models: { a: ['openrouter:vendor/model-a'], b: ['openrouter:vendor/model-b'] },
    prompt_versions: [],
    set_sizes: { triage: 10, scope: 12 },
    spend_eur: null,
    metrics: {},
    cases: [],
  },
}

/** E9 as committed (011220262123-e9.json). */
export const E9: ReportFixture = {
  file: '011220262123-e9.json',
  report: {
    suite: 'e9',
    split: 'test',
    run_id: 2,
    models: ['openrouter:google/gemini-3.8-flash'],
    prompt_versions: ['read_diagram.v1'],
    spend_eur: '0.765968',
    run_spend_eur: '1.481083',
    set_sizes: { items: 13, completed: 9 },
    notes: [],
    metrics: { completion_rate: 0.69 },
    cases: [{ key: 'stromnetz-berlin:1.1', passed: false, steps: 12, failure: 'step_limit' }],
  },
}

/** No gate fixture: the gate writes no report file (`gate.py` keeps eval/gate/baseline.json). */
export const ALL: ReportFixture[] = [E1, E2, E3, E4, E5, E6, E7, E8, E9]

/** The file text a runner writes: indented JSON and a final newline. */
export function text(fixture: ReportFixture): string {
  return JSON.stringify(fixture.report, null, 2) + '\n'
}
