"""MKC-59 (ruling D3): E7's reranked arm on the seeded corpus, with fakes (no live call).

The corpus and the questions are `e7_fixtures` (chunk ids 1 to 6 in `CORPUS` order). The
hybrid top 5 is d1 [2, 4, 1, 3, 5] and d2 [1, 2, 3, 4, 5]. The fake reranker orders by a
fixed preference per question: d1 [4, 3, 2, 1, 5, 6] (the three gold chunks first: better at
3), d2 [2, 1, 3, 4, 5, 6] (its gold chunk second: worse at 1); any other question keeps the
hybrid order. By hand (gold as in `e7_fixtures`; d3 has none and is not scored):

| metric      | hybrid | reranked | delta |
| ----------- | ------ | -------- | ----- |
| precision@1 | 1.0    | 0.5      | -0.5  |
| recall@1    | 0.75   | 0.25     | -0.5  |
| precision@3 | 0.5    | 2/3      | +1/6  |
| recall@3    | 1.0    | 1.0      | 0.0   |
| precision@5 | 0.4    | 0.4      | 0.0   |
| recall@5    | 1.0    | 1.0      | 0.0   |

Pinned interface:

- `run_e7(..., reranker=None)`: `reranker(question, chunks) -> chunks` gets each question's
  hybrid pool (the hybrid search's top `MKC_RAG_RERANK_POOL`, default 20, at least
  `max(K_VALUES)`, best first; coordinator ruling D7, 06.12.2026) and returns them in a new
  order, which is cut to `max(K_VALUES)`; at most one call per question, one for every scored
  question. The hybrid, vector and keyword arms are unchanged by it. Here the pool is the
  whole corpus (six chunks); chunk 6 is last in both preferences, so the table holds.
- `e7_report`: with a reranker, `metrics` gains `reranked.precision@<k>`,
  `reranked.recall@<k>` and `rerank_delta.precision@<k>`, `rerank_delta.recall@<k>`
  (reranked minus hybrid), and a note on the reranked arm that names MKC-365 (the live delta
  and the switch's default). Without one, the report is as before: no such key, no such note.
- `mkc eval e7 --rerank`: the reranked arm through the model client (`mkc.cli.make_client`,
  role `rerank`); the report's `models` and `spend_eur` count its calls. Without `--rerank`
  (and `--judge`) no client is built (`test_e7_cli.py`).
"""

import json
import re
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

import pytest
from langchain_core.messages import BaseMessage
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from mkc.cli import app
from mkc.models.client import CallTrace, ModelClient
from tests.eval import e7_fixtures as fx
from tests.eval.e7_fixtures import DEV_QUESTIONS, MapEmbedder, judge_model
from tests.helpers.cli import strip_ansi
from tests.models.test_client import Built, config

runner = CliRunner()

dim = fx.dim
e7_engine = fx.e7_engine
e7_session = fx.e7_session
questions_file = fx.questions_file

PREFERENCE = {
    DEV_QUESTIONS["d1"]: [4, 3, 2, 1, 5, 6],
    DEV_QUESTIONS["d2"]: [2, 1, 3, 4, 5, 6],
}
HYBRID = {DEV_QUESTIONS["d1"]: [2, 4, 1, 3, 5], DEV_QUESTIONS["d2"]: [1, 2, 3, 4, 5]}
HYBRID_MEANS = {"precision@1": 1.0, "recall@1": 0.75, "precision@3": 0.5, "recall@3": 1.0,
                "precision@5": 0.4, "recall@5": 1.0}  # fmt: skip
RERANKED_MEANS = {"precision@1": 0.5, "recall@1": 0.25, "precision@3": 2 / 3, "recall@3": 1.0,
                  "precision@5": 0.4, "recall@5": 1.0}  # fmt: skip
DELTA = {name: RERANKED_MEANS[name] - HYBRID_MEANS[name] for name in HYBRID_MEANS}


def _ordered(question: str, ids: Sequence[int]) -> list[int]:
    preference = PREFERENCE.get(question)
    if preference is None:
        return list(ids)
    return sorted(ids, key=preference.index)


