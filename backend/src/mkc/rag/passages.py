"""The quoted passages a recommendation and an answer show (MKC-51, features 72 and 73).

A leaf module: `mkc.advisor.explain` puts `LegalReasons` on the recommendation, and
`mkc.rag.answer` builds both, so this module imports nothing from `mkc.advisor`.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

Guard = Literal["clean", "flagged", "not_checked"]
"""The injection guard's verdict on a passage: `not_checked` when no guard ran or it failed
(MKC-47 review N3); a passage is never shown as clean when it was not checked."""

LegalReasonsStatus = Literal["found", "not_covered", "unavailable"]


class QuotedPassage(BaseModel):
    """A corpus passage as shown: the stored chunk text, unchanged, its short excerpt
    (MKC-394, decision 191) and its document."""

    model_config = ConfigDict(frozen=True)

    chunk_id: int
    source_id: str
    title: str
    url: str
    """The corpus document's URL: the source link."""
    source_ref: str
    quote: str
    """The stored chunk text, unchanged: the full Absatz behind "Show all"."""
    excerpt: str
    """MKC-394 (decision 191): the sentences that best match the query the passage was found
    with, at most `mkc.rag.excerpt.MAX_EXCERPT_CHARS` characters; `quote` itself when that
    fits; `""` when `quote` is blank (empty or whitespace only; MKC-490, decision 210)."""
    guard: Guard


class LegalReasons(BaseModel):
    """The legal reasons of a recommendation (feature 72).

    `found`: at least one relevant passage. `not_covered`: the search ran and found nothing
    relevant. `unavailable`: the search could not run (no embedder, or it failed); never
    shown as "not covered"."""

    model_config = ConfigDict(frozen=True)

    status: LegalReasonsStatus
    passages: list[QuotedPassage] = []
