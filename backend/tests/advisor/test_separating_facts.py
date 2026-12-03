"""MKC-317: the site facts and questions that separate Messkonzept 3.3, 4.2 and 5.2.

Pinned interface (the development agent builds it; decision block 121-123):

- `mkc.advisor.facts`: two new PV facts, `Pv.several_plants: bool | None = None` (several
  generation plants, each measured: the titles' "Erzeugungsmessungen") and
  `Pv.delimitation: bool | None = None` (a delimitation measurement, "Abgrenzungsmessung",
  between the plants, e.g. for different EEG tariffs). Their keys `pv.several_plants` and
  `pv.delimitation` follow `pv.generation_metered` in `FACT_KEYS`; `FACT_TEXT` has a line
  for each (the "is it stated?" decision, MKC-47); the model-facing `ExtractedPv` carries
  both, and `to_site_facts` keeps them.
- `mkc.advisor.questions`: two yes/no questions, nested like the battery's. `pv.several_plants`
  is asked when the PV has an own generation meter (`generation_metered` true) and the fact
  is `None`, whether or not the extraction listed it unknown (a `None` nobody asks satisfies
  nothing, so an unasked one would end at "no match" again). `pv.delimitation` is asked when
  `several_plants` is true and the fact is `None`. The delimitation question names the
  operator's term "Abgrenzungsmessung". MKC-317.2 (coordinator ruling 2, feature 52): this is
  the candidate list; `mkc.advisor.match.asked_questions`, the explainer and the `/questions`
  route keep the two only when a remaining concept depends on them
  (`test_asked_questions.py`).
- `mkc.advisor.match.open_facts`: also `pv.several_plants` while `pv.generation_metered` is
  open, and `pv.delimitation` while `pv.several_plants` is open (as `battery.inverter` while
  `battery.present` is open).
"""

from typing import Any

import pytest

from mkc.advisor.facts import (
    FACT_KEYS,
    FACT_TEXT,
    FactsExtraction,
    SiteFacts,
    _unstate,
    to_site_facts,
)
from mkc.advisor.match import open_facts
from mkc.advisor.questions import required_questions
from tests.advisor.separating_fixtures import (
    BERLIN,
    DELIMITATION,
    GENERATION,
    SEVERAL,
    yes_case,
)


def asked(facts: SiteFacts) -> dict[str, list[str]]:
    return {q.field: q.options for q in required_questions(facts)}


def site(pv: dict[str, Any] | None, unknown: list[str] | None = None) -> SiteFacts:
    return SiteFacts.model_validate(
        {
            "operator_id": BERLIN,
            "pv": pv,
            "battery": {"present": True, "inverter": "separate"},
            "extra_households": 0,
            "unknown": unknown or [],
        }
    )


# --- the facts -----------------------------------------------------------------------------


def test_the_new_fact_keys_follow_the_generation_meter() -> None:
    assert FACT_KEYS == (
        "pv.kwp",
        "pv.feed_in",
        "pv.generation_metered",
        "pv.several_plants",
        "pv.delimitation",
        "battery.present",
        "battery.inverter",
        "sve.modul14a",
        "extra_households",
    )


def test_site_facts_keep_the_new_pv_facts() -> None:
    facts = yes_case(several_plants=True, delimitation=False)

    pv: Any = facts.pv
    assert (pv.several_plants, pv.delimitation) == (True, False)
    assert facts.model_dump()["pv"]["several_plants"] is True


def test_the_new_pv_facts_default_to_unknown() -> None:
    pv: Any = yes_case().pv
    assert (pv.several_plants, pv.delimitation) == (None, None)


def test_the_new_fact_keys_can_be_listed_unknown() -> None:
    facts = site({"generation_metered": True}, unknown=[SEVERAL, DELIMITATION])
    assert facts.unknown == [SEVERAL, DELIMITATION]


def test_the_stated_decision_has_a_line_per_new_fact() -> None:
    texts = [FACT_TEXT[SEVERAL], FACT_TEXT[DELIMITATION]]  # type: ignore[index]
    assert all(t.strip() for t in texts)
    assert len(set(FACT_TEXT.values())) == len(FACT_TEXT) == len(FACT_KEYS)


def test_the_extraction_carries_the_new_facts_to_the_site() -> None:
    extraction = FactsExtraction.model_validate(
        {
            "site_kind": "household",
            "pv": {"feed_in": "surplus", "generation_metered": True, "several_plants": True,
                   "delimitation": True},
            "unknown": [],
        }
    )  # fmt: skip

    pv: Any = to_site_facts(extraction, BERLIN).pv
    assert (pv.several_plants, pv.delimitation) == (True, True)


def test_an_unstated_new_fact_is_nulled_and_listed() -> None:
    facts = yes_case(several_plants=True, delimitation=True)

    out = _unstate(facts, [SEVERAL, DELIMITATION])  # type: ignore[list-item]

    pv: Any = out.pv
    assert (pv.several_plants, pv.delimitation) == (None, None)
    assert out.unknown == ["pv.kwp", SEVERAL, DELIMITATION]


# --- the questions -------------------------------------------------------------------------


@pytest.mark.parametrize("listed", [False, True], ids=["not-listed", "listed"])
def test_the_yes_case_asks_for_several_plants(listed: bool) -> None:
    questions = asked(yes_case(listed=listed))

    assert questions == {SEVERAL: ["yes", "no"]}


@pytest.mark.parametrize("listed", [False, True], ids=["not-listed", "listed"])
def test_several_plants_ask_for_the_delimitation(listed: bool) -> None:
    questions = asked(yes_case(listed=listed, several_plants=True))

    assert questions == {DELIMITATION: ["yes", "no"]}


def test_one_plant_asks_nothing_more() -> None:
    assert asked(yes_case(several_plants=False)) == {}


def test_answered_facts_ask_nothing_more() -> None:
    assert asked(yes_case(several_plants=True, delimitation=False)) == {}
    assert asked(yes_case(several_plants=True, delimitation=True)) == {}


def test_no_own_generation_meter_asks_neither() -> None:
    facts = site({"feed_in": "surplus", "generation_metered": False})
    assert asked(facts) == {}


def test_an_open_generation_meter_is_asked_first() -> None:
    facts = site({"feed_in": "surplus", "generation_metered": None}, unknown=[GENERATION])
    assert list(asked(facts)) == [GENERATION]


def test_no_pv_asks_neither() -> None:
    assert asked(site(None)) == {}


def test_the_question_texts_are_distinct_and_name_the_operator_term() -> None:
    several = {q.field: q.text for q in required_questions(yes_case())}[SEVERAL]
    delimitation = {q.field: q.text for q in required_questions(yes_case(several_plants=True))}[
        DELIMITATION
    ]

    assert several.strip() and delimitation.strip() and several != delimitation
    assert "Abgrenzungsmessung" in delimitation


# --- open facts (the matcher's dependencies) -----------------------------------------------


def test_an_open_generation_meter_opens_the_nested_facts() -> None:
    facts = site({"feed_in": "surplus", "generation_metered": None}, unknown=[GENERATION])
    assert {GENERATION, SEVERAL, DELIMITATION} <= open_facts(facts)


def test_open_several_plants_open_the_delimitation() -> None:
    assert open_facts(yes_case()) == {SEVERAL, DELIMITATION}


def test_answered_several_plants_close_their_facts() -> None:
    assert open_facts(yes_case(several_plants=True)) == {DELIMITATION}
    assert open_facts(yes_case(several_plants=False)) == set()
