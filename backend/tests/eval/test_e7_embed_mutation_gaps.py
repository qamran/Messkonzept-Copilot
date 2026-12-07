"""MKC-58 mutation pass (test agent, ruling C-5): gap tests for the mutants that survived the
red and development tests. Green on the real code; each names the mutant it kills. No live
call and no model download (a fake `sentence_transformers` in `sys.modules`).
"""

import sys
import types
from collections.abc import Sequence
from pathlib import Path
from typing import Any, ClassVar

import pytest
from sqlalchemy.orm import Session

from mkc.config import Settings
from tests.eval import e7_fixtures as fx
from tests.eval.e7_fixtures import CORPUS, DEV_QUESTIONS, unit

dim = fx.dim
e7_engine = fx.e7_engine
e7_session = fx.e7_session
questions_file = fx.questions_file

E5 = "intfloat/multilingual-e5-small"
E5_DIM = 384
TEXTS = [body for _, _, body, _ in CORPUS]


class FakeST:
    built: ClassVar[list[str]] = []
    dim: ClassVar[int] = E5_DIM

    def __init__(self, name: str, *args: Any, **kwargs: Any) -> None:
        type(self).built.append(name)

    def encode(self, sentences: Sequence[str], *args: Any, **kwargs: Any) -> list[list[float]]:
        return [[1.0] + [0.0] * (type(self).dim - 1) for _ in sentences]


@pytest.fixture
def fake_st(monkeypatch: pytest.MonkeyPatch) -> type[FakeST]:
    FakeST.built = []
    FakeST.dim = E5_DIM
    module = types.ModuleType("sentence_transformers")
    module.SentenceTransformer = FakeST  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    return FakeST


def _client(mode: str = "live") -> Any:
    from mkc.models.client import EmbeddingClient

    return EmbeddingClient.from_settings(
        Settings(model_mode=mode), provider="local", model=E5, dim=E5_DIM
    )


# --- the local provider ---------------------------------------------------------------------


def test_one_client_loads_the_local_model_once(fake_st: type[FakeST]) -> None:
    """M4: the factory keeps the loaded model; a second call does not load it again."""
    client = _client()
    client.embed(["a"])
    client.embed(["b"])
    assert fake_st.built == [E5]


def test_two_clients_load_their_own_model(fake_st: type[FakeST]) -> None:
    """M3: the cache belongs to the client's factory, never to the process."""
    _client().embed(["a"])
    _client().embed(["b"])
    assert fake_st.built == [E5, E5]


def test_a_longer_local_vector_is_a_model_error(fake_st: type[FakeST]) -> None:
    """M6: the length check refuses longer vectors too, not only shorter ones."""
    from mkc.models.types import ModelConfigError, ModelError

    fake_st.dim = E5_DIM + 1
    with pytest.raises(ModelError) as caught:
        _client().embed(["a"])
    assert not isinstance(caught.value, ModelConfigError)


def test_a_model_that_will_not_load_is_a_setup_error_with_its_class_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M7: any load failure is a `ModelConfigError` naming the error class, not its text."""
    from mkc.models.types import ModelConfigError

    class Broken:
        def __init__(self, name: str, *args: Any, **kwargs: Any) -> None:
            raise OSError("C:/secret/path/model not found")

    module = types.ModuleType("sentence_transformers")
    module.SentenceTransformer = Broken  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    with pytest.raises(ModelConfigError) as caught:
        _client().embed(["a"])
    assert "OSError" in str(caught.value)
    assert "secret" not in str(caught.value)


@pytest.mark.parametrize("mode", ["replay", "record"])
def test_the_local_model_runs_in_live_mode_only(fake_st: type[FakeST], mode: str) -> None:
    """M10 (ruling C-7): like every embedding, the local model needs MKC_MODEL_MODE=live."""
    from mkc.models.types import ModelConfigError

    with pytest.raises(ModelConfigError, match="live"):
        _client(mode)
    assert fake_st.built == []


def test_an_unknown_arm_model_is_refused() -> None:
    """M27: an arm needs a known query format; an unknown model is refused, not guessed."""
    from mkc.eval.e7_embed import ArmModel, arm_embedder

    with pytest.raises(ValueError, match="query format"):
        arm_embedder(Settings(model_mode="live"), ArmModel("local", "some/other-model", 384))


# --- the comparison run ---------------------------------------------------------------------


class Arm:
    """Every query embeds to `e0`; chunk `#n` gets the vector `vectors[n]` (unnormalised
    allowed). Records the queries."""

    def __init__(self, vectors: dict[int, list[float]], *, short: bool = False) -> None:
        self.by_text = {TEXTS[n - 1]: v for n, v in vectors.items()}
        self.short = short
        self.queries: list[str] = []

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = [self.by_text[t] for t in texts]
        return vectors[:-1] if self.short else vectors

    def embed_query(self, query: str) -> list[float]:
        self.queries.append(query)
        return unit(1.0, 0, 8)


def _run(session: Session, path: Path, arms: dict[str, Any]) -> dict[str, Any]:
    from mkc.eval.e7_embed import e7_embed_report, run_e7_embed
    from mkc.eval.e7_set import load_questions

    return e7_embed_report(run_e7_embed(session, load_questions(path), split="dev", arms=arms))


def _axis(cosine: float, n: int, scale: float = 1.0) -> list[float]:
    return [scale * x for x in unit(cosine, n + 1, 8)]


def test_ties_rank_by_chunk_id(e7_session: Session, questions_file: Path) -> None:
    """M14: equal cosines keep the corpus order (chunk id), as the retriever's vector mode.
    Chunks 1 to 6 all tie: the top 1 is chunk 1 (enwg-14a § 3 Abs. 1), d2's gold."""
    arm = Arm({n: _axis(0.5, n) for n in range(1, 7)})
    report = _run(e7_session, questions_file, {"tie": arm})
    # d1 (gold msbg § 29, § 3) misses at k1; d2 (gold enwg § 3) hits at k1.
    assert report["metrics"]["tie.recall@1"] == pytest.approx(0.5)
    assert report["metrics"]["tie.precision@1"] == pytest.approx(0.5)


