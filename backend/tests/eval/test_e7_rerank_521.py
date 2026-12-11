"""MKC-521 (PR #519 review notes 1, 3 and 5; lane rulings D-1 to D-3): E7's reranker
fallbacks, its prompt versions and the runbook's embedding line.

- Item 1 (D-1): an exception of the reranker that is not a `ModelError` (an unclassified
  provider error, a bug) keeps that question's hybrid order and is counted as a third
  fallback reason, `unclassified`, after `transient` and `bad_reply`
  (`FALLBACK_REASONS == ("transient", "bad_reply", "unclassified")`). `mkc eval e7 --rerank`
  then still writes its report (exit 0). A replay miss or a setup error still stops the run
  (`test_e7_rerank_pool.py`, unchanged).
- Item 3 (D-3): `prompt_versions` lists `rerank.v1` whenever rerank calls happen: also under
  `--judge` with `MKC_RAG_RERANK` on and no `--rerank`, where the product's "ask why" reranks
  the judged answers. With the switch off it is not listed (no rerank call).
- Item 2 (D-2): the runbook's E7 line "Every question is embedded once per retrieval mode"
  says that `--rerank` embeds each scored question once more (its pool search); the
  runbook's reranker section names every fallback reason.

The corpus and questions are `e7_fixtures`' (items 1) and `test_e7_product_path.py`'s
(item 3); no model, embedding or network call.
"""

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import BaseMessage
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from tests.eval import e7_fixtures as fx
from tests.eval import test_e7_product_path as pp
from tests.eval.test_e7_rerank_pool import D1, Command, _run
from tests.models.test_client import Built, config
from tests.rag.why_fixtures import WhyApp, build_app

ROOT = Path(__file__).resolve().parents[3]
RUNBOOK = ROOT / "docs" / "251120261645-runbook.md"
SWITCH = "MKC_RAG_RERANK"
POOL = "MKC_RAG_RERANK_POOL"
REASONS = ("transient", "bad_reply", "unclassified")

dim = fx.dim
e7_engine = fx.e7_engine
e7_session = fx.e7_session
questions_file = fx.questions_file


@pytest.fixture(autouse=True)
def _defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(POOL, raising=False)
    monkeypatch.delenv(SWITCH, raising=False)


class ProviderBadRequest(Exception):
    """A provider error `classify_error` does not map (HTTP 400): it stays as it is."""

    status_code = 400


class Raising:
    """Raises `error` (any exception) for d1; keeps every other order."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def __call__(self, question: str, chunks: list[Any]) -> list[Any]:
        if question == D1:
            raise self.error
        return list(chunks)


# --- item 1: an exception that is not a ModelError ------------------------------------------


def test_the_fallback_reasons_add_unclassified_last() -> None:
    from mkc.eval import e7

    assert e7.FALLBACK_REASONS == REASONS


@pytest.mark.parametrize(
    "error", [RuntimeError("bug"), ProviderBadRequest("400")], ids=["runtime-error", "provider-400"]
)
def test_any_other_exception_falls_back_and_is_counted_as_unclassified(
    e7_session: Session, questions_file: Path, dim: int, error: Exception
) -> None:
    from mkc.eval import e7

    report = e7.e7_report(_run(e7_session, questions_file, dim, Raising(error)))
    assert report["rerank_fallbacks"] == {"transient": 0, "bad_reply": 0, "unclassified": 1}
    for k in e7.K_VALUES:
        for name in ("precision", "recall"):
            key = f"{name}@{k}"
            assert report["metrics"][f"reranked.{key}"] == report["metrics"][f"hybrid.{key}"]
            assert report["metrics"][f"rerank_delta.{key}"] == 0
    counted = "transient 0, bad_reply 0, unclassified 1"
    assert any(f"kept the hybrid order: {counted}." in n for n in report["notes"])


def test_the_command_counts_an_unclassified_error_and_writes_the_report(
    e7_engine: Any, questions_file: Path, monkeypatch: pytest.MonkeyPatch, dim: int,
    tmp_path: Path,
) -> None:  # fmt: skip
    """The fake model raises a `RuntimeError` on d1's rerank call; the real `ModelClient`
    passes it on as it is, as it would a provider's 400."""
    command = Command(monkeypatch, dim, RuntimeError("bug"))
    out = tmp_path / "reports"
    result = command.run(questions_file, out)
    assert result.exit_code == 0, result.output
    (json_path,) = out.glob("*-e7.json")
    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["rerank_fallbacks"] == {"transient": 0, "bad_reply": 0, "unclassified": 1}
    assert "rerank.v1" in report["prompt_versions"]


