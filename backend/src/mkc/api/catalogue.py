"""The catalogue and comparison view (MKC-41, feature 59; decisions 118 and 119).

Read-only routes over the approved catalogue (`messkonzept`, MKC-30), for any signed-in user
(401 without a token; MKC-43 makes them public). GET only; no model call.

- `GET /api/catalogue`: the committed records per operator. Only operators with a record are
  listed, sorted by id; the operator is the record body's `operator`.
- `GET /api/catalogue/comparison`: the same records side by side by LBS code, one row per
  distinct code, sorted by code. Each entry keeps its own concept's provenance (`stated` or
  `inferred`), never the row's; a concept with two codes is in two rows; the concepts
  without a code are listed apart in `no_lbs`. Rows come from the data, never a fixed pairing.

A record's `document` is its `document_hash` column (as the advisor's citations), its `page`
the body's `source.page`. The approver (`approved_by`) is never sent.
"""

from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from mkc.api.auth import User, require_user
from mkc.db.models import Messkonzept
from mkc.db.session import get_engine
from mkc.extraction.draft import MesskonzeptDraft

router = APIRouter(prefix="/api/catalogue", tags=["catalogue"])

Reader = Annotated[User, Depends(require_user)]


class Cited(BaseModel):
    """One approved record and where it is printed."""

    record_id: int
    concept_key: str
    number: str
    title: str
    document: str
    page: int


class LbsMark(BaseModel):
    code: str
    provenance: str
    condition: str | None


class CatalogueConcept(Cited):
    lbs: list[LbsMark]


class OperatorConcepts(BaseModel):
    operator_id: str
    concepts: list[CatalogueConcept]


class Catalogue(BaseModel):
    operators: list[OperatorConcepts]


class RowEntry(Cited):
    provenance: str
    condition: str | None


class ComparisonRow(BaseModel):
    code: str
    by_operator: dict[str, list[RowEntry]]


class Unmarked(Cited):
    operator_id: str


class Comparison(BaseModel):
    operators: list[str]
    rows: list[ComparisonRow]
    no_lbs: list[Unmarked]


def _records() -> list[tuple[str, CatalogueConcept]]:
    """Every committed record as (operator, concept), ordered by record id."""
    with Session(get_engine()) as session:
        rows = session.scalars(select(Messkonzept).order_by(Messkonzept.id)).all()
    records: list[tuple[str, CatalogueConcept]] = []
    for row in rows:
        body = MesskonzeptDraft.model_validate(row.body)
        concept = CatalogueConcept(
            record_id=row.id,
            concept_key=row.concept_key,
            number=body.number,
            title=body.title,
            document=row.document_hash,
            page=body.source.page,
            lbs=[
                LbsMark(code=m.code, provenance=m.provenance, condition=m.condition)
                for m in body.lbs
            ],
        )
        records.append((body.operator, concept))
    return records


@router.get("")
def catalogue(_user: Reader) -> Catalogue:
    """The committed records per operator; operators without a record are not listed."""
    per_operator: dict[str, list[CatalogueConcept]] = defaultdict(list)
    for operator, concept in _records():
        per_operator[operator].append(concept)
    return Catalogue(
        operators=[
            OperatorConcepts(operator_id=operator, concepts=per_operator[operator])
            for operator in sorted(per_operator)
        ]
    )


@router.get("/comparison")
def comparison(_user: Reader) -> Comparison:
    """The committed records side by side by LBS code."""
    rows: dict[str, dict[str, list[RowEntry]]] = defaultdict(lambda: defaultdict(list))
    no_lbs: list[Unmarked] = []
    operators: set[str] = set()
    for operator, concept in _records():
        operators.add(operator)
        cited = concept.model_dump(exclude={"lbs"})
        if not concept.lbs:
            no_lbs.append(Unmarked(operator_id=operator, **cited))
        for mark in concept.lbs:
            rows[mark.code][operator].append(
                RowEntry(provenance=mark.provenance, condition=mark.condition, **cited)
            )
    return Comparison(
        operators=sorted(operators),
        rows=[ComparisonRow(code=code, by_operator=dict(rows[code])) for code in sorted(rows)],
        no_lbs=no_lbs,
    )
