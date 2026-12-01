"""MKC-30.12: a second gold drafter's reading, shown as hints in the Gold check.

Pinned interface:

    mkc gold second-opinion FILE          # FILE: an `mkc gold export` document
    mkc.gold.second.load_second_opinions(session, document) -> SecondOpinionResult(stored, skipped)
    mkc.gold.second.differences(drafted, second) -> list[{"path": str, "value": Any}]
    GoldItem.second_payload, GoldItem.second_drafted_by   # migration 0018, drafted rows only

The loader stores, per key, the file's payload and drafter as the drafted row's second
opinion when that drafter differs from the row's own; blind items and same-drafter items are
skipped. Every item is checked first (a `MesskonzeptDraft`, facts only, a drafted row exists);
nothing is stored when one fails. It is idempotent and never touches the drafted payload,
`drafted_by`, `verified_by` or a blind row.
"""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from mkc.cli import app
from mkc.db.models import GoldItem

runner = CliRunner()
WONDER = "meta:muse-wonder-1.0"
HAIKU = "openrouter:anthropic/claude-haiku-5.5"
DOC = "a" * 64
IMAGE = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUg"


def payload(number: str, **changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "operator": "stromnetz-berlin",
        "number": number,
        "title": f"Konzept {number}",
        "applications": ["PV-Anlagen", "Speicher"],
        "meters": [
            {"label": "Z1", "purpose": "Zweirichtung", "directions": ["Bezug", "Einspeisung"],
             "upstream": None, "types": []},
            {"label": "Z2", "purpose": "Erzeugung", "directions": ["Einspeisung"],
             "upstream": "Z1", "types": []},
        ],
        "components": [{"kind": "G", "attached_to": "Z2"}, {"kind": "S", "attached_to": "Z1"}],
        "formulas": [],
        "lbs": [{"code": "9992000000034", "condition": None, "provenance": "stated",
                 "rationale": "printed"}],
        "footnotes": ["*1) Wechselrichter"],
        "source": {"document": DOC, "page": 3},
    }  # fmt: skip
    body.update(changes)
    return body


@pytest.fixture
def gold(gold_engine: Engine) -> Engine:
    """Keys 1 and 2 drafted by Wonder (key 2 verified), key 1 with an empty blind label."""
    with Session(gold_engine) as session, session.begin():
        session.add_all([
            GoldItem(kind="concept", key="stromnetz-berlin:1", split="test", blind=False,
                     drafted_by=WONDER, payload=payload("1")),
            GoldItem(kind="concept", key="stromnetz-berlin:2", split="test", blind=False,
                     drafted_by=WONDER, verified_by="user_x", payload=payload("2")),
            GoldItem(kind="concept", key="stromnetz-berlin:1", split="test", blind=True,
                     payload=None),
        ])  # fmt: skip
    return gold_engine


def item(key: str, drafter: str | None, body: Any, blind: bool = False) -> dict[str, Any]:
    return {"kind": "concept", "key": key, "split": "test", "blind": blind, "payload": body,
            "drafted_by": drafter, "verified_by": None}  # fmt: skip


def export_file(tmp_path: Path, *items: dict[str, Any]) -> Path:
    path = tmp_path / "gold-earlier.json"
    path.write_text(json.dumps({"items": list(items)}, ensure_ascii=False), encoding="utf-8")
    return path


def rows(engine: Engine) -> dict[tuple[str, bool], dict[str, Any]]:
    with Session(engine) as session:
        return {
            (r.key, r.blind): {
                "payload": r.payload, "drafted_by": r.drafted_by, "verified_by": r.verified_by,
                "second_payload": r.second_payload, "second_drafted_by": r.second_drafted_by,
            }
            for r in session.scalars(select(GoldItem))
        }  # fmt: skip


def test_the_loader_stores_another_drafters_reading_and_skips_the_same(
    gold: Engine, tmp_path: Path
) -> None:
    before = rows(gold)
    haiku_1 = payload("1", title="Haiku: Konzept 1")
    file = export_file(
        tmp_path,
        item("stromnetz-berlin:1", HAIKU, haiku_1),
        item("stromnetz-berlin:2", WONDER, payload("2", title="Wonder again")),
        item("stromnetz-berlin:1", None, None, blind=True),
    )
    for _ in range(2):  # idempotent
        result = runner.invoke(app, ["gold", "second-opinion", str(file)])
        assert result.exit_code == 0, result.output
        assert "1 second opinion" in result.output and "2 skipped" in result.output
    after = rows(gold)
    first = after[("stromnetz-berlin:1", False)]
    assert (first["second_payload"], first["second_drafted_by"]) == (haiku_1, HAIKU)
    for field in ("payload", "drafted_by", "verified_by"):
        assert first[field] == before[("stromnetz-berlin:1", False)][field]
    assert after[("stromnetz-berlin:2", False)] == before[("stromnetz-berlin:2", False)]
    assert after[("stromnetz-berlin:1", True)] == before[("stromnetz-berlin:1", True)]


