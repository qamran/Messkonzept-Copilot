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

MKC-595 (the user, 08.12.2026; decision 286 (8)): each concept carries `source_url`, where the
operator publishes the PDF: the `source_document` row whose `sha256` is the record's document
(the exact edition), else the allow-list URL of the record's operator (`operators.yaml`; a
restored or imported database may have no `source_document` row), else null
(`mkc.extraction.sources`, read once per request).
`GET /api/catalogue/documents/{document_hash}` (any signed-in user) serves the stored copy of
a catalogue document as `application/pdf` inline: 422 for a hash that is not 64 lower-case
hex characters, 404 for a hash no record names (no arbitrary blob is readable) and for a
document whose PDF is not stored.

A stored body that is not a `MesskonzeptDraft` (decision 141, the PR #330 review note) never
makes a route answer 500: both list routes leave it out and name it in `invalid` (record id,
concept key, document; no operator, which can't be read from a bad body), and the detail
route answers 409 naming the record, with its `body_hash` and (MKC-393, admin only) the stored
`body` as stored, so `/review` can show it and fill the revise form. A revision replaces such a
body.

MKC-288 (decisions 139 to 141), admin only (401, 403):

- `GET /api/catalogue/{record_id}`: the record with its approval and its earlier rows
  (`history`, newest first); 404 for a missing record.
- `POST /api/catalogue/{record_id}/revision` `{"body": <MesskonzeptDraft>}` with
  `If-Match: "<body_hash>"` (428 without, 412 stale): `mkc.harness.revise.revise_record`.
"""

import logging
from collections import defaultdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Response, status
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mkc.api.auth import User, require_admin, require_user
from mkc.api.review import get_blob_store
from mkc.db.models import Messkonzept
from mkc.db.session import get_engine
from mkc.extraction.draft import MesskonzeptDraft
from mkc.extraction.sources import source_links
from mkc.harness.blobs import PREFIX, BlobStore
from mkc.harness.revise import (
    Revision,
    RevisionRefused,
    document_check,
    record_detail,
    revise_record,
)

log = logging.getLogger("mkc.catalogue")

router = APIRouter(prefix="/api/catalogue", tags=["catalogue"])

Reader = Annotated[User, Depends(require_user)]
Admin = Annotated[User, Depends(require_admin)]
Store = Annotated[BlobStore, Depends(get_blob_store)]


class Cited(BaseModel):
    """One approved record and where it is printed."""

    record_id: int
    concept_key: str
    number: str
    title: str
    document: str
    page: int
    source_url: str | None
    """MKC-595: where the operator publishes the document (the exact edition, else the
    allow-list's URL), or null."""


class LbsMark(BaseModel):
    code: str
    provenance: str
    condition: str | None


class CatalogueConcept(Cited):
    lbs: list[LbsMark]


class OperatorConcepts(BaseModel):
    operator_id: str
    concepts: list[CatalogueConcept]


class InvalidRecord(BaseModel):
    """A record whose stored body is not a `MesskonzeptDraft` (decision 141)."""

    record_id: int
    concept_key: str
    document: str


class Catalogue(BaseModel):
    operators: list[OperatorConcepts]
    invalid: list[InvalidRecord]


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
    invalid: list[InvalidRecord]


def _records() -> tuple[list[tuple[str, CatalogueConcept]], list[InvalidRecord]]:
    """Every committed record as (operator, concept), ordered by record id, and the records
    whose stored body is invalid (decision 141)."""
    with Session(get_engine()) as session:
        rows = session.scalars(select(Messkonzept).order_by(Messkonzept.id)).all()
        links = source_links(session, {row.document_hash for row in rows})
    records: list[tuple[str, CatalogueConcept]] = []
    invalid: list[InvalidRecord] = []
    for row in rows:
        try:
            body = MesskonzeptDraft.model_validate(row.body)
        except ValidationError:
            log.warning("catalogue record %s has an invalid stored body; left out", row.id)
            invalid.append(InvalidRecord(record_id=row.id, concept_key=row.concept_key,
                                         document=row.document_hash))  # fmt: skip
            continue
        concept = CatalogueConcept(
            record_id=row.id,
            concept_key=row.concept_key,
            number=body.number,
            title=body.title,
            document=row.document_hash,
            page=body.source.page,
            source_url=links.url(row.document_hash, body.operator),
            lbs=[
                LbsMark(code=m.code, provenance=m.provenance, condition=m.condition)
                for m in body.lbs
            ],
        )
        records.append((body.operator, concept))
    return records, invalid


@router.get("")
def catalogue(_user: Reader) -> Catalogue:
    """The committed records per operator; operators without a record are not listed."""
    per_operator: dict[str, list[CatalogueConcept]] = defaultdict(list)
    records, invalid = _records()
    for operator, concept in records:
        per_operator[operator].append(concept)
    return Catalogue(
        operators=[
            OperatorConcepts(operator_id=operator, concepts=per_operator[operator])
            for operator in sorted(per_operator)
        ],
        invalid=invalid,
    )


@router.get("/comparison")
def comparison(_user: Reader) -> Comparison:
    """The committed records side by side by LBS code."""
    rows: dict[str, dict[str, list[RowEntry]]] = defaultdict(lambda: defaultdict(list))
    no_lbs: list[Unmarked] = []
    operators: set[str] = set()
    records, invalid = _records()
    for operator, concept in records:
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
        invalid=invalid,
    )


DocumentHash = Annotated[str, Path(pattern=r"^[0-9a-f]{64}$")]


@router.get("/documents/{document_hash}")
def document(document_hash: DocumentHash, _user: Reader, store: Store) -> Response:
    """MKC-595: the stored PDF of a catalogue document, shown inline; only a hash that a
    catalogue record names (404 otherwise, and when the PDF is not stored)."""
    with Session(get_engine()) as session:
        named = session.scalar(
            select(Messkonzept.id).where(Messkonzept.document_hash == document_hash).limit(1)
        )
    if named is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="no catalogue document")
    try:
        pdf = store.get(PREFIX + document_hash)
    except KeyError:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="the document's PDF is not stored"
        ) from None
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{document_hash[:12]}.pdf"',
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        },
    )


