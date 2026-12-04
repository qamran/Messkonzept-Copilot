// MKC-393 item 4 (decision 189): does a stored catalogue body read as a record? The history
// carries no validity flag, so the page decides from the body alone. A structural check of the
// backend's `MesskonzeptDraft` (`mkc/extraction/draft.py`): every required field with its type,
// and an LBS entry's provenance `stated` or `inferred`. It is not the schema: it does not check
// enum values, lengths or unknown fields, and it accepts an LBS `rationale` of null (a body the
// review pages already show). The server's check stays the one that counts.

type Fields = Record<string, unknown>

const isFields = (value: unknown): value is Fields => !!value && typeof value === 'object' && !Array.isArray(value)
const isText = (value: unknown): value is string => typeof value === 'string'
const isTextOrNull = (value: unknown): boolean => value === null || value === undefined || isText(value)
const listOf = (value: unknown, each: (item: unknown) => boolean): boolean => Array.isArray(value) && value.every(each)
const hasTexts = (value: unknown, keys: string[]): value is Fields => isFields(value) && keys.every((key) => isText(value[key]))

function isMeter(value: unknown): boolean {
  return (
    hasTexts(value, ['label', 'purpose']) &&
    listOf(value.directions, isText) &&
    isTextOrNull(value.upstream) &&
    (value.types === undefined || listOf(value.types, (t) => hasTexts(t, ['band', 'type'])))
  )
}

function isLbs(value: unknown): boolean {
  return (
    hasTexts(value, ['code']) &&
    (value.provenance === 'stated' || value.provenance === 'inferred') &&
    isTextOrNull(value.condition) &&
    isTextOrNull(value.rationale)
  )
}

const filled = (value: unknown): boolean => isText(value) && value.length > 0

/** The fields a revision's key check reads (decision 140 (2)), as the schema's types: a non-empty
 * concept number, operator and source document, and a whole page of at least 1. */
export function keyReadable(body: unknown): boolean {
  if (!isFields(body) || !isFields(body.source)) return false
  const page = body.source.page
  return filled(body.number) && filled(body.operator) && filled(body.source.document) && Number.isInteger(page) && (page as number) >= 1
}

/** True when `body` has every field of a record with its type (see above). */
export function isRecordBody(body: unknown): boolean {
  return (
    keyReadable(body) &&
    hasTexts(body, ['title']) &&
    listOf(body.applications, isText) &&
    listOf(body.meters, isMeter) &&
    listOf(body.components, (c) => hasTexts(c, ['kind', 'attached_to'])) &&
    (body.formulas === undefined || listOf(body.formulas, (f) => hasTexts(f, ['expression', 'provenance']))) &&
    listOf(body.lbs, isLbs) &&
    listOf(body.footnotes, isText)
  )
}
