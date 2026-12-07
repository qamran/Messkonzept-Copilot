"""MKC-521 item 3 under ruling D-7 (development agent): the reranked arm lists `rerank.v1` in
`prompt_versions` only when a rerank call happened, that is, when a pool of two or more chunks
reached the product's reranker (`rerank_strict` makes no call for fewer than two).

The pool search (`retrieve` with the pool's `k`, 20 by default) is cut to `n` chunks; the
mode searches (`k` = 5) are left as they are. The fake model counts the rerank calls.
"""

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session

from tests.eval import e7_fixtures as fx
from tests.eval.test_e7_rerank_pool import _run
from tests.rag.test_rerank import _client

dim = fx.dim
e7_engine = fx.e7_engine
e7_session = fx.e7_session
questions_file = fx.questions_file

POOL = 20


@pytest.fixture(autouse=True)
def _defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MKC_RAG_RERANK_POOL", raising=False)


def _cut_pools(monkeypatch: pytest.MonkeyPatch, n: int) -> None:
    from mkc.rag.retriever import retrieve as real

    def retrieve(question: str, k: int, **kwargs: Any) -> Any:
        found = real(question, k, **kwargs)
        return found[:n] if k == POOL else found

    monkeypatch.setattr("mkc.eval.e7.retrieve", retrieve)


@pytest.mark.parametrize(("n", "listed"), [(0, False), (1, False), (2, True)])
def test_the_reranked_arm_lists_rerank_v1_only_after_a_call(
    e7_session: Session,
    questions_file: Path,
    dim: int,
    monkeypatch: pytest.MonkeyPatch,
    n: int,
    listed: bool,
) -> None:
    from mkc.eval import e7

    _cut_pools(monkeypatch, n)
    client, model = _client(lambda ids: ids)
    result = _run(e7_session, questions_file, dim, e7.model_reranker(client))
    assert bool(model.seen) is listed, "a rerank call is made exactly when a pool has two"
    assert ("rerank.v1" in result.prompt_versions) is listed
