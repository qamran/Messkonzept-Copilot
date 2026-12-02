"""MKC-37: the rule row and the rules file loader (`mkc.advisor.rules`).

New ruling 1 (01.12.2026, "minimize reliance on the user"): rows are derived from verified
data first; AI drafts only prose conditions, a second model family checks them; the user
reviews only the rows the models disagree on.

Pinned:

- `RuleWhen` (extra fields refused), every field optional, `None` = any: `pv: bool`,
  `feed_in: "surplus" | "full"`, `generation_metered: bool`, `battery: bool`,
  `battery_inverter: "shared" | "separate"`, `sve: bool`, `sve_modul14a: 1 | 2`,
  `extra_households: bool`. A rule needs at least one condition.
- `ConceptNeeds` (extra refused): `meter_purposes`, `no_meter_purposes` (lists of the
  draft's `Purpose`), `components`, `no_components` (lists of `ComponentKind`); default empty.
- `RuleBody` (extra refused): `title` (non-empty), `when`, `lbs` (at least one code; every
  code is in `backend/data/lbs_structures.yaml`), `concept` (default empty `ConceptNeeds`).
  This is what the review form sends; no status, provenance or verifier.
- `Citation` (extra refused): `document`, `page` (>= 1), `quote` (non-empty).
- `Provenance` (extra refused): `sources: list[str]` (at least one non-empty: record keys,
  LBS structures, pages), `drafted_by: str | None`, `checked_by: str | None`,
  `citation: Citation | None`.
- `RuleStatus = Literal["derived", "machine_verified", "needs_review", "human_verified"]`;
  `USABLE_STATUSES = ("derived", "machine_verified", "human_verified")`.
- `Rule(RuleBody)`: `id` (`^[a-z0-9][a-z0-9-]*$`), `status`, `provenance`,
  `verified_by: str | None`, `verified_at: datetime | None`, `edited: bool = False`. Rules:
  - `derived`: no `drafted_by`, `checked_by` or `citation`;
  - `machine_verified`: `drafted_by`, `checked_by` and `citation` set;
  - `needs_review`: `drafted_by` and `citation` set;
  - `human_verified` if and only if `verified_by` (not blank) and `verified_at` are set.
- `RULES_FILE` (`backend/data/rules.yaml`, top level `rules: [...]`);
  `load_rules_file(path=RULES_FILE) -> list[Rule]` raises `RulesFileError(ValueError)` for a
  malformed row, a duplicate id, or a human-verified row (`human_verified`, `verified_by`,
  `verified_at`, `edited`): only a human in the product verifies a row.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from mkc.advisor.rules import (
    RULES_FILE,
    USABLE_STATUSES,
    Rule,
    RuleBody,
    RulesFileError,
    load_rules_file,
)

CODE = "9992000000042"
UNKNOWN_CODE = "9992000000999"
NOW = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
CITATION = {"document": "d" * 64, "page": 4, "quote": "Speicher am gemeinsamen Wechselrichter"}
AI = {"drafted_by": "openrouter:a/cheap", "citation": CITATION}


def row(status: str = "derived", **overrides: Any) -> dict[str, Any]:
    provenance: dict[str, Any] = {"sources": ["musterstadt-netz:2", "LBS 9992000000042"]}
    if status != "derived":
        provenance |= AI
    if status in ("machine_verified", "human_verified"):
        provenance["checked_by"] = "anthropic:c-haiku"
    raw: dict[str, Any] = {
        "id": "pv-ueberschuss",
        "title": "PV surplus without battery",
        "when": {"pv": True, "feed_in": "surplus"},
        "lbs": [CODE],
        "concept": {"meter_purposes": ["Zweirichtung"], "components": ["G"]},
        "status": status,
        "provenance": provenance,
    }
    if status == "human_verified":
        raw |= {"verified_by": "user_1", "verified_at": NOW}
    raw.update(overrides)
    return raw


def test_usable_statuses() -> None:
    assert set(USABLE_STATUSES) == {"derived", "machine_verified", "human_verified"}


@pytest.mark.parametrize(
    "status", ["derived", "machine_verified", "needs_review", "human_verified"]
)
def test_each_status_parses(status: str) -> None:
    rule = Rule.model_validate(row(status))

    assert rule.status == status
    assert rule.when.pv is True
    assert rule.when.battery is None
    assert rule.concept.no_components == []
    assert rule.edited is False


def test_human_verified_needs_a_verifier_and_a_time() -> None:
    with pytest.raises(ValidationError):
        Rule.model_validate(row("human_verified", verified_by=None))
    with pytest.raises(ValidationError):
        Rule.model_validate(row("human_verified", verified_at=None))
    with pytest.raises(ValidationError):
        Rule.model_validate(row("human_verified", verified_by="  "))


@pytest.mark.parametrize("status", ["derived", "machine_verified", "needs_review"])
def test_only_human_verified_rows_carry_a_verifier(status: str) -> None:
    with pytest.raises(ValidationError):
        Rule.model_validate(row(status, verified_by="user_1", verified_at=NOW))


def test_machine_verified_needs_both_models_and_a_citation() -> None:
    base = row("machine_verified")
    for missing in ("drafted_by", "checked_by", "citation"):
        provenance = {k: v for k, v in base["provenance"].items() if k != missing}
        with pytest.raises(ValidationError):
            Rule.model_validate(base | {"provenance": provenance})


def test_needs_review_needs_a_drafter_and_a_citation() -> None:
    base = row("needs_review")
    for missing in ("drafted_by", "citation"):
        provenance = {k: v for k, v in base["provenance"].items() if k != missing}
        with pytest.raises(ValidationError):
            Rule.model_validate(base | {"provenance": provenance})


def test_derived_rows_have_no_model_provenance() -> None:
    for extra in ({"drafted_by": "m:x"}, {"checked_by": "m:y"}, {"citation": CITATION}):
        provenance = row()["provenance"] | extra
        with pytest.raises(ValidationError):
            Rule.model_validate(row(provenance=provenance))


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
        pytest.param({"provenance": {"sources": []}}, id="no-source"),
        pytest.param({"provenance": {"sources": [""]}}, id="blank-source"),
        pytest.param({"status": "approved"}, id="unknown-status"),
        pytest.param({"id": "Bad Id"}, id="bad-id"),
        pytest.param({"title": ""}, id="no-title"),
    ],
)
def test_rule_rejects(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Rule.model_validate(row(**overrides))


def test_citation_page_and_quote() -> None:
    for citation in (CITATION | {"page": 0}, CITATION | {"quote": ""}):
        provenance = row("needs_review")["provenance"] | {"citation": citation}
        with pytest.raises(ValidationError):
            Rule.model_validate(row("needs_review", provenance=provenance))


def test_rule_body_holds_no_status_provenance_or_verifier() -> None:
    body = {k: v for k, v in row().items() if k in ("title", "when", "lbs", "concept")}
    RuleBody.model_validate(body)
    for extra in (
        {"status": "human_verified"},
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
    text = yaml.safe_dump({"rules": rows}, allow_unicode=True, default_flow_style=False)
    path.write_text(text, encoding="utf-8")
    return path


def _plain(raw: dict[str, Any]) -> dict[str, Any]:
    return {k: v.isoformat() if isinstance(v, datetime) else v for k, v in raw.items()}


def test_load_rules_file_reads_rows(tmp_path: Path) -> None:
    rows = [
        row(),
        row("machine_verified", id="pv-speicher"),
        row("needs_review", id="pv-speicher-getrennt"),
    ]

    rules = load_rules_file(_write(tmp_path, rows))

    assert [r.id for r in rules] == ["pv-ueberschuss", "pv-speicher", "pv-speicher-getrennt"]
    assert [r.status for r in rules] == ["derived", "machine_verified", "needs_review"]


@pytest.mark.parametrize(
    "rows",
    [
        pytest.param([row(), row()], id="duplicate-id"),
        pytest.param([_plain(row("human_verified"))], id="human-verified"),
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
