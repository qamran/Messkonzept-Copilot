"""MKC-37: the rule row and the rules file loader (`mkc.advisor.rules`).

Pinned:

- `RuleWhen` (extra fields refused), every field optional, `None` = any: `pv: bool`,
  `feed_in: "surplus" | "full"`, `generation_metered: bool`, `battery: bool`,
  `battery_inverter: "shared" | "separate"`, `sve: bool`, `sve_modul14a: 1 | 2`,
  `extra_households: bool`. A rule needs at least one condition.
- `ConceptNeeds` (extra refused): `meter_purposes`, `no_meter_purposes` (lists of the
  draft's `Purpose`), `components`, `no_components` (lists of `ComponentKind`); default empty.
- `RuleBody` (extra refused): `title` (non-empty), `when`, `lbs` (at least one code; every
  code is in `backend/data/lbs_structures.yaml`), `concept` (default empty `ConceptNeeds`).
  This is what the verification form sends; it holds no provenance and no verifier.
- `Provenance` (extra refused): `drafted_by` (non-empty), `sources` (at least one non-empty
  citation, e.g. "BDEW Codeliste LBS 1.0, p. 25").
- `Rule(RuleBody)`: `id` (`^[a-z0-9][a-z0-9-]*$`), `provenance`, `verified_by: str | None`,
  `verified_at: datetime | None`, `edited: bool = False`. `verified_by` and `verified_at`
  are both set or both `None`; `verified_by` is never blank.
- `RULES_FILE` (`backend/data/rules.yaml`, top level `rules: [...]`);
  `load_rules_file(path=RULES_FILE) -> list[Rule]` raises `RulesFileError(ValueError)` for a
  malformed row, a duplicate id, or a row that carries verified state (`verified_by`,
  `verified_at`, `edited`): only a human in the product verifies a row.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from mkc.advisor.rules import (
    RULES_FILE,
    Rule,
    RuleBody,
    RulesFileError,
    load_rules_file,
)

CODE = "9992000000042"
UNKNOWN_CODE = "9992000000999"
NOW = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def row(**overrides: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "id": "pv-ueberschuss",
        "title": "PV surplus without battery",
        "when": {"pv": True, "feed_in": "surplus"},
        "lbs": [CODE],
        "concept": {"meter_purposes": ["Zweirichtung"], "components": ["G"]},
        "provenance": {
            "drafted_by": "openrouter:some/model",
            "sources": ["BDEW Codeliste LBS 1.0, p. 23"],
        },
    }
    raw.update(overrides)
    return raw


def test_rule_parses_and_starts_unverified() -> None:
    rule = Rule.model_validate(row())

    assert rule.verified_by is None
    assert rule.verified_at is None
    assert rule.edited is False
    assert rule.when.pv is True
    assert rule.when.battery is None
    assert rule.concept.no_components == []


def test_verified_rule_needs_a_verifier_and_a_time() -> None:
    Rule.model_validate(row(verified_by="user_1", verified_at=NOW))
    with pytest.raises(ValidationError):
        Rule.model_validate(row(verified_by=None, verified_at=NOW))
    with pytest.raises(ValidationError):
        Rule.model_validate(row(verified_by="user_1", verified_at=None))
    with pytest.raises(ValidationError):
        Rule.model_validate(row(verified_by="  ", verified_at=NOW))


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"when": {}}, id="no-condition"),
        pytest.param({"when": {"pv": None}}, id="only-any"),
        pytest.param({"when": {"sve_modul14a": 3}}, id="modul3"),
        pytest.param({"when": {"pv": True, "colour": "red"}}, id="unknown-condition"),
        pytest.param({"lbs": []}, id="no-lbs"),
        pytest.param({"lbs": [UNKNOWN_CODE]}, id="lbs-not-in-codeliste"),
        pytest.param({"concept": {"meter_purposes": ["Wärme"]}}, id="unknown-purpose"),
        pytest.param({"concept": {"components": ["X"]}}, id="unknown-component"),
        pytest.param({"provenance": {"drafted_by": "m", "sources": []}}, id="no-source"),
        pytest.param({"provenance": {"drafted_by": "", "sources": ["s"]}}, id="no-drafter"),
        pytest.param({"id": "Bad Id"}, id="bad-id"),
        pytest.param({"title": ""}, id="no-title"),
    ],
)
def test_rule_rejects(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Rule.model_validate(row(**overrides))


def test_rule_body_holds_no_provenance_or_verifier() -> None:
    body = {k: v for k, v in row().items() if k in ("title", "when", "lbs", "concept")}
    RuleBody.model_validate(body)
    for extra in (
        {"verified_by": "user_1"},
        {"verified_at": NOW.isoformat()},
        {"provenance": row()["provenance"]},
        {"edited": False},
    ):
        with pytest.raises(ValidationError):
            RuleBody.model_validate(body | extra)


def _write(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    import yaml

    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump({"rules": rows}, allow_unicode=True), encoding="utf-8")
    return path


def test_load_rules_file_reads_rows(tmp_path: Path) -> None:
    path = _write(tmp_path, [row(), row(id="bezug", when={"pv": False}, lbs=["9992000000026"])])

    rules = load_rules_file(path)

    assert [r.id for r in rules] == ["pv-ueberschuss", "bezug"]
    assert all(r.verified_by is None for r in rules)


@pytest.mark.parametrize(
    "rows",
    [
        pytest.param([row(), row()], id="duplicate-id"),
        pytest.param([row(verified_by="user_1", verified_at=NOW.isoformat())], id="verified"),
        pytest.param([row(edited=True)], id="edited"),
        pytest.param([row(lbs=[UNKNOWN_CODE])], id="bad-row"),
    ],
)
def test_load_rules_file_refuses(tmp_path: Path, rows: list[dict[str, Any]]) -> None:
    with pytest.raises(RulesFileError):
        load_rules_file(_write(tmp_path, rows))


def test_rules_file_lives_in_backend_data() -> None:
    assert RULES_FILE.parent.name == "data"
    assert RULES_FILE.name == "rules.yaml"
    assert (RULES_FILE.parent / "lbs_structures.yaml").is_file()
