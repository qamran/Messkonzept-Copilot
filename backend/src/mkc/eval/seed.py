"""Seed an eval database with the verified gold of another database (MKC-626).

Evals that write runs and drafts (E6) run on a Postgres of their own, never on production,
so their drafts never reach the review queue. That database starts empty; `seed_gold`
copies the verified, not blind concept items of the source into it, idempotent by key:
key, split, payload, drafter, verifier and draft prompt. The second opinion is not copied.
The source is only read. A payload that is not facts only stops the copy before anything
is stored (the data rule: gold holds facts and page refs only).
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from mkc.db.models import GoldItem
from mkc.gold.facts import facts_only_problems

KIND = "concept"
FIELDS = ("split", "payload", "drafted_by", "verified_by", "draft_prompt")


class SeedError(Exception):
    """The source holds gold that may not be copied; nothing was stored."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class SeedResult:
    added: int
    updated: int


def seed_gold(source: Session, target: Session) -> SeedResult:
    """Copy the source's verified drafted gold into `target` (the caller commits)."""
    rows = list(
        source.scalars(
            select(GoldItem)
            .where(
                GoldItem.kind == KIND,
                GoldItem.blind.is_(False),
                GoldItem.verified_by.is_not(None),
                GoldItem.payload.is_not(None),
            )
            .order_by(GoldItem.key)
        )
    )
    problems = [f"{r.key}: {p}" for r in rows for p in facts_only_problems(r.payload)]
    if problems:
        raise SeedError(problems)
    added = updated = 0
    for row in rows:
        held = target.scalars(
            select(GoldItem).where(
                GoldItem.kind == KIND, GoldItem.key == row.key, GoldItem.blind.is_(False)
            )
        ).one_or_none()
        if held is None:
            held = GoldItem(kind=KIND, key=row.key, blind=False)
            target.add(held)
            added += 1
        else:
            updated += 1
        for field in FIELDS:
            setattr(held, field, getattr(row, field))
    target.flush()
    return SeedResult(added=added, updated=updated)
