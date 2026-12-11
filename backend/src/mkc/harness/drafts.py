"""The real `save_draft` and `enqueue_approval` (MKC-16.5, MKC-23.3, decisions 56 and 83).

`save_draft` keeps one draft per (document hash, concept key). The key comes from the
harness's `ToolEnv`, never from the model's arguments. It writes only when its item is still
`running`, and follows the user's ruling on a later save (decision 83):

- the key's draft still waits for approval (or has none): the body is replaced, one row;
- any item of the key (or the item its queue row points at) is `approved` or `committed`:
  refused with `draft_locked`, nothing written, and the loop fails the saving item
  (decision 85; the body that stays is the body at the time of the refused save).

`enqueue_approval` is the run-level operation the harness runs on a saved draft (decision
53); it upserts the draft's one `approval` row. `commit_record` (MKC-30) uses the same
`record_key`. A draft row can outlive a failed item: go by the item state, not the row.

`decide_draft` is the human decision on a queued draft (MKC-29, decisions 99 and 100): it
takes the key's draft row `FOR UPDATE` (so it waits for a save that holds it), answers a
replayed idempotency key with the stored answer, and moves the item the queue row points at
`pending_approval -> approved | rejected`. Older pending items of the key become `rejected`
(superseded). An item that a later save took the draft from and that crashed before its
enqueue stays `draft_saved` here (it owns no draft row; decision 99 (7)); the worker's commit
pass rejects it once the key is decided (MKC-30, `mkc.harness.commit`, decision 102). A
replayed decision settles its runs again, so a crash before `settle_run` heals on the retry.
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Approval, Draft, Item, ReviewDecision, SourceDocument
from mkc.gold.facts import facts_only_problems
from mkc.harness.queue import settle_run
from mkc.harness.states import ItemState, transition
from mkc.harness.tools import ToolEnv, ToolRefused

LOCKED = frozenset({ItemState.APPROVED.value, ItemState.COMMITTED.value})
"""States of any item of the key in which its draft can no longer be replaced."""


class ItemNotRunning(RuntimeError):
    """The saving item is no longer `running`: another worker or a decision moved it."""


def record_key(env: ToolEnv) -> tuple[str, str]:
    """(document hash, concept key): the idempotency key of a draft and of its commit."""
    if env.document_hash is None or env.concept_key is None:
        raise ValueError(f"a record key needs document_hash and concept_key: {env}")
    return env.document_hash, env.concept_key


def draft_body(args: BaseModel) -> Any:
    """The JSON body of the args' `draft`: a `MesskonzeptDraft` dumped as JSON (MKC-23), or
    the value as it is for a test registry's free-form draft."""
    draft = getattr(args, "draft")  # noqa: B009  (any args model with a `draft` field)
    return draft.model_dump(mode="json") if isinstance(draft, BaseModel) else draft


def stamp_source(body: Any, document_hash: str | None, operator: str | None = None) -> Any:
    """`body` with `source.document` set to the item's `document_hash` (MKC-667, decision 319)
    and, with an `operator`, `operator` set to it (MKC-365.2, decision 327): the harness
    writes both fields, never the model. A copy; the input is not changed. A body that is no
    object is returned as it is; a `source` that is no object, or no hash, keeps its `source`
    (the schema check names it); no `operator` keeps the one sent."""
    if not isinstance(body, dict):
        return body
    stamped = dict(body)
    if operator is not None:
        stamped["operator"] = operator
    source = body.get("source")
    if document_hash is not None and isinstance(source, dict):
        rest = {k: v for k, v in source.items() if k != "document"}
        stamped["source"] = {"document": document_hash, **rest}
    return stamped


def item_operator(session: Session, document_hash: str | None, task: Any) -> str | None:
    """The operator a draft of the item names (decision 327): the operator of the newest
    document row with `document_hash`, else the item task's `operator_id`, else None."""
    if document_hash is not None:
        found = session.scalars(
            select(SourceDocument.operator_id)
            .where(SourceDocument.sha256 == document_hash)
            .order_by(SourceDocument.id.desc())
            .limit(1)
        ).first()
        if found:
            return str(found)
    named = task.get("operator_id") if isinstance(task, dict) else None
    return named.strip() if isinstance(named, str) and named.strip() else None


def make_save_draft(sessions: sessionmaker[Session]) -> Callable[[BaseModel, ToolEnv], Any]:
    """`save_draft` writing through its own short transaction from `sessions`.

    The arguments carry only the body (`args.draft`); the key, the item and the body's
    `source.document` and `operator` (`stamp_source`, decisions 319 and 327) are the
    harness's. Returns `{"draft_id": <id>}`, the same id for every save of one key.
    """

    def save_draft(args: BaseModel, env: ToolEnv) -> Any:
        document_hash, concept_key = record_key(env)
        with sessions.begin() as session:
            _check_writable(session, env, document_hash, concept_key)
            task = session.scalar(select(Item.task).where(Item.id == env.item_id))
            operator = item_operator(session, document_hash, task)
            row = {
                "document_hash": document_hash,
                "concept_key": concept_key,
                "item_id": env.item_id,
                "body": stamp_source(draft_body(args), document_hash, operator),
            }
            new = insert(Draft).values(row)
            upsert = new.on_conflict_do_update(
                constraint="uq_draft_record_key",
                set_={"body": new.excluded.body, "item_id": new.excluded.item_id,
                      "updated_at": func.now()},
            ).returning(Draft.id)  # fmt: skip
            draft_id = session.execute(upsert).scalar_one()
        return {"draft_id": draft_id}

    return save_draft


