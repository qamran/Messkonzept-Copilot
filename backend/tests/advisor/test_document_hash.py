"""MKC-37 (coordinator, 01.12.2026): the real catalogue's `body.source.document` holds no hash
(the operator id, or `unknown`); the record's `document_hash` column does. `Concept` carries
it, and the match result and the drafted citation use it."""

from mkc.advisor.match import Concept, match
from tests.advisor.scenarios import C1, OPERATOR, R_BEZUG, facts

HASH = "a" * 64


def realistic(concept: Concept) -> Concept:
    body = concept.body.model_dump() | {"source": {"document": "unknown", "page": 31}}
    return Concept.model_validate(
        {"id": concept.id, "concept_key": "1", "body": body, "document_hash": HASH}
    )


def test_the_match_names_the_records_document() -> None:
    result = match(facts(), OPERATOR, rules=[R_BEZUG], concepts=[realistic(C1)])

    assert (result.candidates[0].document, result.candidates[0].page) == (HASH, 31)


def test_a_fixture_without_a_record_column_falls_back_to_the_body() -> None:
    assert C1.document == C1.body.source.document
    assert realistic(C1).document == HASH
