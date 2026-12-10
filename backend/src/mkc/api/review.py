"""The review queue (MKC-29, feature 40, design section 11): admin only.

- `GET /api/review/queue`: the drafts waiting for a decision, each with its body, its
  `body_hash`, the code-only `validate_draft` findings (decision 93 (4): `save_draft` keeps
  drafts with errors), `priority` (`review_priority`) and `flagged` (`guard_extracted_text`
  on the region's text). With no decision client, or a failed call, the queue still loads
  and `unchecked` names the checks that did not run (decision 97 (3)).
- `GET /api/review/{draft_id}/region`: the item's source region as a PNG.
- `GET /api/review/{draft_id}/document` (MKC-617): the stored PDF the draft was read from
  (the exact edition), inline; 404 for a missing draft or an unstored PDF. Each queue entry
  also carries `source_url`, the operator's PDF as the catalogue links it (decision 286 (8)).
- `POST /api/review/{draft_id}/decision`: approve, edit or reject, with the header
  `Idempotency-Key` and `If-Match: "<body_hash>"` (both required, 428 without; decisions
  99 and 102).
- `GET /api/review/blind`, `POST /api/review/blind/{key}`: blind labelling (MKC-24,
  decision 89); the list never shows a drafted value. Each key comes with a label `template`
  of facts the harness knows without a model (MKC-30.9), and a label that still holds one of
  its `TODO:` placeholders is refused.
- `GET /api/review/gold`, `POST /api/review/gold/{key}`: the gold check (MKC-30.11): the
  drafted gold items, verified in the review page through the import path (`import_items`),
  with `If-Match: "<version>"`.

Routes are plain `def`: the database, the PDF and the decision calls block. The two region
routes are the exception (MKC-30.8, decision 102 (7)): the page asks for every region at once,
so their work runs on a small executor of its own (`REGION_POOL`), never on the threadpool the
sync auth check needs, and a document's segmentation is kept in the process (`regions_of`).
"""

import asyncio
import functools
import hashlib
import json
import logging
import threading
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from mkc.api.auth import User, require_admin
from mkc.config import Settings, get_settings
from mkc.db.models import (
    Approval,
    DecisionCheck,
    Draft,
    GoldItem,
    Item,
    SourceDocument,
)
from mkc.db.session import get_engine
from mkc.decision import wiring
from mkc.decision.client import DecisionClient
from mkc.decision.llm import PROMPT_ID as DECIDE_PROMPT
from mkc.decision.llm import ROLE as DECIDE_ROLE
from mkc.decision.thresholds import bands_for
from mkc.decision.wiring import guard_extracted_text, review_priority
from mkc.extraction.draft import MesskonzeptDraft
from mkc.extraction.fetch import SourceDocument as FetchedDocument
from mkc.extraction.fetch import document_by_hash
from mkc.extraction.operations import DocumentOps
from mkc.extraction.render import RegionOutsidePage, page_size, render_region
from mkc.extraction.segment import ConceptRegion, NoSegmenter, segment_document
from mkc.extraction.sources import source_links
from mkc.extraction.storage import LOCAL_CACHE_DIR
from mkc.extraction.text import page_lines
from mkc.gold.exchange import (
    KIND,
    GoldFileError,
    blind_row,
    drafted_item,
    drafted_items,
    import_items,
)
from mkc.gold.facts import facts_only_problems
from mkc.gold.second import differences
from mkc.gold.split import load_split, natural_order, split_path
from mkc.harness.blobs import PREFIX, BlobStore
from mkc.harness.drafts import Decision, DecisionRefused, body_hash, decide_draft
from mkc.harness.states import ItemState
from mkc.harness.storage import FileBlobStore, storage_from_settings
from mkc.harness.tools import ToolEnv
from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config
from mkc.models.settings import SettingsStore, resolve_prompt, resolve_role
from mkc.models.types import ModelError

log = logging.getLogger("mkc.review")

router = APIRouter(prefix="/api/review", tags=["review"])