def test_the_index_is_ranked_by_cosine_not_by_length(
    e7_session: Session, questions_file: Path
) -> None:
    """M16: unnormalised corpus vectors (a provider need not normalise) rank by cosine.
    Chunk 1 has the best cosine but a short vector; chunk 6 the worst cosine, a long one."""
    vectors = {n: _axis(c, n) for n, c in {1: 0.99, 2: 0.9, 3: 0.8, 4: 0.3, 5: 0.2}.items()}
    vectors[1] = _axis(0.99, 1, scale=0.01)
    vectors[6] = _axis(0.1, 6, scale=100.0)
    report = _run(e7_session, questions_file, {"len": Arm(vectors)})
    # By cosine: [1, 2, 3, 4, 5, 6]; d2's gold (chunk 1) first, d1's first gold at rank 2.
    assert report["metrics"]["len.recall@1"] == pytest.approx(0.5)


def test_a_question_without_gold_is_not_embedded(e7_session: Session, questions_file: Path) -> None:
    """M17: `d3` has no gold: it is not scored, so it costs no query embedding."""
    arm = Arm({n: _axis(0.5, n) for n in range(1, 7)})
    _run(e7_session, questions_file, {"a": arm})
    assert sorted(arm.queries) == sorted([DEV_QUESTIONS["d1"], DEV_QUESTIONS["d2"]])


def test_an_arm_with_too_few_corpus_vectors_stops_the_run(
    e7_session: Session, questions_file: Path
) -> None:
    """M18 (standing rule 13): an arm that returns fewer vectors than chunks is never scored
    on the part it did return."""
    from mkc.models.types import ModelError

    arm = Arm({n: _axis(0.5, n) for n in range(1, 7)}, short=True)
    with pytest.raises(ModelError):
        _run(e7_session, questions_file, {"short": arm})


def test_a_local_reply_with_too_few_vectors_is_a_model_error(
    fake_st: type[FakeST], monkeypatch: pytest.MonkeyPatch
) -> None:
    """M5: the local call checks the vector count against the texts."""
    from mkc.models.types import ModelConfigError, ModelError

    monkeypatch.setattr(FakeST, "encode", lambda self, sentences, **kw: [[1.0] * E5_DIM])
    with pytest.raises(ModelError) as caught:
        _client().embed(["a", "b"])
    assert not isinstance(caught.value, ModelConfigError)


def test_a_failing_arm_exits_1_naming_the_class_only(
    e7_engine: Any,
    questions_file: Path,
    fake_st: type[FakeST],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """M26: an embedding error of an arm (not a setup error) exits 1, prints the error class
    only (a provider message can quote a question) and writes nothing."""
    from typer.testing import CliRunner

    from mkc.cli import app
    from mkc.eval import e7_embed
    from mkc.models.types import TransientModelError

    class Failing:
        cost_eur = 0.0

        def embed(self, texts: Sequence[str]) -> list[list[float]]:
            raise TransientModelError("Was misst ein Zähler? rate limited")

        def embed_query(self, query: str) -> list[float]:
            raise AssertionError("not reached")

    real = e7_embed.arm_embedder
    monkeypatch.setattr(
        e7_embed,
        "arm_embedder",
        lambda s, m: Failing() if m == e7_embed.PRODUCT_MODEL else real(s, m),
    )
    monkeypatch.setenv("MKC_MODEL_MODE", "live")
    out = tmp_path / "reports"
    args = ["eval", "e7", "--compare-embeddings", "--set", str(questions_file), "--out", str(out)]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1, result.output
    assert "TransientModelError" in result.output
    assert "Zähler" not in result.output
    assert not out.exists() or not list(out.glob("*"))
