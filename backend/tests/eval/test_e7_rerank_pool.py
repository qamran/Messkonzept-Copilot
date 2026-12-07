"""MKC-59 (coordinator rulings D7, D10 and D12): E7's reranked arm, its pool, its counted
fallbacks and its prompt check. The development agent's red tests, next to the test agent's
`test_e7_rerank.py` (same corpus and questions, `e7_fixtures`).

- D7: the reranked arm reranks each question's hybrid pool (`run_e7(rerank_pool=...)`, or
  `MKC_RAG_RERANK_POOL`, default 20; at least `max(K_VALUES)`) and cuts it to
  `max(K_VALUES)`. The pool here: d1 [2, 4, 1, 3, 5, 6], d2 [1, 2, 3, 4, 5, 6]. A reranker
  that puts chunk 6 (not gold, outside the hybrid top 5) first gives d1 precision@1 0 with the
  whole pool and 1 with a pool of 5, where chunk 6 is not a candidate.
- D10, amended by D13: a `TransientModelError` of the reranker, or a reply that does not fit
  the schema (any other plain `ModelError`), keeps that question's hybrid order and is counted
  by reason (`rerank_fallbacks`: `transient`, `bad_reply`, and since MKC-521 `unclassified`;
  and a note); only a setup error
  (`ModelConfigError`) or a replay miss stops the run, and `mkc eval e7 --rerank` exits 1
  with no report.
- D12: `mkc eval e7 --rerank` without the `rerank.v1` prompt exits 1 before any spend (no
  query embedded, no model call) and writes nothing.
"""

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

import pytest
from langchain_core.messages import BaseMessage
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from mkc.cli import app
from mkc.models.client import CallTrace, ModelClient
from mkc.models.types import ModelConfigError, ModelError, ReplayMiss, TransientModelError
from tests.eval import e7_fixtures as fx
from tests.eval.e7_fixtures import DEV_QUESTIONS, MapEmbedder, judge_model
from tests.models.test_client import Built, config

runner = CliRunner()

dim = fx.dim
e7_engine = fx.e7_engine
e7_session = fx.e7_session
questions_file = fx.questions_file

D1, D2 = DEV_QUESTIONS["d1"], DEV_QUESTIONS["d2"]
POOL = "MKC_RAG_RERANK_POOL"


class SixFirst:
    """Puts chunk 6 first for d1, keeps every other order; records the ids it was given."""

    def __init__(self) -> None:
        self.seen: dict[str, list[int]] = {}

    def __call__(self, question: str, chunks: list[Any]) -> list[Any]:
        self.seen[question] = [c.chunk_id for c in chunks]
        if question != D1:
            return list(chunks)
        return sorted(chunks, key=lambda c: c.chunk_id != 6)


class Failing:
    """Raises `error` for d1; keeps every other order."""

    def __init__(self, error: ModelError) -> None:
        self.error = error

    def __call__(self, question: str, chunks: list[Any]) -> list[Any]:
        if question == D1:
            raise self.error
        return list(chunks)


def _run(session: Session, path: Path, dim: int, reranker: Any, **kwargs: Any) -> Any:
    from mkc.eval import e7
    from mkc.eval.e7_set import load_questions

    return e7.run_e7(
        session, load_questions(path), split="dev", embedder=MapEmbedder(dim),
        reranker=reranker, **kwargs,
    )  # fmt: skip


@pytest.fixture(autouse=True)
def _default_pool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(POOL, raising=False)


# --- D7: the pool -----------------------------------------------------------------------------


