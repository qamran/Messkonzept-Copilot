"""MKC-439 item 6: one shared test helper strips ANSI codes from CLI output.

Typer forces a Rich terminal when GITHUB_ACTIONS (or FORCE_COLOR, PY_COLORS) is set, as in CI,
and Rich styles the "-" and "-items" of an option apart. PR #427 and PR #430 fixed that with
an inline `re.sub` in each test; this pins the shared helper `tests.helpers.cli.strip_ansi`
and that no test keeps its own copy.
"""

import importlib
import re
from collections.abc import Callable
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
HELPER = TESTS / "helpers" / "cli.py"
ESC = chr(27)
INLINE = re.compile(r"""re\.sub\(\s*r?["'][^"']*\\x1b""")


@pytest.fixture
def strip_ansi() -> Callable[[str], str]:
    return importlib.import_module("tests.helpers.cli").strip_ansi


def test_rich_split_option_reads_as_one_word(strip_ansi: Callable[[str], str]) -> None:
    styled = f"{ESC}[1;36m-{ESC}[0m{ESC}[1;36m-items{ESC}[0m"
    assert strip_ansi(styled) == "--items"


@pytest.mark.parametrize("code", ["[0m", "[1m", "[38;5;208m", "[2K", "[?25l"])
def test_every_escape_sequence_is_removed(strip_ansi: Callable[[str], str], code: str) -> None:
    assert strip_ansi(f"a{ESC}{code}b") == "ab"


def test_plain_text_is_unchanged(strip_ansi: Callable[[str], str]) -> None:
    text = "Usage: mkc eval e4 [OPTIONS]\n  --items FILE  [1m without ESC stays\n"
    assert strip_ansi(text) == text


def test_no_test_keeps_an_inline_ansi_substitution() -> None:
    inline = [
        path.relative_to(TESTS).as_posix()
        for path in TESTS.rglob("*.py")
        if path != HELPER and INLINE.search(path.read_text(encoding="utf-8"))
    ]
    assert inline == []


@pytest.mark.parametrize("name", ["eval/test_e4_cli.py", "eval/test_e7_cli.py"])
def test_the_cli_tests_use_the_helper(name: str) -> None:
    assert "strip_ansi" in (TESTS / name).read_text(encoding="utf-8")
