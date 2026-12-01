"""MKC-31 (feature 46, design 11.4): E2, LBS inference with Berlin's printed codes masked.

No live call (coordinator ruling 1): the runner is tested with a fake `infer` and, for the
wiring through `infer_lbs`, with a scripted fake model. Berlin's printed codes are the
truth; the inference must never see them, neither in the draft's `lbs` list nor in its text
(a title, an application or a footnote may print `LBS 9992 00000 013 3`).
"""

import json
import re
from collections.abc import Sequence
from typing import Any

import pytest

from mkc.extraction.draft import MesskonzeptDraft
from mkc.reference.lbs import load_lbs
from tests.eval.bench import (
    CASCADE_A,
    GENERATION,
    NO_GENERATION_METER,
    PLANT_GROUP,
    concept,
    key,
    module,
    stated,
)
from tests.extraction.diagrams import user_text
from tests.extraction.validation import rationale_reply
from tests.harness.test_loop import client_for
from tests.models.fakes import ai, fake

PRINTED = (GENERATION, PLANT_GROUP)
Z2_ALONE = {"label": "Z2", "purpose": "Erzeugung", "directions": ["Einspeisung"],
            "upstream": "Z9", "types": []}  # fmt: skip


def berlin_concept() -> dict[str, Any]:
    """Berlin 5.1 as the gold has it: two stated codes, both also printed in the text."""
    return concept(
        "5.1",
        title="Überschusseinspeisung (LBS 9992 00000 013 3)",
        applications=[
            "PV-Anlage, LBS 9992 00000 008 4 (mit Anlagenzusammenfassung)",
            "LBS 9992 00000 013 3 (ohne Anlagenzusammenfassung)",
        ],
        lbs=[
            stated(PLANT_GROUP, "mit Anlagenzusammenfassung"),
            stated(GENERATION, "ohne Anlagenzusammenfassung"),
        ],
        footnotes=["*1) Code 9992000000133 gilt ohne Anlagenzusammenfassung."],
    )


