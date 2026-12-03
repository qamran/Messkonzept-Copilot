"""MKC-51 (MKC-50 review): `EmbedTrace.error` withholds the provider's message.

A provider error can quote the input (a query is a user's question), so the trace keeps the
error's class and says `message withheld`, as `RetrievalTrace.error` does (decision 80). The
caller still gets the full exception.
"""

from collections.abc import Sequence
from typing import Any

import pytest

from tests.rag.test_embeddings_unit import FakeCall, _client

SECRET = "Wärmepumpe in der Musterstraße 1"


class Leaky(Exception):
    pass


def test_the_embed_trace_error_withholds_the_provider_message() -> None:
    def failing(texts: Sequence[str]) -> tuple[list[list[float]], int]:
        raise Leaky(f"bad input: {texts[0]}")

    seen: list[Any] = []
    client = _client(FakeCall(), tracers=[seen.append])
    client._factory = lambda *args: failing

    with pytest.raises(Leaky, match="Musterstraße"):
        client.embed([SECRET])

    (trace,) = seen
    assert trace.error == "Leaky: message withheld"
    assert SECRET not in repr(trace)
