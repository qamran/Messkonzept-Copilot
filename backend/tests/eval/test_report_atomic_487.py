"""MKC-487 item 5: no reader sees a report `.json` that is later removed (red tests, lane A,
wave 13; PR #462 review comment 7419155006 note 5, coordinator ruling A2).

Since MKC-457 (decision 175) `write_files` creates every file of a stem under its final name
with `open(..., "x")`; when a later name of the stem is taken, it removes the files it made
there and moves to the next suffix. So a reader that globs for `*.json` can see a report's
JSON for a moment and then find it gone. Ruling A2: write to a temporary name in the same
folder and move the files into place.

Pinned (with decision 175's guarantees kept: another process's file is never overwritten,
and `test_report_exclusive*.py` stay green):

- no file a `*.json` glob would see (a report's `.json`, or a temporary name ending in
  `.json`) is ever removed or renamed away, also when a later name of the stem (`.md`, E4's
  `-chart.csv`) is taken after the check;
- the `.json` is never opened for writing under its final name (it arrives complete, from a
  temporary name in the same folder);
- no temporary file is left behind; the folder holds exactly the foreign files and ours.

Only the `.json` is pinned: when the last name to be placed is taken, a file placed before it
can only be removed, so a reader globs for the `.json` (the runbook may say so). The race is
simulated as in `test_report_exclusive.py`: `Path.exists` answers `False` once per path
under the report folder.
"""

import builtins
import io
import os
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from mkc.eval.report import write_report
from tests.eval.test_report_exclusive import FOREIGN, NOW, STEM, _foreign, _report, _stale_check

FINAL_JSON = re.compile(r"^\d{14}(-\d+)?-[a-z0-9]+\.json$")


class _Watch:
    """Records, under one folder: every path removed or renamed away, and every path opened
    for writing (by `open`, `io.open`, `Path.open` and `os.open`)."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.gone: list[str] = []
        self.written: list[str] = []

    def _here(self, path: Any) -> str | None:
        try:
            p = Path(os.fspath(path))
        except TypeError:
            return None
        return p.name if p.parent == self.folder else None

    def removal(self, real: Callable[..., Any]) -> Callable[..., Any]:
        def wrapped(path: Any, *args: Any, **kwargs: Any) -> Any:
            if (name := self._here(path)) is not None and os.path.exists(path):
                self.gone.append(name)
            return real(path, *args, **kwargs)

        return wrapped

    def opening(self, real: Callable[..., Any]) -> Callable[..., Any]:
        def wrapped(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
            if (name := self._here(file)) is not None and any(c in mode for c in "wxa+"):
                self.written.append(name)
            return real(file, mode, *args, **kwargs)

        return wrapped

    def os_opening(self, real: Callable[..., Any]) -> Callable[..., Any]:
        def wrapped(path: Any, flags: int, *args: Any, **kwargs: Any) -> Any:
            writes = flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)
            if (name := self._here(path)) is not None and writes:
                self.written.append(name)
            return real(path, flags, *args, **kwargs)

        return wrapped


@contextmanager
def _watch(monkeypatch: pytest.MonkeyPatch, folder: Path) -> Iterator[_Watch]:
    watch = _Watch(folder)
    with monkeypatch.context() as patch:
        for name in ("unlink", "remove", "rename", "replace"):
            patch.setattr(os, name, watch.removal(getattr(os, name)))
        patch.setattr(builtins, "open", watch.opening(builtins.open))
        patch.setattr(io, "open", watch.opening(io.open))
        patch.setattr(os, "open", watch.os_opening(os.open))
        yield watch


def test_the_watch_sees_pathlib_unlink_and_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The seam itself: pathlib's `unlink` and `open` go through the patched functions."""
    probe = tmp_path / f"{STEM}-e3.json"
    with _watch(monkeypatch, tmp_path) as watch:
        with probe.open("x", encoding="utf-8") as f:
            f.write("{}")
        probe.unlink()
    assert watch.written == [probe.name]
    assert watch.gone == [probe.name]


def _check(watch: _Watch, folder: Path, theirs: list[Path], ours: list[Path]) -> None:
    assert [p.read_bytes() for p in theirs] == [FOREIGN] * len(theirs), "overwritten"
    removed = [n for n in watch.gone if n.endswith(".json")]  # any name a `*.json` glob sees
    assert removed == [], f"a reader could see these .json files, later removed: {removed}"
    opened = [n for n in watch.written if FINAL_JSON.match(n)]
    assert opened == [], f"written in place, not moved in from a temporary name: {opened}"
    assert sorted(p.name for p in folder.iterdir()) == sorted(p.name for p in theirs + ours), (
        "a temporary or given-up file is left"
    )


def test_a_taken_markdown_name_never_shows_a_json_that_goes_away(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    theirs = [_foreign(tmp_path / f"{STEM}-e3.md")]
    with _stale_check(monkeypatch, tmp_path), _watch(monkeypatch, tmp_path) as watch:
        json_path, md_path = write_report(_report("e3"), tmp_path, now=NOW)
    assert (json_path.name, md_path.name) == (f"{STEM}-2-e3.json", f"{STEM}-2-e3.md")
    assert '"ours"' in json_path.read_text(encoding="utf-8")
    _check(watch, tmp_path, theirs, [json_path, md_path])


def test_a_taken_e4_chart_name_never_shows_a_json_that_goes_away(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.eval.e4 import CHART_COLUMNS, write_e4

    theirs = [_foreign(tmp_path / f"{STEM}-e4-chart.csv")]
    row = {"arm": "ours", "mode": "full", **{c: 0 for c in CHART_COLUMNS[2:]}}
    with _stale_check(monkeypatch, tmp_path), _watch(monkeypatch, tmp_path) as watch:
        json_path, md_path, chart_path = write_e4(
            {**_report("e4"), "chart": [row]}, tmp_path, now=NOW
        )
    stem = f"{STEM}-2-e4"
    assert (json_path.name, md_path.name, chart_path.name) == (
        f"{stem}.json", f"{stem}.md", f"{stem}-chart.csv"
    )  # fmt: skip
    _check(watch, tmp_path, theirs, [json_path, md_path, chart_path])


def test_a_free_stem_moves_a_complete_json_into_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with _watch(monkeypatch, tmp_path) as watch:
        json_path, md_path = write_report(_report("e3"), tmp_path, now=NOW)
    assert (json_path.name, md_path.name) == (f"{STEM}-e3.json", f"{STEM}-e3.md")
    _check(watch, tmp_path, [], [json_path, md_path])
