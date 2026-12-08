// MKC-595.15 (issue #610): `GET /api/operators` answers for the "Operators and sources" tests.
// Pinned interface (backend/tests/operators_api/test_api.py): an array, one entry per operator
// of operators.yaml in file order, each with id, name, voltage_level, source_url,
// allowed_hosts, the edition facts (edition, pages, concepts, checked_by, note; each may be
// null), segmenter (bool), records (approved catalogue rows), latest_document
// ({document_hash, fetched_at} or null) and last_run ({id, state, started_at} or null).
// Synthetic counts, hashes and runs; the fourth operator is fictional.

export const BERLIN_URL = 'https://www.stromnetz.berlin/files/globalassets/dokumente/anschluss/messkonzepte_09-2026.pdf'
export const NEW_NETZ_URL = 'https://www.new-netz.de/mediathek/2025-09-10__Messkonzepte-NEW%20Netz.pdf'
export const MUSTER_URL = 'https://www.musterstadt.example/messkonzepte.pdf'

export const OPERATORS = [
  {
    id: 'stromnetz-berlin',
    name: 'Stromnetz Berlin GmbH',
    voltage_level: 'NS',
    source_url: BERLIN_URL,
    allowed_hosts: ['www.stromnetz.berlin'],
    edition: 'Messkonzepte, Ausgabe September 2026',
    pages: 33,
    concepts: null,
    checked_by: null,
    note: null,
    segmenter: true,
    records: 4,
    latest_document: { document_hash: 'b'.repeat(64), fetched_at: '2026-12-03T14:30:00+00:00' },
    last_run: { id: 17, state: 'stopped', started_at: '2026-12-05T08:15:00+00:00' },
  },
  {
    id: 'sachsennetze',
    name: 'Sachsen Netze GmbH',
    voltage_level: 'NS',
    source_url: 'https://www.sachsen-netze.de/dam/jcr:d69c0bbc-3e02-4c41-8967-7050e6b3e3ad/Standard-Messkonzepte.pdf',
    allowed_hosts: ['www.sachsen-netze.de'],
    edition: 'Standard-Messkonzepte in Niederspannung, 09/2025',
    pages: 9,
    concepts: 11,
    checked_by: 'MKC-27 (lane A2, decision 74)',
    note: null,
    segmenter: true,
    records: 2,
    latest_document: null,
    last_run: { id: 12, state: 'done', started_at: '2026-12-02T09:00:00+00:00' },
  },
  {
    id: 'new-netz',
    name: 'NEW Netz GmbH',
    voltage_level: 'NS',
    source_url: NEW_NETZ_URL,
    allowed_hosts: ['www.new-netz.de'],
    edition: 'Zulässige Messkonzepte, Stand 10.09.2025',
    pages: 11,
    concepts: null,
    checked_by: 'MKC-56 (lane A2, decision 231)',
    note: 'The URL carries the edition date: a new edition is a config change.',
    segmenter: true,
    records: 0,
    latest_document: null,
    last_run: null,
  },
  {
    id: 'musterstadt-netz',
    name: 'Musterstadt Netz GmbH',
    voltage_level: 'NS',
    source_url: MUSTER_URL,
    allowed_hosts: ['www.musterstadt.example'],
    edition: null,
    pages: null,
    concepts: null,
    checked_by: null,
    note: null,
    segmenter: false,
    records: 0,
    latest_document: null,
    last_run: null,
  },
]

/** Operators only the API names: proves the lists are not hard-coded. */
export const FICTIONAL_ONLY = [
  { ...OPERATORS[3], id: 'beispiel-netz', name: 'Beispiel Netz AG', segmenter: true, records: 3 },
]
