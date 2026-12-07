"""MKC-508 rulings A-508-6 to A-508-9 (the development agent's red tests, lane A, wave 15).

- A-508-6: once the `.json` is linked the report is complete, so an interrupt leaves the
  `.md` too, also when the interrupt lands inside the `.json`'s own `os.link`.
- A-508-7: removing a held placed file is retried a few times (a reader that lets go in time
  frees it); a file held all along is left and named in a WARNING log record.
- A-508-8: a temporary is stale when it is older than `STALE_TEMP_SECONDS`, one hour (decision
  258): one a minute under stays, one a minute over goes.
- A-508-9: only the same suite's temporaries: a suite whose name starts with this one's
  (`e3x` for `e3`) keeps its own.
"""

import logging
import os
from pathlib import Path
from typing import Any

import pytest

from mkc.eval.report import write_report
from tests.eval.test_report_exclusive import NOW, STEM, _foreign, _report, _stale_check
from tests.eval.test_report_followups_508 import HEX, _held, _InterruptAfter, _left, _temps

# A-508-6 -----------------------------------------------------------------------------------


def test_an_interrupt_after_the_json_is_linked_leaves_the_markdown_too(tmp_path: Path) -> None:
    from mkc.eval.report import _place

    temps, paths = _temps(tmp_path)
    with pytest.raises(KeyboardInterrupt):
        _place(temps, paths, _InterruptAfter([1, 0]))  # type: ignore[arg-type]
    assert [p.read_text(encoding="utf-8") for p in paths] == ['{"ours": true}\n', "# ours\n"]


def test_an_interrupt_inside_the_json_link_leaves_the_markdown_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_link = os.link

    def link(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        real_link(src, dst, *args, **kwargs)
        if str(dst).endswith(".json"):
            raise KeyboardInterrupt

    monkeypatch.setattr(os, "link", link)
    with pytest.raises(KeyboardInterrupt):
        write_report(_report("e3"), tmp_path, now=NOW)
    md_path = tmp_path / f"{STEM}-e3.md"
    assert md_path.exists(), "the complete report's .md was removed"
    assert md_path.read_text(encoding="utf-8").startswith("# Eval report: e3")


def test_an_interrupt_before_the_json_is_ours_still_removes_the_markdown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The `.json`'s name is another process's file: the report is not complete."""
    real_link = os.link
    theirs = tmp_path / f"{STEM}-e3.json"

    def link(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        if str(dst).endswith(".json"):
            _foreign(theirs)
            raise KeyboardInterrupt
        real_link(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "link", link)
    with pytest.raises(KeyboardInterrupt):
        write_report(_report("e3"), tmp_path, now=NOW)
    assert not (tmp_path / f"{STEM}-e3.md").exists(), "a .md without our .json was left"
    assert theirs.exists()


# A-508-7 -----------------------------------------------------------------------------------


def test_a_placed_file_freed_in_time_is_removed_by_a_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    held = f"{STEM}-e3.md"
    _foreign(tmp_path / f"{STEM}-e3.json")
    caplog.set_level(logging.WARNING)
    with _stale_check(monkeypatch, tmp_path), _held(monkeypatch, tmp_path, held, once=True):
        write_report(_report("e3"), tmp_path, now=NOW)
    assert not (tmp_path / held).exists(), "the retry did not remove the freed .md"
    assert held not in caplog.text, "a removed file was reported as left"


def test_a_placed_file_held_all_along_is_tried_three_times_and_named_at_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    import time

    held = f"{STEM}-e3.md"
    _foreign(tmp_path / f"{STEM}-e3.json")
    caplog.set_level(logging.DEBUG, logger="mkc.eval.report")
    pauses: list[float] = []
    with (
        _stale_check(monkeypatch, tmp_path),
        _held(monkeypatch, tmp_path, held, once=False) as refused,
        monkeypatch.context() as patch,
    ):
        patch.setattr(time, "sleep", pauses.append)  # undone before `_held` restores the real one
        write_report(_report("e3"), tmp_path, now=NOW)
    assert len(refused) == 3, refused
    assert len(pauses) == 2 and all(0 < p <= 1 for p in pauses), pauses
    left = [r for r in caplog.records if held in r.getMessage()]
    assert [r.levelno for r in left] == [logging.WARNING], "one WARNING names the left file"


# A-508-8 and A-508-9 -----------------------------------------------------------------------


def test_the_stale_threshold_is_one_hour() -> None:
    from mkc.eval.report import STALE_TEMP_SECONDS

    assert STALE_TEMP_SECONDS == 60 * 60


def test_a_temporary_a_minute_under_the_hour_stays_and_one_a_minute_over_goes(
    tmp_path: Path,
) -> None:
    under = _left(tmp_path, f".e3.json.{HEX}.tmp", age=59 * 60)
    over = _left(tmp_path, f".e3.md.{HEX}.tmp", age=61 * 60)
    write_report(_report("e3"), tmp_path, now=NOW)
    assert under.exists(), "a temporary under an hour old was removed"
    assert not over.exists(), "a temporary over an hour old was left"


def test_a_suite_whose_name_starts_with_this_one_keeps_its_temporaries(tmp_path: Path) -> None:
    kept = [
        _left(tmp_path, f".e3x.json.{HEX}.tmp", age=3 * 24 * 60 * 60),
        _left(tmp_path, f".e3-chart.json.{HEX}.tmp", age=3 * 24 * 60 * 60),
    ]
    write_report(_report("e3"), tmp_path, now=NOW)
    assert [p.name for p in kept if not p.exists()] == []