REGION_DPI = 150
"""The source region's resolution on the review screen (small print stays legible)."""
MAX_TEXT = 2_000
Check = Literal["priority", "injection", "validation"]
REGION_WORKERS = 4
"""Threads for the region routes' work (MKC-30.8); the renders queue here, not in FastAPI's
threadpool, so a burst of region requests never delays another request's auth check."""
REGION_POOL = ThreadPoolExecutor(REGION_WORKERS, thread_name_prefix="mkc-region")
SEGMENTED_DOCUMENTS = 8
"""How many documents' segmentations the process keeps (a few KB each)."""

_segmented: OrderedDict[tuple[str, str], list[ConceptRegion]] = OrderedDict()
_segmenting: dict[tuple[str, str], threading.Lock] = {}
_segmented_lock = threading.Lock()


async def _off_pool[T](work: Callable[..., T], *args: Any) -> T:
    """`work(*args)` on `REGION_POOL`; its HTTPException reaches FastAPI as raised."""
    return await asyncio.get_running_loop().run_in_executor(
        REGION_POOL, functools.partial(work, *args)
    )


def regions_of(doc: FetchedDocument, store: BlobStore) -> list[ConceptRegion]:
    """The document's concept regions, segmented once per process (MKC-30.8). The key is the
    operator (its segmenter) and the document's hash, so a new edition is segmented anew; a
    request that arrives while the document is being segmented waits for that result."""
    key = (doc.operator_id, doc.sha256)
    with _segmented_lock:
        if key in _segmented:
            _segmented.move_to_end(key)
            return _segmented[key]
        lock = _segmenting.setdefault(key, threading.Lock())
    with lock:
        with _segmented_lock:
            if key in _segmented:
                return _segmented[key]
        regions = segment_document(doc, store=store)  # KeyError, NoSegmenter: not kept
        with _segmented_lock:
            _segmented[key] = regions
            _segmenting.pop(key, None)
            while len(_segmented) > SEGMENTED_DOCUMENTS:
                _segmented.popitem(last=False)
    return regions


def get_blob_store() -> BlobStore:
    """FastAPI dependency: where the PDFs are (Storage, or the local cache without it)."""
    return storage_from_settings(get_settings()) or FileBlobStore(LOCAL_CACHE_DIR)


def get_decision_client(
    settings: Annotated[Settings, Depends(get_settings)],
) -> DecisionClient | None:
    """FastAPI dependency (MKC-47): the configured decision backend, or None when it can't be
    built; the queue then loads without priority and guard (decision 97 (3))."""
    try:
        return DecisionClient.from_settings(settings)
    except ModelError as error:
        log.warning("review decision client unavailable: %s", type(error).__name__)
        return None


def _sessions() -> sessionmaker[Session]:
    return sessionmaker(get_engine())


Admin = Annotated[User, Depends(require_admin)]
Store = Annotated[BlobStore, Depends(get_blob_store)]
Decisions = Annotated[DecisionClient | None, Depends(get_decision_client)]


# --- the queue ------------------------------------------------------------------------------


def _pdf(store: BlobStore, document_hash: str) -> bytes | None:
    try:
        return store.get(PREFIX + document_hash)
    except KeyError:
        return None


def _bbox(task: dict[str, Any]) -> tuple[float, float, float, float] | None:
    raw = task.get("bbox")
    if isinstance(raw, list) and len(raw) == 4:
        x0, top, x1, bottom = (float(v) for v in raw)
        return x0, top, x1, bottom
    return None


def _region_text(pdf: bytes, task: dict[str, Any]) -> str:
    """The text of the item's region: what an injection in the PDF would sit in (Q5)."""
    page = task.get("page")
    if not isinstance(page, int):
        return ""
    return "\n".join(line.text for line in page_lines(pdf, page, _bbox(task)))


