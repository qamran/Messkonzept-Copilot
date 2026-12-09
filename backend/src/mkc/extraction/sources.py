"""Where an operator publishes a catalogue document (MKC-595, decision 286 (8)).

`source_links(session, hashes)` reads, once, the URL of every fetched edition among `hashes`
(`source_document.sha256`; the latest row wins) and, when there is a hash at all, the
allow-list (`operators.yaml`). `SourceLinks.url(document_hash, operator_id)` is the exact
edition's URL, else the operator's allow-list URL (a restored or imported database may have
no `source_document` row), else None. Read-only: no fetch, no model call.
"""

import logging
from collections.abc import Collection
from dataclasses import dataclass, field

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from mkc.db.models import SourceDocument
from mkc.extraction.operators import load_operators

log = logging.getLogger("mkc.sources")


@dataclass(frozen=True)
class SourceLinks:
    editions: dict[str, str] = field(default_factory=dict)
    """Document hash -> the URL that edition was fetched from."""
    allow_list: dict[str, str] = field(default_factory=dict)
    """Operator id -> the allow-list URL."""

    def url(self, document_hash: str, operator_id: str) -> str | None:
        return self.editions.get(document_hash) or self.allow_list.get(operator_id)


def source_links(session: Session, hashes: Collection[str]) -> SourceLinks:
    """The links for `hashes`, in one query and one read of the allow-list."""
    if not hashes:
        return SourceLinks()
    found = session.execute(
        select(SourceDocument.sha256, SourceDocument.url)
        .where(SourceDocument.sha256.in_(set(hashes)))
        .order_by(SourceDocument.id)
    ).all()
    return SourceLinks({sha256: url for sha256, url in found}, _allow_list())


def _allow_list() -> dict[str, str]:
    """Each operator's URL from `operators.yaml`; none when the file can't be read (the
    caller still answers, only without these links)."""
    try:
        return {op.id: op.url for op in load_operators().values()}
    except (OSError, ValueError, yaml.YAMLError) as error:
        log.warning("operator allow-list unreadable, no source links: %s", type(error).__name__)
        return {}
