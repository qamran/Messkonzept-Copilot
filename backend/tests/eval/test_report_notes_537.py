"""MKC-537: the report writer's notes from the PR #549 review (issue comment; ruling A-16-3).

- Note 1: the module docstring's sentence on model ids, prompt versions and spend now sits
  after the MKC-508 paragraph, where "It" reads as the temporary file. The sentence names
  the report.
- Note 2: an interrupt inside the `.md`'s own `os.link`, after the link is made, leaves an
  orphan `.md` today (the link exists, but the writer has not noted it as placed). The
  `.md` is removed like any other placed file of an incomplete report. Guard: when the name
  was another process's file, the interrupt leaves that file alone. Ruling A-16-3 lets the
  development agent keep the runbook line instead, with the reason in the row; then this
  test changes, with that reason in the PR body.
- Note 3: `_remove_placed` retries only on `PermissionError`. No test can show another
  `OSError` from a held file on Windows (a held file gives `PermissionError`, WinError 32),
  so ruling A-16-3 asks for the reason in row 258's back-pointer instead (see
  `tests/test_empty_file_settings_docs_537.py`). The guard below pins what Windows gives.
"""

import os
import re
import sys
from pathlib import Path
from typing import Any

import pytest

import mkc.eval.report as report_module
from mkc.eval.report import write_report
from tests.eval.test_report_exclusive import FOREIGN, NOW, STEM, _foreign, _report

# Note 1 --------------------------------------------------------------------------------------


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.:])\s+", " ".join(text.split())) if s.strip()]


def test_the_model_ids_sentence_names_the_report() -> None:
    doc = report_module.__doc__ or ""
    hits = [s for s in _sentences(doc) if "model ids" in s]
    assert len(hits) == 1, f"one sentence on the model ids: {hits}"
    sentence = hits[0]
    assert not re.match(r"(It|This|They|Its)\b", sentence), f"starts with a pronoun: {sentence}"
    assert re.search(r"\breports?\b", sentence, re.I), f"does not name the report: {sentence}"


# Note 2 --------------------------------------------------------------------------------------


def test_an_interrupt_inside_the_markdown_link_leaves_no_orphan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_link = os.link

    def link(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        real_link(src, dst, *args, **kwargs)
        if str(dst).endswith(".md"):
            raise KeyboardInterrupt  # after the link is made, before the writer notes it

    monkeypatch.setattr(os, "link", link)
    with pytest.raises(KeyboardInterrupt):
        write_report(_report("e3"), tmp_path, now=NOW)
    assert sorted(p.name for p in tmp_path.iterdir()) == [], "an orphan .md (or a temp) was left"


def test_an_interrupt_inside_the_markdown_link_leaves_another_process_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Guard: the name was another process's file; the interrupt removes nothing of theirs."""
    theirs = tmp_path / f"{STEM}-e3.md"

    def link(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        if str(dst).endswith(".md"):
            _foreign(theirs)
            raise KeyboardInterrupt

    monkeypatch.setattr(os, "link", link)
    with pytest.raises(KeyboardInterrupt):
        write_report(_report("e3"), tmp_path, now=NOW)
    assert theirs.read_bytes() == FOREIGN
    assert sorted(p.name for p in tmp_path.iterdir()) == [theirs.name]


# Note 3 --------------------------------------------------------------------------------------


@pytest.mark.skipif(sys.platform != "win32", reason="a held file blocks removal on Windows only")
def test_a_held_file_on_windows_refuses_removal_with_permission_error(tmp_path: Path) -> None:
    """Guard: the error `_remove_placed` retries is the one Windows gives for a held file."""
    path = tmp_path / "held.md"
    path.write_text("x", encoding="utf-8")
    with path.open("rb"), pytest.raises(OSError) as caught:
        path.unlink()
    assert type(caught.value) is PermissionError