class StoredChecks:
    """MKC-617, decision 293: the review queue's decision checks, computed once and stored in
    `decision_check`. The key is the sha256 of the check's kind, `tag` (what answers the
    check: `decide_tag`) and its exact input, so an edited draft, another `decide` model or
    prompt, or changed bands are checked again (MKC-621). Only answers are stored, never a
    failed check."""

    def __init__(self, sessions: sessionmaker[Session], tag: str) -> None:
        self._sessions = sessions
        self._tag = tag

    @classmethod
    def for_queue(cls, sessions: sessionmaker[Session]) -> "StoredChecks | None":
        """The queue's store, or None (every check asked, nothing kept) when the setup that
        answers the checks cannot be read."""
        try:
            return cls(sessions, decide_tag(get_settings(), SettingsStore(sessions)))
        except (ModelError, KeyError, OSError, ValueError) as error:
            log.warning("decision check key unavailable: %s", type(error).__name__)
            return None

    def key(self, kind: str, text: str) -> str:
        return hashlib.sha256(f"{kind}\n{self._tag}\n{text}".encode()).hexdigest()

    def get(self, key: str) -> dict[str, Any] | None:
        with self._sessions() as session:
            row = session.get(DecisionCheck, key)
            return None if row is None else dict(row.result)

    def put(self, key: str, kind: str, result: dict[str, Any]) -> None:
        with self._sessions.begin() as session:
            session.execute(
                insert(DecisionCheck)
                .values(key=key, kind=kind, result=result)
                .on_conflict_do_nothing()
            )


def decide_tag(settings: Settings, overrides: SettingsStore) -> str:
    """MKC-621: what answers a decision check, as the next call resolves it. `llm`: the
    `decide` role's provider and model (the newest stored setting, else `models.yaml`), the
    `decide` prompt as sent (its version and a hash of its text) and the bands pinned for
    that model; `jev`: the decision model and its bands. Both: a hash of the questions and
    the rubric the checks ask."""
    if settings.decision_backend == "jev":
        model_id = settings.decision_model
        prompt = "none"
    else:
        path = Path(settings.models_file) if settings.models_file else DEFAULT_MODELS_FILE
        role = resolve_role(
            load_models_config(path), DECIDE_ROLE, overrides.latest("role", DECIDE_ROLE)
        )
        model_id = f"{role.provider}:{role.model}"
        sent = resolve_prompt(DECIDE_PROMPT, overrides.latest("prompt", DECIDE_PROMPT))
        prompt = f"{sent.version}:{hashlib.sha256(sent.text.encode()).hexdigest()}"
    bands = {name: [b.low, b.high] for name, b in sorted(bands_for(model_id).items())}
    asked = json.dumps(
        [
            wiring.INJECTION_QUESTION.model_dump(mode="json"),
            wiring.REVIEW_QUESTION,
            wiring.REVIEW_RUBRIC,
        ],
        sort_keys=True,
    )
    return "|".join(
        [
            settings.decision_backend,
            f"decide:{model_id}",
            f"prompt:{prompt}",
            f"bands:{json.dumps(bands, sort_keys=True)}",
            f"questions:{hashlib.sha256(asked.encode()).hexdigest()}",
        ]
    )


def _decision_checks(
    decisions: DecisionClient | None,
    body: dict[str, Any],
    text: str | None,
    stored: StoredChecks | None = None,
) -> tuple[float | None, dict[str, Any] | None, list[Check]]:
    """Priority (the draft and its region's text) and the injection guard (the region's
    text, None when it could not be read); a check that can't run is named, never fatal
    (decision 97 (3)). With `stored`, an answer computed before is reused (decision 293)."""
    if decisions is None:
        return None, None, ["priority", "injection"]
    unchecked: list[Check] = []
    priority = flagged = None
    record = json.dumps(body, ensure_ascii=False, sort_keys=True)
    state = f"Draft record (JSON):\n{record}\n\nSource region text:\n{text or ''}"
    key = stored.key("priority", state) if stored else None
    kept = stored.get(key) if stored and key else None
    if kept is not None:
        priority = float(kept["priority"])
    else:
        try:
            priority = float(review_priority(decisions, state))
            if stored and key:
                stored.put(key, "priority", {"priority": priority})
        except ModelError as error:
            log.warning("review priority unavailable: %s", type(error).__name__)
            unchecked.append("priority")
    if text is None:
        unchecked.append("injection")
    elif text.strip():
        key = stored.key("injection", text) if stored else None
        kept = stored.get(key) if stored and key else None
        if kept is not None:
            flagged = kept["flagged"]
        else:
            try:
                found = guard_extracted_text(decisions, text)
                flagged = found.model_dump(mode="json") if found is not None else None
                if stored and key:
                    stored.put(key, "injection", {"flagged": flagged})
            except ModelError as error:
                log.warning("injection guard unavailable: %s", type(error).__name__)
                unchecked.append("injection")
    return priority, flagged, unchecked


