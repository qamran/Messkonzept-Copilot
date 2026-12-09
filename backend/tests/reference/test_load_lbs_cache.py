"""MKC-617: `load_lbs` parses an unchanged file once per process (the review queue re-read the
LBS YAML for each of 46 drafts, 0.75 s each). The cache is keyed by the path and the file's
content, so an edited file is read again and a broken file still raises every time."""

from pathlib import Path

import pytest
import yaml

from mkc.reference import lbs
from mkc.reference.lbs import DEFAULT_PATH, LbsDataError, load_lbs


@pytest.fixture
def parses(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    lbs.clear_lbs_cache()
    calls: list[int] = []
    real = yaml.safe_load

    def counting(*args, **kwargs):  # type: ignore[no-untyped-def]
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(lbs.yaml, "safe_load", counting)
    return calls


def test_an_unchanged_file_is_parsed_once(parses: list[int]) -> None:
    first = load_lbs(DEFAULT_PATH)
    again = load_lbs(DEFAULT_PATH)
    assert first == again and first is not again  # a copy: callers can't change the cache
    assert len(parses) == 1


def test_an_edited_file_is_read_again(parses: list[int], tmp_path: Path) -> None:
    path = tmp_path / "lbs.yaml"
    text = DEFAULT_PATH.read_text(encoding="utf-8")
    path.write_text(text, encoding="utf-8")
    before = load_lbs(path)
    data = yaml.safe_load(text)
    data["structures"] = data["structures"][:1]
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    after = load_lbs(path)
    assert len(after) == 1 < len(before)


def test_a_broken_file_raises_every_time(parses: list[int], tmp_path: Path) -> None:
    path = tmp_path / "lbs.yaml"
    path.write_text("structures: []\n", encoding="utf-8")
    for _ in range(2):
        with pytest.raises(LbsDataError):
            load_lbs(path)
