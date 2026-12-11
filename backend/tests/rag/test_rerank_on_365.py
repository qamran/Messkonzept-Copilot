"""MKC-365 (the coordinator's decision of 11.12.2026, decision 338), red test: the reranker is
on by default.

E7 in production (11.12.2026) measured it against hybrid retrieval: test precision@1 0.167 to
1.000 and recall@5 +0.111 (`11122026123220-e7`), dev precision@1 +0.286 (`11122026123149-e7`).
By the quality-first rule (decision 336) it is switched on; `MKC_RAG_RERANK=false` still turns
it off.
"""

import pytest


def test_the_reranker_is_on_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.config import Settings

    monkeypatch.delenv("MKC_RAG_RERANK", raising=False)
    assert Settings().rag_rerank is True
    monkeypatch.setenv("MKC_RAG_RERANK", "")
    assert Settings().rag_rerank is True, "empty (as in .env.example) means the default"
    monkeypatch.setenv("MKC_RAG_RERANK", "false")
    assert Settings().rag_rerank is False