def _check_writable(session: Session, env: ToolEnv, document_hash: str, concept_key: str) -> None:
    """Lock the saving item and the key's draft (if any); raise unless the save may write."""
    state = session.scalar(select(Item.state).where(Item.id == env.item_id).with_for_update())
    if state != ItemState.RUNNING.value:
        raise ItemNotRunning(f"item {env.item_id} is {state}, not running: nothing saved")
    draft_id = session.scalar(
        select(Draft.id)
        .where(Draft.document_hash == document_hash, Draft.concept_key == concept_key)
        .with_for_update()
    )
    # Decision 85: any decided item of the key locks it, not only the draft's last saver
    # (a failed later saver can own the row while an older item's approval stands). Only the
    # draft row is locked; the items are read, so two savers of one key can't deadlock.
    same_key = (Item.document_hash == document_hash) & (Item.concept_key == concept_key)
    queued = select(Approval.item_id).where(Approval.draft_id == draft_id)
    decided = session.execute(
        select(Item.id, Item.state)
        .where(Item.state.in_(LOCKED), same_key | Item.id.in_(queued))
        .order_by(Item.id)
    ).first()
    if decided is not None:
        raise ToolRefused(
            "draft_locked",
            f"the draft for concept {concept_key} is {decided[1]} (item {decided[0]}); it can't"
            " be replaced",
        )


def make_enqueue_approval(
    sessions: sessionmaker[Session],
) -> Callable[[BaseModel, ToolEnv], Any]:
    """`enqueue_approval`: queue draft `args.draft_id` for approval, at most one row per draft.

    Only the item that owns the draft may queue it (`env.item_id`). A second call for the same
    draft keeps the row and points it at this item. Returns `{"approval_id": <id>}`.
    """

    def enqueue_approval(args: BaseModel, env: ToolEnv) -> Any:
        raw = str(args.model_dump()["draft_id"])
        if not (raw.isascii() and raw.isdigit()):
            raise ToolRefused("invalid_args", f"draft_id {raw!r} is not a draft row id")
        draft_id = int(raw)
        with sessions.begin() as session:
            owner = session.scalar(select(Draft.item_id).where(Draft.id == draft_id))
            if owner is None or owner != env.item_id:
                raise ToolRefused(
                    "invalid_args", f"draft {draft_id} is not item {env.item_id}'s draft"
                )
            new = insert(Approval).values(draft_id=draft_id, item_id=env.item_id)
            upsert = new.on_conflict_do_update(
                index_elements=["draft_id"],
                set_={"item_id": new.excluded.item_id, "updated_at": func.now()},
            ).returning(Approval.id)
            approval_id = session.execute(upsert).scalar_one()
        return {"approval_id": approval_id}

    return enqueue_approval


# --- MKC-29: the human decision -----------------------------------------------------------

Action = Literal["approve", "edit", "reject"]
Checker = Callable[[dict[str, Any], ToolEnv], dict[str, Any]]
"""The code-only rules of `validate_draft` (`DocumentOps.check_draft`): a report with
`errors` and `warnings`."""

SUPERSEDED = "superseded"


def body_hash(body: Any) -> str:
    """sha256 of a draft body as canonical JSON: what the reviewer saw (`If-Match`, Q4)."""
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Decision:
    """One decision request. `edited` is the reviewer's whole body (action `edit`), already
    a `MesskonzeptDraft` as JSON; `if_match` the body hash the reviewer saw, or None."""

    draft_id: int
    action: Action
    idempotency_key: str
    decided_by: str
    reason: str | None = None
    edited: dict[str, Any] | None = None
    override: bool = False
    override_reason: str | None = None
    if_match: str | None = None

    def fingerprint(self) -> str:
        """sha256 of everything but the key and the reviewer: the same key with another
        request is refused."""
        fields = asdict(self)
        del fields["idempotency_key"], fields["decided_by"]
        return body_hash(fields)


class DecisionRefused(Exception):
    """The decision is not taken; `status` is the HTTP status, `detail` the answer."""

    def __init__(self, status: int, detail: Any) -> None:
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


