"""The reranker behind a switch (MKC-59, feature 81, decisions 225 and 226; amends decision 23).

`rerank(query, chunks, *, client)` orders the hybrid retriever's candidates with one structured
model call (role `rerank`, schema `Reranking`, prompt `rerank.v1`). The system message is the
prompt's fixed System section; the query and each passage go into the user message as data,
each passage only as `RetrievedChunk.as_prompt_data()`. No local model: the call goes through
`ModelClient` like every other.

Whatever the model returns, the result is a permutation of the candidates: the ids it names
that are candidates, each once, in its order, then the candidates it left out in their hybrid
order. Fewer than two candidates need no call.

Two layers (decision 226):

- `rerank_strict` raises the call's `ModelError` (a reply that does not fit the schema is one
  too). E7 uses it: a transient error or a bad reply falls back and is counted by reason, a
  replay miss or a setup error stops the run (ruling D13).
- `rerank` never raises a `ModelError`: it logs one warning naming the error's class (never
  the query, which a message could quote) and gives the hybrid order back. The product path
  uses it, so a failed rerank never fails the answer.

Where it sits (decision 225): `mkc.rag.answer.answer_why_sourced`, with `MKC_RAG_RERANK` on,
fetches a pool of `MKC_RAG_RERANK_POOL` candidates (at least k), reranks them, cuts the result
to k and only then applies the relevance floor. Off, nothing changes: no pool, no call.
`retrieve()` itself never reranks.
"""

import logging
from collections.abc import Sequence

from pydantic import BaseModel, Field, ValidationError

from mkc.models.client import ModelClient
from mkc.models.types import Message, ModelError, Role
from mkc.rag.answer import Prompt, _data, load_prompt
from mkc.rag.retriever import RetrievedChunk

log = logging.getLogger(__name__)

RERANK_ROLE: Role = "rerank"
RERANK_PROMPT = "rerank.v1"


class Reranking(BaseModel):
    """The model's order of the passages, as a tool call. The code makes it a permutation."""

    chunk_ids: list[int] = Field(
        description="the chunk_id of every passage, the most useful for the question first"
    )


def build_messages(query: str, chunks: Sequence[RetrievedChunk], prompt: Prompt) -> list[Message]:
    """The fixed System section as the system message; the query and the passages as data in
    the user message, the passages in their hybrid order."""
    lines = [prompt.instruction, _data("question", query)]
    lines += [chunk.as_prompt_data() for chunk in chunks]
    return [
        Message(role="system", content=prompt.system),
        Message(role="user", content="\n\n".join(lines)),
    ]


def permutation(chunks: Sequence[RetrievedChunk], ids: Sequence[int]) -> list[RetrievedChunk]:
    """`chunks` in the order of `ids`: each known id once, in its order, then the chunks
    `ids` left out, in their own order. Unknown and repeated ids are skipped."""
    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    first = [by_id[i] for i in dict.fromkeys(ids) if i in by_id]
    named = {chunk.chunk_id for chunk in first}
    return first + [chunk for chunk in chunks if chunk.chunk_id not in named]


def rerank_strict(
    query: str,
    chunks: Sequence[RetrievedChunk],
    *,
    client: ModelClient,
    prompt: Prompt | None = None,
) -> list[RetrievedChunk]:
    """`chunks` in the model's order (one call; fewer than two chunks: none). Raises the
    call's `ModelError`; a reply that does not fit `Reranking` is a `ModelError` too.
    `prompt` is the loaded `rerank.v1` (read here when None)."""
    if len(chunks) < 2:
        return list(chunks)
    prompt = load_prompt(RERANK_PROMPT) if prompt is None else prompt
    reply = client.chat_structured(RERANK_ROLE, build_messages(query, chunks, prompt), Reranking)
    try:
        order = Reranking.model_validate(reply.parsed)
    except ValidationError as error:
        raise ModelError("the rerank reply does not fit the schema") from error
    return permutation(chunks, order.chunk_ids)


def rerank(
    query: str,
    chunks: Sequence[RetrievedChunk],
    *,
    client: ModelClient,
    prompt: Prompt | None = None,
) -> list[RetrievedChunk]:
    """`rerank_strict`, except that a `ModelError` gives `chunks` back in their hybrid order,
    with one warning naming the error's class only."""
    try:
        return rerank_strict(query, chunks, client=client, prompt=prompt)
    except ModelError as error:
        log.warning("rerank failed, the hybrid order is kept: %s", type(error).__name__)
        return list(chunks)
