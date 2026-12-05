"""MKC-437 item 3 (coordinator ruling 4; PR #435 note 5): `mkc eval e5` refuses a database
that holds other runs, with E4's rule and wording.

Pinned (`mkc eval e5`, its block in `cli.py`):

- before any case runs, it counts the rows of `run` in the CLI's `_sessions()` database;
- with one or more runs and no `--allow-existing-runs`: exit 2, nothing run, no report, and
  the message "the database holds <n> run[s]: E5 creates runs and drafts and needs a database
  of its own (or pass --allow-existing-runs)" (E4's text with E5 in it);
- `--allow-existing-runs` runs it anyway; an empty `run` table needs no flag.

The cases are a spy here (`mkc.eval.e5.run_e5`); the count uses the real test database.
"""

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.cli import app
from mkc.db.models import Run

runner = CliRunner()


class _Spy:
    def __init__(self) -> None:
        self.calls: list[Any] = []

    def __call__(self, sessions: Any, *, only: Any = None) -> list[Any]:
        self.calls.append(only)
        return []


@pytest.fixture
def spy(monkeypatch: pytest.MonkeyPatch, sessions: sessionmaker[Session]) -> _Spy:
    import mkc.cli
    import mkc.eval.e5

    found = _Spy()
    monkeypatch.setattr(mkc.eval.e5, "run_e5", found)
    monkeypatch.setattr(mkc.cli, "_sessions", lambda: sessions)
    return found


def _add_runs(engine: Engine, n: int) -> None:
    with Session(engine) as session:
        session.add_all(Run(state="done", mode="full") for _ in range(n))
        session.commit()


def _runs(engine: Engine) -> int:
    with Session(engine) as session:
        return int(session.scalar(select(func.count()).select_from(Run)) or 0)


def _e5(out: Path, *extra: str) -> Any:
    return runner.invoke(app, ["eval", "e5", "--out", str(out), *extra])


def test_a_database_with_one_run_is_refused_before_anything_runs(
    engine: Engine, spy: _Spy, tmp_path: Path
) -> None:
    _add_runs(engine, 1)
    result = _e5(tmp_path / "reports")
    assert result.exit_code == 2, result.output
    assert (
        "the database holds 1 run: E5 creates runs and drafts and needs a database of its own "
        "(or pass --allow-existing-runs)"
    ) in " ".join(result.output.split())
    assert spy.calls == []
    assert not (tmp_path / "reports").exists()
    assert _runs(engine) == 1


def test_the_count_is_plural_for_more_runs(engine: Engine, spy: _Spy, tmp_path: Path) -> None:
    _add_runs(engine, 2)
    result = _e5(tmp_path)
    assert result.exit_code == 2, result.output
    assert "the database holds 2 runs: E5 creates runs" in " ".join(result.output.split())
    assert spy.calls == []


def test_allow_existing_runs_runs_it_anyway(engine: Engine, spy: _Spy, tmp_path: Path) -> None:
    _add_runs(engine, 1)
    result = _e5(tmp_path, "--allow-existing-runs")
    assert result.exit_code == 0, result.output
    assert spy.calls == [None]
    assert _runs(engine) == 1


def test_an_empty_database_needs_no_flag(engine: Engine, spy: _Spy, tmp_path: Path) -> None:
    """Guard: the E5 suite's own database (no runs) still runs as before."""
    assert _runs(engine) == 0
    result = _e5(tmp_path, "--case", "unknown_tool")
    assert result.exit_code == 0, result.output
    assert spy.calls == [["unknown_tool"]]
