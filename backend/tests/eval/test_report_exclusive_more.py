"""MKC-457 item 3, the development agent's tests (lane A, wave 12; coordinator answer 12,
decision 175).

- E4's chart name taken while its JSON and Markdown names are free: all three files move to
  the next stem, and the two made on the given-up stem are removed.
- A write that fails for another reason (here the folder refuses the Markdown) leaves no file
  of that stem behind and raises.
"""

from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from mkc.eval.e4 import CHART_COLUMNS, write_e4
from mkc.eval.report import write_report

NOW = datetime(2026, 12, 4, 9, 30, 15)
STEM = "04122026093015"
FOREIGN = b"another process's chart\n"


def _report(suite: str) -> dict[str, Any]:
    row = {"arm": "ours", "mode": "full", **{c: 0 for c in CHART_COLUMNS[2:]}}
    return {
        "suite": suite,
        "split": "test",
        "models": [],
        "prompt_versions": [],
        "spend_eur": 0.0,
        "set_sizes": {},
        "metrics": {},
        "cases": [],
        "chart": [row],
    }


def test_a_taken_chart_name_moves_all_three_files_to_the_next_stem(tmp_path: Path) -> None:
    theirs = tmp_path / f"{STEM}-e4-chart.csv"
    theirs.write_bytes(FOREIGN)
    json_path, md_path, chart_path = write_e4(_report("e4"), tmp_path, now=NOW)
    assert theirs.read_bytes() == FOREIGN
    assert (json_path.name, md_path.name, chart_path.name) == (
        f"{STEM}-2-e4.json",
        f"{STEM}-2-e4.md",
        f"{STEM}-2-e4-chart.csv",
    )
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        [theirs.name, json_path.name, md_path.name, chart_path.name]
    ), "the JSON or Markdown of the given-up stem is left"
    assert chart_path.read_text(encoding="utf-8").splitlines()[0] == ",".join(CHART_COLUMNS)


def test_a_free_stem_writes_all_three_e4_files_on_it(tmp_path: Path) -> None:
    paths = write_e4(_report("e4"), tmp_path, now=NOW)
    assert [p.name for p in paths] == [f"{STEM}-e4.json", f"{STEM}-e4.md", f"{STEM}-e4-chart.csv"]


def test_a_failed_write_leaves_no_file_of_its_stem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = Path.open

    def refusing(self: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if ".md" in self.name and "x" in mode:  # the Markdown's temporary write (MKC-487)
            raise PermissionError("the folder refuses the Markdown")
        return real(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", refusing)
    with pytest.raises(PermissionError):
        write_report(_report("e3"), tmp_path, now=NOW)
    assert list(tmp_path.iterdir()) == []