class FakeReranker:
    """The reranker as a plain callable: records (question, ids given)."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, list[int]]] = []

    def __call__(self, question: str, chunks: list[Any]) -> list[Any]:
        ids = [c.chunk_id for c in chunks]
        self.calls.append((question, ids))
        by_id = {c.chunk_id: c for c in chunks}
        return [by_id[i] for i in _ordered(question, ids)]


def _questions(path: Path) -> Any:
    from mkc.eval.e7_set import load_questions

    return load_questions(path)


def _pool(session: Session, question: str, dim: int) -> list[int]:
    """The hybrid pool at the default `MKC_RAG_RERANK_POOL` (20): here every chunk."""
    from mkc.rag.retriever import retrieve

    found = retrieve(question, 20, session=session, embedder=MapEmbedder(dim))
    return [c.chunk_id for c in found]


def _run(session: Session, path: Path, dim: int, reranker: Any = None) -> Any:
    from mkc.eval import e7

    kwargs = {} if reranker is None else {"reranker": reranker}
    return e7.run_e7(session, _questions(path), split="dev", embedder=MapEmbedder(dim), **kwargs)


# --- the runner -----------------------------------------------------------------------------


def test_the_hybrid_top_five_is_as_documented(e7_session: Session, dim: int) -> None:
    """A green guard: the table above rests on these orders."""
    from mkc.rag.retriever import retrieve

    for question, ids in HYBRID.items():
        found = retrieve(question, 5, session=e7_session, embedder=MapEmbedder(dim))
        assert [c.chunk_id for c in found] == ids, question


def test_the_reranked_arm_and_its_delta(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    from mkc.eval import e7

    metrics = e7.e7_report(_run(e7_session, questions_file, dim, FakeReranker()))["metrics"]
    for name, value in HYBRID_MEANS.items():
        assert metrics[f"hybrid.{name}"] == pytest.approx(value), f"hybrid.{name}"
        assert metrics[f"reranked.{name}"] == pytest.approx(RERANKED_MEANS[name]), name
        assert metrics[f"rerank_delta.{name}"] == pytest.approx(DELTA[name]), name
    assert metrics["rerank_delta.precision@3"] > 0 > metrics["rerank_delta.precision@1"]


def test_the_reranker_gets_each_questions_hybrid_chunks_once(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    reranker = FakeReranker()
    _run(e7_session, questions_file, dim, reranker)
    questions = [q for q, _ in reranker.calls]
    assert len(questions) == len(set(questions)), "at most one call per question"
    assert set(HYBRID) <= set(questions) <= set(DEV_QUESTIONS.values())
    for question, ids in reranker.calls:
        if question in HYBRID:
            assert ids == _pool(e7_session, question, dim), question  # ruling D7


def test_the_other_arms_are_unchanged_by_the_reranker(
    e7_session: Session, questions_file: Path, dim: int
) -> None:
    from mkc.eval import e7

    plain = e7.e7_report(_run(e7_session, questions_file, dim))["metrics"]
    reranked = e7.e7_report(_run(e7_session, questions_file, dim, FakeReranker()))["metrics"]
    for mode in e7.MODES:
        for k in e7.K_VALUES:
            for name in ("precision", "recall"):
                key = f"{mode}.{name}@{k}"
                assert reranked[key] == plain[key], key


def test_without_a_reranker_the_report_is_as_before(
    e7_session: Session, questions_file: Path, dim: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also with the product's switch on: E7's hybrid arm is the baseline (a green guard)."""
    from mkc.eval import e7

    monkeypatch.setenv("MKC_RAG_RERANK", "true")
    report = e7.e7_report(_run(e7_session, questions_file, dim))
    metrics = report["metrics"]
    assert not [k for k in metrics if k.startswith(("reranked.", "rerank_delta."))]
    for name, value in HYBRID_MEANS.items():
        assert metrics[f"hybrid.{name}"] == pytest.approx(value), name
    assert not [n for n in report["notes"] if "rerank" in n.lower()]


def test_the_reranked_report_says_what_it_measured(
    e7_session: Session, questions_file: Path, dim: int, tmp_path: Path
) -> None:
    from mkc.eval import e7
    from mkc.eval.report import write_report

    report = e7.e7_report(_run(e7_session, questions_file, dim, FakeReranker()))
    notes = [n for n in report["notes"] if "rerank" in n.lower()]
    assert notes and any("MKC-365" in n for n in notes)
    json_path, md_path = write_report(report, tmp_path, now=datetime(2026, 12, 6, 15, 0))
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["metrics"]["reranked.precision@3"] == pytest.approx(2 / 3)
    markdown = md_path.read_text(encoding="utf-8")
    assert "reranked.recall@1" in markdown and "rerank_delta.precision@1" in markdown