def _entry(
    ops: DocumentOps,
    decisions: DecisionClient | None,
    draft: Draft,
    item: Item,
    stored: StoredChecks | None = None,
) -> dict[str, Any]:
    body = dict(draft.body)
    task = dict(item.task)
    pdf = _pdf(ops.store, draft.document_hash)
    errors: list[Any] = []
    warnings: list[Any] = []
    unchecked: list[Check] = []
    text: str | None = None
    if pdf is None:
        unchecked.append("validation")
    else:
        env = ToolEnv(item.run_id, item.id, draft.document_hash, draft.concept_key)
        try:
            report = ops.check_draft(body, env)
            errors, warnings = list(report["errors"]), list(report["warnings"])
        except Exception as error:  # the queue still loads; the check is named as not run
            log.warning("review validation failed for draft %s: %s", draft.id, error)
            unchecked.append("validation")
        try:
            text = _region_text(pdf, task)
        except Exception as error:  # an unread text is never "clean": the guard is not run
            log.warning("review region text failed for draft %s: %s", draft.id, error)
            text = None
    priority, flagged, more = _decision_checks(decisions, body, text, stored)
    return {
        "draft_id": draft.id,
        "item_id": item.id,
        "concept_key": draft.concept_key,
        "document_hash": draft.document_hash,
        "page": task.get("page"),
        "body": body,
        "body_hash": body_hash(body),
        "errors": errors,
        "warnings": warnings,
        "priority": priority,
        "flagged": flagged,
        "unchecked": unchecked + more,
    }


def _operator(draft: Draft) -> str:
    """The draft's operator: its body's `operator`, else the concept key's prefix."""
    body = draft.body if isinstance(draft.body, dict) else {}
    operator = body.get("operator")
    return operator if isinstance(operator, str) else draft.concept_key.partition(":")[0]


@router.get("/queue")
def queue(_admin: Admin, store: Store, decisions: Decisions) -> list[dict[str, Any]]:
    """The pending drafts, highest priority first (creation order without priorities)."""
    sessions = _sessions()
    ops = DocumentOps(sessions, store)
    with sessions() as session:
        rows = session.execute(
            select(Draft, Item)
            .join(Approval, Approval.draft_id == Draft.id)
            .join(Item, Item.id == Approval.item_id)
            .where(Item.state == ItemState.PENDING_APPROVAL.value)
            .order_by(Approval.id)
        ).all()
        # MKC-617: each entry links the operator's PDF, as the catalogue does (decision 286 (8)).
        links = source_links(session, {draft.document_hash for draft, _ in rows})
        session.expunge_all()
    stored = StoredChecks.for_queue(sessions)
    entries = [
        {
            **_entry(ops, decisions, draft, item, stored),
            "source_url": links.url(draft.document_hash, _operator(draft)),
        }
        for draft, item in rows
    ]
    return sorted(entries, key=lambda e: (e["priority"] is None, -(e["priority"] or 0.0)))


# --- blind labelling ------------------------------------------------------------------------
# Declared before `/{draft_id}/...`, so `/blind/...` never reaches a draft route.


class BlindLabel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: dict[str, Any]


TEMPLATE_MARK = "TODO:"
"""Starts every placeholder of a blind template; a label holding one is refused (MKC-30.9)."""


def _latest_document(session: Session, operator_id: str) -> FetchedDocument | None:
    """The operator's latest fetched edition, the one the blind screen shows."""
    latest = session.scalars(
        select(SourceDocument.sha256)
        .where(SourceDocument.operator_id == operator_id)
        .order_by(SourceDocument.edition.desc())
    ).first()
    return document_by_hash(session, latest) if latest is not None else None


