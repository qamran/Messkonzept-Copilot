"""MKC-30 mutation pass (test agent, 30.11.2026): `mkc catalogue` tests that kill the
survivors classed G (`handoff/lane-a.md`, "Mutation pass (MKC-30)"). All are green on the
code at `741c7a1`.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from tests.catalogue.bench import records
from tests.catalogue.test_catalogue_cli import (
    DOC_A,
    DOC_B,
    WHEN,
    export,
    import_,
    keys,
    record,
    store,
    write,
)


def test_export_writes_approved_at_in_iso_8601(
    sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    """K19: `approved_at` is `datetime.isoformat()` (a `T`, the offset), not `str()`."""
    store(sessions, (DOC_A, "3", "Konzept 3"))
    assert export(tmp_path)["records"][0]["approved_at"] == WHEN.isoformat()


@pytest.mark.parametrize(
    "bad",
    [
        pytest.param({"extra": "x"}, id="unknown-field"),  # K4
        pytest.param({"approved_at": "2026-11-30T18:05:07"}, id="no-offset"),  # K8
    ],
)
def test_import_refuses_more_broken_records(
    sessions: sessionmaker[Session], tmp_path: Path, bad: dict[str, Any]
) -> None:
    good = record(DOC_A, "3", "Konzept 3")
    wrong = record(DOC_B, "9.9", "Konzept 9.9", **bad)
    result = import_(write(tmp_path, [good, wrong]))
    assert result.exit_code == 2, result.output
    assert "9.9" in result.output
    assert records(sessions) == []
    assert import_(write(tmp_path, [good], "good.json")).exit_code == 0  # the anchor


@pytest.mark.parametrize("value", [None, "", "   "], ids=["missing", "empty", "blank"])
def test_import_refuses_a_record_without_a_concept_key(
    sessions: sessionmaker[Session], tmp_path: Path, value: str | None
) -> None:
    """K5, K6: no concept key, or a blank one, is refused with exit 2; nothing stored."""
    good = record(DOC_A, "3", "Konzept 3")
    wrong = record(DOC_B, "x", "Konzept 9.9")
    if value is None:
        del wrong["concept_key"]
    else:
        wrong["concept_key"] = value
    result = import_(write(tmp_path, [good, wrong]))
    assert result.exit_code == 2, result.output
    assert "concept_key" in result.output
    assert records(sessions) == []


def test_import_refuses_one_key_twice_with_two_bodies(
    sessions: sessionmaker[Session], tmp_path: Path
) -> None:
    """K11: a file with one key twice, with two bodies, is refused; nothing stored."""
    one = record(DOC_A, "3.7", "Konzept 3")
    two = record(DOC_A, "3.7", "Konzept 3 (another body)")
    result = import_(write(tmp_path, [one, two]))
    assert result.exit_code == 2, result.output
    assert "3.7" in result.output
    assert records(sessions) == []
    assert import_(write(tmp_path, [one, one], "same.json")).exit_code == 0  # the anchor
    assert keys(sessions) == [(DOC_A, "3.7")]


@pytest.mark.parametrize(
    "data",
    [{"records": "none"}, {"records": ["not an object"]}, ["a list"]],
    ids=["records-not-a-list", "record-not-an-object", "not-an-object"],
)
def test_import_refuses_a_file_of_the_wrong_shape(
    sessions: sessionmaker[Session], tmp_path: Path, data: Any
) -> None:
    """K15, K16: the wrong shape is exit 2 (a refusal), not a crash."""
    path = tmp_path / "shape.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    result = import_(path)
    assert result.exit_code == 2, result.output
    assert records(sessions) == []
