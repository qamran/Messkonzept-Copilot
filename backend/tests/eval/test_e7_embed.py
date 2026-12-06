"""MKC-58 (feature 80, wave 15 scope; lane brief rulings C-2 to C-4): E7's embedding-model
comparison on the seeded corpus of `e7_fixtures`, with fake embedding models. No live call,
no model download and no migration.

Pinned interface, a new module `mkc.eval.e7_embed` (the test agent's assumptions; a change
needs a reason in the PR body):

- `run_e7_embed(session, questions, *, split, arms) -> result`: `arms` maps a model id to an
  embedder with `embed(texts) -> list[list[float]]` (corpus passages) and
  `embed_query(question) -> list[float]`. Each arm builds its own index: it embeds every
  chunk text of the corpus with its own `embed` (the stored `chunk.embedding` belongs to the
  product's model and dimension, so it is not used), embeds the split's questions with
  `embed_query`, ranks the chunks by cosine and scores precision@k and recall@k
  (`e7.K_VALUES`, `e7.precision_at_k` / `e7.recall_at_k` on `(source_id, source_ref)` keys),
  the mean over the scored questions, as E7's vector mode does.
- `e7_embed_report(result) -> dict` for `mkc.eval.report.write_report`: `suite`
  `"e7_embed"` (not `"e7"`, so the latest E7 report stays the retrieval report), `split`,
  `embedding_models` (the arms' model ids in the given order), `models` (names them too, so
  the Markdown lists them), `set_sizes`, and flat `metrics` with
  `<model id>.precision@<k>` and `<model id>.recall@<k>` for every arm: the models side by
  side.
- An arm whose embedding fails is never scored as if it finished (standing rule 13): the run
  raises the `ModelError`, or that arm's metrics are all None and the report names it
  outside `metrics`, `embedding_models` and `models` (as E4's `failed` does).
- The run writes nothing to the database: no new table, column or chunk change.

The fakes' rankings (each arm's cosine of chunk `#` to its query vector `e0`; every question
embeds to `e0`), and the dev split's means by hand (d1 and d2 scored, d3 not):

| arm    | dim  | order         | p@1 | r@1  | p@3 | r@3 | p@5 | r@5  |
| ------ | ---- | ------------- | --- | ---- | --- | --- | --- | ---- |
| fake/a | 1024 | 4 2 6 1 3 5   | 0.5 | 0.25 | 1/3 | 0.5 | 0.4 | 1.0  |
| fake/b | 384  | 6 5 1 3 2 4   | 0.0 | 0.0  | 1/6 | 0.5 | 0.3 | 0.75 |

The stored vectors rank 1 2 3 4 5 6, so an arm that searched them would score otherwise.
"""

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.eval import e7_fixtures as fx
from tests.eval.e7_fixtures import CORPUS, DEV_QUESTIONS, unit

dim = fx.dim
e7_engine = fx.e7_engine
e7_session = fx.e7_session
questions_file = fx.questions_file

TEXTS = [body for _, _, body, _ in CORPUS]

ORDER_A = {4: 0.95, 2: 0.90, 6: 0.50, 1: 0.40, 3: 0.20, 5: 0.10}
ORDER_B = {6: 0.99, 5: 0.90, 1: 0.80, 3: 0.70, 2: 0.60, 4: 0.50}

EXPECTED = {
    "fake/a": {"precision@1": 0.5, "recall@1": 0.25, "precision@3": 1 / 3, "recall@3": 0.5,
               "precision@5": 0.4, "recall@5": 1.0},
    "fake/b": {"precision@1": 0.0, "recall@1": 0.0, "precision@3": 1 / 6, "recall@3": 0.5,
               "precision@5": 0.3, "recall@5": 0.75},
}  # fmt: skip