def blind_template(
    key: str, doc: FetchedDocument | None, regions: list[ConceptRegion]
) -> dict[str, Any]:
    """A label skeleton for `key` (MKC-30.9, decision 102 (8)): only what the harness knows
    without a model, never a drafted value (decision 89). `operator` and `number` come from
    the key; `source` is the latest edition's hash and the page of the key's concept in its
    segmentation, left out when either is unknown. What the user reads off the drawing is a
    `TODO:` placeholder or an empty list; one example meter, since a label needs one."""
    operator_id, _, number = key.partition(":")
    template: dict[str, Any] = {
        "operator": operator_id,
        "number": number,
        "title": f"{TEMPLATE_MARK} the title as printed",
        "applications": [],
        "meters": [
            {
                "label": f"{TEMPLATE_MARK} Z1",
                "purpose": "Bezug",
                "directions": ["Bezug"],
                "upstream": None,
                "types": [],
            }
        ],
        "components": [],
        "formulas": [],
        "lbs": [],
        "footnotes": [],
    }
    page = next((r.page for r in regions if r.number_hint == number), None)
    if doc is not None and page is not None:
        template["source"] = {"document": doc.sha256, "page": page}
    return template


def _placeholders(value: Any, path: str = "label") -> list[str]:
    """The fields of `value` that still hold a template placeholder."""
    if isinstance(value, str):
        return [path] if value.lstrip().startswith(TEMPLATE_MARK) else []
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in _placeholders(v, f"{path}.{k}")]
    if isinstance(value, list):
        return [p for i, v in enumerate(value) for p in _placeholders(v, f"{path}[{i}]")]
    return []


def _operator_regions(
    session: Session, store: BlobStore, operator_id: str
) -> tuple[FetchedDocument | None, list[ConceptRegion]]:
    doc = _latest_document(session, operator_id)
    if doc is None:
        return None, []
    try:
        return doc, regions_of(doc, store)
    except (KeyError, NoSegmenter):
        return doc, []


@router.get("/blind")
def blind_items(_admin: Admin, store: Store) -> list[dict[str, Any]]:
    """Every key to label blind: the split file's and the gold table's, with its side, the
    user's own label (null until labelled) and a label template (MKC-30.9). Never a drafted
    value or drafter."""
    path = split_path()
    sides: dict[str, str] = dict(load_split(path).assignments) if path.is_file() else {}
    labels: dict[str, Any] = {}
    with _sessions()() as session:
        rows = session.scalars(select(GoldItem).where(GoldItem.kind == KIND).order_by(GoldItem.id))
        for row in rows:
            sides[row.key] = row.split
            if row.blind:
                labels[row.key] = row.payload
        operators = {key.partition(":")[0] for key in sides}
        found = {op: _operator_regions(session, store, op) for op in sorted(operators)}
    return [
        {
            "key": key,
            "split": sides[key],
            "label": labels.get(key),
            "template": blind_template(key, *found[key.partition(":")[0]]),
        }
        for key in sorted(sides, key=natural_order)
    ]


def _check_gold(payload: dict[str, Any], field: str) -> None:
    """422 unless `payload` may be gold: a `MesskonzeptDraft` (each error's `loc` starts with
    `body`, `field`, so the page shows it at its field, MKC-30.10), facts only, and no
    template placeholder left."""
    try:
        MesskonzeptDraft.model_validate(payload)
    except ValidationError as error:
        detail = [
            {**e, "loc": ["body", field, *e["loc"]]}
            for e in error.errors(include_url=False, include_input=False)
        ]
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=detail) from None
    problems = facts_only_problems(payload)
    if problems:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=problems)
    left = _placeholders(payload, field)
    if left:  # an untouched template is never gold (MKC-30.9)
        message = f"replace every {TEMPLATE_MARK} placeholder first: {', '.join(left)}"
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=message)


@router.post("/blind/{key}")
def save_blind_label(key: str, body: BlindLabel, admin: Admin) -> dict[str, Any]:
    """The user's label for `key`, stored as its blind gold item, verified by the admin."""
    _check_gold(body.label, "label")
    try:
        with _sessions().begin() as session:
            row = blind_row(session, key, split_path())
            row.payload = body.label
            row.verified_by = admin.id
            split = row.split
    except GoldFileError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=error.problems) from None
    except IntegrityError:  # a parallel first label of the same key
        raise HTTPException(status.HTTP_409_CONFLICT, detail="saved in parallel; retry") from None
    return {"key": key, "split": split, "label": body.label}


