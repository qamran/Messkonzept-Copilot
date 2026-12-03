"""The query embedder as a FastAPI dependency (MKC-51, MKC-47 review N7).

A leaf module: `mkc.advisor.api` (the recommendation's legal reasons) and `mkc.api.why` both
depend on it, and `mkc.api.why` also depends on `mkc.advisor.api`; `get_model_client` is
imported inside the function so neither import goes in a circle. `mkc.api.why` re-exports
`get_query_embedder` (the name tests replace).
"""

import logging
from typing import Annotated

from fastapi import Depends, Request

from mkc.config import Settings, get_settings
from mkc.rag.embeddings import ProviderEmbedder, QueryEmbedder

log = logging.getLogger("mkc.rag")


def get_query_embedder(
    request: Request, settings: Annotated[Settings, Depends(get_settings)]
) -> QueryEmbedder | None:
    """The configured query embedder, built with `ProviderEmbedder.from_settings` (N7: its
    provider errors are classified). None when it cannot be built, and None while a test
    replaces `get_model_client` (as `get_decision_client` does, MKC-47), so a test never
    reaches an embedding provider. Any build error gives None, not only a `ModelError`
    (MKC-367, decision 137): the recommend route then shows `unavailable` legal reasons and
    the "why" route answers 503."""
    from mkc.advisor.api import get_model_client

    if get_model_client in request.app.dependency_overrides:
        return None
    try:
        return ProviderEmbedder.from_settings(settings)
    except Exception as error:  # MKC-367: any build error, logged by class only
        log.warning("query embedder unavailable: %s", type(error).__name__)
        return None
