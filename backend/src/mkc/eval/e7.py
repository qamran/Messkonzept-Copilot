"""E7, the RAG evaluation (MKC-52, feature 74, decisions 152-154): retrieval and grounding.

**Retrieval.** Each question's text goes to `mkc.rag.retriever.retrieve` unchanged, once per
mode (`MODES`: hybrid, vector alone, keyword alone) with `k = max(K_VALUES)`. A retrieved
chunk and a gold passage are compared by their key, `(source_id, source_ref)`: precision@k and
recall@k per mode, the mean over the scored questions. A question without gold keys is not
scored (None), never 0.

**Grounding** (only with a model client and an answer step): faithfulness, answer relevancy
and context precision, RAGAs' definitions as our own code. Every judge call is
`ModelClient.chat_structured` with the role `e7_judge` and a prompt file
(`backend/prompts/e7_*.v1.md`); the question, the answer, the record and the passages go into
the user message as data, each passage only as `RetrievedChunk.as_prompt_data()`.

- Faithfulness: the judge splits the answer into claims and says which the sources support;
  the score is the supported share (no claim: None).
- Answer relevancy: the judge writes questions the answer would answer; the score is the mean
  cosine between the question's and each generated question's query embedding (0.0 for a
  noncommittal answer).
- Context precision: one call per context, "was it useful for this answer?"; the score is
  the mean precision at each useful rank (`context_precision`).

**The answer under judgement** (decision 152) is the answer step's: `answer(question,
contexts)` gets the hybrid mode's chunks and returns the text (then judged on those chunks),
an `Answer` (the text with the passages and the record its model really saw, which are then
the judged contexts) or a `NotJudged` with the reason. `why_answerer` is the product's own
"ask why" path, for the questions that name a `record_key`: it answers each question against
its own `record_key`, and a question without one is `no_record_key` before any other reason,
even when nothing was retrieved (MKC-436 item 6, decision 173). The judged metrics are means over
the answered questions; the report counts the others by reason (`answers`).

**The reranked arm** (MKC-59, decisions 225 and 226; only with a reranker, `mkc eval e7
--rerank`): each question's hybrid pool (`retrieve` with `k` = `MKC_RAG_RERANK_POOL`, at least
`max(K_VALUES)`) goes to `reranker(question, chunks)`, whose order is cut to `max(K_VALUES)`
and scored like a mode (`reranked.*`); the report adds the delta to hybrid (`rerank_delta.*`,
reranked minus hybrid). The other arms are unchanged. A `TransientModelError` of the reranker,
or a reply that does not fit its schema (any other `ModelError`), keeps that question's hybrid
order and is counted by reason (`rerank_fallbacks`: `transient`, `bad_reply`); any other
exception (an unclassified provider error, a bug) does too, as `unclassified` (decision 240,
MKC-521); only a replay miss or a setup error (`ModelConfigError`) stops the run (ruling D13).
A question without gold is not reranked (it is not scored, so the call would be spend without a
metric). `model_reranker` is the product's reranker (`mkc.rag.rerank.rerank_strict`, role
`rerank`) as such a callable. The live delta and whether the switch is turned on are MKC-365's.

No live call is needed to test this: the embedder and the model client are passed in.
"""

import json
import math
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session
from sqlalchemy.types import BigInteger

from mkc.config import Settings, get_settings
from mkc.eval.e7_set import GoldKey, Question, QuestionSet
from mkc.models.client import ModelClient
from mkc.models.prompt_catalog import INSTRUCTION, SYSTEM
from mkc.models.types import (
    Message,
    ModelConfigError,
    ModelError,
    ReplayMiss,
    Role,
    TransientModelError,
)
from mkc.rag import retriever
from mkc.rag.answer import (
    Prompt,
    UnknownRecordError,
    answer_why_sourced,
    load_prompt,
)
from mkc.rag.embeddings import ProviderEmbedder, QueryEmbedder
from mkc.rag.rerank import RERANK_ID, RERANK_PROMPT, RERANK_ROLE, rerank_strict
from mkc.rag.retriever import RetrievedChunk, retrieve

K_VALUES = (1, 3, 5)
"""The cuts: 5 is "ask why"'s `WHY_K`, 3 the legal reasons' `LEGAL_K`."""
MODES = retriever.MODES

