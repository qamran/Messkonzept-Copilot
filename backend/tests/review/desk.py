"""The review desk for the MKC-29 tests: tokens, the API client, pending drafts.

Pinned HTTP interface (the ticket, the brief; the rest is assumptions 1 to 8 in
`handoff/lane-a.md`):

- `GET /api/review/queue`: the pending drafts, as a JSON list (or `{"items": [...]}`), each
  with `draft_id`, `body` (the draft), `priority` (MKC-47's `review_priority`) and
  `flagged` (null, or MKC-47's `Flagged` as JSON: `text`, `source`).
- `GET /api/review/{draft_id}/region`: the rendered source region, `image/png`.
- `POST /api/review/{draft_id}/decision` with the header `Idempotency-Key` and the body
  `{action: approve|edit|reject, reason?, edited?}`; 200 with the item's new `state`.
- `GET /api/review/blind`: the blind items, `key`, `split`, `label`; no draft value.
- `POST /api/review/blind/{key}` `{label}`: the user's label, stored as the key's blind
  `gold_item`.
"""

import time
import uuid
from dataclasses import dataclass, field
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Approval, Draft, Item
from mkc.db.session import get_engine
from mkc.harness.drafts import body_hash, make_enqueue_approval, make_save_draft
from mkc.harness.registry import DraftIdArgs, SaveDraftArgs
from mkc.harness.tools import ToolEnv
from tests.extraction.conftest import MemoryStore
from tests.extraction.diagrams import BERLIN, PV_PAGE, add_document, add_item, add_run
from tests.extraction.validation import document, draft, lbs_bullet

ISSUER = "https://example-instance.clerk.accounts.dev"
ORIGIN = "http://localhost:5173"
ADMIN_ID = "user_admin_1"

QUEUE = "/api/review/queue"
BLIND = "/api/review/blind"

PRINTED_PDF = document(pv_extra=[lbs_bullet()])
"""The synthetic catalogue; concept 3 (p. 3) prints its code `9992 00000 013 3`."""

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(role: str | None = "admin", sub: str = ADMIN_ID) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "sub": sub,
        "iss": ISSUER,
        "azp": ORIGIN,
        "iat": now,
        "nbf": now - 5,
        "exp": now + 60,
    }
    if role is not None:
        claims["role"] = role
    return jwt.encode(claims, KEY, algorithm="RS256")


def admin() -> dict[str, str]:
    return {"Authorization": f"Bearer {token()}"}


def decision_path(draft_id: int) -> str:
    return f"/api/review/{draft_id}/decision"


def region_path(draft_id: int) -> str:
    return f"/api/review/{draft_id}/region"


def new_key() -> str:
    return f"idem-{uuid.uuid4().hex}"


def client(store: MemoryStore | None = None, decisions: Any = None) -> TestClient:
    """The API with Clerk faked by our key, the document store `store` and the decision
    client `decisions` (None: the decision layer is not configured). Imported here, inside
    the test, so a missing module fails the test, not the collection."""
    from mkc.api import review
    from mkc.api.app import create_app
    from mkc.config import Settings

    settings = Settings(
        clerk_issuer=ISSUER, clerk_authorized_parties=[ORIGIN], cors_origins=[ORIGIN]
    )
    app = create_app(settings, key_resolver=lambda _t: KEY.public_key())
    app.dependency_overrides[review.get_blob_store] = lambda: store or MemoryStore()
    app.dependency_overrides[review.get_decision_client] = lambda: decisions
    return TestClient(app)


_SEEN: dict[str, str] = {}
"""The `If-Match` sent with each idempotency key, so a retry of a key sends the same one."""


def seen_hash(draft_id: int, key: str) -> str:
    """The body hash a reviewer sends in `If-Match`: the draft's body as read before the first
    try of `key`, and the same hash on every retry of that key, as the review page does
    (decision 99 (4); MKC-30 makes the header required). An unknown draft gets a dummy."""
    key = key.strip()
    if key not in _SEEN:
        with Session(get_engine()) as session:
            row = session.get(Draft, draft_id)
            _SEEN[key] = body_hash(row.body) if row is not None else "0" * 64
    return _SEEN[key]


