"""MKC-315, development agent (coordinator ruling 2): a confirmed match beside conditional
concepts. The explanation names the confirmed concept as the recommendation and lists the
conditional ones apart, as depending on the answers; it never mixes them."""

from mkc.advisor.explain import check_citations, recommend
from tests.advisor.scenarios import (
    CATALOGUE,
    ERZEUGUNG_EINE_MELO,
    OPERATOR,
    R_PV_METERED,
    facts,
    pv,
    rule,
)

GENERATION = "pv.generation_metered"

# C7 fits any PV site on this row (confirmed); C3 fits only if the generation meter is "yes".
ANY_PV = rule("pv-any", {"pv": True}, [ERZEUGUNG_EINE_MELO], {"meter_purposes": ["Einspeisung"]})
RULES = [ANY_PV, R_PV_METERED]
SITE = facts(pv=pv(generation_metered=None), unknown=[GENERATION])


def test_a_confirmed_match_and_a_conditional_concept_stay_apart() -> None:
    rec = recommend(SITE, rules=RULES, concepts=CATALOGUE)

    assert rec.status == "match"
    assert [c.number for c in rec.concepts] == ["7"]
    assert [c.number for c in rec.conditional] == ["3"]
    assert [c.record_key for c in rec.citations] == [f"{OPERATOR}:7", f"{OPERATOR}:3"]
    assert check_citations(rec, CATALOGUE) is None
    assert "ambiguous" not in [q.kind for q in rec.questions]
    [meter] = [q for q in rec.questions if q.field == GENERATION]
    assert [(a.answer, a.record_keys) for a in meter.answers] == [("yes", [f"{OPERATOR}:3"])]


def test_the_explanation_recommends_the_confirmed_concept_and_lists_the_others_apart() -> None:
    text = recommend(SITE, rules=RULES, concepts=CATALOGUE).explanation

    confirmed = text.index("Messkonzept 7")
    fits = text.index("fits the confirmed site facts")
    depends = text.index("depend on your answer")
    conditional = text.index("Messkonzept 3")
    assert confirmed < fits < depends < conditional
    assert text.count("fits the confirmed site facts") == 1
    assert "if own generation meter is yes" in text
