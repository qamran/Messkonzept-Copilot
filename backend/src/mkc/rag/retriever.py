"""The hybrid retriever (MKC-50, feature 71, decisions 79 and 80).

`retrieve(query, k)` asks up to three sides and fuses their rankings with reciprocal rank
fusion:

- **Keyword:** Postgres full-text search on `chunk.tsv` with the `german` configuration (the
  one `chunk.tsv` is built with, so "Wärmepumpen" finds "Wärmepumpe"). The query is plain
  text: `plainto_tsquery` reads no operators, and its terms are ORed, so a question in words
  finds every chunk that shares a term; `ts_rank` puts the chunks with more terms first. A
  paragraph reference like "§ 14a" or a decision number like "BK6-22-300" is a term, which
  is what the vector side is weak at.
- **Vector:** the query's embedding (`embed_query`, with the model's query instruction)
  against `chunk.embedding` by cosine distance.
- **Reference:** when the query names a paragraph (`§ 14a`, `§ 14a Abs. 1`), the chunks of
  that paragraph by their `source_ref`, the named Absatz first. With the terms ORed, the other
  words of "Was regelt § 14a Abs. 1?" match other paragraphs too, and the vector side is weak
  at numbers; this side keeps the named paragraph in the result. MKC-57 (decision 256): a law
  named with the paragraph ("§ 3 EEG", "MsbG § 3", "§ 14a Abs. 1 EnWG") scopes that
  reference to the law's sources (`LAW_SOURCES`); a bare "§ 3" matches every law's § 3.

Each side looks at up to `CANDIDATES` chunks; ties go to the lower chunk id everywhere, so
the result is deterministic. A chunk's text is untrusted data: a prompt takes it only
through `RetrievedChunk.as_prompt_data()`, never `text` directly (MKC-51).

Tracing: one `RetrievalTrace` per call (latency of the whole call, embedding included, and
counts; never the query text) to each hook, and one log line. `Tracer.span_retrieval` is the
hook that writes it to `run_log` and Langfuse when the call has a run scope.
"""

import json
import logging
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session
from sqlalchemy.types import BigInteger, Text

from mkc.models.client import TraceScope
from mkc.rag.embeddings import QueryEmbedder

log = logging.getLogger(__name__)

RRF_K = 60
"""The constant of reciprocal rank fusion (Cormack et al. 2009): score = sum 1 / (RRF_K + rank)."""

MAX_K = 20
"""The most chunks one call returns."""

CANDIDATES = 50
"""How many chunks each side ranks before fusion (at least `MAX_K`)."""

MODES = ("hybrid", "vector", "keyword")
"""MKC-52 (E7): `hybrid` fuses every side (the default, what the product uses); `vector` and
`keyword` rank by that one side alone, without the reference side, so an evaluation can
compare them."""

PASSAGE_OPEN = "<retrieved_passage>"
PASSAGE_CLOSE = "</retrieved_passage>"

_KEYWORD = text(
    """
    WITH q AS (
        SELECT replace(plainto_tsquery('german'::regconfig, :query)::text, ' & ', ' | ')::tsquery
            AS terms
    )
    SELECT chunk.id
    FROM chunk, q
    WHERE chunk.tsv @@ q.terms
    ORDER BY ts_rank(chunk.tsv, q.terms) DESC, chunk.id
    LIMIT :limit
    """
)
_VECTOR = text(
    "SELECT id FROM chunk ORDER BY embedding <=> CAST(:vector AS vector), id LIMIT :limit"
)
_REFERENCE = text(
    """
    SELECT chunk.id FROM chunk JOIN corpus_document ON corpus_document.id = chunk.document_id
    WHERE chunk.source_ref = ANY(:paragraphs) OR chunk.source_ref LIKE ANY(:prefixes)
        OR corpus_document.source_id || :sep || chunk.source_ref LIKE ANY(:scoped)
    ORDER BY chunk.source_ref = ANY(:absaetze)
        OR corpus_document.source_id || :sep || chunk.source_ref LIKE ANY(:scoped_absaetze) DESC,
        chunk.id
    LIMIT :limit
    """
).bindparams(
    bindparam("paragraphs", type_=ARRAY(Text)),
    bindparam("prefixes", type_=ARRAY(Text)),
    bindparam("absaetze", type_=ARRAY(Text)),
    bindparam("scoped", type_=ARRAY(Text)),
    bindparam("scoped_absaetze", type_=ARRAY(Text)),
)
_SEP = "\n"
"""Between a source id and a `source_ref` in a scoped pattern; neither ever holds one."""

LAW_SOURCES: dict[str, str] = {"EEG": "eeg", "EnWG": "enwg", "MsbG": "msbg"}
"""MKC-57 (decision 256): a law's name -> the id stem of its sources in the sources file. A
source belongs to the law when its id is the stem or starts with "<stem>-" (`eeg-9`,
`enwg-14a`, `msbg`); source ids hold only `a-z`, `0-9` and `-`, so no LIKE wildcard."""