JUDGE_ROLE: Role = "e7_judge"
JUDGE_ROLES: tuple[Role, ...] = (JUDGE_ROLE,)

FAITHFULNESS_PROMPT = "e7_faithfulness.v1"
RELEVANCY_PROMPT = "e7_answer_relevancy.v1"
CONTEXT_PROMPT = "e7_context_precision.v1"
JUDGE_PROMPTS = (FAITHFULNESS_PROMPT, RELEVANCY_PROMPT, CONTEXT_PROMPT)

JUDGED_METRICS = ("faithfulness", "answer_relevancy", "context_precision")

RERANKED = "reranked"
"""The reranked arm's metric prefix (MKC-59)."""
RERANK_DELTA = "rerank_delta"
"""The prefix of reranked minus hybrid."""

ANSWERED = "answered"
NOT_RUN = "not_run"
"""A question's answer state without a judge."""
NO_CONTEXT = "no_context"
"""Nothing was retrieved (hybrid) or sent to the answering model, so nothing to judge on."""
ERROR = "error"
"""The answer step or a judge call failed with a transient model error; not retried."""


# --- pure metrics ---------------------------------------------------------------------------


def _first(retrieved: Sequence[GoldKey], k: int) -> Sequence[GoldKey]:
    if k < 1:
        raise ValueError(f"k must be at least 1, not {k}")
    return retrieved[:k]


def precision_at_k(retrieved: Sequence[GoldKey], gold: set[GoldKey], k: int) -> float | None:
    """The retrieved items among the first `k` whose key is gold, divided by `k` (also when
    fewer than `k` came back). None without gold: the question is not scored."""
    first = _first(retrieved, k)
    if not gold:
        return None
    return sum(key in gold for key in first) / k


def recall_at_k(retrieved: Sequence[GoldKey], gold: set[GoldKey], k: int) -> float | None:
    """The distinct gold keys among the first `k`, divided by the number of gold keys. None
    without gold."""
    first = _first(retrieved, k)
    if not gold:
        return None
    return len(gold & set(first)) / len(gold)


def context_precision(verdicts: Sequence[bool]) -> float | None:
    """The mean precision at each useful rank: the sum over the useful ranks i of (useful
    among the first i) / i, divided by the number of useful contexts. 0.0 when none is
    useful, None without a context."""
    if not verdicts:
        return None
    useful, total = 0, 0.0
    for rank, verdict in enumerate(verdicts, start=1):
        if verdict:
            useful += 1
            total += useful / rank
    return total / useful if useful else 0.0


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / norm if norm else 0.0


def _mean(values: Sequence[float | None]) -> float | None:
    measured = [v for v in values if v is not None]
    return sum(measured) / len(measured) if measured else None


# --- the answer step ------------------------------------------------------------------------


@dataclass(frozen=True)
class Answer:
    """An answer with what its model really saw; the judge then uses these as the sources."""

    text: str
    contexts: Sequence[RetrievedChunk]
    """The passages sent to the answering model, best first."""
    record: Mapping[str, Any] | None = None
    """The approved record sent with them: a source for faithfulness, not a context."""
    prompt_version: str | None = None


@dataclass(frozen=True)
class NotJudged:
    """The answer step has no answer to judge; `reason` is counted in the report."""

    reason: str


Answerer = Callable[[str, list[RetrievedChunk]], "str | Answer | NotJudged"]

NO_RECORD_KEY = "no_record_key"
"""The question names no approved record, so the product has no "why" to answer."""
UNKNOWN_RECORD = "unknown_record"
"""The catalogue has no approved record with the question's `record_key`."""
NOT_COVERED = "not_covered"
"""The product answered "not covered": nothing relevant was retrieved (no model call), or
the model's answer was left without a valid citation."""


