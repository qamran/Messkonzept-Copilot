"""MKC-37, coordinator rulings 2 and 3 (01.12.2026, decision 108):

- drafted rows only narrow: a drafted field that repeats the derived row's value is dropped;
  one that contradicts it makes the row `needs_review` with the reason
  "contradicts derived <field>", whatever the models agreed; a field the derived row leaves
  unset (also `feed_in`, ruling 1) is kept;
- every `needs_review` row says why (`review_reason`): the checker's reason, a quote not on
  its page, a page not given, or a contradiction;
- a quote is stored with at most 300 characters, cut at a sentence boundary with "…"; the
  citation check uses the whole quote; `Citation` refuses a longer one.
"""

from typing import Any

import pytest
from pydantic import ValidationError

from mkc.advisor.drafting import NoProseCondition, draft_with_cost
from mkc.advisor.rules import Citation
from tests.advisor.scenarios import C3, C4
from tests.advisor.test_drafting import AGREE, DISAGREE, PAGE, PAGE_TEXT, client, drafted

C3_PAGE = 5  # number 3 + 2


def made(when: dict[str, Any], check: dict[str, Any] = AGREE, **overrides: Any) -> Any:
    api, _model = client(drafted(when=when, **overrides), check)
    return draft_with_cost(C4, {PAGE: PAGE_TEXT}, api)


def test_a_repeated_derived_value_is_dropped() -> None:
    row = made({"pv": True, "battery": True, "battery_inverter": "shared"}).rule

    assert row.when.conditions() == {"battery_inverter": "shared"}
    assert row.status == "machine_verified"
    assert row.review_reason is None


@pytest.mark.parametrize(
    ("when", "field"),
    [
        pytest.param({"battery": False, "battery_inverter": "shared"}, "battery", id="battery"),
        pytest.param({"feed_in": "full"}, "feed_in", id="feed-in"),
    ],
)
def test_a_contradiction_needs_review_whatever_the_models_say(
    when: dict[str, Any], field: str
) -> None:
    row = made(when).rule

    assert row.status == "needs_review"
    assert row.review_reason == f"contradicts derived {field}"
    assert row.when.conditions()[field] == when[field]


def test_feed_in_is_drafted_where_the_derived_row_leaves_it_open() -> None:
    api, _model = client(drafted(when={"feed_in": "full"}, page=C3_PAGE), AGREE)

    row = draft_with_cost(C3, {C3_PAGE: PAGE_TEXT}, api).rule

    assert row.status == "machine_verified"
    assert row.when.conditions() == {"feed_in": "full"}


def test_only_repeated_values_is_no_prose_condition() -> None:
    with pytest.raises(NoProseCondition):
        made({"pv": True, "battery": True})


@pytest.mark.parametrize(
    ("check", "overrides", "reason"),
    [
        pytest.param(DISAGREE, {}, f"checker: {DISAGREE['reason']}", id="checker"),
        pytest.param(AGREE, {"quote": "Nicht da."}, f"quote not on page {PAGE}", id="quote"),
        pytest.param(AGREE, {"page": PAGE + 1}, f"page {PAGE + 1} not given", id="page"),
    ],
)
def test_every_needs_review_row_says_why(
    check: dict[str, Any], overrides: dict[str, Any], reason: str
) -> None:
    row = made({"battery_inverter": "shared"}, check, **overrides).rule

    assert row.status == "needs_review"
    assert row.review_reason == reason


SENTENCE = "Der Speicher ist am gemeinsamen Wechselrichter der PV-Anlage angeschlossen. "
LONG_PAGE = SENTENCE * 6


def test_a_long_quote_is_cut_at_a_sentence_boundary() -> None:
    quote = LONG_PAGE.strip()
    assert len(quote) > 300
    api, _model = client(drafted(when={"battery_inverter": "shared"}, quote=quote), AGREE)

    row = draft_with_cost(C4, {PAGE: LONG_PAGE}, api).rule

    stored = row.provenance.citation
    assert stored is not None
    assert len(stored.quote) <= 300
    assert stored.quote.endswith("…")
    assert stored.quote == (SENTENCE * 3).strip() + " …"
    assert stored.page == PAGE
    assert row.status == "machine_verified"


def test_one_long_sentence_is_cut_at_the_cap() -> None:
    sentence = "Wort " * 100 + "Ende."
    api, _model = client(drafted(when={"battery_inverter": "shared"}, quote=sentence), AGREE)

    row = draft_with_cost(C4, {PAGE: sentence}, api).rule

    stored = row.provenance.citation
    assert stored is not None
    assert len(stored.quote) == 300
    assert stored.quote.endswith("…")


def test_a_citation_holds_at_most_300_characters() -> None:
    Citation(document="d", page=1, quote="x" * 300)
    with pytest.raises(ValidationError):
        Citation(document="d", page=1, quote="x" * 301)
