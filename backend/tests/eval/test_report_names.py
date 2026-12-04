"""MKC-436 item 5 (first half): report names can't collide within a minute (red tests, lane A,
wave 12; PR #426 and #427 notes).

Today a report is `<ddMMyyyyHHmm>-<suite>.json` and `.md` (and E4's `-chart.csv`), so a second
report of the same suite written in the same minute overwrites the first. Pinned, as outcomes
only (seconds or a counter is the development agent's choice; reports already committed keep
their names):

- two writes of one suite in the same minute (`now` 09:30:15 and 09:30:40) give different
  paths, and the first files are unchanged afterwards (the same second twice is not pinned:
  the coordinator allows seconds);
- the JSON, the Markdown (and E4's chart) of one write share one stem;
- the names still end in `-<suite>.json`, `-<suite>.md` and `-e4-chart.csv`, so the
  `*-<suite>.json` globs of the CLI tests, `mkc eval diff` users and the docs keep finding
  them.

`test_e4_report.py::test_write_e4_names_its_files_like_mkc31` (exact names for a single
write) stays green if the first write keeps today's name; with seconds in every name it
changes (with the reason in the PR body).
"""

from datetime import datetime
from pathlib import Path
from typing import Any

from mkc.eval.report import write_report

NOW = datetime(2026, 12, 4, 9, 30, 15)


def _report(suite: str, marker: str) -> dict[str, Any]:
    return {
        "suite": suite,
        "split": "test",
        "models": ["m"],
        "prompt_versions": [],
        "spend_eur": 0.0,
        "set_sizes": {"x": 1},
        "notes": [marker],
        "metrics": {},
        "cases": [{"key": "a", "passed": True}],
    }


def _stem(path: Path, suffix: str) -> str:
    assert path.name.endswith(suffix), path.name
    return path.name[: -len(suffix)]


def test_two_reports_of_one_suite_in_one_minute_do_not_overwrite(tmp_path: Path) -> None:
    first = write_report(_report("e3", "first"), tmp_path, now=NOW)
    before = {p: p.read_bytes() for p in first}
    second = write_report(_report("e3", "second"), tmp_path, now=NOW.replace(second=40))
    assert set(first).isdisjoint(second), "the second report reused a name of the first"
    assert {p: p.read_bytes() for p in first} == before, "the first report was overwritten"
    assert len(list(tmp_path.glob("*-e3.json"))) == 2
    assert len(list(tmp_path.glob("*-e3.md"))) == 2


def test_guard_json_and_markdown_of_one_write_share_a_stem(tmp_path: Path) -> None:
    write_report(_report("e3", "first"), tmp_path, now=NOW)
    json_path, md_path = write_report(_report("e3", "second"), tmp_path, now=NOW.replace(second=40))
    assert _stem(json_path, "-e3.json") == _stem(md_path, "-e3.md")


def test_e4_reports_in_one_minute_keep_their_own_chart(tmp_path: Path) -> None:
    from mkc.eval.e4 import CHART_COLUMNS, write_e4

    def e4(marker: str) -> dict[str, Any]:
        row = {"arm": marker, "mode": "full", **{c: 0 for c in CHART_COLUMNS[2:]}}
        return {**_report("e4", marker), "chart": [row]}

    first = write_e4(e4("first"), tmp_path, now=NOW)
    before = {p: p.read_bytes() for p in first}
    later = NOW.replace(second=40)
    json_path, md_path, chart_path = write_e4(e4("second"), tmp_path, now=later)
    assert set(first).isdisjoint((json_path, md_path, chart_path))
    assert {p: p.read_bytes() for p in first} == before
    stem = _stem(json_path, "-e4.json")
    assert _stem(md_path, "-e4.md") == stem
    assert _stem(chart_path, "-e4-chart.csv") == stem
    assert "second" in chart_path.read_text(encoding="utf-8")
