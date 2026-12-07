"""MKC-58 (feature 80, wave 15 scope; lane brief rulings C-1 and C-3): a local multilingual
embedding model through `EmbeddingClient`, from an optional extra the image and CI do not
install. No live call and no model download: the local package is hidden or replaced by a
fake module in `sys.modules`.

Pinned interface (the test agent's assumptions; a change needs a reason in the PR body):

- `EmbeddingClient.from_settings(settings, provider="local", model=<name>, dim=<d>)` selects
  the local provider; the provider layer imports `sentence_transformers` only when the first
  `embed()` call builds the model (lazy), never at import time of `mkc.models.*`, `mkc.cli`
  or `mkc.eval.e7_embed`.
- Without the extra, that `embed()` raises `ModelConfigError` (the class `mkc eval e7` prints
  with its message) naming the install command `uv sync --extra local-embeddings`.
- With the package, it builds `SentenceTransformer(<name>)`, encodes the texts unchanged
  (the caller adds any model prefix), returns `dim`-length float vectors in input order,
  `model_id` `local:<name>` and costs EUR 0; a vector of another length is a `ModelError`.
- The model choice (decision 243 or later): `mkc.eval.e7_embed.LOCAL_MODEL` is
  `intfloat/multilingual-e5-small`, 384 dimensions, provider `local`;
  `mkc.eval.e7_embed.arm_embedder(settings, model)` is that model's E7 arm (`embed`,
  `embed_query`), sending e5's `passage: ` and `query: ` prefixes through `EmbeddingClient`.
- Only `mkc/models/providers.py` imports `sentence_transformers` (a guard, green today).
"""

import subprocess
import sys
import types
from collections.abc import Sequence
from pathlib import Path
from typing import Any, ClassVar

import pytest

from mkc.config import Settings

BACKEND = Path(__file__).resolve().parents[2]
E5 = "intfloat/multilingual-e5-small"
E5_DIM = 384
PACKAGE = "sentence_transformers"
INSTALL = "uv sync --extra local-embeddings"


class FakeSentenceTransformer:
    """Stands in for `sentence_transformers.SentenceTransformer`; records every call."""

    built: ClassVar[list[str]] = []
    encoded: ClassVar[list[list[str]]] = []
    dim: ClassVar[int] = E5_DIM

    def __init__(self, name: str, *args: Any, **kwargs: Any) -> None:
        type(self).built.append(name)

    def encode(self, sentences: Sequence[str], *args: Any, **kwargs: Any) -> list[list[float]]:
        texts = list(sentences)
        type(self).encoded.append(texts)
        return [[float(i + 1)] + [0.0] * (type(self).dim - 1) for i, _ in enumerate(texts)]


@pytest.fixture
def fake_package(monkeypatch: pytest.MonkeyPatch) -> type[FakeSentenceTransformer]:
    FakeSentenceTransformer.built = []
    FakeSentenceTransformer.encoded = []
    FakeSentenceTransformer.dim = E5_DIM
    module = types.ModuleType(PACKAGE)
    module.SentenceTransformer = FakeSentenceTransformer  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, PACKAGE, module)
    return FakeSentenceTransformer


def _client(model: str = E5, dim: int = E5_DIM) -> Any:
    from mkc.models.client import EmbeddingClient

    return EmbeddingClient.from_settings(
        Settings(model_mode="live"), provider="local", model=model, dim=dim
    )


def test_without_the_extra_embedding_names_the_install_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from mkc.models.types import ModelConfigError

    monkeypatch.setitem(sys.modules, PACKAGE, None)  # `import sentence_transformers` fails
    with pytest.raises(ModelConfigError) as caught:
        _client().embed(["Wer ist grundzuständiger Messstellenbetreiber?"])
    assert INSTALL in str(caught.value)
    assert "local-embeddings" in str(caught.value)


def test_the_local_provider_embeds_through_the_client(
    fake_package: type[FakeSentenceTransformer],
) -> None:
    texts = ["passage: Ein Zähler misst den Bezug.", "query: Was misst ein Zähler?"]
    reply = _client().embed(texts)
    assert fake_package.built == [E5]
    assert [t for batch in fake_package.encoded for t in batch] == texts  # unchanged, in order
    assert len(reply.vectors) == 2
    assert all(len(v) == E5_DIM for v in reply.vectors)
    assert all(isinstance(x, float) for v in reply.vectors for x in v)
    assert reply.vectors[0][0] == 1.0 and reply.vectors[1][0] == 2.0  # input order kept
    assert reply.model_id == f"local:{E5}"
    assert reply.cost_eur == 0.0


