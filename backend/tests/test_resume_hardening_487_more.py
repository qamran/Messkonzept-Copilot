"""MKC-487 items 2 and 3, the development agent's tests (lane A, wave 13; decision 204).

- An owner with an explicit `lease_seconds` of 0 or below is refused like one without it
  (`ValueError`, nothing changed, no run made): no lease is born expired.
- `_process`'s refusal when nobody holds the lease names the run's state, and a run that is
  gone is named as missing, never "leased by None" or "is None".
"""

from typing import Any

import pytest
import typer
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.cli import _holder_refusal
from mkc.config import get_settings
from mkc.db.models import Run
from mkc.harness.mode import HarnessMode
from mkc.harness.start import ItemSpec, resume_run, start_run
from tests.harness.conftest import engine, make_run
from tests.test_cli_resume_lease import _lease, _row

__all__ = ["engine"]

OWNER = "cli-hardening-487"


@pytest.mark.parametrize("seconds", [0.0, -5.0])
def test_resume_run_refuses_an_owner_with_no_positive_lease(engine: Engine, seconds: float) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    before = _row(engine, run_id)
    with pytest.raises(ValueError, match="lease_seconds"), Session(engine) as session:
        resume_run(session, run_id, lease_owner=OWNER, lease_seconds=seconds)
    assert _row(engine, run_id) == before


@pytest.mark.parametrize("seconds", [0.0, -5.0])
def test_start_run_refuses_an_owner_with_no_positive_lease(engine: Engine, seconds: float) -> None:
    spec = ItemSpec(concept_key="MK-1", document_hash="sha256:doc", task={"n": 1})

    def make_documents(*_: Any) -> Any:  # pragma: no cover - specs given, never called
        raise AssertionError("no operator")

    with pytest.raises(ValueError, match="lease_seconds"):
        start_run(
            get_settings(), sessionmaker(bind=engine), mode=HarnessMode.FULL,
            make_documents=make_documents, specs=[spec], lease_owner=OWNER,
            lease_seconds=seconds,
        )  # fmt: skip
    with Session(engine) as session:
        assert session.scalars(select(Run)).first() is None


def test_resume_run_without_an_owner_ignores_the_length(engine: Engine) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    with Session(engine) as session, session.begin():
        assert resume_run(session, run_id, lease_seconds=0.0) == ("stopped", None)
    assert _row(engine, run_id)[2] is None


def _refusal(engine: Engine, run_id: int, capsys: pytest.CaptureFixture[str]) -> str:
    exit_ = _holder_refusal(sessionmaker(bind=engine), run_id)
    assert isinstance(exit_, typer.Exit) and exit_.exit_code == 1
    return capsys.readouterr().err


def test_the_refusal_names_the_holder(engine: Engine, capsys: pytest.CaptureFixture[str]) -> None:
    run_id, _ = make_run(engine, "queued")
    _lease(engine, run_id, "worker-9", "5 minutes")
    assert (
        _refusal(engine, run_id, capsys)
        == f"run {run_id} is leased by worker-9; not processed here\n"
    )


def test_the_refusal_without_a_holder_names_the_state(
    engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    run_id, _ = make_run(engine, "queued", run_state="stopped")
    assert _refusal(engine, run_id, capsys) == f"run {run_id} is stopped; not claimable here\n"


def test_the_refusal_for_a_missing_run_says_so(
    engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _refusal(engine, 4870, capsys) == "no run 4870\n"
