"""Revise a committed catalogue record (MKC-288, decisions 139 to 141).

`revise_record` is harness code run by the admin's request, never a model tool (decision
53). The reviser's submit is the human decision (decision 99: an admin's edit); there is no
second approver. In order:

1. the record must exist (404) and its current `body_hash` must be the `If-Match` the
   reviser read (412);
2. the revised body keeps the record's key and document (decision 140 (2)): its `number`,
   `operator` and `source.document` each equal the record's own value or the value of the
   body it replaces, else 422; a revision never moves a record to another key. The key may
   be entered in `/review` when the stored body's can't be read (MKC-488, decision 207): a
   committed record's `source.page` must then be its item's page or the stored body's page
   (an imported record's page is checked against its document, below); the operator comes
   from the document row, the stored body or the item's task, else from another record of
   the same document, else from the `operator` table and the allow-list (decision 208);
3. it is facts only (decision 104) and passes `validate_draft`'s code-only rules (the
   caller's `check`, `DocumentOps.check_draft`), else 422;
4. under a row lock on the record, the hash is compared again (two revisers with one hash:
   one wins, the other gets 412), the current row is copied into `messkonzept_revision`
   with the reviser and the time, and the row is updated in place (decision 56: one row per
   record key): `body`, `body_hash`, `approved_by` (the reviser), `approved_at` (now), and
   `decision_id` cleared (the new body has no queue decision; the history row keeps it).

Every refusal changes nothing. Decision 139: the history table alone holds the revision; no
`review_decision` row is written (its `draft_id` and `item_id` are NOT NULL, and an imported
record has neither; decision 48 keeps the change additive). The advisor's rule table is never
touched: `mkc advisor rules sync` is run by hand after a revision (the runbook).
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, Messkonzept, MesskonzeptRevision, Operator
from mkc.db.models import SourceDocument as SourceDocumentRow
from mkc.extraction.operations import DocumentOps
from mkc.extraction.operators import load_operators
from mkc.extraction.render import page_size
from mkc.gold.facts import facts_only_problems
from mkc.harness.blobs import PREFIX, BlobStore
from mkc.harness.drafts import body_hash
from mkc.harness.tools import ToolEnv

IMPORTED_RUN = 0
"""`ToolEnv.run_id` for an imported record's check: it has no run. `check_draft` reads no run
(no inference call, no trace), only the document's hash."""


class RevisionRefused(Exception):
    """The revision is not made; `status` is the HTTP status, `detail` the answer."""

    def __init__(self, status: int, detail: Any) -> None:
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


@dataclass(frozen=True)
class Stored:
    """What the checks need of the record as read before the lock."""

    record_id: int
    document_hash: str
    concept_key: str
    item_id: int | None
    body: Any


Checker = Callable[[dict[str, Any], Stored], dict[str, Any]]
"""`validate_draft`'s code-only rules on the revised body: `{errors, warnings}`; it raises
`RevisionRefused` when it can't run (503 without the PDF)."""


@dataclass(frozen=True)
class Revision:
    """One revision request: the validated body (`MesskonzeptDraft` dumped as JSON), the
    reviser's Clerk `sub` and the `If-Match` hash (quotes removed)."""

    record_id: int
    body: dict[str, Any]
    revised_by: str
    if_match: str


