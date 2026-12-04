"""MKC-457 mutation pass, item 3 (lane A test agent, wave 12; decision 175).

- Mutant M11 (a file counted as made only after its text is written) survived: a write that
  fails after the exclusive open left that file behind.
- Mutant M12 (the E4 chart opened with the platform's `newline`) survived: on Windows the
  chart got CRLF line ends; it keeps LF as before MKC-457.
"""

from datetime import datetime
from pathlib import Path

import pytest

from mkc.eval.e4 import write_e4
from mkc.eval.report import write_files
from tests.eval.test_report_exclusive_more import _report

NOW = datetime(2026, 12, 4, 9, 30, 15)


def test_a_write_that_fails_after_the_open_leaves_no_file(tmp_path: Path) -> None:
    files = [(".json", "{}\n", None), (".md", "\ud800", None)]  # a lone surrogate: no UTF-8
    with pytest.raises(UnicodeEncodeError):
        write_files(tmp_path, "e3", files, now=NOW)
    assert list(tmp_path.iterdir()) == []


def test_the_e4_chart_keeps_lf_line_ends(tmp_path: Path) -> None:
    _, _, chart_path = write_e4(_report("e4"), tmp_path, now=NOW)
    data = chart_path.read_bytes()
    assert data.count(b"\n") == 2 and b"\r" not in data
