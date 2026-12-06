"""MKC-487 mutation pass, gap tests (test agent, lane A, wave 13; decision 204).

- Mutant C2 (`_released_on_error` catching `Exception`, not `BaseException`) survived: a
  Ctrl-C (`KeyboardInterrupt`) right after the inline lease's commit, before `_process`'s own
  `try`, then left the CLI's lease held until it expired. Pinned: it is released.
"""

from pathlib import Path

import pytest
import typer
from sqlalchemy import Engine

from tests.harness.conftest import engine
from tests.models.fakes import FakeChatModel
from tests.test_cli import items, mkc, model, run_row
from tests.test_cli_resume_lease import _created, _set
from tests.test_resume_hardening_487 import _echo_fault, _OneShot

__all__ = ["engine", "items", "model"]


class _Interrupt(_OneShot):
    def __call__(self, *args: object, **kwargs: object) -> object:
        self.calls += 1
        if not self.fired and self.when(self.calls, args):
            self.fired += 1
            raise KeyboardInterrupt
        return self.real(*args, **kwargs)


@pytest.mark.parametrize("command", ["resume", "start"])
def test_a_ctrl_c_after_the_commit_releases_the_cli_lease(
    engine: Engine, items: Path, model: FakeChatModel, monkeypatch: pytest.MonkeyPatch,
    command: str,
) -> None:  # fmt: skip
    args: tuple[str, ...]
    if command == "resume":
        run_id = _created(items)
        _set(engine, run_id, state="stopped", stop_reason="wall_time")
        args, word = ("run", "resume", str(run_id), "--inline"), "resuming"
    else:
        run_id = 1
        args, word = ("run", "start", "--items", str(items), "--inline"), "created"
    fault = _Interrupt(typer.echo, _echo_fault(word))
    monkeypatch.setattr(typer, "echo", fault)
    result = mkc(*args)
    assert fault.fired == 1, result.output
    assert result.exit_code != 0, result.output
    assert run_row(engine, run_id).lease_owner is None, "the CLI's lease is still held"
    assert model.seen == []
