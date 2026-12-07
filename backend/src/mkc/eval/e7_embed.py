"""E7's embedding-model comparison (MKC-58, feature 80, decisions 243-245).

One arm per embedding model. The stored `chunk.embedding` belongs to the product's model and
dimension (migration 0013), so each arm builds its own index in memory: it embeds every
chunk text of the corpus with its own `embed`, embeds each scored question of the split with
its own `embed_query`, ranks all chunks by cosine (ties by chunk id, as the retriever's
vector mode) and scores precision@k and recall@k on `(source_id, source_ref)` keys
(`mkc.eval.e7`), the mean over the scored questions. Vector ranking only: the keyword side
and the fusion do not depend on the embedding model (ruling C-10). The run writes nothing
to the database.

A failed arm is never scored as if it finished (standing rule 13): any error of an arm's
embeddings stops the whole run, and `mkc eval e7 --compare-embeddings` then writes nothing.

The arms of `mkc eval e7 --compare-embeddings` (`comparison_arms`) are the local model
(`LOCAL_MODEL`, from the optional extra `local-embeddings`) first, so a missing extra or a
model that will not load stops the run before the paid arm makes a call, then the product's
model (`PRODUCT_MODEL`, Qwen3-Embedding-8B, decision 71). The ticket names Gemini's
embeddings as the baseline; the guardrail refused that model (ADR 004), so the baseline is
the product's model (ruling C-9). The live run and the choice in ADR 004 are MKC-365's.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Protocol

from sqlalchemy import text
from sqlalchemy.orm import Session

from mkc.eval.e7 import K_VALUES, precision_at_k, recall_at_k
from mkc.eval.e7_set import GoldKey, QuestionSet
from mkc.models.client import LOCAL, EmbeddingClient, EmbedProvider
from mkc.models.types import ModelError
from mkc.rag.embeddings import EMBEDDING, ProviderEmbedder

if TYPE_CHECKING:
    from mkc.config import Settings

SUITE = "e7_embed"
"""Not `e7`: the latest E7 report stays the retrieval report."""


@dataclass(frozen=True)
class ArmModel:
    """An embedding model of the comparison. Its provider may be `LOCAL`, which the corpus
    model (`mkc.rag.embeddings.EmbeddingModel`) does not allow."""

    provider: EmbedProvider
    model: str
    dim: int

    @property
    def id(self) -> str:
        """The arm's name in the report: the model id `EmbeddingClient` reports."""
        return f"{self.provider}:{self.model}"


PRODUCT_MODEL = ArmModel(provider=EMBEDDING.provider, model=EMBEDDING.model, dim=EMBEDDING.dim)
"""The product's corpus model (decision 71): the comparison's baseline."""

LOCAL_MODEL = ArmModel(provider=LOCAL, model="intfloat/multilingual-e5-small", dim=384)
"""Decision 243: multilingual-e5-small, a small, widely used multilingual model (about 120 M
parameters, 384 dimensions, German among its languages) that runs on a laptop CPU."""

E5_PASSAGE = "passage: "
E5_QUERY = "query: "
"""multilingual-e5's input formats (its model card): documents and queries are prefixed."""


class ArmEmbedder(Protocol):
    """One arm: corpus passages and questions to vectors."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, query: str) -> list[float]: ...


class E5Embedder:
    """multilingual-e5 through `EmbeddingClient`: `passage: ` on documents, `query: ` on
    queries (never Qwen's `Instruct:` line)."""

    def __init__(self, client: EmbeddingClient) -> None:
        self.client = client
        self.cost_eur = 0.0

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        reply = self.client.embed([f"{E5_PASSAGE}{t}" for t in texts])
        self.cost_eur += reply.cost_eur
        return reply.vectors

    def embed_query(self, query: str) -> list[float]:
        reply = self.client.embed([f"{E5_QUERY}{query}"])
        self.cost_eur += reply.cost_eur
        (vector,) = reply.vectors
        return vector


def arm_embedder(settings: "Settings", model: ArmModel) -> ArmEmbedder:
    """The arm of `model`, with that model's query format. Only the two known models: an
    unknown one has no known format, so it is refused rather than guessed."""
    if model not in (LOCAL_MODEL, PRODUCT_MODEL):
        raise ValueError(f"no E7 arm for {model.id}: its query format is not known")
    client = EmbeddingClient.from_settings(
        settings, provider=model.provider, model=model.model, dim=model.dim
    )
    if model == LOCAL_MODEL:
        return E5Embedder(client)
    return ProviderEmbedder(client, dim=model.dim)


def comparison_arms(settings: "Settings") -> dict[str, ArmEmbedder]:
    """The arms of `mkc eval e7 --compare-embeddings`, the local (free) model first."""
    return {model.id: arm_embedder(settings, model) for model in (LOCAL_MODEL, PRODUCT_MODEL)}


# --- the run --------------------------------------------------------------------------------

_CORPUS = text(
    "SELECT c.id, c.source_ref, c.text, d.source_id FROM chunk c "
    "JOIN corpus_document d ON d.id = c.document_id ORDER BY c.id"
)


@dataclass(frozen=True)
class QuestionScores:
    id: str
    scored: bool
    metrics: Mapping[str, float | None]
    """`<model id>.precision@<k>` and `<model id>.recall@<k>`; None when not scored."""


@dataclass(frozen=True)
class E7EmbedResult:
    split: str
    arms: list[str]
    """The model ids, in the caller's order."""
    questions: list[QuestionScores]
    corpus_chunks: int
    gold_unverified: int
    spend_eur: Decimal | None
    """The arms' embedding cost; None when no arm counts it."""


def _unit(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector))
    return [x / norm for x in vector] if norm else [0.0] * len(vector)