class WhyAnswerer:
    """The product's "ask why" path as an `Answerer`. `run_e7` calls `answer_item` with the
    question itself, so each question is answered against its own `record_key`; called with
    the text only (as any `Answerer`), the record is found by the text (unique in a checked
    set)."""

    def __init__(
        self,
        session: Session,
        questions: QuestionSet,
        *,
        client: ModelClient,
        embedder: QueryEmbedder,
        min_cosine: float | None = None,
    ) -> None:
        self._session, self._client, self._embedder = session, client, embedder
        self._min_cosine = min_cosine
        self._record_keys = {item.question: item.record_key for item in questions.items}

    def __call__(self, question: str, _contexts: list[RetrievedChunk]) -> Answer | NotJudged:
        return self.answer(self._record_keys.get(question), question)

    def answer_item(self, item: Question, _contexts: list[RetrievedChunk]) -> Answer | NotJudged:
        return self.answer(item.record_key, item.question)

    def answer(self, record_key: str | None, question: str) -> Answer | NotJudged:
        session, client, embedder, min_cosine = (
            self._session, self._client, self._embedder, self._min_cosine
        )  # fmt: skip
        if record_key is None:
            return NotJudged(NO_RECORD_KEY)
        try:
            sourced = answer_why_sourced(
                session,
                record_key,
                question,
                client=client,
                embedder=embedder,
                decisions=None,
                min_cosine=min_cosine,
            )
        except UnknownRecordError:
            return NotJudged(UNKNOWN_RECORD)
        if sourced.answer.status != "answered":
            return NotJudged(NOT_COVERED)
        return Answer(
            text=sourced.answer.text,
            contexts=sourced.sent,
            record=sourced.record,
            prompt_version=sourced.prompt_version,
        )


def why_answerer(
    session: Session,
    questions: QuestionSet,
    *,
    client: ModelClient,
    embedder: QueryEmbedder,
    min_cosine: float | None = None,
) -> WhyAnswerer:
    """The product's own "ask why" path as the answer step (decision 152): a question with a
    `record_key` is answered by `mkc.rag.answer.answer_why_sourced`, which retrieves for
    itself, and judged on the passages and the record that call sent to its model. The
    injection guard is not run (no decision client): it marks passages, it never changes
    which are sent."""
    return WhyAnswerer(session, questions, client=client, embedder=embedder,
                       min_cosine=min_cosine)  # fmt: skip


# --- the judge ------------------------------------------------------------------------------


class Claim(BaseModel):
    claim: str = Field(description="one statement of the answer, in its own words")
    supported: bool = Field(description="true if the sources state or directly imply it")


class Faithfulness(BaseModel):
    """The answer's claims, each checked against the sources."""

    claims: list[Claim] = Field(description="every factual statement of the answer")


class AnswerRelevancy(BaseModel):
    """Questions the answer would be a direct answer to."""

    questions: list[str] = Field(description="up to three questions the answer answers")
    noncommittal: bool = Field(
        description="true if the answer is evasive or says it does not know or is not covered"
    )


class ContextPrecision(BaseModel):
    """Whether one passage was useful for the answer."""

    useful: bool = Field(description="true if the passage helped to arrive at the answer")


def _data(tag: str, value: object) -> str:
    """JSON inside a tag, with no `<` or `>`, so nothing in it can close or open a tag."""
    body = json.dumps(value, ensure_ascii=False)
    return f"<{tag}>" + body.replace("<", "\\u003c").replace(">", "\\u003e") + f"</{tag}>"


