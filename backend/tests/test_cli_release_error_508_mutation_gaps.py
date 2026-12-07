"""MKC-508 mutation pass, gap tests for `_released_on_error` (test agent, lane A, wave 15).

- M20 (no stderr line) and M21 (no note) each survived: the red tests accept either channel,
  but decision 260 says both. A failed release is on stderr and a note on the original error.
- M23 (`except RuntimeError` for `except Exception`) survived: a release that fails with any
  other error (a database driver's error is no `RuntimeError`) keeps the original too.
"""

import pytest

from tests.test_cli_release_error_508 import RELEASE_ERROR, _Sessions


def _fail_with(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    def release_lease(*args: object, **kwargs: object) -> None:
        raise error

    monkeypatch.setattr("mkc.cli._sessions", _Sessions)
    monkeypatch.setattr("mkc.cli.release_lease", release_lease)


def test_a_failed_release_is_on_stderr_and_a_note_on_the_original(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from mkc.cli import _released_on_error

    _fail_with(monkeypatch, RuntimeError(RELEASE_ERROR))
    original = ValueError("the command's own error")
    with pytest.raises(ValueError) as raised, _released_on_error(7, "cli:test"):
        raise original
    assert raised.value is original
    assert any(RELEASE_ERROR in note for note in getattr(original, "__notes__", [])), "no note"
    assert RELEASE_ERROR in capsys.readouterr().err, "not on stderr"


def test_a_release_failing_with_another_error_class_keeps_the_original(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mkc.cli import _released_on_error

    _fail_with(monkeypatch, ConnectionError(RELEASE_ERROR))
    original = ValueError("the command's own error")
    with pytest.raises(ValueError) as raised, _released_on_error(7, "cli:test"):
        raise original
    assert raised.value is original