# --- the command ----------------------------------------------------------------------------


def _question_of(messages: list[BaseMessage]) -> str | None:
    """Which dev question a rerank prompt is about, read outside the passages."""
    joined = "\n".join(str(m.content) for m in messages)
    outside = re.sub(r"<retrieved_passage>.*?</retrieved_passage>", "", joined, flags=re.S)
    if "Wer ist grundzust" in outside:
        return DEV_QUESTIONS["d1"]
    if "Was misst ein Z" in outside:
        return DEV_QUESTIONS["d2"]
    return None


@pytest.fixture
def rerank_client(monkeypatch: pytest.MonkeyPatch, dim: int) -> list[CallTrace]:
    """`mkc eval e7 --rerank` over a fake model that reranks by `PREFERENCE`."""
    fake_embedder = MapEmbedder(dim)
    monkeypatch.setattr("mkc.eval.e7.make_embedder", lambda settings: fake_embedder)
    traces: list[CallTrace] = []

    def respond(fields: set[str], messages: list[BaseMessage]) -> dict[str, Any]:
        assert fields == {"chunk_ids"}, f"only the reranker is called, not {fields}"
        joined = "\n".join(str(m.content) for m in messages)
        blocks = re.findall(r"<retrieved_passage>(.*?)</retrieved_passage>", joined, re.S)
        ids = [json.loads(block)["chunk_id"] for block in blocks]
        question = _question_of(messages)
        return {"chunk_ids": _ordered(question, ids) if question else ids}

    def make_client(_settings: Any, tracers: Sequence[Any]) -> ModelClient:
        return ModelClient(
            config(), Built(cast(Any, judge_model(respond))), mode="live",
            tracers=[*tracers, traces.append],
        )  # fmt: skip

    monkeypatch.setattr("mkc.cli.make_client", make_client)
    return traces


def test_mkc_eval_e7_rerank_reports_the_delta(
    e7_engine: Any, questions_file: Path, rerank_client: list[CallTrace], tmp_path: Path
) -> None:
    out = tmp_path / "reports"
    result = runner.invoke(
        app, ["eval", "e7", "--rerank", "--set", str(questions_file), "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    (json_path,) = out.glob("*-e7.json")
    report = json.loads(json_path.read_text(encoding="utf-8"))
    metrics = report["metrics"]
    for name, value in RERANKED_MEANS.items():
        assert metrics[f"reranked.{name}"] == pytest.approx(value), name
        assert metrics[f"rerank_delta.{name}"] == pytest.approx(DELTA[name]), name
    roles = [t.role for t in rerank_client]
    assert set(roles) == {"rerank"}
    assert 2 <= len(roles) <= len(DEV_QUESTIONS), "one call per question at most"
    assert report["models"] == ["openrouter:a/cheap"]
    assert Decimal(report["spend_eur"]) > 0
    assert metrics["faithfulness"] is None, "--rerank is not --judge"


def test_mkc_eval_e7_without_rerank_has_no_reranked_arm(
    e7_engine: Any, questions_file: Path, monkeypatch: pytest.MonkeyPatch, dim: int,
    tmp_path: Path,
) -> None:  # fmt: skip
    monkeypatch.setattr("mkc.eval.e7.make_embedder", lambda settings: MapEmbedder(dim))

    def no_client(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("no model client without --rerank or --judge")

    monkeypatch.setattr("mkc.cli.make_client", no_client)
    out = tmp_path / "reports"
    result = runner.invoke(app, ["eval", "e7", "--set", str(questions_file), "--out", str(out)])
    assert result.exit_code == 0, result.output
    (json_path,) = out.glob("*-e7.json")
    metrics = json.loads(json_path.read_text(encoding="utf-8"))["metrics"]
    assert not [k for k in metrics if k.startswith(("reranked.", "rerank_delta."))]


def test_mkc_eval_e7_offers_rerank() -> None:
    result = runner.invoke(app, ["eval", "e7", "--help"])
    assert result.exit_code == 0, result.output
    assert "--rerank" in strip_ansi(result.output)
