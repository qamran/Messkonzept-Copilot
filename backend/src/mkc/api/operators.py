"""The "Operators and sources" page's API (MKC-595.15, issue #610, decision 288).

`GET /api/operators`, any signed-in user (401 without a token): one entry per operator of
`operators.yaml` (`operators_path()`, read per request, so `MKC_OPERATORS_FILE` applies), in
file order. Each entry has the file's `id`, `name`, `voltage_level`, `url` (as `source_url`)
and `allowed_hosts`, the optional edition facts (`edition`, `pages`, `concepts`,
`checked_by`, `note`; null when missing), whether a segmenter exists (`SEGMENTERS`), the
approved catalogue rows whose body names the operator (`records`), the fetched
`source_document` with the highest edition (`latest_document`) and the newest run with an
item for the operator (`last_run`, as `GET /api/runs` names a run's operator).

Read only: GET only, plain selects; no fetch, no `operator` upsert, no model call.
"""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mkc.api.auth import User, require_user
from mkc.db.models import Item, Messkonzept, Run, SourceDocument
from mkc.db.session import get_engine
from mkc.extraction.operators import load_operator_facts, load_operators
from mkc.extraction.segment import SEGMENTERS

router = APIRouter(prefix="/api/operators", tags=["operators"])

Reader = Annotated[User, Depends(require_user)]


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _records(session: Session) -> dict[str, int]:
    operator = Messkonzept.body["operator"].astext
    rows = session.execute(select(operator, func.count(Messkonzept.id)).group_by(operator))
    return {str(op): n for op, n in rows if op is not None}


def _latest_documents(session: Session) -> dict[str, dict[str, Any]]:
    newest = (
        select(SourceDocument.operator_id, func.max(SourceDocument.edition).label("edition"))
        .group_by(SourceDocument.operator_id)
        .subquery()
    )
    rows = session.execute(
        select(SourceDocument.operator_id, SourceDocument.sha256, SourceDocument.fetched_at).join(
            newest,
            (SourceDocument.operator_id == newest.c.operator_id)
            & (SourceDocument.edition == newest.c.edition),
        )
    )
    return {
        op: {"document_hash": sha256, "fetched_at": _iso(fetched_at)}
        for op, sha256, fetched_at in rows
    }


def _last_runs(session: Session) -> dict[str, dict[str, Any]]:
    operator = Item.task["operator_id"].astext
    newest = (
        select(operator.label("operator"), func.max(Item.run_id).label("run_id"))
        .group_by(operator)
        .subquery()
    )
    rows = session.execute(
        select(newest.c.operator, Run.id, Run.state, Run.started_at).join(
            Run, Run.id == newest.c.run_id
        )
    )
    return {
        str(op): {"id": run_id, "state": state, "started_at": _iso(started_at)}
        for op, run_id, state, started_at in rows
        if op is not None
    }


@router.get("")
def list_operators(_user: Reader) -> list[dict[str, Any]]:
    """Every operator of the file with its source, edition facts and catalogue state."""
    ops = load_operators()
    facts = load_operator_facts()
    with Session(get_engine()) as session:
        records = _records(session)
        documents = _latest_documents(session)
        runs = _last_runs(session)
    return [
        {
            "id": op.id,
            "name": op.name,
            "voltage_level": op.voltage_level,
            "source_url": op.url,
            "allowed_hosts": list(op.allowed_hosts),
            "edition": facts[op.id].edition,
            "pages": facts[op.id].pages,
            "concepts": facts[op.id].concepts,
            "checked_by": facts[op.id].checked_by,
            "note": facts[op.id].note,
            "segmenter": op.id in SEGMENTERS,
            "records": records.get(op.id, 0),
            "latest_document": documents.get(op.id),
            "last_run": runs.get(op.id),
        }
        for op in ops.values()
    ]
