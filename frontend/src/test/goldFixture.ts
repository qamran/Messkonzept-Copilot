// MKC-30.17: a Gold check item shaped like Berlin 1.1 (the user's screenshot of 01.12.2026):
// four components (S, G, B, WR), a second reading by claude-haiku-5.5 with a meter S, other
// components and the footnote's word-level differences. Synthetic: no PDF, no real record.

const DOC = '4e12c90faeb35383dafe86f9ae55ddad220dea50d827167f009d22fe27b29a18'

export const WONDER_FOOTNOTE =
  '*1) Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei: - Anlagenzusammenfassungen nach KWKG - Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen'
export const HAIKU_FOOTNOTE =
  'Der Anschluss von weiteren Erzeugungsanlagen ist parallel möglich bei Anlagenzusammenfassungen nach KWKG, Anlagenzusammenfassungen nach EEG oder Parallelbetrieb von PV-Anlagen.'

export const DRAFT = {
  operator: 'stromnetz-berlin',
  number: '1.1',
  title: 'Erzeugungsanlage mit Speicher, Überschusseinspeisung',
  applications: ['PV-Anlagen mit Batteriespeicher', 'KWK-Anlagen mit Speicher'],
  meters: [
    { label: 'Z1', purpose: 'Zweirichtung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] },
    { label: 'Z2', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
  ],
  components: [
    { kind: 'S', attached_to: 'Z1' },
    { kind: 'G', attached_to: 'Z2' },
    { kind: 'B', attached_to: 'Z2' },
    { kind: 'WR', attached_to: 'Z2' },
  ],
  formulas: [],
  lbs: [{ code: '9992000000034', condition: null, provenance: 'stated', rationale: 'printed in the LBS bullet' }],
  footnotes: [
    WONDER_FOOTNOTE,
    'Die Beladung des Speichers erfolgt ausschließlich aus der Erzeugungsanlage. Die Entladung erfolgt in das öffentliche Netz.',
  ],
  source: { document: DOC, page: 5 },
}

export const SECOND = {
  ...DRAFT,
  title: 'Erzeugungsanlage mit Speicher',
  meters: [
    { label: 'Z1', purpose: 'Einspeisung', directions: ['Bezug', 'Einspeisung'], upstream: null, types: [] },
    { label: 'Z2', purpose: 'Erzeugung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
    { label: 'S', purpose: 'Abgrenzung', directions: ['Einspeisung'], upstream: 'Z1', types: [] },
  ],
  components: [
    { kind: 'G', attached_to: 'Z2' },
    { kind: 'B', attached_to: 'Z2' },
    { kind: 'SE', attached_to: 'Z1' },
  ],
  lbs: [{ code: '9992000000026', condition: null, provenance: 'stated', rationale: 'printed in the LBS bullet' }],
  footnotes: [
    HAIKU_FOOTNOTE,
    'Die Beladung des Speichers erfolgt ausschließlich aus der Erzeugungsanlage. Die Entladung erfolgt in das öffentliche Netz.',
  ],
}

export const GOLD_ITEM = {
  key: 'stromnetz-berlin:1.1',
  split: 'test',
  drafted_by: 'meta:muse-wonder-1.0',
  verified_by: null,
  payload: DRAFT,
  version: 'v1',
  second_opinion: { drafted_by: 'openrouter:anthropic/claude-haiku-5.5', differences: [], payload: SECOND },
}
