"""MKC-439 (decision 164): how `check_helm` reads the production `MKC_CORS_ORIGIN_REGEX`.

The red tests in `test_production_cors_regex.py` pin the rule on the repository and on one
set pattern; these cases pin the value reader: quotes, a trailing comment and an unset key.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import check_helm  # noqa: E402


def _values(line: str) -> str:
    env = f"env:\n  MKC_CORS_ORIGINS: https://a.example\n{line}\n"
    return f"existingSecret: mkc-secrets\n{env}backup:\n  enabled: true\n"


@pytest.mark.parametrize(
    "line",
    [
        '  MKC_CORS_ORIGIN_REGEX: ""',
        "  MKC_CORS_ORIGIN_REGEX: ''",
        "  MKC_CORS_ORIGIN_REGEX:",
        '  MKC_CORS_ORIGIN_REGEX: ""  # decision 164',
        "  # no MKC_CORS_ORIGIN_REGEX",
    ],
)
def test_an_empty_or_unset_pattern_is_read_as_empty(line: str) -> None:
    assert check_helm._env_value(_values(line), "MKC_CORS_ORIGIN_REGEX") == ""


@pytest.mark.parametrize(
    ("line", "want"),
    [
        ("  MKC_CORS_ORIGIN_REGEX: '^https://x$'", "^https://x$"),
        ('  MKC_CORS_ORIGIN_REGEX: "^https://x$"  # previews', "^https://x$"),
        ("  MKC_CORS_ORIGIN_REGEX: ^https://x$", "^https://x$"),
    ],
)
def test_a_set_pattern_is_read(line: str, want: str) -> None:
    assert check_helm._env_value(_values(line), "MKC_CORS_ORIGIN_REGEX") == want


def test_the_same_key_outside_env_does_not_count() -> None:
    text = 'other:\n  MKC_CORS_ORIGIN_REGEX: "^https://x$"\nenv:\n  MKC_CORS_ORIGINS: https://a.example\n'
    assert check_helm._env_value(text, "MKC_CORS_ORIGIN_REGEX") == ""