_LAW = "|".join(LAW_SOURCES)
_NUMBER = r"\d+[a-z]?"
_PARAGRAPH_REF = re.compile(
    rf"(?:(?<![\w-])(?i:({_LAW}))\s*)?§§?\s*({_NUMBER})\b"
    rf"(?:\s*Abs(?:atz|\.)?\s*({_NUMBER})\b)?"
    rf"(?:(?:\s*(?:Satz|Nr\.|Nummer)\s*{_NUMBER}\b)*\s+(?i:({_LAW}))(?![\w-]))?"
)
"""A paragraph reference in a query, as `mkc.rag.chunking` writes `source_ref`, with the law
named right before the `§` or right after the reference (after an Absatz, Satz or Nummer).
The name is a whole word on both sides: no letter, digit, `_` or `-` joins it, so
"EEG-Umlage § 3", "§ 3 EEG-Umlage" and "AltEEG § 3" name no law (MKC-57, D-57-18)."""
_LAW_NAMES = {law.casefold(): law for law in LAW_SOURCES}


@dataclass(frozen=True)
class ParagraphRef:
    """One reference a query names (MKC-57)."""

    law: str | None
    """The law named with it, as in `LAW_SOURCES`; None for a bare reference."""
    number: str
    absatz: str | None


def paragraph_refs(query: str) -> list[ParagraphRef]:
    """The paragraph references `query` names, in order; a law named before the `§` wins over
    one named after the reference."""
    return [
        ParagraphRef(
            law=_LAW_NAMES[(before or after).casefold()] if before or after else None,
            number=number,
            absatz=absatz or None,
        )
        for before, number, absatz, after in _PARAGRAPH_REF.findall(query)
    ]


_ROWS = text(
    "SELECT id, source_ref, text, 1 - (embedding <=> CAST(:vector AS vector)) AS cosine "
    "FROM chunk WHERE id = ANY(:ids)"
).bindparams(bindparam("ids", type_=ARRAY(BigInteger)))


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: int
    score: float
    """The RRF score (not normalised)."""
    source_ref: str
    text: str
    """The stored chunk text, unchanged. Untrusted: use `as_prompt_data()` in a prompt."""
    flagged: bool | None = False
    """MKC-47: the injection guard flagged this text (`retrieve(..., guard=...)`). A flagged
    chunk is kept, for a human to see (design section 10); MKC-51 shows it. None: the guard
    raised for this chunk, so it was not checked (MKC-47 review N3), never shown as clean.
    Without a guard it stays False: the caller knows no guard ran."""
    cosine: float | None = None
    """MKC-51 (decision 128): the chunk's cosine similarity to the query vector; None when
    the chunk has no embedding."""
    named: bool = False
    """MKC-51 (decision 128): the query names this chunk's paragraph (the reference side)."""

    def as_prompt_data(self) -> str:
        """The chunk as untrusted data for a prompt: one `<retrieved_passage>` tag around JSON
        with no `<` or `>`, so nothing in the text or reference can close the wrapper."""
        body = json.dumps(
            {"chunk_id": self.chunk_id, "source_ref": self.source_ref, "text": self.text},
            ensure_ascii=False,
        )
        return PASSAGE_OPEN + body.replace("<", "\\u003c").replace(">", "\\u003e") + PASSAGE_CLOSE


@dataclass(frozen=True)
class RetrievalTrace:
    """One `retrieve` call, as the trace hooks see it. Counts only: never the query text."""

    latency_ms: int
    k: int
    query_chars: int
    returned: int
    keyword_hits: int
    vector_hits: int
    error: str | None
    """`<Class>: SQLSTATE <code>` or `<Class>: message withheld` when the call failed (then
    `returned == 0`); never the message, which can quote the query."""
    scope: TraceScope | None = None
    reference_hits: int = 0
    """Chunks of a paragraph the query names (0 when it names none)."""


RetrievalTracer = Callable[[RetrievalTrace], None]


