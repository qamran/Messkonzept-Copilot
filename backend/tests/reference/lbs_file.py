"""MKC-523 helpers: a Codeliste file of its own in `tmp_path`, and a spy on the repo file.

The image installs `mkc` into the venv, so the repo default (`parents[3] / "data"`) points
where nothing is and only `MKC_LBS_FILE` finds the file. These helpers let a test name a
different file through the setting and see whether a reader used it:

- `write_lbs(tmp_path, codes)` writes the repo file's structures with those codes (all of
  them when `codes` is None) and a marked edition, so a reader's output shows which file
  it read.
- `repo_reads(monkeypatch)` records every open of the repo file through `pathlib.Path`; a
  reader that follows the setting never opens it.
"""

from collections.abc import Iterable
from pathlib import Path

import pytest
import yaml

REPO_FILE = (Path(__file__).resolve().parents[2] / "data" / "lbs_structures.yaml").resolve()
EDITION = "MKC-523 test edition"


def write_lbs(tmp_path: Path, codes: Iterable[str] | None = None, name: str = "lbs.yaml") -> Path:
    data = yaml.safe_load(REPO_FILE.read_text(encoding="utf-8"))
    if codes is not None:
        keep = set(codes)
        data["structures"] = [s for s in data["structures"] if s["code"] in keep]
        assert {s["code"] for s in data["structures"]} == keep, "codes not in the repo file"
    data["source"]["edition"] = EDITION
    path = tmp_path / name
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def repo_reads(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """The opens of the repo file from now on (the list fills as readers run)."""
    opened: list[Path] = []
    real = Path.open

    def spy(self: Path, *args, **kwargs):  # type: ignore[no-untyped-def]
        if Path(self).resolve() == REPO_FILE:
            opened.append(Path(self))
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", spy)
    return opened