def decide_draft(
    sessions: sessionmaker[Session], decision: Decision, check: Checker
) -> dict[str, Any]:
    """Take `decision` once and return the answer; a replay of the same request returns the
    stored answer and changes nothing. Raises `DecisionRefused`: 404 unknown draft; 409 a key
    used for another request, an item no longer pending, or a body changed since `if_match`;
    422 a reject without a reason, an edit without a body, or `validate_draft` errors without
    an override and its reason. A refusal leaves the database as it was."""
    try:
        with sessions.begin() as session:
            _replayed, answer, runs = _decide(session, decision, check)
    except IntegrityError as error:  # the same key, taken by a parallel request
        raise DecisionRefused(409, "the idempotency key was used by another request") from error
    for run_id in runs:  # a replay too: a crash may have cut the first settle (MKC-30)
        with sessions.begin() as session:
            settle_run(session, run_id)
    return answer


def _decide(
    session: Session, decision: Decision, check: Checker
) -> tuple[bool, dict[str, Any], list[int]]:
    draft = session.scalars(
        select(Draft).where(Draft.id == decision.draft_id).with_for_update()
    ).first()
    if draft is None:
        raise DecisionRefused(404, f"no draft {decision.draft_id}")
    prior = session.scalars(
        select(ReviewDecision).where(ReviewDecision.idempotency_key == decision.idempotency_key)
    ).first()
    if prior is not None:
        if prior.draft_id == decision.draft_id and prior.request_hash == decision.fingerprint():
            answer = dict(prior.response)
            touched = [prior.item_id, *answer.get(SUPERSEDED, [])]
            runs = session.scalars(select(Item.run_id).where(Item.id.in_(touched)).distinct())
            return True, answer, sorted(runs)
        raise DecisionRefused(409, "the idempotency key was used for another request")
    owner_id = session.scalar(select(Approval.item_id).where(Approval.draft_id == draft.id))
    owner = session.get(Item, owner_id) if owner_id is not None else None
    if owner is None or owner.state != ItemState.PENDING_APPROVAL.value:
        state = owner.state if owner is not None else "not queued"
        raise DecisionRefused(409, f"draft {draft.id} is {state}, not pending_approval")
    if draft.item_id != owner.id:  # a later save, not queued yet: its body is not decidable
        raise DecisionRefused(409, f"draft {draft.id} has a newer save waiting to be queued")
    if decision.if_match is not None and decision.if_match != body_hash(draft.body):
        raise DecisionRefused(409, f"draft {draft.id} changed since it was read; reload it")
    _check_request(decision, draft, owner, check)
    if decision.action == "edit" and decision.edited is not None:
        operator = item_operator(session, draft.document_hash, owner.task)
        draft.body = stamp_source(decision.edited, draft.document_hash, operator)  # 319, 327
    target = ItemState.REJECTED if decision.action == "reject" else ItemState.APPROVED
    owner.state = transition(ItemState(owner.state), target).value
    older = list(
        session.scalars(
            select(Item)
            .where(
                Item.document_hash == draft.document_hash,
                Item.concept_key == draft.concept_key,
                Item.state == ItemState.PENDING_APPROVAL.value,
                Item.id != owner.id,
            )
            .order_by(Item.id)
        )
    )
    for item in older:
        item.state = transition(ItemState(item.state), ItemState.REJECTED).value
    final = body_hash(draft.body)
    answer = {
        "draft_id": draft.id,
        "item_id": owner.id,
        "action": decision.action,
        "state": owner.state,
        "body_hash": final,
        SUPERSEDED: [item.id for item in older],
    }
    session.add(
        ReviewDecision(
            idempotency_key=decision.idempotency_key, draft_id=draft.id, item_id=owner.id,
            action=decision.action, reason=decision.reason,
            override_reason=decision.override_reason if decision.override else None,
            request_hash=decision.fingerprint(), body_hash=final, status_code=200,
            response=answer, decided_by=decision.decided_by,
        )
    )  # fmt: skip
    session.flush()
    return False, answer, sorted({owner.run_id, *(item.run_id for item in older)})


def _blank(text: str | None) -> bool:
    return text is None or not text.strip()


def _check_request(decision: Decision, draft: Draft, owner: Item, check: Checker) -> None:
    """The request's own rules, and `validate_draft`'s errors on the body to approve."""
    if decision.action == "reject":
        if _blank(decision.reason):
            raise DecisionRefused(422, "a reject needs a reason")
        return
    if decision.action == "edit" and decision.edited is None:
        raise DecisionRefused(422, "an edit needs the edited body")
    if decision.override and _blank(decision.override_reason):
        raise DecisionRefused(422, "an override needs a reason")
    body = decision.edited if decision.action == "edit" else draft.body
    problems = facts_only_problems(body)
    if problems:  # MKC-30, decision 104: never approve what the catalogue can't export
        message = "the body is not facts only (decision 89 (4)); remove the image or text block"
        raise DecisionRefused(422, {"message": message, "problems": problems})
    env = ToolEnv(owner.run_id, owner.id, draft.document_hash, draft.concept_key)
    errors = list(check(dict(body or {}), env).get("errors", []))
    if errors and not decision.override:
        message = "validate_draft finds errors; correct the draft or override with a reason"
        raise DecisionRefused(422, {"message": message, "errors": errors})
