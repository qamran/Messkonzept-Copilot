"""MKC-34 (E6): gap tests from the test agent's short mutation pass on review round 1
(rulings A17-A20; lane file "Mutation pass, review round 1 (MKC-34)").

- `harness_extract` reads how the candidate's run ended: a run that is not `done` or
  `awaiting_approval`, or that left an item `queued` or `running`, raises `RunStopped` with
  the run's stop reason (or the run's state when it has none); a settled run gives the drafts
  (N10 to N12).
- A run that stopped after failed model calls (`model_unavailable`) is `run_stopped`, not
  `model_error` (N9).
- A replay miss is not charged a bound: no provider was asked (N6).
- `--max-eur` is required in `record` mode too, not only in `live` (N14).
"""

import contextlib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.cli import app
from mkc.db.models import Draft, Item, Run
from mkc.harness.start import ItemSpec
from mkc.models.replay import ReplayStore
from mkc.models.types import ModelError
from tests.eval.bench import module
from tests.eval.e6_fixtures import (
    BAD,
    GOOD,
    Fleet,
    base_config,
    candidates_yaml,
    fake_extract,
    gold,
    write_candidates,
)
from tests.eval.test_e6_cli import bench, nothing_written  # noqa: F401

OPERATOR = "stromnetz-berlin"


def spec(n: int) -> ItemSpec:
    return ItemSpec(concept_key=str(n), document_hash="sha256:doc", task={"operator_id": OPERATOR})


def extract_after(
    sessions: sessionmaker[Session], run_state: str, item_states: Sequence[str],
    stop_reason: str | None = None,
) -> Any:  # fmt: skip
    """`harness_extract` with a `process` that leaves one run in `run_state` with an item per
    entry of `item_states` (a draft for each)."""
    specs = [spec(n) for n in range(1, len(item_states) + 1)]

    def process(chosen: Sequence[ItemSpec], client: Any) -> int:
        with sessions.begin() as session:
            run = Run(state=run_state, stop_reason=stop_reason)
            session.add(run)
            session.flush()
            for s, state in zip(chosen, item_states, strict=True):
                item = Item(run_id=run.id, concept_key=s.concept_key,
                            document_hash=s.document_hash, task=s.task, state=state)  # fmt: skip
                session.add(item)
                session.flush()
                draft = Draft(item_id=item.id, document_hash=f"sha256:run-{run.id}",
                              concept_key=s.concept_key, body={"key": s.concept_key})  # fmt: skip
                session.add(draft)
            return run.id

    extract = module("e6").harness_extract(sessions, specs, process)
    return extract(None, [module("e6").item_key(s) for s in specs])


@pytest.mark.parametrize(
    ("run_state", "item_states"),
    [
        ("done", ["draft_saved", "queued"]),
        ("awaiting_approval", ["pending_approval", "running"]),
        ("done", ["running"]),
    ],
)
def test_a_settled_run_with_an_open_item_is_run_stopped(
    sessions: sessionmaker[Session], run_state: str, item_states: list[str]
) -> None:
    with pytest.raises(module("e6").RunStopped):
        extract_after(sessions, run_state, item_states)


def test_a_stopped_run_names_its_stop_reason(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(module("e6").RunStopped, match=r"^cost_limit$"):
        extract_after(sessions, "stopped", ["draft_saved", "failed"], stop_reason="cost_limit")


def test_a_settled_run_with_every_item_finished_gives_its_drafts(
    sessions: sessionmaker[Session],
) -> None:
    found = extract_after(sessions, "awaiting_approval", ["pending_approval", "failed"])
    assert list(found) == [f"{OPERATOR}:1"]


# --- status order and the charge -----------------------------------------------------------


def test_a_run_that_stopped_after_failed_calls_is_run_stopped(tmp_path: Path) -> None:
    """`model_unavailable` stops a run after its model calls failed: the row says the run
    stopped (ruling A17), not `model_error`."""
    e6 = module("e6")
    payloads = gold()

    class Failing(Fleet):
        def factory(self, provider: Any, model: str, timeout: float) -> Any:
            fake = super().factory(provider, model, timeout)
            fake.error = ModelError("503")
            return fake

    def unavailable(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        with contextlib.suppress(ModelError):
            fake_extract(payloads)(client, keys[:1])
        raise e6.RunStopped("model_unavailable")

    text = candidates_yaml(roles={"extract_vision": [GOOD]})
    report = e6.run_e6(
        payloads, e6.load_candidates(write_candidates(tmp_path / "c.yaml", text)),
        config=base_config(), make_client=Failing().make_client(), extract=unavailable,
    )  # fmt: skip
    (row,) = report["cases"]
    assert row["status"] == "run_stopped"
    assert any("model_unavailable" in n for n in report["notes"])


def test_a_replay_miss_is_not_charged(tmp_path: Path) -> None:
    """GOOD was recorded, BAD was not: BAD's miss asked no provider, so it costs nothing and
    the spend is GOOD's recorded cost."""
    e6 = module("e6")
    payloads = gold()
    store = ReplayStore(tmp_path / "replay")

    def run(text: str, fleet: Fleet, mode: str) -> Any:
        return e6.run_e6(
            payloads, e6.load_candidates(write_candidates(tmp_path / "c.yaml", text)),
            config=base_config(), make_client=fleet.make_client(mode, store),  # type: ignore[arg-type]
            extract=fake_extract(payloads),
        )  # fmt: skip

    recorded = run(candidates_yaml(roles={"extract_vision": [GOOD]}), Fleet(), "record")
    both = candidates_yaml(roles={"extract_vision": [GOOD, BAD]})
    report = run(both, Fleet(live=False), "replay")
    found = {c["model"]: c for c in report["cases"]}
    assert found[BAD]["status"] == "replay_miss"
    assert float(found[BAD]["cost_eur"]) == 0.0
    assert report["spend_eur"] == recorded["spend_eur"]


# --- ruling A20 -----------------------------------------------------------------------------


def test_record_mode_needs_max_eur(bench: dict[str, Any]) -> None:  # noqa: F811
    """`record` makes the same paid calls as `live`: without `--max-eur` it exits 2."""
    args = ["eval", "e6", "--candidates", str(bench["candidates"]), "--out", str(bench["out"])]
    result = CliRunner().invoke(app, args)  # the bench runs with MKC_MODEL_MODE=record
    assert result.exit_code == 2, result.output
    assert "--max-eur" in result.output
    nothing_written(bench, result)
