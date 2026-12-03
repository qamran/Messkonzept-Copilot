// MKC-43 (feature 61): synthetic responses of the public demo routes for the page tests.
// The catalogue and comparison are MKC-41's fixtures (the public routes give the same JSON);
// the examples have the shape `mkc demo build` stores (backend tests/public/test_demo_examples.py):
// `{examples: [{id, title, facts, recommendation}]}`. All titles, codes and pages are made up.

import { BERLIN, CATALOGUE, COMPARISON } from '@/pages/CataloguePage.fixtures'

export { CATALOGUE, COMPARISON }

export const INFERRED_CODE = '9992000000133'
export const STATED_CODE = '9992000000042'
const HASH = 'e'.repeat(64)

const facts = (pv: Record<string, unknown> | null, unknown: string[] = []) => ({
  operator_id: BERLIN,
  pv,
  battery: null,
  sve: [],
  extra_households: null,
  unknown,
  out_of_scope: [],
  flagged: [],
  unchecked: [],
})

/** A match on an inferred code: the page must never show it as stated. */
export const MATCH = {
  id: 'pv-metered',
  title: 'Synthetic house with PV and its own generation meter',
  facts: facts({ kwp: 9.5, feed_in: 'surplus', generation_metered: true, several_plants: false }),
  recommendation: {
    operator_id: BERLIN,
    status: 'match',
    concepts: [
      {
        concept_id: 3,
        record_key: `${BERLIN}:3`,
        number: '3',
        title: 'Synthetic PV surplus with a generation meter',
        lbs: [{ code: INFERRED_CODE, provenance: 'inferred' }],
      },
    ],
    conditional: [],
    explanation: 'Synthetic explanation: Messkonzept 3 fits the site; its LBS code is inferred.',
    citations: [{ record_key: `${BERLIN}:3`, concept_id: 3, number: '3', document: HASH, page: 17 }],
    questions: [],
    legal_reasons: null,
  },
}

/** A conditional result: the concepts are shown apart, with the answer each one needs. */
export const CONDITIONAL = {
  id: 'pv-meter-open',
  title: 'Synthetic house with PV, generation meter not yet known',
  facts: facts({ kwp: 9.5, feed_in: 'surplus', generation_metered: null }, ['pv.generation_metered']),
  recommendation: {
    operator_id: BERLIN,
    status: 'conditional',
    concepts: [],
    conditional: [
      {
        concept_id: 2,
        record_key: `${BERLIN}:2`,
        number: '2',
        title: 'Synthetic PV surplus without a generation meter',
        lbs: [{ code: STATED_CODE, provenance: 'stated' }],
        depends_on: [{ field: 'pv.generation_metered', value: 'no' }],
      },
    ],
    explanation: 'Synthetic explanation: the result depends on the generation meter.',
    citations: [{ record_key: `${BERLIN}:2`, concept_id: 2, number: '2', document: HASH, page: 21 }],
    questions: [
      {
        kind: 'unknown_fact',
        text: 'Synthetic question: is the PV generation measured by its own meter?',
        record_keys: [`${BERLIN}:2`],
        field: 'pv.generation_metered',
        answers: [{ answer: 'no', record_keys: [`${BERLIN}:2`] }],
      },
    ],
    legal_reasons: null,
  },
}

export const EXAMPLES = { examples: [MATCH, CONDITIONAL] }
