"""MKC-37: the catalogue's `concept_key` is the bare concept number (`1.2`); the record key
that binds a rule row is `<operator>:<number>` (`Concept.record_key`). Two operators' concept
`1` get distinct row ids and never share their rows."""

from typing import Any

from mkc.advisor.derive import derive_rules
from mkc.advisor.match import Concept, match
from mkc.reference.lbs import load_lbs
from tests.advisor.scenarios import C1, OPERATOR, OTHER_OPERATOR, facts


def bare(concept: Concept, operator: str) -> Concept:
    body: dict[str, Any] = concept.body.model_dump() | {"operator": operator}
    return Concept.model_validate({"id": concept.id, "concept_key": "1", "body": body})


OURS, THEIRS = bare(C1, OPERATOR), bare(C1, OTHER_OPERATOR).model_copy(update={"id": 999})


def test_the_record_key_names_the_operator() -> None:
    assert OURS.record_key == f"{OPERATOR}:1"
    assert C1.record_key == C1.concept_key  # already `<operator>:<number>`


def test_bare_keys_of_two_operators_derive_two_rows() -> None:
    rows = derive_rules([OURS, THEIRS], load_lbs())

    assert [(r.id, r.concept_key) for r in rows] == [
        ("andere-netz-1", f"{OTHER_OPERATOR}:1"),
        ("musterstadt-netz-1", f"{OPERATOR}:1"),
    ]


def test_rows_bind_by_record_key_across_operators() -> None:
    rows = derive_rules([OURS, THEIRS], load_lbs())

    result = match(facts(), OPERATOR, rules=rows, concepts=[OURS, THEIRS])

    assert [c.concept_id for c in result.candidates] == [OURS.id]
    assert [r.id for r in result.candidates[0].rules] == ["musterstadt-netz-1"]