# --- item 3: prompt_versions under --judge with the switch on -------------------------------


@pytest.fixture
def why(database_env: URL, monkeypatch: pytest.MonkeyPatch, dim: int) -> Iterator[WhyApp]:
    yield from build_app(database_env, monkeypatch, dim)


@pytest.fixture
def product_questions(tmp_path: Path) -> Path:
    path = tmp_path / "questions.yaml"
    path.write_text(pp.QUESTIONS, encoding="utf-8")
    return path


def _respond() -> Any:
    """`test_e7_product_path`'s answering model and judge, and a reranker that keeps the
    order it is given."""
    inner = pp._respond()

    def respond(fields: set[str], messages: list[BaseMessage]) -> dict[str, Any]:
        if "chunk_ids" in fields:
            ids = [int(i) for i in re.findall(r'"chunk_id": (\d+)', fx.passages_in(messages))]
            return {"chunk_ids": ids}
        return dict(inner(fields, messages))

    return respond


@pytest.mark.parametrize("switch", ["true", "false"], ids=["on", "off"])  # MKC-365: unset is on
def test_judge_lists_rerank_v1_when_ask_why_reranks(
    why: WhyApp, product_questions: Path, monkeypatch: pytest.MonkeyPatch, switch: str | None
) -> None:
    from mkc.eval import e7

    if switch is not None:
        monkeypatch.setenv(SWITCH, switch)
    model = fx.judge_model(_respond())
    result, meter, traces = pp._run(why, product_questions, model)
    report = e7.e7_report(result, calls=meter)
    reranked = [t for t in traces if t.role == "rerank"]
    assert "ask_why.v1" in report["prompt_versions"]
    if switch == "false":
        assert reranked == [] and "rerank.v1" not in report["prompt_versions"]
    else:
        assert reranked, "with the switch on, ask why made a rerank call"
        assert "rerank.v1" in report["prompt_versions"]


def test_the_judge_command_lists_rerank_v1_with_the_switch_on(
    why: WhyApp, product_questions: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from mkc.cli import app
    from mkc.models.client import ModelClient

    monkeypatch.setenv(SWITCH, "true")
    model = fx.judge_model(_respond())
    roles: list[str] = []
    monkeypatch.setattr("mkc.eval.e7.make_embedder", lambda settings: pp._embedder(why.dim))
    monkeypatch.setattr(
        "mkc.cli.make_client",
        lambda settings, tracers: ModelClient(
            config(), Built(model), mode="live",  # type: ignore[arg-type]
            tracers=[*tracers, lambda trace: roles.append(trace.role)],
        ),
    )  # fmt: skip
    out = tmp_path / "reports"
    args = ["eval", "e7", "--set", str(product_questions), "--out", str(out), "--judge"]
    result = pp.runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    assert "rerank" in roles, "with the switch on, ask why made a rerank call"
    (json_path,) = out.glob("*-e7.json")
    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert "rerank_fallbacks" not in report, "no --rerank: no reranked arm"
    assert "rerank.v1" in report["prompt_versions"]


# --- item 2: the runbook --------------------------------------------------------------------


def _line(text: str, phrase: str) -> str:
    (line,) = [line for line in text.splitlines() if phrase in line]
    return line


def _section(heading: str) -> str:
    text = RUNBOOK.read_text(encoding="utf-8")
    start = text.index(heading)
    end = text.find("\n## ", start + 1)
    return text[start:] if end == -1 else text[start:end]


def test_the_runbook_says_rerank_embeds_each_scored_question_once_more() -> None:
    line = _line(_section("## RAG evaluation, E7 (MKC-52)"), "embedded once per retrieval mode")
    assert "--rerank" in line, "the E7 embedding line names --rerank"
    assert re.search(r"each scored question.*once more", line, re.I), line


def test_the_runbook_names_every_fallback_reason() -> None:
    line = _line(_section("## Reranker (MKC-59)"), "rerank_fallbacks")
    for reason in REASONS:
        assert f"`{reason}`" in line, f"the runbook's rerank_fallbacks line names {reason}"