# --- MKC-288: one record, and its revision (admin only) -----------------------------------


class RevisionBody(BaseModel):
    """`{"body": <MesskonzeptDraft>}`: the reviser's whole revised body."""

    model_config = ConfigDict(extra="forbid")
    body: MesskonzeptDraft


def _etag(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip().removeprefix("W/").strip('"') or None


@router.get("/{record_id}")
def record(record_id: int, _admin: Admin) -> dict[str, Any]:
    """The record, its approval and its earlier rows, newest first; 409 when the stored body
    is invalid (decision 141), with the `body_hash` a revision needs and the stored `body`
    (MKC-393, decision 188)."""
    try:
        with Session(get_engine()) as session:
            detail = record_detail(session, record_id)
    except RevisionRefused as refused:
        raise HTTPException(refused.status, detail=refused.detail) from None
    try:
        MesskonzeptDraft.model_validate(detail["body"])
    except ValidationError:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={
                "message": f"catalogue record {record_id} has an invalid stored body; revise"
                " it: POST .../revision with this body_hash in If-Match",
                "record_id": record_id,
                "body_hash": detail["body_hash"],
                "body": detail["body"],
            },
        ) from None
    return detail


@router.post("/{record_id}/revision")
def revise(
    record_id: int,
    request: RevisionBody,
    admin: Admin,
    store: Store,
    if_match: Annotated[str | None, Header(max_length=200)] = None,
) -> dict[str, Any]:
    """Replace the record's body once with the admin's revision; the replaced row is kept."""
    seen = _etag(if_match)
    if seen is None:
        raise HTTPException(
            status.HTTP_428_PRECONDITION_REQUIRED, detail="the If-Match header is required"
        )
    sessions = sessionmaker(get_engine())
    revision = Revision(record_id, request.body.model_dump(mode="json"), admin.id, seen)
    try:
        return revise_record(sessions, revision, document_check(sessions, store))
    except RevisionRefused as refused:
        raise HTTPException(refused.status, detail=refused.detail) from None