# --- the gold check (MKC-30.11) --------------------------------------------------------------


class GoldVerification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    payload: dict[str, Any]


def _second_opinion(row: GoldItem) -> dict[str, Any] | None:
    """Another gold drafter's reading as hints (MKC-30.12): its drafter and the fields where
    it differs, with its values; never the extractor's drafts."""
    if row.second_payload is None:
        return None
    return {
        "drafted_by": row.second_drafted_by,
        "differences": differences(row.payload, row.second_payload),
        "payload": row.second_payload,  # MKC-30.15: compared with the user's form as it changes
    }


@router.get("/gold")
def gold_items(_admin: Admin) -> list[dict[str, Any]]:
    """The drafted gold items (never a blind label, never an extractor draft), unverified
    first, each with its `version` (the payload's `body_hash`) for `If-Match`."""
    with _sessions()() as session:
        rows = drafted_items(session)
        items = [
            {
                "key": row.key,
                "split": row.split,
                "drafted_by": row.drafted_by,
                "verified_by": row.verified_by,
                "payload": row.payload,
                "version": body_hash(row.payload),
                "second_opinion": _second_opinion(row),
            }
            for row in rows
        ]
    return sorted(items, key=lambda i: (i["verified_by"] is not None, natural_order(i["key"])))


@router.post("/gold/{key}")
def verify_gold(
    key: str,
    body: GoldVerification,
    admin: Admin,
    if_match: Annotated[str | None, Header(max_length=200)] = None,
) -> dict[str, Any]:
    """Store the user's checked payload for the drafted item of `key` and mark it verified
    by the admin, through `import_items` (the CLI's verify path: `drafted_by` stays, no blind
    row is written). `If-Match` must name the version the user read: 428 without, 412 when
    the item changed in the meantime (another tab or an import)."""
    seen = _etag(if_match)
    if seen is None:
        raise HTTPException(
            status.HTTP_428_PRECONDITION_REQUIRED, detail="the If-Match header is required"
        )
    _check_gold(body.payload, "payload")
    with _sessions().begin() as session:
        row = drafted_item(session, key, lock=True)
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no drafted gold item {key}")
        if body_hash(row.payload) != seen:
            raise HTTPException(
                status.HTTP_412_PRECONDITION_FAILED,
                detail="the item changed since it was read; reload it",
            )
        try:
            import_items(
                session, {"items": [{"key": key, "payload": body.payload}]}, verified_by=admin.id
            )
        except GoldFileError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, error.problems) from None
        result = {
            "key": key,
            "split": row.split,
            "drafted_by": row.drafted_by,
            "verified_by": row.verified_by,
            "payload": row.payload,
            "version": body_hash(row.payload),
            "second_opinion": _second_opinion(row),
        }
    return result


@router.get("/blind/{key}/region")
async def blind_region(key: str, _admin: Admin, store: Store) -> Response:
    """The source region of a blind key (coordinator Q6): the operator's latest edition,
    segmented, the concept whose number is the key's. A blind key has no draft to read it
    from, and the labeller needs the drawing, never a draft."""
    return await _off_pool(_blind_region, key, store)


def _blind_region(key: str, store: BlobStore) -> Response:
    operator_id, _, number = key.partition(":")
    with _sessions()() as session:
        doc = _latest_document(session, operator_id)
    if doc is None or not number:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no document for {key}")
    try:
        regions = regions_of(doc, store)
    except (KeyError, NoSegmenter):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no regions for {key}") from None
    found = next((r for r in regions if r.number_hint == number), None)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no concept {number} in {key}")
    return _png(_pdf(store, doc.sha256), found.page, found.bbox)


# --- one draft ------------------------------------------------------------------------------


@router.get("/{draft_id}/region")
async def region(draft_id: int, _admin: Admin, store: Store) -> Response:
    """The source region of the draft's item, rendered as a PNG."""
    return await _off_pool(_draft_region, draft_id, store)