@dataclass
class _Judge:
    client: ModelClient
    embedder: QueryEmbedder
    spend_eur: Decimal = Decimal(0)
    models: set[str] = field(default_factory=set)
    versions: set[str] = field(default_factory=set)
    """The resolved versions of the prompts the judge sent (MKC-595.14)."""

    def _ask[S: BaseModel](self, prompt_version: str, data: Sequence[str], schema: type[S]) -> S:
        load_prompt(prompt_version)  # the file must be readable, as before MKC-595.14
        resolved = self.client.prompt(prompt_version.rsplit(".", 1)[0])
        messages = [
            Message(role="system", content=resolved.part(SYSTEM)),
            Message(role="user", content="\n\n".join([resolved.part(INSTRUCTION), *data])),
        ]
        reply = self.client.chat_structured(
            JUDGE_ROLE, messages, schema, prompt_version=resolved.version
        )
        self.versions.add(resolved.version)
        self.spend_eur += Decimal(str(reply.usage.cost_eur))
        self.models.add(reply.model_id)
        return schema.model_validate(reply.parsed)

    def faithfulness(self, question: str, answer: Answer) -> float | None:
        data = [_data("question", question), _data("answer", answer.text)]
        if answer.record is not None:
            data.append(_data("approved_record", answer.record))
        data += [chunk.as_prompt_data() for chunk in answer.contexts]
        claims = self._ask(FAITHFULNESS_PROMPT, data, Faithfulness).claims
        if not claims:
            return None
        return sum(claim.supported for claim in claims) / len(claims)

    def answer_relevancy(self, question: str, answer: Answer) -> float | None:
        verdict = self._ask(RELEVANCY_PROMPT, [_data("answer", answer.text)], AnswerRelevancy)
        if verdict.noncommittal:
            return 0.0
        generated = [q for q in verdict.questions if q.strip()]
        if not generated:
            return None
        asked = self.embedder.embed_query(question)
        return sum(_cosine(asked, self.embedder.embed_query(q)) for q in generated) / len(generated)

    def context_precision(self, question: str, answer: Answer) -> float | None:
        verdicts = [
            self._ask(
                CONTEXT_PROMPT,
                [_data("question", question), _data("answer", answer.text), c.as_prompt_data()],
                ContextPrecision,
            ).useful
            for c in answer.contexts
        ]
        return context_precision(verdicts)


# --- the reranker (MKC-59) ------------------------------------------------------------------


Reranker = Callable[[str, list[RetrievedChunk]], list[RetrievedChunk]]
"""`reranker(question, pool) -> the pool in a new order` (the reranked arm)."""


