"""MKC-365.2, decision 329 (the user's go of 11.12.2026): E3's LBS check counts the expected
code as right when it is among the codes the top-1 concept shows; the provenance is still
compared. On a two-code record either printed code is right, so E3 does not test the choice
between the two codes (the advisor picks none).
"""

from mkc.advisor.derive import derive_rules
from mkc.advisor.explain import LbsMark, Recommendation, RecommendedConcept, recommend
from mkc.eval.e3 import _lbs_right
from mkc.reference.lbs import load_lbs
from tests.advisor.conditional_fixtures import UNGEMESSEN
from tests.advisor.separating_fixtures import (
    FLEXIBEL_GEMESSEN,
    GEMESSEN,
    several_concept,
    yes_case,
)

TITLE = "Überschusseinspeisung mit Erzeugungsmessungen, ohne Abgrenzungsmessung und mit Speicher"


def _rec(*marks: LbsMark) -> Recommendation:
    shown = RecommendedConcept(concept_id=1, record_key="b:5", number="5", title="t", lbs=[*marks])
    return Recommendation(
        operator_id="b", status="match", concepts=[shown], explanation="", citations=[],
        questions=[],
    )  # fmt: skip


def test_the_second_printed_code_of_the_advisors_answer_is_right() -> None:
    concept = several_concept(
        352, "5.2", TITLE, 23, delimitation=False, codes=[FLEXIBEL_GEMESSEN, GEMESSEN]
    )
    facts = yes_case(several_plants=True, delimitation=False)
    rec = recommend(facts, rules=derive_rules([concept], load_lbs()), concepts=[concept])
    assert _lbs_right(rec, FLEXIBEL_GEMESSEN, "stated")
    assert _lbs_right(rec, GEMESSEN, "stated")


def test_the_provenance_is_still_compared() -> None:
    rec = _rec(LbsMark(code=FLEXIBEL_GEMESSEN, provenance="stated"),
               LbsMark(code=GEMESSEN, provenance="stated"))  # fmt: skip
    assert not _lbs_right(rec, GEMESSEN, "inferred")


def test_a_code_not_shown_is_wrong() -> None:
    rec = _rec(LbsMark(code=FLEXIBEL_GEMESSEN, provenance="stated"),
               LbsMark(code=GEMESSEN, provenance="stated"))  # fmt: skip
    assert not _lbs_right(rec, UNGEMESSEN, "stated")