@router.get("/{draft_id}/document")
def document(draft_id: int, _admin: Admin, store: Store) -> Response:
    """MKC-617: the stored PDF the draft was read from, shown inline (admin only)."""
    with _sessions()() as session:
        draft = session.get(Draft, draft_id)
        if draft is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no draft {draft_id}")
        document_hash = draft.document_hash
    pdf = _pdf(store, document_hash)
    if pdf is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="the document's PDF is not stored")
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{document_hash[:12]}.pdf"',
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _draft_region(draft_id: int, store: BlobStore) -> Response:
    with _sessions()() as session:
        draft = session.get(Draft, draft_id)
        item = session.get(Item, draft.item_id) if draft is not None else None
        if draft is None or item is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"no draft {draft_id}")
        task, document_hash = dict(item.task), draft.document_hash
    page = task.get("page")
    return _png(_pdf(store, document_hash), page if isinstance(page, int) else None, _bbox(task))


def _png(
    pdf: bytes | None, page: int | None, bbox: tuple[float, float, float, float] | None
) -> Response:
    """The region as a PNG answer; 404 when the PDF, the page or the region is missing."""
    if pdf is None or page is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="the source region is unavailable")
    try:
        box = bbox or _page_box(pdf, page)
        image = render_region(pdf, page, box, min(REGION_DPI, get_settings().render_max_dpi))
    except RegionOutsidePage as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(error)) from None
    return Response(content=image.png, media_type="image/png")


def _page_box(pdf: bytes, page: int) -> tuple[float, float, float, float]:
    size = page_size(pdf, page)  # under the process's PDFium lock (MKC-30.7)
    if size is None:
        return 0.0, 0.0, 0.0, 0.0
    return 0.0, 0.0, size[0], size[1]


class DecisionBody(BaseModel):
    """`{action, reason?, edited?}` (the ticket); `override` and `override_reason` let a
    reviewer approve despite `validate_draft` errors (decision 93 (4), Q3)."""

    model_config = ConfigDict(extra="forbid")
    action: Literal["approve", "edit", "reject"]
    reason: str | None = Field(default=None, max_length=MAX_TEXT)
    edited: MesskonzeptDraft | None = None
    override: bool = False
    override_reason: str | None = Field(default=None, max_length=MAX_TEXT)


def _etag(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip().removeprefix("W/").strip('"') or None


@router.post("/{draft_id}/decision")
def decide(
    draft_id: int,
    body: DecisionBody,
    admin: Admin,
    store: Store,
    idempotency_key: Annotated[str | None, Header(max_length=200)] = None,
    if_match: Annotated[str | None, Header(max_length=200)] = None,
) -> dict[str, Any]:
    """Approve, edit or reject the draft once (decision 99)."""
    if not idempotency_key or not idempotency_key.strip():
        raise HTTPException(
            status.HTTP_428_PRECONDITION_REQUIRED, detail="the Idempotency-Key header is required"
        )
    if _etag(if_match) is None:  # MKC-30: the body hash the reviewer saw (decision 102)
        raise HTTPException(
            status.HTTP_428_PRECONDITION_REQUIRED, detail="the If-Match header is required"
        )
    sessions = _sessions()
    ops = DocumentOps(sessions, store)

    def check(draft: dict[str, Any], env: ToolEnv) -> dict[str, Any]:
        if _pdf(store, str(env.document_hash)) is None:
            raise DecisionRefused(503, "the source document is unavailable; nothing decided")
        return ops.check_draft(draft, env)

    decision = Decision(
        draft_id=draft_id,
        action=body.action,
        idempotency_key=idempotency_key.strip(),
        decided_by=admin.id,
        reason=body.reason,
        edited=body.edited.model_dump(mode="json") if body.edited is not None else None,
        override=body.override,
        override_reason=body.override_reason,
        if_match=_etag(if_match),
    )
    try:
        return decide_draft(sessions, decision, check)
    except DecisionRefused as refused:
        raise HTTPException(refused.status, detail=refused.detail) from None
