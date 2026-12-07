"""MKC-508 items 1, 2 and 4: the report writer's rough edges (red tests, lane A, wave 15; PR #506
review comment 7455585109 notes 1, 2 and 4; ruling A-508-2).

- Item 1: when a name of a stem is taken after the check and a reader holds the just-placed
  `.md` (or E4's `-chart.csv`) open, removing it raises `PermissionError` on Windows. The
  report must not be lost: it moves to the next suffix as with any taken name. A placed file
  that cannot be removed is left and said (its name in a log record, a warning or stderr).
  When the link itself fails for another reason, that error is the one raised, never the
  `PermissionError` of the clean-up.
- Item 2: a `KeyboardInterrupt` after the `.json`'s link (the window between `os.link` and
  `_place`'s return) must not remove the visible `.json`.
- Item 4: a stale temporary of the same suite (`.<suite><ending>.<32 hex>.tmp`, left by a hard
  kill) is removed by the next write of that suite. A fresh one (another writer in flight),
  another suite's and any other `*.tmp` stay; a stale one that cannot be removed does not fail
  the write.

The race is simulated as in `test_report_exclusive.py` (`_stale_check`); the held file by a
patched `os.unlink`/`os.remove` that refuses only that file's final name, and on Windows also
by a real open handle. "Said" means a log record at WARNING or above, a warning, or stderr.
"""

import errno
import logging
import os
import sys
import time
import warnings
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from mkc.eval.report import write_report
from tests.eval.test_report_exclusive import FOREIGN, NOW, STEM, _foreign, _report, _stale_check

HEX = "0123456789abcdef" * 2  # a uuid4().hex's shape
DAY = 24 * 60 * 60


def _no_temps(folder: Path) -> list[str]:
    return [p.name for p in folder.iterdir() if p.name.endswith(".tmp")]


@contextmanager
def _held(
    monkeypatch: pytest.MonkeyPatch, folder: Path, name: str, *, once: bool
) -> Iterator[list[str]]:
    """Removing `folder / name` raises `PermissionError` (a reader holds it open), once or
    always; every other path is removed as usual. Yields the names refused."""
    refused: list[str] = []

    def guard(real: Callable[..., Any]) -> Callable[..., Any]:
        def wrapped(path: Any, *args: Any, **kwargs: Any) -> Any:
            p = Path(os.fspath(path))
            if p.parent == folder and p.name == name and not (once and refused):
                refused.append(p.name)
                raise PermissionError(errno.EACCES, "used by another process", str(p))
            return real(path, *args, **kwargs)

        return wrapped

    with monkeypatch.context() as patch:
        patch.setattr(os, "unlink", guard(os.unlink))
        patch.setattr(os, "remove", guard(os.remove))
        patch.setattr(time, "sleep", lambda *_: None)  # a retry stays fast
        yield refused


def _said(name: str, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str],
          caught: list[warnings.WarningMessage]) -> bool:  # fmt: skip
    _, err = capsys.readouterr()
    return name in caplog.text or any(name in str(w.message) for w in caught) or name in err


@pytest.mark.parametrize("once", [True, False], ids=["held-then-free", "held-all-along"])
def test_a_held_placed_markdown_does_not_lose_the_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    once: bool,
) -> None:
    theirs = _foreign(tmp_path / f"{STEM}-e3.json")  # taken after the check: the .md is placed
    held = f"{STEM}-e3.md"
    caplog.set_level(logging.WARNING)
    with (
        warnings.catch_warnings(record=True) as caught,
        _stale_check(monkeypatch, tmp_path),
        _held(monkeypatch, tmp_path, held, once=once) as refused,
    ):
        warnings.simplefilter("always")
        json_path, md_path = write_report(_report("e3"), tmp_path, now=NOW)
    assert refused, "the seam: the placed .md's removal was refused"
    assert theirs.read_bytes() == FOREIGN, "overwritten"
    assert (json_path.name, md_path.name) == (f"{STEM}-2-e3.json", f"{STEM}-2-e3.md")
    assert '"ours"' in json_path.read_text(encoding="utf-8")
    assert md_path.read_text(encoding="utf-8").strip(), "the report's Markdown"
    assert _no_temps(tmp_path) == [], "a temporary is left"
    if (tmp_path / held).exists():
        assert _said(held, caplog, capsys, caught), "a left .md is not reported"


