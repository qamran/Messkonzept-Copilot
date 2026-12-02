"""MKC-37: the real `backend/data/rules.yaml` (provenance per row).

Structural checks only. Coordinator ruling E (01.12.2026): the file holds only the
AI-drafted prose rows from one live run after the coordinator's go (new ruling 1 (b), (f)),
with their status and provenance; derived rows are computed at sync time from each
environment's own catalogue, so none is in the file. A human verifies `needs_review` rows in
the product, never in it.
"""

from mkc.advisor.rules import RULES_FILE, load_rules_file
from mkc.models.config import load_models_config
from mkc.reference.lbs import load_lbs


def test_rules_file_exists() -> None:
    assert RULES_FILE.is_file(), f"{RULES_FILE} is missing"


def test_every_row_has_a_source() -> None:
    rules = load_rules_file()

    assert rules, "the rule table is empty"  # restored: the live run filled the file
    for rule in rules:
        assert rule.provenance.sources, rule.id
        assert all(s.strip() for s in rule.provenance.sources), rule.id


def test_the_file_holds_only_drafted_rows() -> None:
    for rule in load_rules_file():
        assert rule.status in ("machine_verified", "needs_review"), rule.id
        assert rule.concept_key, rule.id


def test_machine_verified_rows_name_two_model_families() -> None:
    from mkc.gold.draft import model_family

    for rule in load_rules_file():
        if rule.status != "machine_verified":
            continue
        drafted, checked = rule.provenance.drafted_by, rule.provenance.checked_by
        assert drafted and checked, rule.id
        families = {model_family(*m.split(":", 1)) for m in (drafted, checked)}
        assert len(families) == 2, rule.id


def test_row_ids_are_unique() -> None:
    ids = [rule.id for rule in load_rules_file()]

    assert len(ids) == len(set(ids))


def test_every_lbs_code_is_in_the_codeliste() -> None:
    known = {s.code for s in load_lbs()}

    for rule in load_rules_file():
        assert set(rule.lbs) <= known, rule.id


def test_no_row_is_human_verified_in_the_file() -> None:
    for rule in load_rules_file():
        assert rule.status != "human_verified", rule.id
        assert rule.verified_by is None, rule.id


def test_rule_roles_are_configured_and_independent() -> None:
    from mkc.advisor.drafting import ensure_rule_checker_independent

    config = load_models_config()

    assert "rule_draft" in config.roles
    assert "rule_check" in config.roles
    ensure_rule_checker_independent(config)