def test_the_loader_stores_nothing_when_one_item_fails(gold: Engine, tmp_path: Path) -> None:
    before = rows(gold)
    good = item("stromnetz-berlin:1", HAIKU, payload("1", title="Haiku"))
    for bad in (
        item("stromnetz-berlin:2", HAIKU, payload("2", meters=[])),  # not a MesskonzeptDraft
        item("stromnetz-berlin:2", HAIKU, payload("2", title=IMAGE)),  # not facts only
        item("stromnetz-berlin:99", HAIKU, payload("99")),  # no drafted row
        item("stromnetz-berlin:2", None, payload("2")),  # no drafter
    ):
        result = runner.invoke(
            app, ["gold", "second-opinion", str(export_file(tmp_path, good, bad))]
        )
        assert result.exit_code == 2, result.output
        assert "nothing stored" in result.output
        assert rows(gold) == before


def test_a_new_file_replaces_the_second_opinion(gold: Engine) -> None:
    from mkc.gold.second import load_second_opinions

    for title in ("first", "second"):
        document = {"items": [item("stromnetz-berlin:1", HAIKU, payload("1", title=title))]}
        with Session(gold) as session, session.begin():
            result = load_second_opinions(session, document)
        assert (result.stored, result.skipped) == (1, 0)
    assert rows(gold)[("stromnetz-berlin:1", False)]["second_payload"]["title"] == "second"


def test_the_differences_name_each_contested_field_with_the_second_value() -> None:
    from mkc.gold.second import differences

    drafted = payload("1")
    second = copy.deepcopy(drafted)
    second["title"] = "Anders gelesen"
    second["applications"] = ["Speicher", "PV-Anlagen"]  # same set: no difference
    second["meters"] = [
        {"label": "Z 1", "purpose": "Einspeisung", "directions": ["Einspeisung"],
         "upstream": None, "types": []},
        {"label": "S", "purpose": "Erzeugung", "directions": ["Einspeisung"],
         "upstream": "Z1", "types": []},
    ]  # fmt: skip
    second["components"] = [{"kind": "G", "attached_to": "Z1"}]
    second["lbs"] = [{"code": "9992000000026", "condition": None, "provenance": "stated",
                      "rationale": "printed"}]  # fmt: skip
    assert differences(drafted, second) == [
        {"path": "title", "value": "Anders gelesen"},
        {"path": "meters[Z1].purpose", "value": "Einspeisung"},
        {"path": "meters[Z1].directions", "value": ["Einspeisung"]},
        {"path": "meters[Z2]", "value": None},
        {"path": "meters[S]", "value": second["meters"][1]},
        {"path": "components", "value": [{"kind": "G", "attached_to": "Z1"}]},
        {"path": "lbs", "value": ["9992000000026"]},
    ]
    assert differences(drafted, copy.deepcopy(drafted)) == []


def test_a_blind_row_cannot_hold_a_second_opinion(gold: Engine) -> None:
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError), Session(gold) as session, session.begin():
        row = session.scalars(select(GoldItem).where(GoldItem.blind.is_(True))).one()
        row.second_payload = payload("1")
        row.second_drafted_by = HAIKU


def test_migration_0018_is_additive(gold: Engine) -> None:
    """Decision 48: `0018` adds two nullable columns to `gold_item` and changes nothing else;
    its downgrade removes only them. The database is left at head."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    from tests.review.conftest import ALEMBIC_INI

    def schema() -> dict[str, list[tuple[str, str, bool]]]:
        found = inspect(gold)
        return {
            t: [(c["name"], str(c["type"]), bool(c["nullable"])) for c in found.get_columns(t)]
            for t in found.get_table_names()
            if t != "alembic_version"
        }

    config = Config(str(ALEMBIC_INI))
    try:
        command.downgrade(config, "0017")
        before = schema()
        command.upgrade(config, "0018")
        after = schema()
        added = [c for c in after["gold_item"] if c not in before["gold_item"]]
        assert added == [("second_payload", "JSONB", True), ("second_drafted_by", "TEXT", True)]
        assert {t: c for t, c in after.items() if t != "gold_item"} == {
            t: c for t, c in before.items() if t != "gold_item"
        }
        command.downgrade(config, "0017")
        assert schema() == before
    finally:
        command.upgrade(config, "head")
