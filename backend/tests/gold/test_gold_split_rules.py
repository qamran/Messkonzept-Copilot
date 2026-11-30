"""MKC-24 mutation pass (test agent): split rules the first tests left open (`mkc.gold.split`).

Each test kills a mutant that survived the first pass (labels from `handoff/lane-a2.md`).
"""

from pathlib import Path

import pytest

from mkc.gold.split import load_split, split_keys

BERLIN = [f"stromnetz-berlin:{n}" for n in range(1, 8)]  # 7 keys: dev holds 4


@pytest.mark.parametrize("key", ["stromnetz-berlin:", ":4.1"])
def test_a_key_needs_both_an_operator_and_a_number(key: str) -> None:
    """split-1, split-3: `op:` and `:4.1` are not concept keys."""
    with pytest.raises(ValueError, match="not a concept key"):
        split_keys([*BERLIN, key])


def test_pins_may_fill_dev_exactly() -> None:
    """split-7: ceil(n/2) pins are allowed; only more are refused."""
    split = split_keys(BERLIN, pinned_dev=BERLIN[:4])
    assert [split.assignments[k] for k in BERLIN] == ["dev"] * 4 + ["test"] * 3


def test_pinned_dev_is_sorted_and_without_repeats() -> None:
    """split-11: the pins come back sorted, whatever order they were given in."""
    pins = ["stromnetz-berlin:5", "stromnetz-berlin:2", "stromnetz-berlin:5"]
    assert split_keys(BERLIN, pinned_dev=pins).pinned_dev == (
        "stromnetz-berlin:2",
        "stromnetz-berlin:5",
    )


def test_repeated_keys_count_once_and_any_iterable_works() -> None:
    """split-18: a key listed twice is one key; a generator gives the same split."""
    once = split_keys(BERLIN)
    twice = split_keys([*BERLIN, *BERLIN[:3]])
    generated = split_keys(k for k in BERLIN)
    assert dict(twice.assignments) == dict(once.assignments)
    assert dict(generated.assignments) == dict(once.assignments)


def test_load_refuses_a_key_on_both_sides(tmp_path: Path) -> None:
    """split-15."""
    path = tmp_path / "split.yaml"
    path.write_text("pinned_dev: []\ndev:\n- a-op:1\ntest:\n- a-op:1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="a-op:1"):
        load_split(path)


def test_load_refuses_a_pin_that_is_not_in_dev(tmp_path: Path) -> None:
    """split-16."""
    path = tmp_path / "split.yaml"
    path.write_text("pinned_dev:\n- a-op:2\ndev:\n- a-op:1\ntest:\n- a-op:2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="a-op:2"):
        load_split(path)
