"""MKC-317 mutation pass (test agent): the title-reading survivors.

- A suspended hyphen before "bzw." or "sowie" is not a split word either (only "und" and
  "oder" were pinned; mutants dropping "bzw" or "sowie" from the exclusion survived).
- A hyphen with no whitespace after it is not a line-end split (a mutant with `-\\s*`
  survived).
- "Erzeugungsmessung" must be the whole word: a compound like "Erzeugungsmessungszähler"
  names neither form, so the plant count stays unset (a mutant without the word end gave
  "one plant").
- `FACT_TEXT` names the operator's term "Abgrenzungsmessung" (the decision request reads
  German input), and the plant-count question's text is pinned as the frontend shows it.
- `open_facts` opens the plant count only under an open generation meter and never reopens
  a stated delimitation under an open plant count.
- `asked_questions` keeps a gated question when any conditional concept depends on it, not
  only the first one.
"""

import pytest

from mkc.advisor.derive import derive_rules, normalise_title
from mkc.advisor.facts import FACT_TEXT, SiteFacts
from mkc.advisor.match import asked_questions, match, open_facts
from mkc.advisor.questions import required_questions
from mkc.reference.lbs import load_lbs
from tests.advisor.conditional_fixtures import production_facts
from tests.advisor.separating_fixtures import (
    DELIMITATION,
    GENERATION,
    SEPARATING_CATALOGUE,
    SEPARATING_RULES,
    SEVERAL,
    several_concept,
    yes_case,
)


@pytest.mark.parametrize(
    "printed",
    [
        "Erzeugungs- bzw. Abgrenzungsmessung",
        "Erzeugungs- sowie Abgrenzungsmessung",
        "Erzeugungs-messung",
    ],
)
def test_these_hyphens_stay(printed: str) -> None:
    assert normalise_title(printed) == printed


def test_a_compound_names_neither_plant_count() -> None:
    concept = several_concept(
        991,
        "9.8",
        "Überschusseinspeisung mit Erzeugungsmessungszähler",
        40,
        delimitation=False,
        codes=["9992000000133"],
    )
    (row,) = derive_rules([concept], load_lbs())

    assert "several_plants" not in dict(row.when.conditions())


def test_the_fact_text_names_the_operator_term() -> None:
    assert "Abgrenzungsmessung" in FACT_TEXT[DELIMITATION]


def test_the_plant_count_question_text() -> None:
    texts = {q.field: q.text for q in required_questions(yes_case())}

    assert texts[SEVERAL] == (
        "Are there several generation plants, each with a generation meter of its own?"
    )


def _with_pv(**pv: object) -> SiteFacts:
    site = yes_case()
    assert site.pv is not None
    return site.model_copy(update={"pv": site.pv.model_copy(update=pv)})


def test_no_plant_count_is_open_without_an_own_generation_meter() -> None:
    assert SEVERAL not in open_facts(_with_pv(generation_metered=False))
    assert DELIMITATION not in open_facts(_with_pv(generation_metered=False))


def test_a_stated_delimitation_is_not_reopened_by_an_open_plant_count() -> None:
    opened = open_facts(_with_pv(several_plants=None, delimitation=False))

    assert SEVERAL in opened
    assert DELIMITATION not in opened


def test_any_conditional_concept_keeps_a_gated_question() -> None:
    # A concept that depends only on the generation meter (2.2 of the open-meter case) put
    # first: the plant count is still asked, because 4.2, 5.2 and 3.3 depend on it.
    site = yes_case()
    result = match(site, site.operator_id, rules=SEPARATING_RULES, concepts=SEPARATING_CATALOGUE)
    open_meter = production_facts()
    other = match(
        open_meter, open_meter.operator_id, rules=SEPARATING_RULES, concepts=SEPARATING_CATALOGUE
    )
    [c22] = [c for c in other.conditional if c.number == "2.2"]
    assert [d.field for d in c22.depends_on] == [GENERATION]
    mixed = result.model_copy(update={"conditional": [c22, *result.conditional]})

    assert [q.field for q in asked_questions(site, mixed)] == [SEVERAL]