def test_a_local_vector_of_another_length_is_a_model_error(
    fake_package: type[FakeSentenceTransformer],
) -> None:
    from mkc.models.types import ModelConfigError, ModelError

    client = _client()
    assert len(client.embed(["Zweck des Gesetzes."]).vectors[0]) == E5_DIM
    fake_package.dim = E5_DIM - 1
    with pytest.raises(ModelError) as caught:
        client.embed(["Zweck des Gesetzes."])
    assert not isinstance(caught.value, ModelConfigError)  # a bad reply, not a setup error


def test_no_local_model_is_built_before_the_first_embedding(
    fake_package: type[FakeSentenceTransformer],
) -> None:
    client = _client()
    assert fake_package.built == []
    client.embed(["Festlegung zur Steuerung."])
    assert fake_package.built == [E5]


def test_importing_the_backend_does_not_import_the_local_package() -> None:
    """In a fresh interpreter (other tests may have put a fake in `sys.modules`)."""
    code = (
        "import sys\n"
        "import mkc.models.client, mkc.models.providers, mkc.rag.embeddings\n"
        "import mkc.eval.e7, mkc.eval.e7_embed, mkc.cli\n"
        f"print([m for m in ({PACKAGE!r}, 'torch', 'transformers') if m in sys.modules])\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True, timeout=120
    )
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.strip().splitlines()[-1] == "[]"


def test_the_local_model_choice_is_recorded() -> None:
    from mkc.eval.e7_embed import LOCAL_MODEL

    assert (LOCAL_MODEL.provider, LOCAL_MODEL.model, LOCAL_MODEL.dim) == ("local", E5, E5_DIM)


def test_the_local_arm_sends_the_e5_formats_not_the_qwen_instruction(
    fake_package: type[FakeSentenceTransformer], monkeypatch: pytest.MonkeyPatch
) -> None:
    """multilingual-e5 wants `passage: ` on documents and `query: ` on queries (its model
    card); Qwen's `Instruct: ... Query:` line (`ProviderEmbedder.embed_query`) must not reach
    it, and a fake that takes any text would hide that."""
    from mkc.eval.e7_embed import LOCAL_MODEL, arm_embedder
    from mkc.models.client import EmbeddingClient

    through_client: list[list[str]] = []
    real_embed = EmbeddingClient.embed

    def spy(self: EmbeddingClient, texts: Sequence[str], **kwargs: Any) -> Any:
        through_client.append(list(texts))
        return real_embed(self, texts, **kwargs)

    monkeypatch.setattr(EmbeddingClient, "embed", spy)
    arm = arm_embedder(Settings(model_mode="live"), LOCAL_MODEL)
    assert len(arm.embed(["Ein Zähler misst den Bezug."])[0]) == E5_DIM
    assert len(arm.embed_query("Was misst ein Zähler?")) == E5_DIM
    sent = [t for batch in fake_package.encoded for t in batch]
    assert sent == ["passage: Ein Zähler misst den Bezug.", "query: Was misst ein Zähler?"]
    assert not any("Instruct:" in t for t in sent)
    assert [t for batch in through_client for t in batch] == sent  # through EmbeddingClient


def test_only_the_provider_factory_imports_the_local_package() -> None:
    """AGENTS.md model rules: provider packages are imported in `mkc/models/providers.py`
    only (`tests/models/guards.py`); the local model's package is one of them."""
    import ast

    from tests.models.guards import PROVIDER_FACTORY, _imported_modules, _in

    src = BACKEND / "src"
    found = [
        f"{name}:{line}: imports {module}"
        for path in sorted(src.rglob("*.py"))
        if (name := path.relative_to(src).as_posix()) != PROVIDER_FACTORY
        for line, module in _imported_modules(ast.parse(path.read_text(encoding="utf-8")))
        if _in(module, (PACKAGE, "torch", "transformers"))
    ]
    assert found == []
