"""MKC-24 mutation pass (test agent): export, import and facts-only rules the first tests
left open. Each test kills a mutant that survived the first pass (labels from
`handoff/lane-a2.md`).
"""

import json
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from mkc.gold.facts import MAX_TEXT, facts_only_problems
from tests.gold.conftest import draft_payload
from tests.gold.test_gold_exchange import KEY, OTHER, add_drafted, mkc, read, rows, write

# --- facts only (decision 89: 2,000 characters, base64 runs, data URIs) ---------------


def _text(length: int) -> str:
    return ("Zweirichtungszaehler am Netzanschluss. " * 100)[:length]


def test_the_text_limit_is_2000_characters() -> None:
    """facts-2, facts-8: 2,000 characters pass, 2,001 are a text block."""
    assert MAX_TEXT == 2_000
    assert facts_only_problems(draft_payload(footnotes=[_text(2_000)])) == []
    assert facts_only_problems(draft_payload(footnotes=[_text(2_001)]))


def test_a_data_uri_in_capitals_is_an_image() -> None:
    """facts-5."""
    assert facts_only_problems(draft_payload(footnotes=["DATA:IMAGE/PNG;BASE64,AAAA"]))


def test_a_base64url_run_is_refused() -> None:
    """facts-11: `-` and `_` belong to the run (base64url)."""
    assert facts_only_problems(draft_payload(footnotes=["Ab-_" * 150]))


def test_a_refused_export_exits_1(gold_engine: Engine, tmp_path: Path) -> None:
    """re-cli-14: a data rule refusal is exit 1 (2 is bad input)."""
    add_drafted(gold_engine, footnotes=["data:image/png;base64,AAAA"])
    assert mkc("gold", "export", "--out", str(tmp_path / "gold.json")).exit_code == 1


# --- export --------------------------------------------------------------------------


def test_export_shows_who_verified(gold_engine: Engine, tmp_path: Path) -> None:
    """exch-2."""
    add_drafted(gold_engine)
    out = tmp_path / "gold.json"
    assert mkc("gold", "export", "--out", str(out)).exit_code == 0
    assert read(out)[0]["verified_by"] is None
    assert mkc("gold", "import", str(out), "--verified-by", "qamran").exit_code == 0
    assert mkc("gold", "export", "--out", str(out)).exit_code == 0
    assert read(out)[0]["verified_by"] == "qamran"


def test_a_blind_export_needs_keys(gold_engine: Engine, tmp_path: Path) -> None:
    """exch-3."""
    add_drafted(gold_engine)
    result = mkc("gold", "export", "--out", str(tmp_path / "b.json"), "--blind")
    assert result.exit_code == 1, result.output
    assert "--key" in result.output
    assert list(rows(gold_engine)) == [False]


def test_a_normal_export_holds_drafted_items_only(gold_engine: Engine, tmp_path: Path) -> None:
    """exch-4: the blind label is not exported as a draft."""
    add_drafted(gold_engine)
    blind = mkc("gold", "export", "--out", str(tmp_path / "b.json"), "--blind", "--key", KEY)
    assert blind.exit_code == 0, blind.output
    out = tmp_path / "gold.json"
    assert mkc("gold", "export", "--out", str(out)).exit_code == 0
    assert [(i["key"], i["blind"]) for i in read(out)] == [(KEY, False)]


def test_a_normal_export_can_be_limited_to_keys(gold_engine: Engine, tmp_path: Path) -> None:
    """exch-5."""
    add_drafted(gold_engine)
    add_drafted(gold_engine, key=OTHER, number="5")
    out = tmp_path / "gold.json"
    assert mkc("gold", "export", "--out", str(out), "--key", OTHER).exit_code == 0
    assert [i["key"] for i in read(out)] == [OTHER]


def test_export_is_sorted_by_key(gold_engine: Engine, tmp_path: Path) -> None:
    """exch-20: a stable order, so two exports diff cleanly."""
    for key in ("stromnetz-berlin:9", "stromnetz-berlin:1", "stromnetz-berlin:5"):
        add_drafted(gold_engine, key=key)
    out = tmp_path / "gold.json"
    assert mkc("gold", "export", "--out", str(out)).exit_code == 0
    assert [i["key"] for i in read(out)] == [
        "stromnetz-berlin:1", "stromnetz-berlin:5", "stromnetz-berlin:9",
    ]  # fmt: skip


def test_a_blind_item_takes_the_drafted_items_side(gold_engine: Engine, tmp_path: Path) -> None:
    """exch-8."""
    from mkc.db.models import GoldItem

    with Session(gold_engine) as session, session.begin():
        session.add(GoldItem(kind="concept", key=KEY, split="test", blind=False,
                             payload=draft_payload(), drafted_by="openrouter:y/gold"))  # fmt: skip
    out = tmp_path / "b.json"
    assert mkc("gold", "export", "--out", str(out), "--blind", "--key", KEY).exit_code == 0
    assert read(out)[0]["split"] == "test"
    assert rows(gold_engine)[True].split == "test"


def test_a_repeated_blind_key_gives_one_item_in_key_order(
    gold_engine: Engine, tmp_path: Path
) -> None:
    """exch-21."""
    add_drafted(gold_engine)
    add_drafted(gold_engine, key=OTHER, number="5")
    out = tmp_path / "b.json"
    result = mkc("gold", "export", "--out", str(out), "--blind",
                 "--key", OTHER, "--key", KEY, "--key", OTHER)  # fmt: skip
    assert result.exit_code == 0, result.output
    assert [i["key"] for i in read(out)] == [KEY, OTHER]


# --- import --------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["", "   "])
def test_import_refuses_an_empty_verified_by(
    gold_engine: Engine, tmp_path: Path, name: str
) -> None:
    """exch-10."""
    add_drafted(gold_engine)
    out = tmp_path / "gold.json"
    assert mkc("gold", "export", "--out", str(out)).exit_code == 0
    assert mkc("gold", "import", str(out), "--verified-by", name).exit_code == 2
    assert rows(gold_engine)[False].verified_by is None


def test_import_refuses_a_file_without_an_item_list(gold_engine: Engine, tmp_path: Path) -> None:
    """exch-11."""
    out = tmp_path / "gold.json"
    out.write_text(json.dumps({"items": 3}), encoding="utf-8")
    assert mkc("gold", "import", str(out), "--verified-by", "qamran").exit_code == 2


def test_a_drafted_item_without_payload_is_refused(gold_engine: Engine, tmp_path: Path) -> None:
    """exch-12: only a blind item may come back empty; a drafted one is removed instead."""
    add_drafted(gold_engine)
    out = tmp_path / "gold.json"
    assert mkc("gold", "export", "--out", str(out)).exit_code == 0
    items = read(out)
    items[0]["payload"] = None
    write(out, items)
    result = mkc("gold", "import", str(out), "--verified-by", "qamran")
    assert result.exit_code == 2, result.output
    assert KEY in result.output
    assert rows(gold_engine)[False].verified_by is None


def test_import_counts_the_unlabelled_blind_items(gold_engine: Engine) -> None:
    """re-exch-23."""
    from mkc.gold.exchange import import_items

    add_drafted(gold_engine)
    document = {"items": [{"key": KEY, "blind": True, "payload": None}]}
    with Session(gold_engine) as session, session.begin():
        result = import_items(session, document, verified_by="qamran")
    assert (result.verified, result.skipped) == (0, 1)