def test_a_held_placed_e4_chart_does_not_lose_the_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from mkc.eval.e4 import CHART_COLUMNS, write_e4

    theirs = _foreign(tmp_path / f"{STEM}-e4.json")
    held = f"{STEM}-e4-chart.csv"
    row = {"arm": "ours", "mode": "full", **{c: 0 for c in CHART_COLUMNS[2:]}}
    caplog.set_level(logging.WARNING)
    with (
        warnings.catch_warnings(record=True) as caught,
        _stale_check(monkeypatch, tmp_path),
        _held(monkeypatch, tmp_path, held, once=False) as refused,
    ):
        warnings.simplefilter("always")
        json_path, md_path, chart_path = write_e4(
            {**_report("e4"), "chart": [row]}, tmp_path, now=NOW
        )
    assert refused, "the seam: the placed chart's removal was refused"
    assert theirs.read_bytes() == FOREIGN, "overwritten"
    stem = f"{STEM}-2-e4"
    assert (json_path.name, md_path.name, chart_path.name) == (
        f"{stem}.json", f"{stem}.md", f"{stem}-chart.csv"
    )  # fmt: skip
    assert _no_temps(tmp_path) == [], "a temporary is left"
    assert (tmp_path / held).exists(), "held all along: it can only be left"
    assert _said(held, caplog, capsys, caught), "a left chart is not reported"


