"""MKC-508 item 3: a failing release inside `_released_on_error` keeps the original error (red
tests, lane A, wave 15; PR #506 review comment 7455585109 note 3; ruling A-508-2 (3)).

Before, when the release itself failed (the database gone), its error replaced the one that
ended the command (the original only as `__context__`). Pinned: the very exception that left
the block is raised again, with its type, message and exit code; the release's error is not
lost: it is reachable from the original (`__cause__`, `__context__` or `__notes__`), logged
(WARNING or above) or written to stderr. The release can fail at `_sessions()` or inside
`release_lease`.
"""

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
import typer

RELEASE_ERROR = "database gone (the test's release error)"


class _Sessions:
    """A sessionmaker stand-in whose `begin()` gives a session object."""

    def begin(self) -> Any:
        @contextmanager
        def session() -> Iterator[object]:
            yield object()

        return session()


def _fail_at_sessions(monkeypatch: pytest.MonkeyPatch) -> None:
    def sessions() -> Any:
        raise RuntimeError(RELEASE_ERROR)

    monkeypatch.setattr("mkc.cli._sessions", sessions)


def _fail_at_release_lease(monkeypatch: pytest.MonkeyPatch) -> None:
    def release_lease(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError(RELEASE_ERROR)

    monkeypatch.setattr("mkc.cli._sessions", _Sessions)
    monkeypatch.setattr("mkc.cli.release_lease", release_lease)


FAILURES: dict[str, Callable[[pytest.MonkeyPatch], None]] = {
    "sessions": _fail_at_sessions,
    "release_lease": _fail_at_release_lease,
}


def _chain(error: BaseException) -> str:
    """Every message reachable from `error`: its causes, contexts and notes."""
    seen, parts, todo = set[int](), [], [error]
    while todo:
        e = todo.pop()
        if id(e) in seen:
            continue
        seen.add(id(e))
        parts += [str(e), *getattr(e, "__notes__", [])]
        todo += [x for x in (e.__cause__, e.__context__) if x is not None]
    return "\n".join(parts)


def _release_error_kept(
    error: BaseException, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> bool:
    _, err = capsys.readouterr()
    return RELEASE_ERROR in _chain(error) or RELEASE_ERROR in caplog.text or RELEASE_ERROR in err


@pytest.mark.parametrize("where", list(FAILURES))
@pytest.mark.parametrize(
    "original",
    [ValueError("the command's own error"), KeyboardInterrupt()],
    ids=["ValueError", "KeyboardInterrupt"],
)
def test_a_failing_release_keeps_the_original_error(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    where: str,
    original: BaseException,
) -> None:
    from mkc.cli import _released_on_error

    FAILURES[where](monkeypatch)
    caplog.set_level(logging.WARNING)
    with pytest.raises(BaseException) as raised, _released_on_error(7, "cli:test"):
        raise original
    assert raised.value is original, f"replaced by {raised.value!r}"
    assert _release_error_kept(raised.value, caplog, capsys), "the release's error is lost"


@pytest.mark.parametrize("where", list(FAILURES))
def test_a_failing_release_keeps_the_exit_code(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    where: str,
) -> None:
    """`typer.Exit(3)` (a run stopped by a limit) still exits 3."""
    from mkc.cli import _released_on_error

    FAILURES[where](monkeypatch)
    caplog.set_level(logging.WARNING)
    with pytest.raises(BaseException) as raised, _released_on_error(7, "cli:test"):
        raise typer.Exit(3)
    assert isinstance(raised.value, typer.Exit), f"replaced by {raised.value!r}"
    assert raised.value.exit_code == 3
    assert _release_error_kept(raised.value, caplog, capsys), "the release's error is lost"


def test_guard_no_owner_releases_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.cli import _released_on_error

    _fail_at_sessions(monkeypatch)
    with pytest.raises(ValueError, match="own"), _released_on_error(7, None):
        raise ValueError("own")


def test_guard_a_clean_block_releases_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.cli import _released_on_error

    _fail_at_sessions(monkeypatch)
    with _released_on_error(7, "cli:test"):
        pass
