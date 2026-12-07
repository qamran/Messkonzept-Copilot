"""MKC-508 mutation pass, gap tests for the report writer (test agent, lane A, wave 15).

- M5 (the WARNING one try early, `tries == REMOVE_TRIES - 1`) survived: a file held for two
  tries and freed for the third is removed, and no WARNING names it (decision 258: a file is
  left and named only after the last try).
- M16 (`temp.match` for `temp.fullmatch`) survived: a stale name that only starts like the
  suite's temporary (`.e3.json.<32 hex>.tmp.keep`) is not the writer's and stays (decision
  259, whole-name match).
"""

import errno
import logging
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from mkc.eval.report import write_report
from tests.eval.test_report_exclusive import NOW, STEM, _foreign, _report, _stale_check
from tests.eval.test_report_followups_508 import HEX, _left


def test_a_file_held_for_two_tries_is_removed_on_the_third_and_not_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    held = f"{STEM}-e3.md"
    _foreign(tmp_path / f"{STEM}-e3.json")
    refused: list[str] = []

    def guard(real: Callable[..., Any]) -> Callable[..., Any]:
        def wrapped(path: Any, *args: Any, **kwargs: Any) -> Any:
            p = Path(os.fspath(path))
            if p.parent == tmp_path and p.name == held and len(refused) < 2:
                refused.append(p.name)
                raise PermissionError(errno.EACCES, "used by another process", str(p))
            return real(path, *args, **kwargs)

        return wrapped

    caplog.set_level(logging.WARNING)
    with _stale_check(monkeypatch, tmp_path), monkeypatch.context() as patch:
        patch.setattr(os, "unlink", guard(os.unlink))
        patch.setattr(os, "remove", guard(os.remove))
        patch.setattr(time, "sleep", lambda *_: None)
        write_report(_report("e3"), tmp_path, now=NOW)
    assert len(refused) == 2, "the seam: two tries refused"
    assert not (tmp_path / held).exists(), "the third try did not remove it"
    assert held not in caplog.text, "a file removed on the last try was reported as left"


def test_a_name_that_only_starts_like_a_temporary_stays(tmp_path: Path) -> None:
    kept = _left(tmp_path, f".e3.json.{HEX}.tmp.keep", age=3 * 24 * 60 * 60)
    write_report(_report("e3"), tmp_path, now=NOW)
    assert kept.exists(), "removed a file that is not the writer's temporary"
