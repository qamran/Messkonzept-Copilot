"""MKC-487 item 5, the development agent's tests (lane A, wave 13; decision 205).

- A link that fails with an error other than a taken name (a file system without hard links,
  a refused folder) raises it and leaves no file: neither the ones placed before it nor the
  temporaries.
- The temporaries never carry a report name or end in `.json`.
"""

import errno
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from mkc.eval import report as report_module
from mkc.eval.report import write_files
from tests.eval.test_report_exclusive import NOW

FILES = [(".json", "{}\n", None), (".md", "# r\n", None), ("-chart.csv", "a\n", "")]


def _link_failing_on(call: int, monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    real: Callable[..., Any] = os.link
    seen: list[tuple[str, str]] = []

    def link(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        seen.append((Path(src).name, Path(dst).name))
        if len(seen) == call:
            raise OSError(errno.EPERM, "no hard links here")
        real(src, dst, *args, **kwargs)

    monkeypatch.setattr(report_module.os, "link", link)
    return seen


@pytest.mark.parametrize("call", [1, 2, 3])
def test_a_link_error_raises_and_leaves_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, call: int
) -> None:
    seen = _link_failing_on(call, monkeypatch)
    with pytest.raises(OSError, match="no hard links"):
        write_files(tmp_path, "e4", FILES, now=NOW)
    assert len(seen) == call
    assert list(tmp_path.iterdir()) == []


def test_the_json_is_linked_last_from_temporaries_without_report_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = _link_failing_on(0, monkeypatch)  # never fails
    paths = write_files(tmp_path, "e4", FILES, now=NOW)
    assert [dst for _, dst in seen] == [paths[1].name, paths[2].name, paths[0].name]
    for src, _ in seen:
        assert src.startswith(".") and not src.endswith(".json"), src
        assert src not in {p.name for p in paths}
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(p.name for p in paths)
