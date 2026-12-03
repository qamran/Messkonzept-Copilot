"""MKC-355.1 (development agent): the answer's times are additive fields on `Item`
(decision 150), so one answer is one write and older set files still load and check."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from mkc.eval.e8_sets import SET_NAMES, SETS_DIR, check_set, disagreements, load_set
from tests.eval.e8_form_fixtures import TRIAGE

ANSWERED = """\
  verified: false
  answered_at: '2026-12-03T10:30:00+01:00'
  opened_at: '2026-12-03T09:12:00+00:00'
"""


def _with_times(tmp_path: Path) -> Path:
    path = tmp_path / "triage.yaml"
    marker = "  origin: drafted\n  check: false\n- id: tr-dev-06\n"
    assert marker in TRIAGE
    text = TRIAGE.replace(marker, marker.replace("- id", ANSWERED + "- id"))
    path.write_text(text, encoding="utf-8")
    return path


def test_a_file_without_the_times_loads_as_before() -> None:
    for name in SET_NAMES:
        labelled = load_set(SETS_DIR / f"{name}.yaml")
        assert check_set(labelled) == []
        assert {(i.answered_at, i.opened_at) for i in labelled.items} == {(None, None)}


def test_the_times_load_as_aware_datetimes(tmp_path: Path) -> None:
    labelled = load_set(_with_times(tmp_path))
    item = next(i for i in labelled.items if i.id == "tr-dev-05")
    assert item.verified is False
    assert item.answered_at == datetime(2026, 12, 3, 9, 30, tzinfo=UTC)
    assert item.answered_at is not None and item.answered_at.utcoffset() == timedelta(hours=1)
    assert item.opened_at == datetime(2026, 12, 3, 9, 12, tzinfo=UTC)


def test_the_times_change_no_check_and_no_truth(tmp_path: Path) -> None:
    labelled = load_set(_with_times(tmp_path))
    assert check_set(labelled) == []
    assert next(i for i in labelled.items if i.id == "tr-dev-05").truth is False
    assert [i.id for i in disagreements(labelled)] == ["tr-test-02"]
