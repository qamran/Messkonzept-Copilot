"""MKC-365.2, decision 329 (the ruling of 11.12.2026 on product finding 3, the user's go of
11.12.2026): a record that prints two LBS codes for one drawing (Berlin's 4, 4.1, 4.2, 4.4,
5, 5.1, 5.2, 6 and 11.1) is shown with every code the matched rows list, each with its
condition and its provenance. The advisor picks none.

Pinned interface (lane E, 11.12.2026):

- `RankedConcept.lbs`: a list of `LbsOption(code, provenance, condition)`, every entry of the
  record's `lbs` whose code a matched row lists, in the record's order. `lbs_code` and
  `lbs_provenance` stay (the first of them, the MKC-37 interface); nothing shown reads them.
- `LbsMark` gets `condition: str | None` (None when the record holds none);
  `RecommendedConcept.lbs` and `ConditionalRecommendation.lbs` hold one mark per option.
- The explanation of a record with two or more codes names every code with its provenance
  and condition, and closes by provenance: with every code stated it says the operator
  prints N codes and the condition decides; the advisor picks none. An inferred code is never
  said to be printed (the fix round after the review FAIL of PR #673). A one-code record's
  sentence is unchanged.
"""

from mkc.advisor.derive import derive_rules
from mkc.advisor.explain import LbsMark, check_citations, recommend
from mkc.advisor.match import Concept, LbsOption, match
from mkc.extraction.draft import MesskonzeptDraft
from mkc.reference.lbs import load_lbs
from tests.advisor.separating_fixtures import (
    FLEXIBEL_GEMESSEN,
    GEMESSEN,
    several_concept,
    yes_case,
)

MIT = "mit Anlagenzusammenfassung"
OHNE = "ohne Anlagenzusammenfassung"
TITLE = "Überschusseinspeisung mit Erzeugungsmessungen, ohne Abgrenzungsmessung und mit Speicher"


def _two_codes(conditions: tuple[str | None, str | None] = (MIT, OHNE)) -> Concept:
    concept = several_concept(
        352, "5.2", TITLE, 23, delimitation=False, codes=[FLEXIBEL_GEMESSEN, GEMESSEN]
    )
    body = concept.body.model_dump(mode="json")
    for entry, condition in zip(body["lbs"], conditions, strict=True):
        entry["condition"] = condition
    return concept.model_copy(update={"body": MesskonzeptDraft.model_validate(body)})


FACTS = yes_case(several_plants=True, delimitation=False)


def test_the_ranked_concept_carries_every_listed_code_with_its_condition() -> None:
    concept = _two_codes()
    result = match(
        FACTS, FACTS.operator_id, rules=derive_rules([concept], load_lbs()), concepts=[concept]
    )
    assert result.status == "match"
    assert result.candidates[0].lbs == [
        LbsOption(code=FLEXIBEL_GEMESSEN, provenance="stated", condition=MIT),
        LbsOption(code=GEMESSEN, provenance="stated", condition=OHNE),
    ]


def test_a_code_no_matched_row_lists_is_not_shown() -> None:
    concept = _two_codes()
    rows = [r.model_copy(update={"lbs": [GEMESSEN]}) for r in derive_rules([concept], load_lbs())]
    result = match(FACTS, FACTS.operator_id, rules=rows, concepts=[concept])
    assert [o.code for o in result.candidates[0].lbs] == [GEMESSEN]


def test_the_recommendation_shows_every_code_with_its_condition() -> None:
    concept = _two_codes()
    rec = recommend(FACTS, rules=derive_rules([concept], load_lbs()), concepts=[concept])
    assert rec.status == "match"
    assert rec.concepts[0].lbs == [
        LbsMark(code=FLEXIBEL_GEMESSEN, provenance="stated", condition=MIT),
        LbsMark(code=GEMESSEN, provenance="stated", condition=OHNE),
    ]
    check_citations(rec, [concept])


def test_the_explanation_names_both_codes_and_says_the_condition_decides() -> None:
    concept = _two_codes()
    rec = recommend(FACTS, rules=derive_rules([concept], load_lbs()), concepts=[concept])
    text = rec.explanation
    assert f"LBS code {FLEXIBEL_GEMESSEN} (stated by the operator) where '{MIT}'" in text
    assert f"LBS code {GEMESSEN} (stated by the operator) where '{OHNE}'" in text
    assert "the operator prints 2 codes for this concept and the condition decides" in text
    assert "the advisor picks none" in text