def digits(value: Any) -> str:
    """Every character of the JSON text but whitespace, so `9992 00000 013 3` is found."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return re.sub(r"\s", "", text)


def as_dict(draft: Any) -> dict[str, Any]:
    if isinstance(draft, MesskonzeptDraft):
        return draft.model_dump(mode="json")
    return dict(draft)


def test_e2_masks_berlin_printed_codes() -> None:
    e2 = module("e2")
    cases = e2.e2_cases({key("5.1"): berlin_concept()})
    assert [c.key for c in cases] == [key("5.1")]
    assert set(cases[0].truth) == set(PRINTED)

    seen: list[dict[str, Any]] = []

    def infer(draft: MesskonzeptDraft) -> Sequence[str]:
        seen.append(as_dict(draft))
        return [GENERATION]

    e2.run_e2(cases, infer)
    assert len(seen) == 1
    sent = seen[0]
    assert sent["lbs"] == []
    for code in PRINTED:
        assert code not in digits(sent), code
    MesskonzeptDraft.model_validate(sent)
    assert sent["meters"] == berlin_concept()["meters"]
    assert sent["components"] == berlin_concept()["components"]


def test_mask_printed_codes_keeps_everything_else() -> None:
    masked = module("e2").mask_printed_codes(berlin_concept())
    assert masked["lbs"] == []
    for code in PRINTED:
        assert code not in digits(masked)
    assert "Anlagenzusammenfassung" in masked["applications"][0]
    assert masked["number"] == "5.1"
    assert masked["meters"] == berlin_concept()["meters"]


def drafts_sent(messages: Any) -> str:
    """The `<draft>` blocks of the user messages. The `<structures>` block lists the candidate
    codes computed from the topology (`infer.user_text`), so a printed code that also fits is
    rightly there; the mask is on the draft (coordinator ruling 3)."""
    return "".join(re.findall(r"<draft>(.*?)</draft>", user_text(messages), re.S))


def test_the_model_never_sees_a_printed_code() -> None:
    """Through the real inference (`infer_lbs`, role `infer_lbs`) with a scripted model."""
    model = fake(*(ai(rationale_reply()) for _ in range(3)))
    e2 = module("e2")
    cases = e2.e2_cases({key("5.1"): berlin_concept()})
    result = e2.run_e2(cases, e2.model_infer(client_for(model)))
    assert model.seen, "the inference made no model call"
    for messages in model.seen:
        sent = drafts_sent(messages)
        assert "Anlagenzusammenfassung" in sent  # the draft is there, only its codes are gone
        for code in PRINTED:
            assert code not in digits(sent), code
    candidates = result.cases[0].candidates
    assert GENERATION in candidates  # Z1 with Z2 under it, G on Z2: 133 fits (MKC-28)
    assert set(candidates) <= {s.code for s in load_lbs()}


def test_top1_and_top2() -> None:
    """Coordinator ruling 2 (decision 106): `infer_lbs` returns an unranked candidate set, so
    top-1 is the set being exactly the printed codes and top-2 a printed code in a set of at
    most 2. The order of the candidates never matters."""
    e2 = module("e2")
    gold = {
        key("5.1"): concept("5.1", lbs=[stated(GENERATION)]),
        key("7.1"): concept("7.1", lbs=[stated(GENERATION)]),
        key("4.4"): concept("4.4", lbs=[stated(CASCADE_A)]),
    }
    answers = {
        "5.1": [GENERATION],
        "7.1": [NO_GENERATION_METER, GENERATION],
        "4.4": [GENERATION, NO_GENERATION_METER, CASCADE_A],
    }
    result = e2.run_e2(e2.e2_cases(gold), lambda draft: answers[draft.number])
    assert result.top1 == pytest.approx(1 / 3)
    assert result.top2 == pytest.approx(2 / 3)
    assert result.recall == 1.0
    assert result.mean_set_size == pytest.approx(2.0)
    passed = {c.key: c.passed for c in result.cases}
    assert passed == {key("5.1"): True, key("7.1"): False, key("4.4"): False}
    reordered = {**answers, "7.1": [GENERATION, NO_GENERATION_METER]}
    again = e2.run_e2(e2.e2_cases(gold), lambda draft: reordered[draft.number])
    assert (again.top1, again.top2) == (result.top1, result.top2)


def test_two_printed_alternatives_are_top1_only_as_the_whole_set() -> None:
    """Berlin prints two codes as alternatives for one drawing (5.1: 084 and 133). Top-1 is
    the set equal to the printed codes; one of them alone is a top-2 hit, not top-1."""
    e2 = module("e2")
    cases = e2.e2_cases({key("5.1"): berlin_concept()})
    both = e2.run_e2(cases, lambda draft: [GENERATION, PLANT_GROUP])
    assert (both.top1, both.top2, both.recall) == (1.0, 1.0, 1.0)
    one = e2.run_e2(cases, lambda draft: [GENERATION])
    assert (one.top1, one.top2, one.recall) == (0.0, 1.0, 1.0)


def test_a_set_without_a_printed_code_is_a_miss() -> None:
    e2 = module("e2")
    cases = e2.e2_cases({key("4.4"): concept("4.4", lbs=[stated(CASCADE_A)])})
    result = e2.run_e2(cases, lambda draft: [])
    assert (result.top1, result.top2, result.recall, result.mean_set_size) == (0.0, 0.0, 0.0, 0.0)
    assert result.cases[0].passed is False


def test_no_case_gives_no_rate() -> None:
    """An operator without verified gold (SachsenNetze for now) gives no case: no error, no
    rate (coordinator ruling 7)."""
    result = module("e2").run_e2([], lambda draft: [GENERATION])
    assert result.cases == []
    assert (result.top1, result.top2, result.recall, result.mean_set_size) == (
        None,
        None,
        None,
        None,
    )


def test_no_candidate_makes_no_model_call() -> None:
    """A topology with no candidate (here: Z2 hangs on a meter not drawn) needs no rationale."""
    model = fake()
    e2 = module("e2")
    lone = concept("5.1", meters=[{**Z2_ALONE}], components=[], lbs=[stated(GENERATION)])
    result = e2.run_e2(e2.e2_cases({key("5.1"): lone}), e2.model_infer(client_for(model)))
    assert model.seen == []
    assert result.cases[0].candidates == []


def test_a_concept_with_no_printed_code_is_no_e2_case() -> None:
    inferred = {**stated(GENERATION), "provenance": "inferred"}
    gold = {
        key("5.1"): concept("5.1", lbs=[]),
        key("7.1"): concept("7.1", lbs=[inferred]),
        key("4.4"): concept("4.4", lbs=[stated(CASCADE_A), inferred]),
    }
    cases = module("e2").e2_cases(gold)
    assert [c.key for c in cases] == [key("4.4")]
    assert set(cases[0].truth) == {CASCADE_A}
