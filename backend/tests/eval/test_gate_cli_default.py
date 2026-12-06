"""MKC-35 (CI eval gate), the development agent's red tests for `mkc eval gate`'s defaults.

- Without `--event` (a local run) the command gates the branch's changes, with no PR body.
- The default `evaluate` is E1 over the subset file (ruling H10): `gate_e1.e1_evaluate` with
  the subset's keys and the command's `gate_gold` and `gate_extract` seams.
- `client_for(mode)` builds the client through `mkc.cli.make_client` in that model mode.
- A model client that can't be built (replay without recordings) fails the gate (exit 1).
- `gate_extract` (the lane database, a fake getter and a scripted model, no network): it starts
  a run for the operator, which fetches and segments its PDF through the run-level
  operations, processes it inline with the gate's client, releases its lease and returns the
  drafts by key.
"""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

import mkc.cli as cli
from mkc.config import Settings
from mkc.db.models import GoldItem, Run
from mkc.eval import gate, gate_e1
from mkc.models.client import ModelClient
from mkc.models.types import ModelConfigError
from tests.extraction.conftest import (
    ALEMBIC_INI,
    OPERATOR_ID,
    URL_OK,
    FakeGet,
    MemoryStore,
    berlin_pages,
    make_pdf,
    operators,
)
from tests.harness.test_baseline import saved
from tests.harness.test_loop import config
from tests.helpers.cli import strip_ansi
from tests.models.fakes import FakeChatModel

runner = CliRunner()
CHANGED = ["backend/src/mkc/extraction/validate.py"]


def invoke(*args: str) -> tuple[int, str]:
    result = runner.invoke(cli.app, ["eval", "gate", "--base", "origin/main", *args])
    return result.exit_code, strip_ansi(result.output)


