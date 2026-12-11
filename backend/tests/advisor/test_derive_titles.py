"""MKC-317.1 (coordinator ruling 1, decision 122): the title is read as printed but with the
PDF's hyphenation and whitespace normalised before matching. Amended by decision 328
(MKC-365.2): a singular title over two or more generation meters is several plants, so the
title no longer decides alone.

A record's title comes from the PDF: a word split at the line end keeps its hyphen and a
space ("Erzeugungsmessun- gen"), and line breaks or double spaces stay in the text. A German
suspended hyphen ("Erzeugungs- und Abgrenzungsmessung") is not a split word and stays.
"""

import pytest

from mkc.advisor.derive import derive_rules, normalise_title
from mkc.reference.lbs import load_lbs
from tests.advisor.conditional_fixtures import berlin_concept
from tests.advisor.separating_fixtures import several_concept


@pytest.mark.parametrize(
    ("printed", "normalised"),
    [
        ("mit Erzeugungsmessun- gen", "mit Erzeugungsmessungen"),
        ("mit Erzeugungsmessun-\ngen", "mit Erzeugungsmessungen"),
        ("mit Erzeugungs\u00admessungen", "mit Erzeugungsmessungen"),
        (
            "mit  Erzeugungsmessung\n und ohne\tAbgrenzungs- messung",
            "mit Erzeugungsmessung und ohne Abgrenzungsmessung",
        ),
        ("Erzeugungs- und Abgrenzungsmessung", "Erzeugungs- und Abgrenzungsmessung"),
        ("Erzeugungs- oder Abgrenzungsmessung", "Erzeugungs- oder Abgrenzungsmessung"),
        ("mehrere PV- Anlagen", "mehrere PV- Anlagen"),
        (" Überschusseinspeisung ", "Überschusseinspeisung"),
    ],
)
def test_the_title_is_normalised(printed: str, normalised: str) -> None:
    assert normalise_title(printed) == normalised


def _derived(title: str) -> dict[str, object]:
    concept = several_concept(990, "9.9", title, 40, delimitation=False, codes=["9992000000133"])
    (row,) = derive_rules([concept], load_lbs())
    return dict(row.when.conditions())


def test_a_split_plural_still_means_several_plants() -> None:
    conditions = _derived(
        "Überschusseinspeisung mit Erzeugungsmessun- gen, ohne Abgrenzungs-\nmessung"
    )

    assert conditions["several_plants"] is True
    assert conditions["delimitation"] is False


def test_a_split_singular_stays_one_plant() -> None:
    # Decision 328 (MKC-365.2): two generation meters under a singular title now mean several
    # plants, so this test reads the split singular on a one-meter record (it used `_derived`,
    # two meters); what it pins, the split singular read as the singular, is unchanged.
    concept = berlin_concept(
        989, "9.7", "Überschusseinspeisung mit Erzeugungs-\nmessung und mit Speicher", 40,
        metered=True,
    )  # fmt: skip
    (row,) = derive_rules([concept], load_lbs())
    conditions = dict(row.when.conditions())

    assert conditions["several_plants"] is False
    assert "delimitation" not in conditions


def test_the_title_is_read_without_regard_to_case() -> None:
    conditions = _derived("ÜBERSCHUSSEINSPEISUNG MIT ERZEUGUNGSMESSUNGEN UND ABGRENZUNGSMESSUNG")

    assert conditions["several_plants"] is True
    assert conditions["delimitation"] is True