class FakeArm:
    """An embedding model: each corpus text gets its set cosine to `e0` (its own axis), every
    query embeds to `e0`. Records what reached it."""

    def __init__(self, dim: int, cosines: dict[int, float], *, fail: str | None = None) -> None:
        self.dim = dim
        self.by_text = {TEXTS[n - 1]: (cosine, n + 1) for n, cosine in cosines.items()}
        self.fail = fail
        self.documents: list[str] = []
        self.queries: list[str] = []

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        from mkc.models.types import TransientModelError

        if self.fail == "documents":
            raise TransientModelError("local model gone")
        self.documents += list(texts)
        return [unit(self.by_text[t][0], self.by_text[t][1], self.dim) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        from mkc.models.types import TransientModelError

        self.queries.append(query)
        if self.fail == "queries" and len(self.queries) == 2:
            raise TransientModelError("local model gone")
        return unit(1.0, 0, self.dim)


def _arms(fail_b: str | None = None) -> dict[str, FakeArm]:
    return {"fake/a": FakeArm(1024, ORDER_A), "fake/b": FakeArm(384, ORDER_B, fail=fail_b)}


def _run(session: Session, path: Path, arms: dict[str, FakeArm]) -> Any:
    from mkc.eval.e7_embed import run_e7_embed
    from mkc.eval.e7_set import load_questions

    return run_e7_embed(session, load_questions(path), split="dev", arms=arms)


def _report(result: Any) -> dict[str, Any]:
    from mkc.eval.e7_embed import e7_embed_report

    return e7_embed_report(result)


def test_each_arm_is_scored_on_its_own_index(e7_session: Session, questions_file: Path) -> None:
    report = _report(_run(e7_session, questions_file, _arms()))
    metrics = report["metrics"]
    for model, expected in EXPECTED.items():
        for name, value in expected.items():
            assert metrics[f"{model}.{name}"] == pytest.approx(value), f"{model}.{name}"


def test_each_arm_embeds_the_corpus_and_the_questions_itself(
    e7_session: Session, questions_file: Path
) -> None:
    arms = _arms()
    _run(e7_session, questions_file, arms)
    scored = {DEV_QUESTIONS["d1"], DEV_QUESTIONS["d2"]}
    for model, arm in arms.items():
        assert sorted(arm.documents) == sorted(TEXTS), model  # every chunk, once, unprefixed
        assert scored <= set(arm.queries) <= set(DEV_QUESTIONS.values()), model


def test_the_report_names_the_models_side_by_side(
    e7_session: Session, questions_file: Path, tmp_path: Path
) -> None:
    from mkc.eval.e7 import K_VALUES
    from mkc.eval.report import write_report

    report = _report(_run(e7_session, questions_file, _arms()))
    assert report["suite"] == "e7_embed"
    assert report["split"] == "dev"
    assert report["embedding_models"] == ["fake/a", "fake/b"]
    assert {"fake/a", "fake/b"} <= set(report["models"])
    assert report["set_sizes"] == {"questions": 3, "scored": 2}
    for model in ("fake/a", "fake/b"):
        for k in K_VALUES:
            for name in ("precision", "recall"):
                assert f"{model}.{name}@{k}" in report["metrics"]
    json_path, md_path = write_report(report, tmp_path, now=datetime(2026, 12, 6, 12, 0))
    markdown = md_path.read_text(encoding="utf-8")
    assert json_path.name.endswith("-e7_embed.json")
    for needle in ("fake/a", "fake/b", "fake/a.recall@5", "fake/b.recall@5"):
        assert needle in markdown, needle


def test_the_arms_order_follows_the_caller(e7_session: Session, questions_file: Path) -> None:
    arms = _arms()
    report = _report(_run(e7_session, questions_file, dict(reversed(list(arms.items())))))
    assert report["embedding_models"] == ["fake/b", "fake/a"]


@pytest.mark.parametrize("phase", ["documents", "queries"])
def test_a_failed_arm_is_never_scored_as_finished(
    e7_session: Session, questions_file: Path, phase: str
) -> None:
    from mkc.models.types import ModelError

    try:
        report = _report(_run(e7_session, questions_file, _arms(fail_b=phase)))
    except ModelError:
        return  # the run stopped: nothing is scored
    failed = {k: v for k, v in report["metrics"].items() if k.startswith("fake/b.")}
    assert failed, "the failed arm's metrics are missing"
    assert all(v is None for v in failed.values()), failed
    named = {k: v for k, v in report.items() if k not in ("metrics", "embedding_models", "models")}
    assert "fake/b" in str(named), "the report must say which arm failed"
    for name, value in EXPECTED["fake/a"].items():
        assert report["metrics"][f"fake/a.{name}"] == pytest.approx(value)


def _snapshot(session: Session) -> tuple[list[Any], list[Any]]:
    columns = session.execute(
        text(
            "SELECT table_name, column_name, data_type, udt_name FROM information_schema.columns "
            "WHERE table_schema = 'public' ORDER BY table_name, column_name"
        )
    ).all()
    chunks = session.execute(
        text("SELECT id, document_id, source_ref, text, embedding::text FROM chunk ORDER BY id")
    ).all()
    return list(columns), list(chunks)


def test_the_comparison_changes_no_schema_and_no_chunk(
    e7_session: Session, questions_file: Path
) -> None:
    before = _snapshot(e7_session)
    _run(e7_session, questions_file, _arms())
    e7_session.rollback()
    assert _snapshot(e7_session) == before
