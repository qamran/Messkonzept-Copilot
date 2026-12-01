"""MKC-37, coordinator ruling A (01.12.2026, decision 108): a prose row narrows its concept.

A concept's effective conditions are its derived row's AND every usable prose row's for that
concept (rows bound by `concept_key`). A concept with a `needs_review` prose row is not a
candidate; when its usable rows hold, `MatchResult.pending_review` names it.
"""

from typing import Any

from mkc.advisor.derive import derive_rules
from mkc.advisor.facts import ScopeNote
from mkc.advisor.match import match
from mkc.advisor.rules import Rule
from mkc.reference.lbs import load_lbs
from tests.advisor.scenarios import C4, CATALOGUE, OPERATOR, facts, pv, rule

DERIVED = derive_rules(CATALOGUE, load_lbs())
SHARED = {"present": True, "inverter": "shared"}
SEPARATE = {"present": True, "inverter": "separate"}


def prose(status: str, inverter: str = "shared") -> Rule:
    """C4's drafted prose row: the battery sits on the PV inverter."""
    drafted = rule("c4-prose", {"battery_inverter": inverter}, [c.code for c in C4.body.lbs])
    raw: dict[str, Any] = drafted.model_dump() | {"concept_key": C4.concept_key}
    raw["status"] = status
    raw["provenance"] |= {
        "drafted_by": "openrouter:a/cheap",
        "citation": {"document": "d" * 64, "page": 6, "quote": "gemeinsamer Wechselrichter"},
    }
    if status == "machine_verified":
        raw["provenance"]["checked_by"] = "anthropic:c-haiku"
    return Rule.model_validate(raw)


def numbers(site_facts: Any, rules: list[Rule]) -> tuple[str, list[str], list[str]]:
    result = match(site_facts, OPERATOR, rules=rules, concepts=CATALOGUE)
    return result.status, [c.number for c in result.candidates], result.pending_review


def test_derived_rows_alone_cannot_tell_the_inverters_apart() -> None:
    site = facts(pv=pv(), battery=SEPARATE)

    assert numbers(site, DERIVED) == ("match", ["4"], [])


def test_a_prose_row_narrows_its_concept() -> None:
    rules = [*DERIVED, prose("machine_verified")]

    assert numbers(facts(pv=pv(), battery=SEPARATE), rules) == ("none", [], [])
    assert numbers(facts(pv=pv(), battery=SHARED), rules) == ("match", ["4"], [])


def test_the_effective_rule_counts_every_condition_once() -> None:
    result = match(
        facts(pv=pv(), battery=SHARED),
        OPERATOR,
        rules=[*DERIVED, prose("machine_verified")],
        concepts=CATALOGUE,
    )

    top = result.candidates[0]
    derived = next(r for r in DERIVED if r.concept_key == C4.concept_key)
    assert top.score == len(derived.when.conditions()) + 1
    assert [r.id for r in top.rules] == sorted([derived.id, "c4-prose"])
    assert {r.status for r in top.rules} == {"derived", "machine_verified"}


def test_a_prose_row_never_qualifies_another_concept() -> None:
    # Ruling 1: C2's stated code decides surplus; C7's (optional Verbrauch MaLo) and C8's
    # (inferred) leave the feed-in open, so they rank below C2 but stay candidates.
    rules = [*DERIVED, prose("machine_verified")]

    assert numbers(facts(pv=pv()), rules) == ("match", ["2", "7", "8"], [])


def test_a_needs_review_prose_row_holds_its_concept_back() -> None:
    rules = [*DERIVED, prose("needs_review")]

    assert numbers(facts(pv=pv(), battery=SHARED), rules) == ("none", [], [C4.concept_key])
    assert numbers(facts(pv=pv(), battery=SEPARATE), rules) == ("none", [], [C4.concept_key])


def test_pending_review_names_only_concepts_the_facts_fit() -> None:
    rules = [*DERIVED, prose("needs_review")]

    assert numbers(facts(), rules) == ("match", ["1"], [])
    assert numbers(facts(pv=pv()), rules) == ("match", ["2", "7", "8"], [])


def test_out_of_scope_names_no_pending_concept() -> None:
    note = ScopeNote(reason="commercial", message="Not covered, clarify with the operator.")
    site = facts(pv=pv(), battery=SHARED, out_of_scope=[note])

    assert numbers(site, [*DERIVED, prose("needs_review")]) == ("none", [], [])


def test_human_verified_prose_row_counts() -> None:
    raw = prose("needs_review").model_dump() | {
        "status": "human_verified",
        "verified_by": "user_1",
        "verified_at": "2026-12-01T10:00:00+00:00",
    }
    rules = [*DERIVED, Rule.model_validate(raw)]

    assert numbers(facts(pv=pv(), battery=SHARED), rules) == ("match", ["4"], [])
    assert numbers(facts(pv=pv(), battery=SEPARATE), rules) == ("none", [], [])
