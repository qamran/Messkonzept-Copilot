"""MKC-41 (feature 59): synthetic catalogue records and the app for the catalogue route tests.

All records are synthetic (titles, codes and pages are made up; no PDF, no real data). The
operator ids are the catalogue's (`stromnetz-berlin`, `sachsennetze`) plus a fictional third
one (`musterstadt-netz`) that no config names, so a view built from the data must show it.

- `Rec` describes one record; `seed` stores records as committed `messkonzept` rows (as
  `mkc.harness.commit` or an import leaves them) and returns their ids in order.
- The record's `document_hash` column (`HASH[operator]`) differs from the body's
  `source.document` (`BODY_DOC`): a citation names the column, as the advisor's
  `check_citations` does (MKC-38), plus the body's `source.page`.
- `client` builds the API over the test database with the Clerk test key of
  `tests.advisor.test_rules_api` (`user()` is a signed-in user without the admin role).
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from mkc.api.app import create_app
from mkc.config import Settings
from mkc.db.models import Messkonzept
from mkc.extraction.draft import MesskonzeptDraft
from mkc.harness.drafts import body_hash
from tests.advisor.test_rules_api import ISSUER, KEY, ORIGIN

CATALOGUE = "/api/catalogue"
COMPARISON = "/api/catalogue/comparison"

BERLIN = "stromnetz-berlin"
SACHSEN = "sachsennetze"
MUSTER = "musterstadt-netz"
"""A fictional third operator: not in `operators.yaml`, so only the data can name it."""

HASH = {BERLIN: "b" * 64, SACHSEN: "5" * 64, MUSTER: "7" * 64}
"""The `document_hash` column per operator."""
BODY_DOC = "d" * 64
"""Every body's `source.document`; never the citation's document."""
AT = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)

# Synthetic 13-digit codes (format of `Lbs.code`).
CODE_A = "9991000000017"
CODE_B = "9991000000025"
CODE_C = "9991000000033"
CODE_D = "9991000000041"
CODE_F = "9991000000058"
CODE_G = "9991000000066"
CODE_H = "9991000000074"
CODE_PENDING = "9991000000999"
CONDITION = "mit gemessener Erzeugung"

Mark = tuple[str, str, str | None]
"""One LBS entry of a record: (code, provenance, condition)."""


@dataclass(frozen=True)
class Rec:
    operator: str
    number: str
    title: str
    page: int
    lbs: Sequence[Mark] = field(default_factory=tuple)

    @property
    def concept_key(self) -> str:
        return self.number  # the catalogue stores the bare number (MKC-30)

    def body(self) -> dict[str, Any]:
        body = {
            "operator": self.operator,
            "number": self.number,
            "title": self.title,
            "applications": ["synthetic application"],
            "meters": [
                {
                    "label": "Z1",
                    "purpose": "Bezug",
                    "directions": ["Bezug"],
                    "upstream": None,
                    "types": [],
                }
            ],
            "components": [],
            "formulas": [],
            "lbs": [
                {"code": c, "condition": cond, "provenance": p, "rationale": "synthetic"}
                for c, p, cond in self.lbs
            ],
            "footnotes": [],
            "source": {"document": BODY_DOC, "page": self.page},
        }
        MesskonzeptDraft.model_validate(body)  # the fixture is a valid draft body
        return body


# --- dataset A: the "Berlin 4.4 ≈ SachsenNetze 3-5" case and its neighbours ----------------

B44 = Rec(BERLIN, "4.4", "Synthetic PV surplus with battery", 12, [(CODE_A, "stated", None)])
S35 = Rec(SACHSEN, "3-5", "Synthetic PV and storage", 6, [(CODE_A, "inferred", None)])
B11 = Rec(
    BERLIN, "1.1", "Synthetic two-code concept", 3,
    [(CODE_B, "stated", None), (CODE_C, "stated", CONDITION)],
)  # fmt: skip
B21 = Rec(BERLIN, "2.1", "Synthetic sibling of 1.1", 5, [(CODE_B, "inferred", None)])
B1 = Rec(BERLIN, "1", "Synthetic plain supply", 2, [(CODE_D, "stated", None)])
S1 = Rec(SACHSEN, "1", "Synthetic concept without a code", 1, [])
DATASET_A = (B44, S35, B11, B21, B1, S1)

# --- dataset B: other numbers, other codes, a third operator -------------------------------

B21_F = Rec(BERLIN, "2.1", "Synthetic shared supply", 5, [(CODE_F, "stated", None)])
MA2_F = Rec(MUSTER, "A-2", "Synthetic Musterstadt supply", 9, [(CODE_F, "inferred", None)])
B44_G = Rec(BERLIN, "4.4", "Synthetic Berlin-only concept", 12, [(CODE_G, "stated", None)])
S35_H = Rec(SACHSEN, "3-5", "Synthetic Sachsen-only concept", 6, [(CODE_H, "stated", None)])
DATASET_B = (B21_F, MA2_F, B44_G, S35_H)


def seed(sessions: sessionmaker[Session], records: Sequence[Rec]) -> list[int]:
    """Store `records` as committed catalogue rows; return their ids in order."""
    ids: list[int] = []
    with sessions.begin() as session:
        for rec in records:
            body = rec.body()
            row = Messkonzept(
                document_hash=HASH[rec.operator],
                concept_key=rec.concept_key,
                body=body,
                body_hash=body_hash(body),
                approved_by="user_synthetic_approver",
                approved_at=AT,
            )
            session.add(row)
            session.flush()
            ids.append(row.id)
    return ids


def client() -> TestClient:
    """The app over the test database (the caller's `engine` fixture emptied it)."""
    settings = Settings(clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN])
    return TestClient(create_app(settings, key_resolver=lambda _t: KEY.public_key()))
