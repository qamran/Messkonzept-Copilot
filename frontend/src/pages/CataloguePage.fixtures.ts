// MKC-41 (feature 59): synthetic catalogue and comparison responses for the page tests.
// The shapes are the backend's (backend/tests/catalogue/test_catalogue_api.py and
// test_catalogue_comparison.py). All titles, codes and pages are made up.

export const BERLIN = 'stromnetz-berlin'
export const SACHSEN = 'sachsennetze'
export const MUSTER = 'musterstadt-netz'

export const CODE_A = '9991000000017'
export const CODE_B = '9991000000025'
export const CODE_F = '9991000000058'
export const CONDITION = 'mit gemessener Erzeugung'

const HASH_B = 'b'.repeat(64)
const HASH_S = '5'.repeat(64)
const HASH_M = '7'.repeat(64)

function entry(record_id: number, number: string, title: string, document: string, page: number,
  provenance: 'stated' | 'inferred', condition: string | null = null) {
  return { record_id, concept_key: number, number, title, document, page, provenance, condition }
}

export const B44 = entry(1, '4.4', 'Synthetic PV surplus with battery', HASH_B, 12, 'stated')
export const S35 = entry(2, '3-5', 'Synthetic PV and storage', HASH_S, 6, 'inferred')
export const B11 = entry(3, '1.1', 'Synthetic two-code concept', HASH_B, 3, 'stated', CONDITION)
export const B21 = entry(4, '2.1', 'Synthetic sibling of 1.1', HASH_B, 5, 'inferred')
export const S1 = {
  operator_id: SACHSEN, record_id: 5, concept_key: '1', number: '1',
  title: 'Synthetic concept without a code', document: HASH_S, page: 1,
}

/** Dataset A: the "Berlin 4.4 ≈ SachsenNetze 3-5" row (stated vs inferred), a shared code. */
export const COMPARISON = {
  operators: [SACHSEN, BERLIN],
  rows: [
    { code: CODE_A, by_operator: { [BERLIN]: [B44], [SACHSEN]: [S35] } },
    { code: CODE_B, by_operator: { [BERLIN]: [B11, B21] } },
  ],
  no_lbs: [S1],
}

function concept(e: ReturnType<typeof entry>, lbs: { code: string; provenance: string; condition: string | null }[]) {
  const { record_id, concept_key, number, title, document, page } = e
  return { record_id, concept_key, number, title, document, page, lbs }
}

export const CATALOGUE = {
  operators: [
    {
      operator_id: SACHSEN,
      concepts: [
        concept(S35, [{ code: CODE_A, provenance: 'inferred', condition: null }]),
        { record_id: 5, concept_key: '1', number: '1', title: S1.title, document: HASH_S, page: 1, lbs: [] },
      ],
    },
    {
      operator_id: BERLIN,
      concepts: [
        concept(B44, [{ code: CODE_A, provenance: 'stated', condition: null }]),
        concept(B11, [{ code: CODE_B, provenance: 'stated', condition: CONDITION }]),
        concept(B21, [{ code: CODE_B, provenance: 'inferred', condition: null }]),
      ],
    },
  ],
}

/** Dataset B: other data. 4.4 and 3-5 share no code; Berlin 2.1 pairs with a third operator. */
const B21_F = entry(11, '2.1', 'Synthetic shared supply', HASH_B, 5, 'stated')
const MA2_F = entry(12, 'A-2', 'Synthetic Musterstadt supply', HASH_M, 9, 'inferred')
export const OTHER_COMPARISON = {
  operators: [MUSTER, BERLIN],
  rows: [{ code: CODE_F, by_operator: { [BERLIN]: [B21_F], [MUSTER]: [MA2_F] } }],
  no_lbs: [],
}
export const OTHER_CATALOGUE = {
  operators: [
    { operator_id: MUSTER, concepts: [concept(MA2_F, [{ code: CODE_F, provenance: 'inferred', condition: null }])] },
    { operator_id: BERLIN, concepts: [concept(B21_F, [{ code: CODE_F, provenance: 'stated', condition: null }])] },
  ],
}

/** Berlin alone (ruling 5: today only Berlin has committed records). */
export const BERLIN_COMPARISON = {
  operators: [BERLIN],
  rows: [
    { code: CODE_A, by_operator: { [BERLIN]: [B44] } },
    { code: CODE_B, by_operator: { [BERLIN]: [B11, B21] } },
  ],
  no_lbs: [],
}
export const BERLIN_CATALOGUE = { operators: [CATALOGUE.operators[1]] }