def _ranked(query: Sequence[float], index: Sequence[Sequence[float]], top: int) -> list[int]:
    """The positions of the `top` chunks by cosine, best first, ties by chunk id."""
    q = _unit(query)
    cosines = [sum(a * b for a, b in zip(q, row, strict=True)) for row in index]
    return sorted(range(len(index)), key=lambda i: (-cosines[i], i))[:top]


def _arm_metrics(
    model_id: str,
    arm: ArmEmbedder,
    corpus: Sequence[str],
    keys: Sequence[GoldKey],
    questions: Sequence[tuple[str, set[GoldKey]]],
) -> list[dict[str, float | None]]:
    """One arm's metrics per scored question; its errors stop the run."""
    vectors = arm.embed(corpus) if corpus else []
    if len(vectors) != len(corpus):
        raise ModelError(f"{model_id} returned {len(vectors)} vectors for {len(corpus)} chunks")
    index = [_unit(v) for v in vectors]
    top = max(K_VALUES)
    scores: list[dict[str, float | None]] = []
    for question, gold in questions:
        ranked = [keys[i] for i in _ranked(arm.embed_query(question), index, top)]
        metrics: dict[str, float | None] = {}
        for k in K_VALUES:
            metrics[f"{model_id}.precision@{k}"] = precision_at_k(ranked, gold, k)
            metrics[f"{model_id}.recall@{k}"] = recall_at_k(ranked, gold, k)
        scores.append(metrics)
    return scores


def run_e7_embed(
    session: Session, questions: QuestionSet, *, split: str, arms: Mapping[str, ArmEmbedder]
) -> E7EmbedResult:
    """The comparison on the questions of `split`: every arm on its own in-memory index of
    the whole corpus. A question without gold is not scored and not embedded."""
    items = [item for item in questions.items if item.split == split]
    rows = session.execute(_CORPUS).all()
    corpus = [row.text for row in rows]
    keys: list[GoldKey] = [(row.source_id, row.source_ref) for row in rows]
    scored = [(item.question, item.gold_keys) for item in items if item.gold_keys]
    per_arm = {
        model_id: _arm_metrics(model_id, arm, corpus, keys, scored)
        for model_id, arm in arms.items()
    }
    results: list[QuestionScores] = []
    at = 0
    for item in items:
        metrics: dict[str, float | None] = {}
        if item.gold_keys:
            for arm_scores in per_arm.values():
                metrics |= arm_scores[at]
            at += 1
        else:
            for model_id in arms:
                for k in K_VALUES:
                    metrics[f"{model_id}.precision@{k}"] = None
                    metrics[f"{model_id}.recall@{k}"] = None
        results.append(QuestionScores(id=item.id, scored=bool(item.gold_keys), metrics=metrics))
    costs = [getattr(arm, "cost_eur", None) for arm in arms.values()]
    counted = [Decimal(str(c)) for c in costs if isinstance(c, int | float)]
    return E7EmbedResult(
        split=split,
        arms=list(arms),
        questions=results,
        corpus_chunks=len(corpus),
        gold_unverified=sum(slot.verified is None for item in items for slot in item.gold),
        spend_eur=sum(counted, Decimal(0)) if counted else None,
    )


# --- the report -----------------------------------------------------------------------------


def _mean(values: Sequence[float | None]) -> float | None:
    measured = [v for v in values if v is not None]
    return sum(measured) / len(measured) if measured else None


def e7_embed_report(result: E7EmbedResult) -> dict[str, Any]:
    """The report for `mkc.eval.report.write_report`: each model's metrics side by side."""
    scored = [q for q in result.questions if q.scored]
    metrics: dict[str, float | None] = {
        f"{model_id}.{name}@{k}": _mean([q.metrics[f"{model_id}.{name}@{k}"] for q in scored])
        for model_id in result.arms
        for k in K_VALUES
        for name in ("precision", "recall")
    }
    top = max(K_VALUES)
    return {
        "suite": SUITE,
        "split": result.split,
        "k_values": list(K_VALUES),
        "embedding_models": list(result.arms),
        "models": list(result.arms),
        "prompt_versions": [],
        "spend_eur": None if result.spend_eur is None else str(result.spend_eur),
        "set_sizes": {"questions": len(result.questions), "scored": len(scored)},
        "corpus_chunks": result.corpus_chunks,
        "gold_unverified": result.gold_unverified,
        "notes": _notes(result, len(scored)),
        "metrics": metrics,
        "cases": [
            {
                "key": q.id,
                **{f"{m} recall@{top}": q.metrics[f"{m}.recall@{top}"] for m in result.arms},
            }
            for q in result.questions
        ],
    }


def _notes(result: E7EmbedResult, scored: int) -> list[str]:
    notes = [
        "Embedding-model comparison (MKC-58): each model embeds the whole corpus and the "
        "scored questions itself and ranks the chunks by cosine alone (vector ranking; the "
        "keyword side and the fusion do not depend on the embedding model). precision@k and "
        "recall@k are the mean over the scored questions.",
        "The baseline is the product's model (decision 71); Gemini's embedding model was "
        "refused by the guardrail (ADR 004). The choice is recorded in ADR 004 by MKC-365.",
    ]
    if result.gold_unverified:
        notes.append(
            f"{result.gold_unverified} gold slots of this split are unverified: numbers on "
            "unverified gold are provisional."
        )
    if not scored:
        notes.append("No question of this split has a gold passage yet: no metric.")
    if result.spend_eur is None:
        notes.append("Spend: the arms' embeddings are not counted.")
    return notes
