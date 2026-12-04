"""MKC-52 (E7, coordinator ruling 3): the `mkc eval e7` command.

One CLI block appended to `mkc/cli.py` (`# --- MKC-52: ... (lane D) ---`). Pinned:

- `mkc eval e7 [--split dev|test] [--set PATH] [--out DIR] [--judge]`: `--split` defaults to
  `dev`, `--set` to `mkc.eval.e7_set.SET_FILE`, `--out` to `mkc.eval.report.REPORTS_DIR`.
  It checks the set first (exit 2, naming the item, on a problem), runs `run_e7` on the
  database of `DATABASE_URL` and writes the report with `write_report`
  (`<ddMMyyyyHHmmss>-e7.json` and `.md`), printing both paths.
- The query embedder comes from `mkc.eval.e7.make_embedder(settings)` (the tests replace
  it, as `mkc.rag.cli.make_embedder` in the corpus tests).
- Without `--judge` no model client is built: retrieval metrics only. `--judge` adds the
  judged metrics through the model client. The query embedder runs only with
  `MKC_MODEL_MODE=live` (`EmbeddingClient` has no record or replay), so the whole command
  does: nothing of an E7 run is replayed. The answer under judgement is the product's own
  "ask why" (decision 152; see the lane file).
"""

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from mkc.cli import app
from tests.eval import e7_fixtures as fx
from tests.eval.e7_fixtures import MapEmbedder
from tests.helpers.cli import strip_ansi

runner = CliRunner()

dim = fx.dim
e7_engine = fx.e7_engine
questions_file = fx.questions_file


@pytest.fixture
def embedder(monkeypatch: pytest.MonkeyPatch, dim: int) -> MapEmbedder:
    fake = MapEmbedder(dim)
    monkeypatch.setattr("mkc.eval.e7.make_embedder", lambda settings: fake)

    def no_client(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("no model client without --judge")

    monkeypatch.setattr("mkc.cli.make_client", no_client)
    return fake


def test_mkc_eval_e7_writes_the_retrieval_report(
    e7_engine: Any, questions_file: Path, embedder: MapEmbedder, tmp_path: Path
) -> None:
    out = tmp_path / "reports"
    result = runner.invoke(
        app, ["eval", "e7", "--split", "dev", "--set", str(questions_file), "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    (json_path,) = out.glob("*-e7.json")
    (md_path,) = out.glob("*-e7.md")
    assert str(json_path) in result.output and str(md_path) in result.output
    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["suite"] == "e7" and report["split"] == "dev"
    assert report["metrics"]["hybrid.recall@5"] == 1.0
    assert report["metrics"]["vector.precision@1"] == 0.5
    assert report["metrics"]["faithfulness"] is None
    assert set(embedder.queries) == set(fx.DEV_QUESTIONS.values())


def test_mkc_eval_e7_refuses_a_bad_set_before_running(
    e7_engine: Any, embedder: MapEmbedder, tmp_path: Path
) -> None:
    bad = tmp_path / "questions.yaml"
    bad.write_text(fx.QUESTIONS.replace('source: "MsbG § 1"', 'source: "BGB § 1"'), "utf-8")
    out = tmp_path / "reports"
    result = runner.invoke(app, ["eval", "e7", "--set", str(bad), "--out", str(out)])
    assert result.exit_code == 2, result.output
    assert "d3" in result.output
    assert embedder.queries == [] and not list(out.glob("*"))


def test_mkc_eval_e7_offers_its_options() -> None:
    result = runner.invoke(app, ["eval", "e7", "--help"])
    assert result.exit_code == 0, result.output
    # Typer forces a Rich terminal when GITHUB_ACTIONS (or FORCE_COLOR, PY_COLORS) is set, as
    # in CI; Rich then styles the "-" and "-split" of an option apart. Read the plain text
    # through the shared helper (MKC-439).
    text = strip_ansi(result.output)
    for option in ("--split", "--set", "--out", "--judge"):
        assert option in text, option