def rrf_merge(rankings: Sequence[Sequence[int]], *, rrf_k: int = RRF_K) -> list[tuple[int, float]]:
    """Reciprocal rank fusion: (chunk id, score), highest first, ties to the lower id."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (rrf_k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def retrieve(
    query: str,
    k: int = 5,
    *,
    session: Session,
    embedder: QueryEmbedder,
    tracers: Sequence[RetrievalTracer] = (),
    scope: TraceScope | None = None,
    guard: Callable[[str], bool] | None = None,
    mode: str = "hybrid",
) -> list[RetrievedChunk]:
    """The `k` chunks that best match `query`, best first. `ValueError` for `k` outside
    1..`MAX_K`, a blank query or a `mode` that is not one of `MODES`, before anything runs
    (and untraced).

    MKC-52: `mode` picks the sides (`MODES`). A single mode runs only its own side's search
    (the trace counts the others as 0); the query is still embedded, for each chunk's
    `cosine`.

    MKC-47: with `guard` (True = flagged; e.g. `mkc.decision.wiring.guard_text` bound to a
    decision client), each returned chunk's text is screened once and flagged chunks are
    marked, kept in place: never dropped."""
    if not 1 <= k <= MAX_K:
        raise ValueError(f"k must be between 1 and {MAX_K}, not {k}")
    if not query.strip():
        raise ValueError("the query is blank")
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, not {mode!r}")
    start = time.perf_counter()
    keyword: list[int] = []
    vector: list[int] = []
    reference: list[int] = []
    found: list[RetrievedChunk] = []
    error: str | None = None
    try:
        query_vector = embedder.embed_query(query)
        if mode != "vector":
            keyword = list(session.scalars(_KEYWORD, {"query": query, "limit": CANDIDATES}))
        if mode != "keyword":
            vector = list(
                session.scalars(
                    _VECTOR, {"vector": _vector_text(query_vector), "limit": CANDIDATES}
                )
            )
        if mode == "hybrid":
            reference = _reference_ranking(session, query)
        found = _chunks(
            session, rrf_merge([keyword, vector, reference])[:k], query_vector, set(reference)
        )
    except Exception as exc:
        error = _error(exc)
        raise
    finally:
        _trace(
            RetrievalTrace(
                latency_ms=round((time.perf_counter() - start) * 1000),
                k=k,
                query_chars=len(query),
                returned=len(found),
                keyword_hits=len(keyword),
                vector_hits=len(vector),
                error=error,
                scope=scope,
                reference_hits=len(reference),
            ),
            tracers,
        )
    if guard is not None:
        found = [replace(chunk, flagged=screen(guard, chunk.text)) for chunk in found]
    return found


def screen(guard: Callable[[str], bool], text: str) -> bool | None:
    """The guard's verdict, or None when it raises (a decision provider outage): the chunk
    is kept, marked not checked, and the retrieval goes on (MKC-47 review N3)."""
    try:
        return guard(text)
    except Exception as exc:
        log.warning("retrieval guard failed: %s", type(exc).__name__)
        return None


def _reference_ranking(session: Session, query: str) -> list[int]:
    """The chunks of each paragraph the query names, the named Absätze first. A reference
    with a law matches only that law's sources (decision 256)."""
    paragraphs: list[str] = []
    absaetze: list[str] = []
    scoped: list[str] = []
    scoped_absaetze: list[str] = []
    refs = paragraph_refs(query)
    for ref in refs:
        paragraph = f"§ {ref.number}"
        absatz = None if ref.absatz is None else f"{paragraph} Abs. {ref.absatz}"
        if ref.law is None:
            paragraphs.append(paragraph)
            absaetze += [] if absatz is None else [absatz]
            continue
        stem = LAW_SOURCES[ref.law]
        for source in (stem, f"{stem}-%"):
            scoped += [f"{source}{_SEP}{paragraph}", f"{source}{_SEP}{paragraph} Abs. %"]
            scoped_absaetze += [] if absatz is None else [f"{source}{_SEP}{absatz}"]
    if not refs:
        return []
    params = {
        "paragraphs": paragraphs,
        "prefixes": [f"{p} Abs. %" for p in paragraphs],
        "absaetze": absaetze,
        "scoped": scoped,
        "scoped_absaetze": scoped_absaetze,
        "sep": _SEP,
        "limit": CANDIDATES,
    }
    return list(session.scalars(_REFERENCE, params))


def _error(exc: Exception) -> str:
    """`<Class>: …` without the message: a SQLAlchemy error quotes the statement's parameters
    (the query), and a provider or tsquery error can quote the input. The SQLSTATE of a
    database error is kept; the caller still gets the full exception."""
    code = getattr(getattr(exc, "orig", None), "sqlstate", None)
    return f"{type(exc).__name__}: " + (f"SQLSTATE {code}" if code else "message withheld")


def _vector_text(vector: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(x)) for x in vector) + "]"


def _chunks(
    session: Session,
    merged: list[tuple[int, float]],
    query_vector: Sequence[float],
    named: set[int],
) -> list[RetrievedChunk]:
    if not merged:
        return []
    params = {"ids": [i for i, _ in merged], "vector": _vector_text(query_vector)}
    rows = {row.id: row for row in session.execute(_ROWS, params)}
    return [
        RetrievedChunk(
            chunk_id=i,
            score=score,
            source_ref=rows[i].source_ref,
            text=rows[i].text,
            cosine=None if rows[i].cosine is None else float(rows[i].cosine),
            named=i in named,
        )
        for i, score in merged
    ]


def _trace(trace: RetrievalTrace, tracers: Sequence[RetrievalTracer]) -> None:
    """One log line (counts and the error class only), then each hook; a hook that raises is
    logged and skipped."""
    error_class = None if trace.error is None else trace.error.split(":", 1)[0]
    log.info(
        "retrieval latency_ms=%d k=%d query_chars=%d returned=%d keyword_hits=%d "
        "vector_hits=%d reference_hits=%d run_id=%s error=%s",
        trace.latency_ms, trace.k, trace.query_chars, trace.returned, trace.keyword_hits,
        trace.vector_hits, trace.reference_hits,
        None if trace.scope is None else trace.scope.run_id, error_class,
    )  # fmt: skip
    for tracer in tracers:
        try:
            tracer(trace)
        except Exception:
            log.exception("retrieval trace hook failed")
