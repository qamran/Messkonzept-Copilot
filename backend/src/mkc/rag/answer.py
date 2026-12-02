"""Legal reasons and "ask why" over the corpus (MKC-51, features 72 and 73, decisions 127-129).

Relevance (decision 128): RRF scores are rank-based, so every returned chunk has one and they
cannot say "nothing here is relevant". A retrieved chunk is relevant when the query names its
paragraph (`RetrievedChunk.named`) or its cosine to the query reaches the floor
(`MKC_RAG_MIN_COSINE`, default `DEFAULT_MIN_COSINE`). A shared word alone is not enough: the
keyword side ORs the query's terms, so a word like "gilt" matches most of a law.
"""

from mkc.rag.retriever import RetrievedChunk

DEFAULT_MIN_COSINE = 0.5
"""The default cosine floor (`Settings.rag_min_cosine`); provisional until the final eval."""


def is_relevant(chunk: RetrievedChunk, min_cosine: float) -> bool:
    """Named by the query, or a cosine at or above `min_cosine`."""
    return chunk.named or (chunk.cosine is not None and chunk.cosine >= min_cosine)
