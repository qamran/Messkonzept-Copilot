"""MKC-37, new ruling 1 (b), (c): AI drafts prose conditions; a second family checks them.

Pinned (`mkc.advisor.drafting`; every call through `ModelClient`, tests use fakes):

- roles `rule_draft` and `rule_check` (added to `Role` and `models.yaml`);
- `DraftedCondition` (the drafter's schema; its class name is the tool name): `when: RuleWhen`,
  `page: int`, `quote: str` (the text on that page the condition rests on);
- `ConditionCheck` (the checker's schema): `supported: bool`, `reason: str`;
- `draft_rule(concept: Concept, pages: Mapping[int, str], client: ModelClient) -> Rule`:
  one `chat_structured("rule_draft", ..., DraftedCondition)`, then one
  `chat_structured("rule_check", ..., ConditionCheck)` that gets the drafted condition and the
  cited page's text. Page text goes only into user messages, never the system message.
  The row is `machine_verified` when the checker says `supported` and the citation check
  passes (the quote, whitespace collapsed, is on the cited page); else `needs_review`.
  `provenance`: `drafted_by` and `checked_by` are the replies' `model_id`s, `citation` is
  the concept's document, the cited page and the quote, `sources` name the record key.
  `lbs`: the concept's codes. The id is stable for the same concept.
- `ensure_rule_checker_independent(config: ModelsConfig)`: `ModelConfigError` when
  `rule_check` is `rule_draft`'s model or of its family (`mkc.gold.draft.model_family`);
  `draft_rule` checks its client's config first and refuses (no model call).
"""

from typing import Any

import pytest
from langchain_core.messages import SystemMessage

from mkc.advisor.drafting import (
    ConditionCheck,
    DraftedCondition,
    draft_rule,
    ensure_rule_checker_independent,
)
from mkc.models.client import ModelClient
from mkc.models.config import ModelsConfig, RoleModel
from mkc.models.types import ModelConfigError
from tests.advisor.scenarios import C4, DOCUMENT
from tests.models.fakes import FakeChatModel, ai, fake
from tests.models.test_client import Built, config

PAGE = 6  # C4's source page (number 4 + 2)
MARKER = "QX7-PAGE-MARKER"
"""A token only the page text holds, so a prompt's own words can't trip the check."""
PAGE_TEXT = (
    f"Messkonzept 4 ({MARKER}): PV-Anlage mit Batteriespeicher.\n"
    "Der Speicher ist am  gemeinsamen Wechselrichter\nder PV-Anlage angeschlossen."
)
QUOTE = "Der Speicher ist am gemeinsamen Wechselrichter der PV-Anlage angeschlossen."
WHEN = {"pv": True, "battery": True, "battery_inverter": "shared"}


def models(
    draft: str = "a/cheap", check: tuple[str, str] = ("anthropic", "c-haiku")
) -> ModelsConfig:
    cfg = config()
    cfg.roles["rule_draft"] = RoleModel(provider="openrouter", model=draft)
    cfg.roles["rule_check"] = RoleModel(provider=check[0], model=check[1])  # type: ignore[arg-type]
    return cfg


def client(
    drafted: dict[str, Any], check: dict[str, Any], cfg: ModelsConfig | None = None
) -> tuple[ModelClient, FakeChatModel]:
    model = fake(
        ai("", tool_calls=[{"id": "d-1", "name": DraftedCondition.__name__, "args": drafted}]),
        ai("", tool_calls=[{"id": "c-1", "name": ConditionCheck.__name__, "args": check}]),
    )
    return ModelClient(cfg or models(), Built(model), mode="live"), model


def drafted(**overrides: Any) -> dict[str, Any]:
    return {"when": WHEN, "page": PAGE, "quote": QUOTE} | overrides


AGREE = {"supported": True, "reason": "The page states the shared inverter."}
DISAGREE = {"supported": False, "reason": "The page does not say which inverter."}


def test_agreement_with_a_valid_citation_is_machine_verified() -> None:
    api, model = client(drafted(), AGREE)

    rule = draft_rule(C4, {PAGE: PAGE_TEXT}, api)

    assert rule.status == "machine_verified"
    assert rule.when.battery_inverter == "shared"
    assert rule.lbs == [c.code for c in C4.body.lbs]
    assert rule.provenance.drafted_by == "openrouter:a/cheap"
    assert rule.provenance.checked_by == "anthropic:c-haiku"
    citation = rule.provenance.citation
    assert citation is not None
    assert (citation.document, citation.page, citation.quote) == (DOCUMENT, PAGE, QUOTE)
    assert any(C4.concept_key in s for s in rule.provenance.sources)
    assert rule.verified_by is None
    assert len(model.seen) == 2


def test_disagreement_needs_review() -> None:
    api, _model = client(drafted(), DISAGREE)

    rule = draft_rule(C4, {PAGE: PAGE_TEXT}, api)

    assert rule.status == "needs_review"
    assert rule.provenance.drafted_by == "openrouter:a/cheap"
    assert rule.verified_by is None


@pytest.mark.parametrize(
    ("overrides", "pages"),
    [
        pytest.param(
            {"quote": "Der Speicher hat einen eigenen Wechselrichter."},
            {PAGE: PAGE_TEXT},
            id="quote-not-on-page",
        ),
        pytest.param(
            {"quote": "Inhaltsverzeichnis"},
            {PAGE: PAGE_TEXT, PAGE + 1: "Inhaltsverzeichnis"},
            id="quote-on-another-page",
        ),
        pytest.param({"page": PAGE + 1}, {PAGE: PAGE_TEXT}, id="page-not-given"),
    ],
)
def test_failed_citation_check_needs_review(
    overrides: dict[str, Any], pages: dict[int, str]
) -> None:
    api, _model = client(drafted(**overrides), AGREE)

    rule = draft_rule(C4, pages, api)

    assert rule.status == "needs_review"


def test_checker_sees_the_condition_and_the_cited_text() -> None:
    api, model = client(drafted(), AGREE)

    draft_rule(C4, {PAGE: PAGE_TEXT}, api)

    check = " ".join(str(m.content) for m in model.seen[1])
    assert "battery_inverter" in check
    assert "gemeinsamen Wechselrichter" in check


def test_page_text_never_goes_into_the_system_message() -> None:
    api, model = client(drafted(), AGREE)

    draft_rule(C4, {PAGE: PAGE_TEXT}, api)

    for request in model.seen:
        for message in request:
            if isinstance(message, SystemMessage):
                assert MARKER not in str(message.content)
    assert any(MARKER in str(m.content) for request in model.seen for m in request)


def test_same_concept_same_id() -> None:
    first = draft_rule(C4, {PAGE: PAGE_TEXT}, client(drafted(), AGREE)[0])
    second = draft_rule(C4, {PAGE: PAGE_TEXT}, client(drafted(), DISAGREE)[0])

    assert first.id == second.id


def test_different_family_checker_is_accepted() -> None:
    ensure_rule_checker_independent(models())


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(("openrouter", "a/cheap"), id="same-model"),
        pytest.param(("openrouter", "a/other"), id="same-family"),
    ],
)
def test_same_family_checker_is_refused(check: tuple[str, str]) -> None:
    with pytest.raises(ModelConfigError):
        ensure_rule_checker_independent(models(check=check))


def test_draft_rule_refuses_a_same_family_checker() -> None:
    api, model = client(drafted(), AGREE, models(check=("openrouter", "a/other")))

    with pytest.raises(ModelConfigError):
        draft_rule(C4, {PAGE: PAGE_TEXT}, api)
    assert model.seen == []
