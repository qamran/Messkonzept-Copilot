"""MKC-38: the development agent's tests beside the test agent's `test_explain.py`."""

import pytest

from mkc.advisor.explain import CitationError, check_citations, recommend
from tests.advisor.scenarios import RULES, facts, pv
from tests.advisor.test_explain import APPROVED, METERED


def test_a_citation_with_another_records_number_is_rejected() -> None:
    rec = recommend(METERED, rules=RULES, concepts=APPROVED)
    bad = rec.citations[0].model_copy(update={"number": "2"})

    with pytest.raises(CitationError):
        check_citations(rec.model_copy(update={"citations": [bad]}), APPROVED)


def test_open_facts_are_named_in_the_explanation() -> None:
    site = facts(pv=pv(feed_in=None))
    rec = recommend(site, rules=RULES, concepts=APPROVED)

    assert "open questions" in rec.explanation
    # MKC-317: an own generation meter also asks "several generation plants?"; answered "no".
    one_plant = facts(pv=pv(generation_metered=True) | {"several_plants": False})
    assert "open questions" not in recommend(one_plant, rules=RULES, concepts=APPROVED).explanation