def test_a_failed_link_raises_its_own_error_not_the_clean_ups(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The `.json`'s link fails (not a taken name) and the placed `.md` is held: the link's
    error is raised, not the `PermissionError` of removing the `.md`."""
    real_link = os.link

    def link(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        if str(dst).endswith(".json"):
            raise OSError(errno.EXDEV, "link refused by the test")
        real_link(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "link", link)
    with (
        _held(monkeypatch, tmp_path, f"{STEM}-e3.md", once=False),
        pytest.raises(OSError) as raised,
    ):
        write_report(_report("e3"), tmp_path, now=NOW)
    assert not isinstance(raised.value, PermissionError), "the clean-up's error replaced it"
    assert "link refused by the test" in str(raised.value)


@pytest.mark.skipif(sys.platform != "win32", reason="a held file blocks removal on Windows only")
def test_a_reader_holding_the_placed_markdown_open_on_windows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The review's probe with a real handle: between the `.md`'s link and the `.json`'s, a
    reader opens the placed `.md` and another process takes the `.json`'s name."""
    real_link, handles = os.link, list[Any]()
    theirs = tmp_path / f"{STEM}-e3.json"
    held = tmp_path / f"{STEM}-e3.md"

    def link(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        if Path(os.fspath(dst)) == theirs and not handles:
            handles.append(held.open("rb"))  # the reader
            _foreign(theirs)  # the other process
        real_link(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "link", link)
    monkeypatch.setattr(time, "sleep", lambda *_: None)
    caplog.set_level(logging.WARNING)
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            json_path, md_path = write_report(_report("e3"), tmp_path, now=NOW)
    finally:
        for handle in handles:
            handle.close()
    assert handles, "the seam: the reader opened the placed .md"
    assert theirs.read_bytes() == FOREIGN, "overwritten"
    assert (json_path.name, md_path.name) == (f"{STEM}-2-e3.json", f"{STEM}-2-e3.md")
    assert '"ours"' in json_path.read_text(encoding="utf-8")
    assert _no_temps(tmp_path) == [], "a temporary is left"
    if held.exists():
        assert _said(held.name, caplog, capsys, caught), "a left .md is not reported"


# Item 2 ------------------------------------------------------------------------------------


class _InterruptAfter:
    """An `order` that yields its indices, then raises `KeyboardInterrupt`: the interrupt lands
    after the last link (the `.json`'s) and its bookkeeping, before `_place` returns."""

    def __init__(self, order: list[int]) -> None:
        self.order = order

    def __iter__(self) -> Iterator[int]:
        yield from self.order
        raise KeyboardInterrupt

    def __len__(self) -> int:
        return len(self.order)

    def __getitem__(self, i: int) -> int:
        return self.order[i]


def _temps(folder: Path) -> tuple[list[Path], list[Path]]:
    temps = [folder / f".e3.json.{HEX}.tmp", folder / f".e3.md.{HEX}.tmp"]
    temps[0].write_text('{"ours": true}\n', encoding="utf-8")
    temps[1].write_text("# ours\n", encoding="utf-8")
    return temps, [folder / f"{STEM}-e3.json", folder / f"{STEM}-e3.md"]


def test_an_interrupt_after_the_json_is_linked_leaves_the_json(tmp_path: Path) -> None:
    from mkc.eval.report import _place

    temps, paths = _temps(tmp_path)
    with pytest.raises(KeyboardInterrupt):
        _place(temps, paths, _InterruptAfter([1, 0]))  # type: ignore[arg-type]
    assert paths[0].exists(), "a visible .json was removed"
    assert paths[0].read_text(encoding="utf-8") == '{"ours": true}\n'


def test_guard_an_interrupt_inside_the_json_link_leaves_the_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The link went through and the interrupt came before `os.link` returned."""
    real_link = os.link

    def link(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        real_link(src, dst, *args, **kwargs)
        if str(dst).endswith(".json"):
            raise KeyboardInterrupt

    monkeypatch.setattr(os, "link", link)
    with pytest.raises(KeyboardInterrupt):
        write_report(_report("e3"), tmp_path, now=NOW)
    json_path = tmp_path / f"{STEM}-e3.json"
    assert json_path.exists(), "a visible .json was removed"
    assert '"ours"' in json_path.read_text(encoding="utf-8")
    assert _no_temps(tmp_path) == [], "a temporary is left"


# Item 4 ------------------------------------------------------------------------------------


def _left(folder: Path, name: str, *, age: float) -> Path:
    path = folder / name
    path.write_text("half a report", encoding="utf-8")
    then = time.time() - age
    os.utime(path, (then, then))
    return path


def test_stale_temporaries_of_the_suite_are_removed_on_the_next_write(tmp_path: Path) -> None:
    stale = [
        _left(tmp_path, f".e3.json.{HEX}.tmp", age=3 * DAY),
        _left(tmp_path, f".e3.md.{HEX[::-1]}.tmp", age=3 * DAY),
    ]
    json_path, md_path = write_report(_report("e3"), tmp_path, now=NOW)
    assert [p.name for p in stale if p.exists()] == [], "a stale temporary is left"
    assert (json_path.name, md_path.name) == (f"{STEM}-e3.json", f"{STEM}-e3.md")


def test_guard_other_temporaries_stay(tmp_path: Path) -> None:
    """A fresh one of the suite (another writer in flight: its link would fail), another
    suite's, and any `*.tmp` that is not a report temporary are never removed."""
    kept = [
        _left(tmp_path, f".e3.json.{HEX}.tmp", age=0),
        _left(tmp_path, f".e4.json.{HEX}.tmp", age=3 * DAY),
        _left(tmp_path, f".e3.json.{'z' * 32}.tmp", age=3 * DAY),
        _left(tmp_path, "notes.tmp", age=3 * DAY),
        _left(tmp_path, f"e3.json.{HEX}.tmp", age=3 * DAY),
    ]
    write_report(_report("e3"), tmp_path, now=NOW)
    assert [p.name for p in kept if not p.exists()] == [], "removed a temporary not ours to take"


def test_guard_a_stale_temporary_that_cannot_be_removed_does_not_fail_the_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    name = f".e3.json.{HEX}.tmp"
    _left(tmp_path, name, age=3 * DAY)
    with _held(monkeypatch, tmp_path, name, once=False):
        json_path, md_path = write_report(_report("e3"), tmp_path, now=NOW)
    assert (json_path.name, md_path.name) == (f"{STEM}-e3.json", f"{STEM}-e3.md")
    assert '"ours"' in json_path.read_text(encoding="utf-8")
