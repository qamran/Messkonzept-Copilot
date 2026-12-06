"""MKC-34 (E6), ruling A10: a replay miss and a setup error (development agent's tests).

A replay miss for one candidate marks that candidate not run (`status` `replay_miss`, its row
key in `not_run`, a note naming it) and the run goes on. A setup error (`ModelConfigError`)
ends the run: `run_e6` raises it. Both hold when the extraction arm swallows the error, as
the harness does (a stopped run, a failed item).
"""

import contextlib
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from mkc.models.replay import ReplayStore
from mkc.models.types import ModelAuthError, ModelConfigError, ModelError
from tests.eval.bench import module
from tests.eval.e6_fixtures import (
    BAD,
    GOOD,
    INFER_A,
    INFER_B,
    Fleet,
    base_config,
    candidates_yaml,
    fake_extract,
    gold,
    write_candidates,
)


def swallowing(payloads: dict[str, Any]) -> Callable[..., dict[str, Any]]:
    """An extraction arm that swallows every model error, as the harness loop does."""
    inner = fake_extract(payloads)

    def extract(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        try:
            return inner(client, keys)
        except Exception:
            return {}

    return extract


def run(
    tmp_path: Path, fleet: Fleet, text: str, *, mode: str = "live",
    store: ReplayStore | None = None, swallow: bool = False,
) -> dict[str, Any]:  # fmt: skip
    e6 = module("e6")
    payloads = gold()
    extract = swallowing(payloads) if swallow else fake_extract(payloads)
    return dict(
        e6.run_e6(
            payloads, e6.load_candidates(write_candidates(tmp_path / "c.yaml", text)),
            config=base_config(), make_client=fleet.make_client(mode, store),  # type: ignore[arg-type]
            extract=extract,
        )
    )  # fmt: skip


def rows(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["model"]: c for c in report["cases"]}


@pytest.mark.parametrize("swallow", [False, True])
def test_a_replay_miss_marks_the_candidate_not_run_and_the_run_goes_on(
    tmp_path: Path, swallow: bool
) -> None:
    """GOOD and INFER_A were recorded; BAD and INFER_B miss. BAD comes before INFER_A, so the
    run went on after the miss."""
    store = ReplayStore(tmp_path / "replay")
    recorded = candidates_yaml(roles={"extract_vision": [GOOD], "infer_lbs": [INFER_A]})
    run(tmp_path, Fleet(), recorded, mode="record", store=store)
    fleet = Fleet(live=False)
    report = run(tmp_path, fleet, candidates_yaml(), mode="replay", store=store, swallow=swallow)
    assert fleet.built == []
    found = rows(report)
    for model_id in (BAD, INFER_B):
        assert found[model_id]["status"] == "replay_miss", model_id
        assert found[model_id]["accuracy"] is None, model_id
    for model_id in (GOOD, INFER_A):
        assert found[model_id]["status"] == "ran", model_id
        assert found[model_id]["accuracy"] is not None, model_id
    assert set(report["not_run"]) == {found[BAD]["key"], found[INFER_B]["key"]}
    assert any("replay_miss" in n and found[BAD]["key"] in n for n in report["notes"])


class Refusing(Fleet):
    """BAD's provider refuses the key (401): a setup error."""

    def factory(self, provider: Any, model: str, timeout: float) -> Any:
        if f"{provider}:{model}" == BAD:
            self.built.append(BAD)
            raise ModelAuthError("401: key refused")
        return super().factory(provider, model, timeout)


@pytest.mark.parametrize("swallow", [False, True])
def test_a_setup_error_ends_the_run(tmp_path: Path, swallow: bool) -> None:
    fleet = Refusing()
    with pytest.raises(ModelConfigError, match="key refused"):
        run(tmp_path, fleet, candidates_yaml(), swallow=swallow)
    assert INFER_A not in fleet.built and INFER_B not in fleet.built  # nothing after it


def test_a_rows_status_is_ran_when_it_ran(tmp_path: Path) -> None:
    report = run(tmp_path, Fleet(), candidates_yaml())
    assert {row["status"] for row in report["cases"]} == {"ran"}
    assert report["not_run"] == []


def test_a_model_error_marks_the_candidate_failed_and_the_run_goes_on(tmp_path: Path) -> None:
    """A provider error that is not a setup error (here a plain `ModelError` from a reply
    without token usage) ends that candidate only."""

    class NoUsage(Fleet):
        def factory(self, provider: Any, model: str, timeout: float) -> Any:
            fake = super().factory(provider, model, timeout)
            if f"{provider}:{model}" == INFER_A:
                fake.error = ModelError("no usage")
            return fake

    fleet = NoUsage()
    report = run(tmp_path, fleet, candidates_yaml())
    found = rows(report)
    assert found[INFER_A]["status"] == "model_error"
    assert found[INFER_A]["accuracy"] is None
    assert found[INFER_B]["status"] == "ran"
    assert report["not_run"] == [found[INFER_A]["key"]]


def test_the_note_of_a_failed_candidate_names_the_error_class_only(tmp_path: Path) -> None:
    """A provider message can quote the input; the report keeps the class."""

    class Secret(Fleet):
        def factory(self, provider: Any, model: str, timeout: float) -> Any:
            fake = super().factory(provider, model, timeout)
            if f"{provider}:{model}" == INFER_B:
                fake.error = RuntimeError("echo of the prompt")
            return fake

    report = run(tmp_path, Secret(), candidates_yaml())
    assert "echo of the prompt" not in str(report)
    assert rows(report)[INFER_B]["status"] == "model_error"
    assert any("RuntimeError" in n for n in report["notes"])


def test_an_error_that_is_not_a_model_calls_is_raised_after_a_caught_model_error(
    tmp_path: Path,
) -> None:
    """The arm catches a model call's error, then fails on its own (a bug, here a
    `KeyError`): the run ends with that error; it is never taken for the model's."""
    payloads = gold()
    inner = fake_extract(payloads)

    def extract(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        with contextlib.suppress(ModelError):
            inner(client, keys)
        raise KeyError("the arm's own bug")

    class Failing(Fleet):
        def factory(self, provider: Any, model: str, timeout: float) -> Any:
            fake = super().factory(provider, model, timeout)
            fake.error = ModelError("a model error the arm catches")
            return fake

    e6 = module("e6")
    text = candidates_yaml(roles={"extract_vision": [GOOD]})
    with pytest.raises(KeyError, match="own bug"):
        e6.run_e6(
            payloads, e6.load_candidates(write_candidates(tmp_path / "c.yaml", text)),
            config=base_config(), make_client=Failing().make_client(), extract=extract,
        )  # fmt: skip


def test_a_swallowed_model_error_marks_the_candidate_model_error(tmp_path: Path) -> None:
    """Ruling A16: the arm catches each failed call per key, as the harness fails an item and
    goes on, and still yields an accuracy (every key a miss). A lower score from failed calls
    is no fair comparison: the row is `model_error`, without accuracy, in `not_run`, and the
    note gives the number of failed calls and the error class only."""
    payloads = gold()

    def per_key(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        drafts: dict[str, Any] = {}
        for k in keys:
            with contextlib.suppress(ModelError):
                drafts.update(fake_extract(payloads)(client, [k]))
        return drafts

    class Failing(Fleet):
        def factory(self, provider: Any, model: str, timeout: float) -> Any:
            fake = super().factory(provider, model, timeout)
            if f"{provider}:{model}" == BAD:
                fake.error = ModelError("echo of the prompt")
            return fake

    e6 = module("e6")
    text = candidates_yaml(roles={"extract_vision": [GOOD, BAD]})
    report = e6.run_e6(
        payloads, e6.load_candidates(write_candidates(tmp_path / "c.yaml", text)),
        config=base_config(), make_client=Failing().make_client(), extract=per_key,
    )  # fmt: skip
    found = rows(report)
    assert found[BAD]["status"] == "model_error"
    assert found[BAD]["accuracy"] is None
    assert found[GOOD]["status"] == "ran"
    assert report["not_run"] == [found[BAD]["key"]]
    (note,) = [n for n in report["notes"] if found[BAD]["key"] in n]
    assert "3 failed calls" in note and "ModelError" in note
    assert "echo of the prompt" not in str(report)
