"""MKC-58 (ruling C-11): `mkc eval e7 --compare-embeddings` runs E7's embedding-model
comparison (`mkc.eval.e7_embed`) with the local model's arm and the product's, and writes
the `e7_embed` report. Without the extra `local-embeddings` it exits 1 with the install
hint, before the product's (paid) arm makes a call, and writes nothing.

No live call and no model download: `sentence_transformers` is a fake module (or hidden) in
`sys.modules`, and the product's arm is a fake through `mkc.eval.e7_embed.arm_embedder`.
"""

import json
import sys
import types
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from mkc.cli import app
from tests.eval import e7_fixtures as fx
from tests.eval.e7_fixtures import unit
from tests.helpers.cli import strip_ansi

runner = CliRunner()

dim = fx.dim
e7_engine = fx.e7_engine
questions_file = fx.questions_file

LOCAL_ID = "local:intfloat/multilingual-e5-small"
PRODUCT_ID = "openrouter:qwen/qwen3-embedding-8b"


class FakeSentenceTransformer:
    def __init__(self, name: str, *args: Any, **kwargs: Any) -> None:
        self.name = name

    def encode(self, sentences: Sequence[str], *args: Any, **kwargs: Any) -> list[list[float]]:
        return [unit(1.0, 0, 384) for _ in sentences]


class ProductArm:
    """The product's arm: records every call; a call is a paid one."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.cost_eur = 0.0

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += list(texts)
        return [unit(1.0, 0, 1024) for _ in texts]

    def embed_query(self, query: str) -> list[float]:
        self.calls.append(query)
        return unit(1.0, 0, 1024)


@pytest.fixture
def product(monkeypatch: pytest.MonkeyPatch) -> ProductArm:
    from mkc.eval import e7_embed

    fake = ProductArm()
    real = e7_embed.arm_embedder

    def arms(settings: Any, model: Any) -> Any:
        return fake if model == e7_embed.PRODUCT_MODEL else real(settings, model)

    monkeypatch.setattr(e7_embed, "arm_embedder", arms)
    monkeypatch.setenv("MKC_MODEL_MODE", "live")

    def no_client(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("no model client for the comparison")

    monkeypatch.setattr("mkc.cli.make_client", no_client)
    return fake


def _invoke(questions_file: Path, out: Path, *extra: str) -> Any:
    args = ["eval", "e7", "--compare-embeddings", "--set", str(questions_file)]
    return runner.invoke(app, [*args, "--out", str(out), *extra])


def test_compare_embeddings_writes_the_comparison_report(
    e7_engine: Any,
    questions_file: Path,
    product: ProductArm,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    module = types.ModuleType("sentence_transformers")
    module.SentenceTransformer = FakeSentenceTransformer  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    out = tmp_path / "reports"
    result = _invoke(questions_file, out)
    assert result.exit_code == 0, result.output
    (json_path,) = out.glob("*-e7_embed.json")
    (md_path,) = out.glob("*-e7_embed.md")
    assert str(json_path) in result.output and str(md_path) in result.output
    assert not list(out.glob("*-e7.json"))  # the latest E7 report stays the retrieval one
    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["suite"] == "e7_embed" and report["split"] == "dev"
    assert report["embedding_models"] == [LOCAL_ID, PRODUCT_ID]
    assert f"{LOCAL_ID}.recall@5" in report["metrics"]
    assert f"{PRODUCT_ID}.recall@5" in report["metrics"]
    assert product.calls  # the product's arm ran


def test_without_the_extra_the_comparison_exits_1_with_the_install_hint(
    e7_engine: Any,
    questions_file: Path,
    product: ProductArm,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    out = tmp_path / "reports"
    result = _invoke(questions_file, out)
    assert result.exit_code == 1, result.output
    assert "uv sync --extra local-embeddings" in strip_ansi(result.output)
    assert product.calls == []  # stopped before the paid arm made a call
    assert not out.exists() or not list(out.glob("*"))


@pytest.mark.parametrize("other", ["--judge", "--rerank"])
def test_compare_embeddings_refuses_the_retrieval_run_options(
    e7_engine: Any, questions_file: Path, product: ProductArm, tmp_path: Path, other: str
) -> None:
    out = tmp_path / "reports"
    result = _invoke(questions_file, out, other)
    assert result.exit_code == 2, result.output
    text = " ".join(strip_ansi(result.output).split())
    assert f"--compare-embeddings runs alone, not with {other}" in text
    assert product.calls == []
    assert not out.exists() or not list(out.glob("*"))


def test_mkc_eval_e7_offers_the_comparison_option() -> None:
    result = runner.invoke(app, ["eval", "e7", "--help"])
    assert result.exit_code == 0, result.output
    assert "--compare-embeddings" in strip_ansi(result.output)