def test_the_reranker_gets_the_whole_pool_by_default(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    from mkc.eval import e7

    reranker = SixFirst()
    report = e7.e7_report(_run(e7_session, questions_file, dim, reranker))
    assert reranker.seen[D1] == [2, 4, 1, 3, 5, 6]
    assert reranker.seen[D2] == [1, 2, 3, 4, 5, 6]
    assert report["metrics"]["reranked.precision@1"] == pytest.approx(0.5), "d1 0, d2 1"
    assert report["metrics"]["hybrid.precision@1"] == pytest.approx(1.0)


@pytest.mark.parametrize("how", ["argument", "setting"])
def test_a_pool_of_five_leaves_chunk_six_out(
    e7_session: Session, questions_file: Path, dim: int, monkeypatch: pytest.MonkeyPatch,
    how: str,
) -> None:  # fmt: skip
    from mkc.eval import e7

    reranker = SixFirst()
    kwargs: dict[str, Any] = {}
    if how == "argument":
        kwargs["rerank_pool"] = 5
    else:
        monkeypatch.setenv(POOL, "5")
    report = e7.e7_report(_run(e7_session, questions_file, dim, reranker, **kwargs))
    assert reranker.seen[D1] == [2, 4, 1, 3, 5]
    assert report["metrics"]["reranked.precision@1"] == pytest.approx(1.0)


def test_a_question_without_gold_is_not_reranked(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    """d3 has no gold passage, so its reranked metrics are not scored: no call, no spend."""
    reranker = SixFirst()
    _run(e7_session, questions_file, dim, reranker)
    assert set(reranker.seen) == {D1, D2}


def test_a_pool_below_the_largest_k_fetches_that_k(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    reranker = SixFirst()
    _run(e7_session, questions_file, dim, reranker, rerank_pool=1)
    assert reranker.seen[D2] == [1, 2, 3, 4, 5]


def test_the_reranked_arm_is_cut_to_the_largest_k(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    """A reranker that returns the pool reversed: the cut keeps five, so d2's gold chunk 1
    (last of six) is outside it: recall@5 drops to 0 for d2."""
    from mkc.eval import e7

    def reverse(_question: str, chunks: list[Any]) -> list[Any]:
        return list(reversed(chunks))

    metrics = e7.e7_report(_run(e7_session, questions_file, dim, reverse))["metrics"]
    # d1 reversed [6, 5, 3, 1, 4]: gold §29 (3) and §3 msbg (4) both in: recall@5 1; d2 0.
    assert metrics["reranked.recall@5"] == pytest.approx(0.5)


# --- D10 and D13: counted fallbacks ---------------------------------------------------------


@pytest.mark.parametrize(
    ("error", "reason"),
    [(TransientModelError("down"), "transient"), (ModelError("bad"), "bad_reply")],
    ids=["transient", "bad-reply"],
)
def test_a_transient_error_or_a_bad_reply_falls_back_and_is_counted(
    e7_session: Session, questions_file: Path, dim: int, error: ModelError, reason: str
) -> None:
    from mkc.eval import e7

    result = _run(e7_session, questions_file, dim, Failing(error))
    report = e7.e7_report(result)
    expected = {"transient": 0, "bad_reply": 0, "unclassified": 0} | {reason: 1}
    assert report["rerank_fallbacks"] == expected
    for k in e7.K_VALUES:
        for name in ("precision", "recall"):
            key = f"{name}@{k}"
            assert report["metrics"][f"reranked.{key}"] == report["metrics"][f"hybrid.{key}"]
            assert report["metrics"][f"rerank_delta.{key}"] == 0
    counted = ", ".join(f"{r} {expected[r]}" for r in ("transient", "bad_reply", "unclassified"))
    assert any(f"kept the hybrid order: {counted}." in n for n in report["notes"])


def test_no_fallback_is_counted_as_zero(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    from mkc.eval import e7

    report = e7.e7_report(_run(e7_session, questions_file, dim, SixFirst()))
    assert report["rerank_fallbacks"] == {"transient": 0, "bad_reply": 0, "unclassified": 0}


def test_without_a_reranker_there_is_no_fallback_count(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    from mkc.eval import e7

    report = e7.e7_report(_run(e7_session, questions_file, dim, None))
    assert "rerank_fallbacks" not in report


@pytest.mark.parametrize(
    "error", [ReplayMiss("no reply"), ModelConfigError("no key")], ids=["replay-miss", "setup"]
)
def test_a_replay_miss_or_a_setup_error_stops_the_run(
    e7_session: Session, questions_file: Path, dim: int, error: ModelError
) -> None:
    with pytest.raises(type(error)):
        _run(e7_session, questions_file, dim, Failing(error))


# --- the command: D10 and D12 ---------------------------------------------------------------


def _ids_in(messages: list[BaseMessage]) -> list[int]:
    joined = "\n".join(str(m.content) for m in messages)
    blocks = re.findall(r"<retrieved_passage>(.*?)</retrieved_passage>", joined, re.S)
    return [json.loads(block)["chunk_id"] for block in blocks]


class BadReply(Exception):
    """Marks a rerank reply that does not fit `Reranking` (the client raises `ModelError`)."""


class Command:
    """`mkc eval e7 --rerank` over a fake embedder and a fake model whose rerank calls raise
    `error` for d1 (or keep the order)."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, dim: int, error: Exception | None):
        self.embedder = MapEmbedder(dim)
        self.traces: list[CallTrace] = []
        self.error = error
        self.model = judge_model(self.respond)
        monkeypatch.setattr("mkc.eval.e7.make_embedder", lambda settings: self.embedder)
        monkeypatch.setattr("mkc.cli.make_client", self.make_client)

    def respond(self, fields: set[str], messages: list[BaseMessage]) -> dict[str, Any]:
        assert fields == {"chunk_ids"}
        if self.error is not None and "Wer ist grundzust" in str(messages[-1].content):
            if isinstance(self.error, BadReply):
                return {"chunk_ids": "erst 2, dann 4"}  # does not fit the schema
            raise self.error
        return {"chunk_ids": _ids_in(messages)}

    def make_client(self, _settings: Any, tracers: Sequence[Any]) -> ModelClient:
        return ModelClient(
            config(), Built(cast(Any, self.model)), mode="live",
            tracers=[*tracers, self.traces.append],
        )  # fmt: skip

    def run(self, questions_file: Path, out: Path) -> Any:
        args = ["eval", "e7", "--rerank", "--set", str(questions_file), "--out", str(out)]
        return runner.invoke(app, args)


@pytest.mark.parametrize(
    ("error", "reason"),
    [(TransientModelError("down"), "transient"), (BadReply(), "bad_reply")],
    ids=["transient", "bad-reply"],
)
def test_the_command_counts_a_fallback_by_reason(
    e7_engine: Any, questions_file: Path, monkeypatch: pytest.MonkeyPatch, dim: int,
    tmp_path: Path, error: Exception, reason: str,
) -> None:  # fmt: skip
    command = Command(monkeypatch, dim, error)
    out = tmp_path / "reports"
    result = command.run(questions_file, out)
    assert result.exit_code == 0, result.output
    (json_path,) = out.glob("*-e7.json")
    report = json.loads(json_path.read_text(encoding="utf-8"))
    zero = {"transient": 0, "bad_reply": 0, "unclassified": 0}
    assert report["rerank_fallbacks"] == zero | {reason: 1}
    assert "rerank.v1" in report["prompt_versions"]


@pytest.mark.parametrize(
    "error", [ReplayMiss("no reply"), ModelConfigError("no key")], ids=["replay-miss", "setup"]
)
def test_the_command_stops_on_a_replay_miss_or_a_setup_error(
    e7_engine: Any, questions_file: Path, monkeypatch: pytest.MonkeyPatch, dim: int,
    tmp_path: Path, error: ModelError,
) -> None:  # fmt: skip
    command = Command(monkeypatch, dim, error)
    out = tmp_path / "reports"
    result = command.run(questions_file, out)
    assert result.exit_code == 1, result.output
    assert "e7 not run, nothing written" in result.output
    assert not out.exists() or not list(out.iterdir()), "no report"


def test_the_command_checks_the_rerank_prompt_before_any_spend(
    e7_engine: Any, questions_file: Path, monkeypatch: pytest.MonkeyPatch, dim: int,
    tmp_path: Path,
) -> None:  # fmt: skip
    monkeypatch.setenv("MKC_PROMPTS_DIR", str(tmp_path / "no-prompts"))
    command = Command(monkeypatch, dim, None)
    out = tmp_path / "reports"
    result = command.run(questions_file, out)
    assert result.exit_code == 1, result.output
    assert "rerank.v1" in result.output
    assert command.embedder.queries == [], "a query was embedded before the prompt was read"
    assert command.traces == [] and command.model.seen == []
    assert not out.exists() or not list(out.iterdir()), "no report"
