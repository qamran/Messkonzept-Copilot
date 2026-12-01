"""MKC-37: the real `backend/data/rules.yaml` (AI-drafted; provenance per row).

Structural checks only: the content is drafted by one live run after the coordinator's go
(ruling 2) and verified by the user in the product (ruling 1), never by these tests.
"""

from mkc.advisor.rules import RULES_FILE, load_rules_file
from mkc.reference.lbs import load_lbs


def test_rules_file_exists() -> None:
    assert RULES_FILE.is_file(), f"{RULES_FILE} is missing"


def test_every_row_has_provenance_and_a_source() -> None:
    rules = load_rules_file()

    assert rules, "the rule table is empty"
    for rule in rules:
        assert rule.provenance.drafted_by.strip(), rule.id
        assert rule.provenance.sources, rule.id
        assert all(s.strip() for s in rule.provenance.sources), rule.id


def test_row_ids_are_unique() -> None:
    ids = [rule.id for rule in load_rules_file()]

    assert len(ids) == len(set(ids))


def test_every_lbs_code_is_in_the_codeliste() -> None:
    known = {s.code for s in load_lbs()}

    for rule in load_rules_file():
        assert set(rule.lbs) <= known, rule.id


def test_drafted_rows_are_unverified() -> None:
    for rule in load_rules_file():
        assert rule.verified_by is None, rule.id
        assert rule.verified_at is None, rule.id
