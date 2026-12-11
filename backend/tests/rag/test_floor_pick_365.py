"""MKC-365 (MKC-51's part; the coordinator's ruling B6), red test: the RAG relevance floor is
the E7 dev sweep's pick, 0.4.

The sweep (11.12.2026, production, dev split, `--judge`) answered 10 questions at 0.3, 11 at
0.4, 10 at 0.5 and 10 at 0.6; the rule picks the floors with the most answers, so 0.4
(reports `11122026122012-e7` to `11122026123022-e7`). The default is set in one place.
"""

import pytest


def test_the_default_floor_is_the_sweeps_pick(monkeypatch: pytest.MonkeyPatch) -> None:
    from mkc.config import Settings
    from mkc.rag.answer import DEFAULT_MIN_COSINE

    monkeypatch.delenv("MKC_RAG_MIN_COSINE", raising=False)
    assert DEFAULT_MIN_COSINE == 0.4
    assert Settings().rag_min_cosine == 0.4
