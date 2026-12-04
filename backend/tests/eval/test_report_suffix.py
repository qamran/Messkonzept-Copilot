"""MKC-436 item 5, the development agent's tests (lane A, wave 12; coordinator ruling 11).

A report's stem is `<ddMMyyyyHHmmss>-<suite>`; when that stem is taken (two reports of one
suite in the same second), the next write gets `-2`, `-3` before the suite, so the names
still end in `-<suite>.json`. A stem counts as taken when its JSON or its Markdown exists.
"""

from datetime import datetime
from pathlib import Path

from mkc.eval.report import write_report
from tests.eval.test_report_names import _report

NOW = datetime(2026, 12, 4, 9, 30, 15)


def test_the_stem_has_seconds(tmp_path: Path) -> None:
    json_path, md_path = write_report(_report("e3", "one"), tmp_path, now=NOW)
    assert (json_path.name, md_path.name) == ("04122026093015-e3.json", "04122026093015-e3.md")


def test_the_same_second_gets_a_counter_before_the_suite(tmp_path: Path) -> None:
    names = [write_report(_report("e3", str(n)), tmp_path, now=NOW)[0].name for n in range(3)]
    assert names == ["04122026093015-e3.json", "04122026093015-2-e3.json",
                     "04122026093015-3-e3.json"]  # fmt: skip
    assert len(list(tmp_path.glob("*-e3.md"))) == 3


def test_a_lone_markdown_file_also_takes_the_stem(tmp_path: Path) -> None:
    (tmp_path / "04122026093015-e3.md").write_text("kept", encoding="utf-8")
    json_path, _ = write_report(_report("e3", "x"), tmp_path, now=NOW)
    assert json_path.name == "04122026093015-2-e3.json"
    assert (tmp_path / "04122026093015-e3.md").read_text(encoding="utf-8") == "kept"


def test_another_suite_in_the_same_second_keeps_the_plain_stem(tmp_path: Path) -> None:
    write_report(_report("e3", "x"), tmp_path, now=NOW)
    json_path, _ = write_report(_report("e7", "y"), tmp_path, now=NOW)
    assert json_path.name == "04122026093015-e7.json"