def test_a_code_without_a_printed_condition_is_named_without_one() -> None:
    concept = _two_codes((MIT, None))
    rec = recommend(FACTS, rules=derive_rules([concept], load_lbs()), concepts=[concept])
    assert rec.concepts[0].lbs[1] == LbsMark(code=GEMESSEN, provenance="stated", condition=None)
    assert f"LBS code {GEMESSEN} (stated by the operator) (" in rec.explanation


def test_a_one_code_record_reads_as_before() -> None:
    concept = several_concept(352, "5.2", TITLE, 23, delimitation=False, codes=[GEMESSEN])
    rec = recommend(FACTS, rules=derive_rules([concept], load_lbs()), concepts=[concept])
    assert rec.concepts[0].lbs == [LbsMark(code=GEMESSEN, provenance="stated")]
    assert rec.explanation.startswith(
        f"Messkonzept 5.2 ({TITLE}, page 23) with LBS code {GEMESSEN} (stated by the operator)"
        " fits the confirmed site facts."
    )


# The fix round after the review FAIL of PR #673 (finding 1; AGENTS.md: an inferred LBS code
# is never shown as if the operator had stated it): the closing clause follows the
# provenance. Only when every code is `stated` does the text say the operator prints them.

PRINTS_TWO = "the operator prints 2 codes for this concept"


def _with_provenance(provenance: tuple[str, str]) -> Concept:
    concept = _two_codes()
    body = concept.body.model_dump(mode="json")
    for entry, value in zip(body["lbs"], provenance, strict=True):
        entry["provenance"] = value
    return concept.model_copy(update={"body": MesskonzeptDraft.model_validate(body)})


def test_two_inferred_codes_are_never_said_to_be_printed() -> None:
    concept = _with_provenance(("inferred", "inferred"))
    rec = recommend(FACTS, rules=derive_rules([concept], load_lbs()), concepts=[concept])
    text = rec.explanation
    assert [m.provenance for m in rec.concepts[0].lbs] == ["inferred", "inferred"]
    assert PRINTS_TWO not in text
    assert "(the operator prints neither of these codes; both are inferred, not printed," in text
    assert "the condition decides; the advisor picks none)" in text


def test_a_stated_and_an_inferred_code_name_which_one_the_operator_prints() -> None:
    concept = _with_provenance(("stated", "inferred"))
    rec = recommend(FACTS, rules=derive_rules([concept], load_lbs()), concepts=[concept])
    text = rec.explanation
    assert PRINTS_TWO not in text
    assert (
        f"(the operator prints LBS code {FLEXIBEL_GEMESSEN} for this concept; LBS code"
        f" {GEMESSEN} is inferred, not printed; the condition decides; the advisor picks none)"
    ) in text


def test_two_stated_codes_keep_the_printed_sentence() -> None:
    rec = recommend(FACTS, rules=derive_rules([_two_codes()], load_lbs()), concepts=[_two_codes()])
    assert (
        f"where '{OHNE}' (the operator prints 2 codes for this concept and the condition decides;"
        " the advisor picks none) fits the confirmed site facts."
    ) in rec.explanation


def test_the_conditional_text_follows_the_provenance_too() -> None:
    concept = _with_provenance(("inferred", "inferred"))
    facts = yes_case(listed=True, delimitation=False)
    rec = recommend(facts, rules=derive_rules([concept], load_lbs()), concepts=[concept])
    assert rec.status == "conditional"
    assert [m.provenance for m in rec.conditional[0].lbs] == ["inferred", "inferred"]
    assert PRINTS_TWO not in rec.explanation
    assert "(the operator prints neither of these codes; both are inferred" in rec.explanation


def test_inferred_codes_beside_a_stated_one_no_row_lists_do_not_deny_it() -> None:
    """The record states a third code, but the matched rows list only the two inferred ones:
    the text must not say the operator prints no code for this concept."""
    concept = _with_provenance(("inferred", "inferred"))
    body = concept.body.model_dump(mode="json")
    body["lbs"].append(dict(body["lbs"][0], code="9992000000042", provenance="stated"))
    concept = concept.model_copy(update={"body": MesskonzeptDraft.model_validate(body)})
    rows = [
        r.model_copy(update={"lbs": [FLEXIBEL_GEMESSEN, GEMESSEN]})
        for r in derive_rules([concept], load_lbs())
    ]
    rec = recommend(FACTS, rules=rows, concepts=[concept])
    assert [m.code for m in rec.concepts[0].lbs] == [FLEXIBEL_GEMESSEN, GEMESSEN]
    assert "the operator prints no code" not in rec.explanation
    assert "(the operator prints neither of these codes; both are inferred, not printed," in (
        rec.explanation
    )