@pytest.fixture
def runs(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    monkeypatch.setattr(gate, "changed_files", lambda *_, **__: list(CHANGED))

    def run_gate(changed: Any, **kwargs: Any) -> gate.GateResult:
        found.append({"changed": list(changed), **kwargs})
        return gate.GateResult(True, False, None, 0.0, ["eval gate: spy"])

    monkeypatch.setattr(gate, "run_gate", run_gate)
    return found


def test_without_an_event_file_the_changes_are_gated(runs: list[dict[str, Any]]) -> None:
    code, out = invoke()
    assert code == 0, out
    assert runs and runs[0]["changed"] == CHANGED
    assert runs[0]["pr_body"] is None


def test_the_default_evaluate_is_e1_on_the_subset(
    runs: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    built: list[dict[str, Any]] = []

    def e1_evaluate(keys: Any, **kwargs: Any) -> Any:
        built.append({"keys": list(keys), **kwargs})
        return "the e1 evaluate"

    monkeypatch.setattr(gate_e1, "e1_evaluate", e1_evaluate)
    code, out = invoke()
    assert code == 0, out
    assert built and built[0]["keys"] == gate_e1.load_subset()
    assert callable(built[0]["gold"]) and callable(built[0]["extract"])
    assert runs[0]["evaluate"] == "the e1 evaluate"


@pytest.mark.parametrize("mode", ["replay", "live"])
def test_client_for_builds_the_client_in_its_mode(
    runs: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    seen: list[Settings] = []
    monkeypatch.setattr(cli, "make_client", lambda settings, tracers: seen.append(settings) or 1)
    code, out = invoke()
    assert code == 0, out
    assert runs[0]["client_for"](mode) == 1
    assert [s.model_mode for s in seen] == [mode]


def test_a_client_that_cannot_be_built_fails_the_gate(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(gate, "changed_files", lambda *_, **__: list(CHANGED))

    def no_client(*_: Any) -> Any:
        raise ModelConfigError("mode 'replay' needs MKC_MODEL_REPLAY_DIR")

    monkeypatch.setattr(cli, "make_client", no_client)
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        json.dumps({"suite": "s", "recorded": "x", "metrics": {}, "tolerance": {}, "cases": []}),
        encoding="utf-8",
    )
    code, out = invoke("--baseline", str(baseline))
    assert code == 1, out
    assert "MKC_MODEL_REPLAY_DIR" in out


# --- gate_extract on the lane database ---------------------------------------------------


@pytest.fixture
def engine(database_env: URL) -> Iterator[Engine]:
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    eng = create_engine(database_env)
    with eng.begin() as conn:
        conn.execute(
            text(
                "truncate run_log, turn, item, run, source_document, operator, blob, gold_item "
                "restart identity cascade"
            )
        )
    try:
        yield eng
    finally:
        eng.dispose()


def test_gate_extract_runs_the_operator_inline(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mkc.extraction.operations import DocumentOps

    get = FakeGet([(URL_OK, make_pdf(berlin_pages(["1", "2a"])))])
    store = MemoryStore()
    monkeypatch.setattr(
        cli, "make_documents", lambda s, sessions: DocumentOps(sessions, store, get=get,
                                                               operators=operators()),
    )  # fmt: skip
    monkeypatch.setenv("MKC_WORKER_HEARTBEAT_FILE", "")
    fake = FakeChatModel(responses=[saved(1), saved(2)])
    client = ModelClient(config(), lambda provider, name, timeout: fake, mode="live")
    capped = gate.CappedClient(client, max_eur=1.0)
    found = cli.gate_extract(Settings())(capped, OPERATOR_ID)
    assert get.calls == [URL_OK]
    assert sorted(found) == [f"{OPERATOR_ID}:1", f"{OPERATOR_ID}:2a"]
    assert found[f"{OPERATOR_ID}:1"]["title"] == "draft 1"
    assert capped.spend_eur > 0
    with Session(engine) as session:
        run = session.scalars(select(Run)).one()
        assert run.lease_owner is None
    with sessionmaker(engine)() as session:
        assert gate_e1.run_drafts(session, run.id) == found


def test_gate_gold_reads_the_verified_gold_of_the_keys(engine: Engine) -> None:
    a, b, c = (f"{OPERATOR_ID}:{n}" for n in ("1", "2", "8"))  # test-split keys
    with Session(engine) as session, session.begin():
        for key, verified in ((a, "qa"), (b, None), (c, "qa")):
            session.add(
                GoldItem(
                    kind="concept",
                    key=key,
                    split="test",
                    blind=False,
                    payload={"title": key},
                    drafted_by="m",
                    verified_by=verified,
                )
            )
    assert cli.gate_gold()([a, b]) == {a: {"title": a}}  # b unverified, c not asked for


def _fake_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.extraction.operations import DocumentOps

    get = FakeGet([(URL_OK, make_pdf(berlin_pages(["1", "2a"])))])
    store = MemoryStore()
    monkeypatch.setattr(
        cli, "make_documents", lambda s, sessions: DocumentOps(sessions, store, get=get,
                                                               operators=operators()),
    )  # fmt: skip
    monkeypatch.setenv("MKC_WORKER_HEARTBEAT_FILE", "")


def _lease_free(engine: Engine) -> bool:
    with Session(engine) as session:
        return session.scalars(select(Run)).one().lease_owner is None


def test_the_harness_swallows_a_replay_miss_and_the_client_remembers_it(
    engine: Engine, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Decision 220 (3): the harness fails the items and returns; the flag decides."""
    from mkc.models.replay import ReplayStore

    _fake_documents(monkeypatch)

    def never(*_: Any) -> Any:
        raise AssertionError("no live model on replay")

    replay = ModelClient(config(), never, mode="replay", store=ReplayStore(tmp_path / "r"))
    capped = gate.CappedClient(replay, max_eur=1.0)
    found = cli.gate_extract(Settings())(capped, OPERATOR_ID)
    assert found == {}
    assert capped.missed is True and capped.capped is False
    assert _lease_free(engine)


def test_the_harness_swallows_a_reached_cap_and_the_client_remembers_it(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_documents(monkeypatch)
    fake = FakeChatModel(responses=[saved(1), saved(2)])
    client = ModelClient(config(), lambda provider, name, timeout: fake, mode="live")
    capped = gate.CappedClient(client, max_eur=1e-9)
    found = cli.gate_extract(Settings())(capped, OPERATOR_ID)
    assert capped.capped is True
    assert len(found) == 1  # the first item's call ran; the second was refused
    assert _lease_free(engine)


def test_an_error_inside_the_run_still_releases_its_lease(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mutation gap (MKC-35, ruling H7): the run's lease is released however it ends, also
    when building or running the executor raises (the normal end frees it on its own)."""
    _fake_documents(monkeypatch)

    def broken(*_: Any, **__: Any) -> Any:
        raise RuntimeError("the executor broke")

    monkeypatch.setattr(cli, "build_executor", broken)
    client = ModelClient(config(), lambda *_: FakeChatModel(responses=[]), mode="live")
    with pytest.raises(RuntimeError, match="the executor broke"):
        cli.gate_extract(Settings())(gate.CappedClient(client, max_eur=1.0), OPERATOR_ID)
    assert _lease_free(engine)