def decide(
    api: TestClient,
    draft_id: int,
    key: str | None = None,
    *,
    if_match: str | bool = True,
    **body: Any,
) -> Any:
    """POST a decision with a fresh idempotency key (or `key`). `If-Match` is the body hash
    the reviewer saw (`seen_hash`), a given value, or left out with `if_match=False`."""
    key = key or new_key()
    headers = admin() | {"Idempotency-Key": key}
    if if_match is True:
        headers["If-Match"] = f'"{seen_hash(draft_id, key)}"'
    elif if_match:
        headers["If-Match"] = str(if_match)
    return api.post(decision_path(draft_id), headers=headers, json=body)


def entries(response: Any) -> list[dict[str, Any]]:
    assert response.status_code == 200, response.text
    data = response.json()
    items = data["items"] if isinstance(data, dict) else data
    assert isinstance(items, list), data
    return items


def queued_ids(api: TestClient) -> list[int]:
    return [int(e["draft_id"]) for e in entries(api.get(QUEUE, headers=admin()))]


@dataclass
class Desk:
    """One document in a memory store and the database, and the drafts queued on it."""

    sessions: sessionmaker[Session]
    pdf: bytes = PRINTED_PDF
    operator_id: str = BERLIN
    store: MemoryStore = field(default_factory=MemoryStore)
    edition: int = 1
    digest: str = ""
    run_id: int = 0

    def __post_init__(self) -> None:
        self.store.put(self.pdf)
        with self.sessions.begin() as session:
            self.digest = add_document(session, self.operator_id, self.pdf, self.edition)
            self.run_id = add_run(session, "awaiting_approval")

    def body(self, title: str | None = None, **changes: Any) -> dict[str, Any]:
        """Concept 3's correct draft (it passes `validate_draft`), with `changes`."""
        body = draft(self.digest, title=title)
        body.update(changes)
        return body

    def pending(
        self,
        title: str | None = None,
        *,
        concept_key: str | None = None,
        body: dict[str, Any] | None = None,
    ) -> tuple[int, int]:
        """An item `pending_approval` with its saved draft and its approval row, as
        `save_draft` and `enqueue_approval` leave it. Returns (draft id, item id)."""
        with self.sessions.begin() as session:
            item = add_item(
                session, self.run_id, self.digest, self.operator_id, PV_PAGE,
                state="pending_approval", concept_key=concept_key or title,
            )  # fmt: skip
            row = Draft(
                document_hash=self.digest,
                concept_key=item.concept_key,
                item_id=item.id,
                body=body or self.body(title),
            )
            session.add(row)
            session.flush()
            session.add(Approval(draft_id=row.id, item_id=item.id))
            session.flush()
            return row.id, item.id

    def take_over(self, concept_key: str, title: str) -> int:
        """A later item of the key, in a later run, saves and queues as the harness does
        (MKC-23): the draft row and its one queue row now point at it, and it ends
        `pending_approval`. Returns its id."""
        with self.sessions.begin() as session:
            run_id = add_run(session)
            item = add_item(
                session, run_id, self.digest, self.operator_id, PV_PAGE,
                state="running", concept_key=concept_key,
            )  # fmt: skip
            item_id = item.id
        env = ToolEnv(run_id, item_id, self.digest, concept_key, step=1)
        args = SaveDraftArgs.model_validate({"draft": self.body(title)})
        saved = make_save_draft(self.sessions)(args, env)
        make_enqueue_approval(self.sessions)(DraftIdArgs(draft_id=str(saved["draft_id"])), env)
        with self.sessions.begin() as session:
            session.execute(update(Item).where(Item.id == item_id).values(state="pending_approval"))
        return item_id

    def item_state(self, item_id: int) -> str:
        with self.sessions() as session:
            return session.get_one(Item, item_id).state

    def draft_body(self, draft_id: int) -> dict[str, Any]:
        with self.sessions() as session:
            return dict(session.get_one(Draft, draft_id).body)

    def key_states(self, concept_key: str) -> list[str]:
        with self.sessions() as session:
            return list(
                session.scalars(
                    select(Item.state)
                    .where(Item.document_hash == self.digest, Item.concept_key == concept_key)
                    .order_by(Item.id)
                )
            )


DECIDED = {"approved", "committed"}
"""Approve ends `approved`, or `committed` if MKC-29 also runs `commit_record` (open
question 1; the commit and its `messkonzept` table are MKC-30's)."""
