"""MKC-457 item 3: report files are created exclusively (red tests, lane A, wave 12; PR #456
review note 3, coordinator ruling 4).

Today `write_report` asks `report_paths` for a free stem (`exists()`), then writes with
`write_text`: another process that creates the same name between the check and the write is
overwritten. And `write_e4` writes its `-chart.csv` with `open("w")`. Pinned (MKC-436's names
stay: `ddMMyyyyHHmmss-<suite>`, then `-2`, `-3`):

- the JSON claims the stem exclusively: when its name is taken, the report moves to the next
  `-<n>` suffix and the other file is untouched;
- the Markdown is created exclusively too: when its name is taken after the JSON was
  created, that JSON is removed (no orphan) and the report moves to the next suffix;
- E4's chart is created exclusively: a chart file already there is never overwritten.

The race is simulated with a stale check: `Path.exists` answers `False` once for each path
under the report folder (as a check made just before another process created the file),
then tells the truth. `report_paths` may stay as the name generator; `open` is not patched.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from mkc.eval.report import write_report

NOW = datetime(2026, 12, 4, 9, 30, 15)
STEM = "04122026093015"
FOREIGN = b"another process's report\n"


def _report(suite: str) -> dict[str, Any]:
    return {
        "suite": suite,
        "split": "test",
        "models": ["m"],
        "prompt_versions": [],
        "spend_eur": 0.0,
        "set_sizes": {"x": 1},
        "notes": ["ours"],
        "metrics": {},
        "cases": [{"key": "a", "passed": True}],
    }


@contextmanager
def _stale_check(monkeypatch: pytest.MonkeyPatch, folder: Path) -> Iterator[None]:
    """`exists()` under `folder` says `False` the first time for each path, then the truth."""
    real, asked = Path.exists, set[Path]()

    def exists(self: Path, *args: Any, **kwargs: Any) -> bool:
        if self.parent == folder and self not in asked:
            asked.add(self)
            return False
        return real(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "exists", exists)
        yield


def _foreign(path: Path) -> Path:
    path.write_bytes(FOREIGN)
    return path


def test_a_taken_json_name_moves_the_report_to_the_next_suffix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    theirs = [_foreign(tmp_path / f"{STEM}-e3.json"), _foreign(tmp_path / f"{STEM}-e3.md")]
    with _stale_check(monkeypatch, tmp_path):
        json_path, md_path = write_report(_report("e3"), tmp_path, now=NOW)
    assert [p.read_bytes() for p in theirs] == [FOREIGN, FOREIGN], "overwritten"
    assert (json_path.name, md_path.name) == (f"{STEM}-2-e3.json", f"{STEM}-2-e3.md")
    assert '"ours"' in json_path.read_text(encoding="utf-8")


def test_a_taken_markdown_name_leaves_no_orphan_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    theirs = _foreign(tmp_path / f"{STEM}-e3.md")
    with _stale_check(monkeypatch, tmp_path):
        json_path, md_path = write_report(_report("e3"), tmp_path, now=NOW)
    assert theirs.read_bytes() == FOREIGN, "overwritten"
    assert not (tmp_path / f"{STEM}-e3.json").exists(), "the JSON of the given-up stem is left"
    assert (json_path.name, md_path.name) == (f"{STEM}-2-e3.json", f"{STEM}-2-e3.md")
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        [theirs.name, json_path.name, md_path.name]
    )


def test_an_existing_e4_chart_is_never_overwritten(tmp_path: Path) -> None:
    """No stale check needed: today the chart is written with `open("w")` whatever is there.
    What happens then (an error, or all three files on the next stem) is not pinned."""
    from mkc.eval.e4 import CHART_COLUMNS, write_e4

    theirs = _foreign(tmp_path / f"{STEM}-e4-chart.csv")
    row = {"arm": "ours", "mode": "full", **{c: 0 for c in CHART_COLUMNS[2:]}}
    try:
        paths = write_e4({**_report("e4"), "chart": [row]}, tmp_path, now=NOW)
    except FileExistsError:
        paths = None
    assert theirs.read_bytes() == FOREIGN, "overwritten"
    if paths is not None:
        json_path, md_path, chart_path = paths
        stem = json_path.name.removesuffix("-e4.json")
        assert md_path.name == f"{stem}-e4.md"
        assert chart_path.name == f"{stem}-e4-chart.csv"


def test_guard_a_free_stem_keeps_mkc436s_name(tmp_path: Path) -> None:
    json_path, md_path = write_report(_report("e3"), tmp_path, now=NOW)
    assert (json_path.name, md_path.name) == (f"{STEM}-e3.json", f"{STEM}-e3.md")