def revise_record(
    sessions: sessionmaker[Session], revision: Revision, check: Checker
) -> dict[str, Any]:
    """Make `revision` once (see the module) and return the record's detail."""
    with sessions() as session:
        row = session.get(Messkonzept, revision.record_id)
        if row is None:
            raise RevisionRefused(404, f"no catalogue record {revision.record_id}")
        _fresh(row, revision)
        stored = Stored(row.id, row.document_hash, row.concept_key, row.item_id, row.body)
        task = _item_task(session, row.item_id)
        operators = _operators(session, row, task)
    _check_key(revision.body, stored, operators)
    if stored.item_id is not None:
        _check_page(revision.body, stored, task)
    problems = facts_only_problems(revision.body)
    if problems:
        message = "the body is not facts only (decision 104); remove the image or text block"
        raise RevisionRefused(422, {"message": message, "problems": problems})
    errors = list(check(dict(revision.body), stored).get("errors", []))
    if errors:
        message = "validate_draft finds errors in the revision; correct the body"
        raise RevisionRefused(422, {"message": message, "errors": errors})
    with sessions.begin() as session:
        row = session.scalars(
            select(Messkonzept)
            .where(Messkonzept.id == revision.record_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).first()
        if row is None:
            raise RevisionRefused(404, f"no catalogue record {revision.record_id}")
        _fresh(row, revision)
        session.add(
            MesskonzeptRevision(
                record_id=row.id, body=row.body, body_hash=row.body_hash,
                approved_by=row.approved_by, approved_at=row.approved_at, item_id=row.item_id,
                decision_id=row.decision_id, committed_at=row.committed_at,
                revised_by=revision.revised_by,
            )
        )  # fmt: skip
        row.body = revision.body
        row.body_hash = body_hash(revision.body)
        row.approved_by = revision.revised_by
        row.approved_at = func.now()  # the database's clock, as every other stamp
        row.decision_id = None
    with sessions() as session:
        return record_detail(session, revision.record_id)


def _fresh(row: Messkonzept, revision: Revision) -> None:
    if row.body_hash != revision.if_match:
        raise RevisionRefused(
            412, f"record {row.id} changed since it was read; reload it and revise again"
        )


def _document_operator(session: Session, document_hash: str) -> str | None:
    return session.scalars(
        select(SourceDocumentRow.operator_id)
        .where(SourceDocumentRow.sha256 == document_hash)
        .order_by(SourceDocumentRow.id.desc())
        .limit(1)
    ).first()


def _stored_value(body: Any, *path: str) -> Any:
    for name in path:
        if not isinstance(body, dict):
            return None
        body = body.get(name)
    return body


def _text(value: Any) -> str | None:
    """A non-empty string, else None (decision 141: stored values are read leniently)."""
    return value if isinstance(value, str) and value else None


def _page(value: Any) -> int | None:
    """A whole page of at least 1, else None (`True` is no page)."""
    ok = isinstance(value, int) and not isinstance(value, bool) and value >= 1
    return value if ok else None


def _item_task(session: Session, item_id: int | None) -> Any:
    item = session.get(Item, item_id) if item_id is not None else None
    return item.task if item is not None else None


def _operators(session: Session, row: Messkonzept, task: Any) -> list[str]:
    """Decision 208: the operators a revision may name. The record key (document hash,
    concept key) names none, so: the document row's, the stored body's and the item's task
    `operator_id`; when none of them can be read, the readable operators of the other
    records of the same document; when there is none either, every registered operator: the
    `operator` table's and the allow-list's (`operators.yaml`; a restored database may have
    no `operator` row). So a record is never left without an allowed operator while the
    allow-list names one (no invalid record needs a script)."""
    own = {
        _text(_document_operator(session, row.document_hash)),
        _text(_stored_value(row.body, "operator")),
        _text(_stored_value(task, "operator_id")),
    }
    found = sorted(o for o in own if o)
    if found:
        return found
    siblings = session.scalars(
        select(Messkonzept.body).where(
            Messkonzept.document_hash == row.document_hash, Messkonzept.id != row.id
        )
    ).all()
    found = sorted({o for o in (_text(_stored_value(b, "operator")) for b in siblings) if o})
    if found:
        return found
    registered = set(session.scalars(select(Operator.id)).all()) | set(load_operators())
    return sorted(registered)


def _refuse_key(errors: list[dict[str, str]]) -> None:
    if errors:
        raise RevisionRefused(
            422, {"message": "the revision does not match the record's key", "errors": errors}
        )


def _mismatch(name: str, value: Any, allowed: list[Any]) -> dict[str, str]:
    return {
        "code": "record_key_mismatch",
        "message": f"{name} {value!r} is not this record's ({', '.join(map(str, allowed))}); a"
        " revision never moves a record to another key or document",
    }


def _check_key(body: dict[str, Any], stored: Stored, operators: list[str]) -> None:
    """Decision 140 (2): the body keeps the record's key and document. Each field may hold
    the record's own value or the value of the body it replaces (a stored body names its
    document as the extractor wrote it, e.g. the operator id). Decision 141: the stored
    values are read leniently; only a non-empty string counts, so a list or an object in an
    invalid stored body is no allowed value (never hashed, never a 500). `operators` holds
    the allowed operators (decision 208, `_operators`). The same check serves a key entered
    in `/review` for a stored body whose key can't be read (MKC-488, decision 207)."""
    fields = (
        ("number", body.get("number"), (stored.concept_key, _stored_value(stored.body, "number"))),
        ("operator", body.get("operator"), tuple(operators)),
        (
            "source.document",
            _stored_value(body, "source", "document"),
            (stored.document_hash, _stored_value(stored.body, "source", "document")),
        ),
    )
    errors = []
    for name, value, candidates in fields:
        allowed = sorted({a for a in candidates if isinstance(a, str) and a})
        if value not in allowed:
            errors.append(_mismatch(name, value, allowed))
    _refuse_key(errors)


def _check_page(body: dict[str, Any], stored: Stored, task: Any) -> None:
    """Decision 207 (ruling B6): a committed record's `source.page` is its item's page (the
    region `validate_draft` reads) or the stored body's readable page (the form shows that
    page read-only when the key can be read); any other page is refused like a key field."""
    candidates = (
        _page(_stored_value(task, "page")),
        _page(_stored_value(stored.body, "source", "page")),
    )
    allowed = sorted({p for p in candidates if p is not None})
    value = _stored_value(body, "source", "page")
    if _page(value) not in allowed:
        _refuse_key([_mismatch("source.page", value, allowed)])


# --- the check and the detail ------------------------------------------------------------


def document_check(sessions: sessionmaker[Session], store: BlobStore) -> Checker:
    """`validate_draft`'s code-only rules on a revision, as on a queue edit. A committed
    record is checked against its item's region (its page was checked before, decision
    207); an imported record (no item) against the whole page of the body's own
    `source.page` (decision 140 (1)). 503 without the PDF; 422 for a page the document does
    not have."""

    def check(body: dict[str, Any], stored: Stored) -> dict[str, Any]:
        try:
            pdf = store.get(PREFIX + stored.document_hash)
        except KeyError:
            pdf = None
        if pdf is None:
            raise RevisionRefused(503, "the source document is unavailable; nothing revised")
        ops = DocumentOps(sessions, store)
        if stored.item_id is not None:
            with sessions() as session:
                item = session.get(Item, stored.item_id)
                run_id = item.run_id if item is not None else IMPORTED_RUN
            env = ToolEnv(run_id, stored.item_id, stored.document_hash, stored.concept_key)
            return ops.check_draft(body, env)
        page = _stored_value(body, "source", "page")
        if not isinstance(page, int) or page_size(pdf, page) is None:
            finding = {"code": "page_not_in_document",
                       "message": f"page {page} is not in the record's document"}  # fmt: skip
            raise RevisionRefused(422, {"message": finding["message"], "errors": [finding]})
        env = ToolEnv(IMPORTED_RUN, None, stored.document_hash, stored.concept_key)
        return ops.check_draft(body, env, task={"page": page})

    return check


def record_detail(session: Session, record_id: int) -> dict[str, Any]:
    """The record and its earlier rows, newest first (`GET /api/catalogue/{record_id}`).
    Raises `RevisionRefused(404)` for a missing record. The bodies are returned as stored."""
    row = session.get(Messkonzept, record_id)
    if row is None:
        raise RevisionRefused(404, f"no catalogue record {record_id}")
    earlier = session.scalars(
        select(MesskonzeptRevision)
        .where(MesskonzeptRevision.record_id == record_id)
        .order_by(MesskonzeptRevision.id.desc())
    ).all()
    return {
        "record_id": row.id,
        "document_hash": row.document_hash,
        "concept_key": row.concept_key,
        "body": row.body,
        "body_hash": row.body_hash,
        "approved_by": row.approved_by,
        "approved_at": row.approved_at,
        "history": [
            {
                "body": h.body,
                "body_hash": h.body_hash,
                "approved_by": h.approved_by,
                "approved_at": h.approved_at,
                "revised_by": h.revised_by,
                "revised_at": h.revised_at,
            }
            for h in earlier
        ],
    }