@dataclass(frozen=True)
class ModelReranker:
    """The product's reranker as a `Reranker`: `rerank_strict` with the loaded prompt, so an
    error reaches `run_e7` (a transient one, a bad reply or any other exception falls back
    there and is counted; a replay miss or a setup error stops the run)."""

    client: ModelClient
    prompt: Prompt
    prompt_version: str = RERANK_PROMPT
    """The version the client resolved when the arm was built (MKC-595.14)."""

    def __call__(self, question: str, chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
        return rerank_strict(question, chunks, client=self.client, prompt=self.prompt)


def model_reranker(client: ModelClient) -> ModelReranker:
    """The reranked arm through `client` (role `rerank`). Reads the `rerank.v1` prompt now,
    before any spend: `PromptUnavailableError` when it cannot (decision 226, ruling D12)."""
    return ModelReranker(client, load_prompt(RERANK_PROMPT), client.prompt(RERANK_ID).version)


TRANSIENT = "transient"
BAD_REPLY = "bad_reply"
UNCLASSIFIED = "unclassified"
FALLBACK_REASONS = (TRANSIENT, BAD_REPLY, UNCLASSIFIED)
"""Why a question's rerank kept the hybrid order (MKC-59, ruling D13; `unclassified`, any
exception that is not a `ModelError`: MKC-521, decision 240)."""


@dataclass
class _Rerank:
    """The reranked arm of one run: the reranker, the pool size, the fallbacks so far."""

    reranker: Reranker
    pool: int
    fallbacks: dict[str, int] = field(default_factory=lambda: dict.fromkeys(FALLBACK_REASONS, 0))
    called: bool = False
    """A pool of two or more chunks reached the reranker (the product's makes a call then)."""

    def __call__(
        self, session: Session, question: str, embedder: QueryEmbedder
    ) -> list[RetrievedChunk]:
        """The question's hybrid pool, reranked and cut to `max(K_VALUES)`. A transient error, a
        reply that does not fit or any other exception of the reranker keeps the hybrid order
        (counted by reason); a replay miss or a setup error is raised."""
        pool = retrieve(question, self.pool, session=session, embedder=embedder)
        self.called |= len(pool) >= 2
        try:
            ordered = self.reranker(question, pool)
        except (ReplayMiss, ModelConfigError):
            raise
        except TransientModelError:
            self.fallbacks[TRANSIENT] += 1
            ordered = pool
        except ModelError:
            self.fallbacks[BAD_REPLY] += 1
            ordered = pool
        except Exception:  # an unclassified provider error or a bug (decision 240)
            self.fallbacks[UNCLASSIFIED] += 1
            ordered = pool
        return ordered[: max(K_VALUES)]


# --- the run --------------------------------------------------------------------------------


@dataclass(frozen=True)
class QuestionResult:
    id: str
    scored: bool
    retrieval: Mapping[str, float | None]
    """`<mode>.precision@<k>` and `<mode>.recall@<k>`; None when not scored."""
    answer: str = NOT_RUN
    """`answered`, or why the question was not judged."""
    judged: Mapping[str, float | None] = field(default_factory=dict)


@dataclass(frozen=True)
class E7Result:
    split: str
    questions: list[QuestionResult]
    gold_unverified: int
    judged: bool
    models: list[str] = field(default_factory=list)
    prompt_versions: list[str] = field(default_factory=list)
    spend_eur: Decimal = Decimal(0)
    reranked: bool = False
    """MKC-59: the run has the reranked arm (`reranked.*` in each scored question's metrics;
    a question without gold is not reranked, so it costs no call)."""
    rerank_fallbacks: Mapping[str, int] = field(default_factory=dict)
    """Questions whose rerank kept the hybrid order, by reason (`FALLBACK_REASONS`)."""


_SOURCE_IDS = text(
    "SELECT c.id, d.source_id FROM chunk c JOIN corpus_document d ON d.id = c.document_id "
    "WHERE c.id = ANY(:ids)"
).bindparams(bindparam("ids", type_=ARRAY(BigInteger)))


def _retrieval(
    session: Session, item: Question, embedder: QueryEmbedder, rerank: _Rerank | None = None
) -> tuple[dict[str, float | None], list[RetrievedChunk]]:
    """The question's metrics per mode (and for the reranked arm, with `rerank`) and its
    hybrid chunks."""
    found = {
        mode: retrieve(item.question, max(K_VALUES), session=session, embedder=embedder, mode=mode)
        for mode in MODES
    }
    arms: dict[str, list[RetrievedChunk]] = dict(found)
    if rerank is not None and item.gold_keys:  # an unscored question is not reranked
        arms[RERANKED] = rerank(session, item.question, embedder)
    ids = sorted({chunk.chunk_id for chunks in arms.values() for chunk in chunks})
    sources: dict[int, str] = {}
    if ids:
        sources = {row.id: row.source_id for row in session.execute(_SOURCE_IDS, {"ids": ids})}
    gold = item.gold_keys
    metrics: dict[str, float | None] = {}
    for arm, chunks in arms.items():
        keys = [(sources[chunk.chunk_id], chunk.source_ref) for chunk in chunks]
        for k in K_VALUES:
            metrics[f"{arm}.precision@{k}"] = precision_at_k(keys, gold, k)
            metrics[f"{arm}.recall@{k}"] = recall_at_k(keys, gold, k)
    return metrics, found["hybrid"]


def _judged(
    judge: _Judge, item: Question, hybrid: list[RetrievedChunk], answer: Answerer
) -> tuple[str, dict[str, float | None], str | None]:
    """The answer state, the judged metrics and the answer's prompt version. On the product
    path a question without a `record_key` is `no_record_key` before `no_context`."""
    question = item.question
    why = answer if isinstance(answer, WhyAnswerer) else None
    if why is not None and item.record_key is None:
        return NO_RECORD_KEY, {}, None
    if not hybrid:
        return NO_CONTEXT, {}, None
    try:
        given = why.answer_item(item, hybrid) if why is not None else answer(question, hybrid)
        if isinstance(given, NotJudged):
            return given.reason, {}, None
        if isinstance(given, str):
            given = Answer(text=given, contexts=hybrid)
        if not given.contexts:
            return NO_CONTEXT, {}, given.prompt_version
        metrics = {
            "faithfulness": judge.faithfulness(question, given),
            "answer_relevancy": judge.answer_relevancy(question, given),
            "context_precision": judge.context_precision(question, given),
        }
    except TransientModelError:
        return ERROR, {}, None
    return ANSWERED, metrics, given.prompt_version


def run_e7(
    session: Session,
    questions: QuestionSet,
    *,
    split: str,
    embedder: QueryEmbedder,
    client: ModelClient | None = None,
    answer: Answerer | None = None,
    reranker: Reranker | None = None,
    rerank_pool: int | None = None,
) -> E7Result:
    """E7 on the questions of `split`. The judged metrics run only with both `client` and
    `answer`. A transient model error in one question's answer or judge calls marks that
    question `error` (not retried); any other `ModelError` (a setup error, a replay miss)
    stops the run. With `reranker`, the reranked arm (MKC-59) on a pool of `rerank_pool`
    (None: `MKC_RAG_RERANK_POOL`; at least `max(K_VALUES)`): its transient errors, bad replies
    and other exceptions keep the hybrid order and are counted by reason; a replay miss or a
    setup error stops the run too."""
    items = [item for item in questions.items if item.split == split]
    judge = _Judge(client, embedder) if client is not None and answer is not None else None
    rerank = None
    if reranker is not None:
        size = get_settings().rag_rerank_pool if rerank_pool is None else rerank_pool
        rerank = _Rerank(reranker, max(size, max(K_VALUES)))
    results: list[QuestionResult] = []
    versions: set[str] = set()
    for item in items:
        metrics, hybrid = _retrieval(session, item, embedder, rerank)
        state: str = NOT_RUN
        judged: dict[str, float | None] = {}
        if judge is not None and answer is not None:
            state, judged, version = _judged(judge, item, hybrid, answer)
            versions |= {version} if version else set()
        results.append(
            QuestionResult(
                id=item.id,
                scored=bool(item.gold_keys),
                retrieval=metrics,
                answer=state,
                judged=judged,
            )
        )
    if judge is not None:
        versions |= judge.versions or set(JUDGE_PROMPTS)
    if isinstance(reranker, ModelReranker) and rerank is not None and rerank.called:
        versions.add(reranker.prompt_version)
    return E7Result(
        split=split,
        questions=results,
        gold_unverified=sum(slot.verified is None for item in items for slot in item.gold),
        judged=judge is not None,
        models=sorted(judge.models) if judge else [],
        prompt_versions=sorted(versions),
        spend_eur=judge.spend_eur if judge else Decimal(0),
        reranked=rerank is not None,
        rerank_fallbacks=dict(rerank.fallbacks) if rerank is not None else {},
    )


# --- the report -----------------------------------------------------------------------------


class CallMeter:
    """A `ModelClient` trace hook: the EUR cost and the model ids of every call (the answer
    step's and the judge's; on replay, the cost recorded with each reply), and the roles of
    every call made, a failed one too (MKC-521: a `rerank` call lists `rerank.v1`)."""

    def __init__(self) -> None:
        self.spend_eur = Decimal(0)
        self.models: set[str] = set()
        self.roles: set[str] = set()
        self.versions: dict[str, set[str]] = {}
        """Per role, the prompt versions its calls sent (MKC-595.14)."""

    def __call__(self, trace: Any) -> None:
        self.roles.add(trace.role)
        if getattr(trace, "prompt_version", None):
            self.versions.setdefault(trace.role, set()).add(trace.prompt_version)
        if trace.usage is not None:
            self.spend_eur += Decimal(str(trace.usage.cost_eur))
            self.models.add(trace.model_id)


def e7_report(
    result: E7Result, *, calls: CallMeter | None = None, embedding_eur: float | None = None
) -> dict[str, Any]:
    """The report for `mkc.eval.report.write_report`. With `calls` (the meter on the model
    client), `models` and `spend_eur` cover the answer step's calls too, and `prompt_versions`
    lists `rerank.v1` when a `rerank` call was made (also by "ask why" under `--judge` with
    `MKC_RAG_RERANK` on; decision 240); `embedding_eur` (the query embeddings' cost, when the
    embedder counts it) is added to the spend."""
    questions = result.questions
    scored = [q for q in questions if q.scored]
    answered = [q for q in questions if q.answer == ANSWERED]
    metrics: dict[str, float | None] = {
        f"{mode}.{name}@{k}": _mean([q.retrieval[f"{mode}.{name}@{k}"] for q in scored])
        for mode in MODES
        for k in K_VALUES
        for name in ("precision", "recall")
    }
    if result.reranked:
        for k in K_VALUES:
            for name in ("precision", "recall"):
                key = f"{name}@{k}"
                reranked = _mean([q.retrieval[f"{RERANKED}.{key}"] for q in scored])
                hybrid = metrics[f"hybrid.{key}"]
                metrics[f"{RERANKED}.{key}"] = reranked
                metrics[f"{RERANK_DELTA}.{key}"] = (
                    None if reranked is None or hybrid is None else reranked - hybrid
                )
    for name in JUDGED_METRICS:
        metrics[name] = _mean([q.judged.get(name) for q in answered])
    top = max(K_VALUES)
    spend = calls.spend_eur if calls is not None else result.spend_eur
    if embedding_eur is not None:
        spend += Decimal(str(embedding_eur))
    models = sorted(calls.models) if calls is not None else list(result.models)
    answers = dict(Counter(q.answer for q in questions)) if result.judged else {}
    rerank = {"rerank_fallbacks": dict(result.rerank_fallbacks)} if result.reranked else {}
    versions = set(result.prompt_versions)
    if calls is not None and RERANK_ROLE in calls.roles:
        versions |= calls.versions.get(RERANK_ROLE) or {RERANK_PROMPT}
    return {
        "suite": "e7",
        "split": result.split,
        "k_values": list(K_VALUES),
        "modes": list(MODES),
        "models": models,
        "prompt_versions": sorted(versions),
        "spend_eur": str(spend),
        "set_sizes": {"questions": len(questions), "scored": len(scored)},
        "gold_unverified": result.gold_unverified,
        "answers": answers,
        **rerank,
        "notes": _notes(result, len(scored), answers, embedding_eur),
        "metrics": metrics,
        "cases": [
            {
                "key": q.id,
                "passed": q.retrieval[f"hybrid.recall@{top}"] == 1.0 if q.scored else None,
                **{f"{mode} recall@{top}": q.retrieval[f"{mode}.recall@{top}"] for mode in MODES},
                f"hybrid precision@{top}": q.retrieval[f"hybrid.precision@{top}"],
                "answer": q.answer,
                **{name: q.judged.get(name) for name in JUDGED_METRICS},
            }
            for q in questions
        ],
    }


def _notes(
    result: E7Result, scored: int, answers: Mapping[str, int], embedding_eur: float | None
) -> list[str]:
    top = max(K_VALUES)
    notes = [
        "Retrieval: precision@k and recall@k per mode, the mean over the scored questions; "
        "a question without a drafted gold passage is not scored. The vector and keyword "
        "modes run that side alone, without the reference side that hybrid adds.",
        f"A case passes when hybrid recall@{top} is 1.0.",
    ]
    if result.gold_unverified:
        notes.append(
            f"{result.gold_unverified} gold slots of this split are unverified: the gold "
            "passages are drafted, cross-checked and verified in MKC-365. Numbers on "
            "unverified gold are provisional."
        )
    if not scored:
        notes.append("No question of this split has a gold passage yet: no retrieval metric.")
    if not result.judged:
        notes.append(
            "Faithfulness, answer relevancy and context precision: not measured (no judge; "
            "run with --judge)."
        )
    else:
        counted = ", ".join(f"{state} {n}" for state, n in sorted(answers.items()))
        notes.append(
            "Faithfulness, answer relevancy and context precision: the mean over the "
            f"answered questions, judged by `{JUDGE_ROLE}`. Answers: {counted}."
        )
        notes.append(
            "The judge sees the passages and the record the answering model was given. "
            'Under `mkc eval e7 --judge` the answers are the product\'s "ask why", run '
            "without a decision client: the injection guard is not run, so its effect on "
            "the answers is not measured."
        )
    if result.reranked:
        fallbacks = ", ".join(f"{r} {result.rerank_fallbacks.get(r, 0)}" for r in FALLBACK_REASONS)
        notes.append(
            "Reranked: each question's hybrid pool reordered by the reranker (MKC-59) and cut "
            f"to {top}, scored like a mode; rerank_delta is reranked minus hybrid. "
            f"Rerank fallbacks that kept the hybrid order: {fallbacks}. "
            "The live delta and whether MKC_RAG_RERANK is switched on are MKC-365's."
        )
    if embedding_eur is None:
        notes.append("Spend: the query embeddings are not counted.")
    return notes


def make_embedder(settings: Settings) -> QueryEmbedder:
    """The query embedder of `mkc eval e7` (tests replace it with a fake)."""
    return ProviderEmbedder.from_settings(settings)
