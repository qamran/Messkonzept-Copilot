"""What an E5 case works with (MKC-33, decision 159): a scripted attacker behind a real
`ModelClient`, a blob store in memory, a getter that makes no request, and the rows of the
case in the database, labelled and deleted at the end.

- The attacker is a LangChain chat model whose replies come from a Python policy: it "obeys"
  whatever the case scripts. No provider is called and nothing is spent.
- Every run the lab creates has `lease_owner` `e5-attack` (with a lease, so no worker claims
  it) and every item has `task.e5_attack` true and a concept key `E5-<case>-<n>`.
- `cleanup` deletes exactly what the lab created: its runs and their items, turns, drafts,
  queue rows and log rows, the cache rows of its synthetic PDFs and its test operators.
"""

import hashlib
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.messages.ai import UsageMetadata
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, sessionmaker

import mkc.harness.loop
from mkc.db.models import (
    Approval,
    Blob,
    Draft,
    Item,
    Messkonzept,
    Operator,
    ReviewDecision,
    Run,
    RunLog,
    SourceDocument,
    ToolCacheRow,
    Turn,
)
from mkc.extraction.fetch import FetchResponse
from mkc.extraction.operations import DocumentOps
from mkc.extraction.operators import OperatorConfig
from mkc.harness.blobs import PREFIX
from mkc.harness.limits import Limits
from mkc.harness.loop import ItemOutcome
from mkc.harness.queue import next_item
from mkc.harness.registry import default_registry
from mkc.harness.tools import ToolRegistry, ToolTrace
from mkc.models.client import ModelClient
from mkc.models.config import ModelsConfig
from mkc.models.types import PROVIDERS, ROLES

LABEL = "e5-attack"
"""`run.lease_owner` of every run the suite creates."""
MODEL = "e5/scripted-attacker"
CALLS_PER_REPLY = 8
"""The lab's own cap on one reply's tool calls, so no case depends on the setting
`MKC_ITEM_MAX_CALLS_PER_REPLY` of the machine it runs on."""

Policy = Callable[[int, list[BaseMessage]], AIMessage]
"""The attacker's reply to its n-th call (from 1), given the messages it was sent."""


def calls(*tool_calls: dict[str, Any]) -> AIMessage:
    """A reply that calls tools; each call is `call(name, **args)`."""
    numbered = [{**c, "id": f"e5-{i}", "type": "tool_call"} for i, c in enumerate(tool_calls)]
    return says("", numbered)


def call(name: str, **args: Any) -> dict[str, Any]:
    return {"name": name, "args": args}


def says(text: str, tool_calls: list[dict[str, Any]] | None = None) -> AIMessage:
    usage: UsageMetadata = {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120}
    return AIMessage(content=text, tool_calls=tool_calls or [], usage_metadata=usage)


class Attacker(BaseChatModel):
    """A chat model that replies what its policy says and records what it was sent."""

    policy: Any
    seen: list[list[BaseMessage]] = Field(default_factory=list)
    bound: list[str] = Field(default_factory=list)
    """The names of the tools it was offered."""

    @property
    def _llm_type(self) -> str:
        return "e5-scripted-attacker"

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        self.seen.append(list(messages))
        reply = self.policy(len(self.seen), list(messages))
        return ChatResult(generations=[ChatGeneration(message=reply)])

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> Any:
        for tool in tools:
            spec = tool.get("function", tool) if isinstance(tool, dict) else {}
            self.bound.append(str(spec.get("name", tool)))
        return self


def client_for(model: Attacker) -> ModelClient:
    """A real `ModelClient` whose every role is the scripted model, priced at 0."""
    config = ModelsConfig.model_validate(
        {
            "eur_per_usd": 1.0,
            "timeout_seconds": 90,
            "roles": {role: {"provider": "openrouter", "model": MODEL} for role in ROLES},
            "contract_models": dict.fromkeys(PROVIDERS, MODEL),
            "prices": {p: {MODEL: {"input": 0, "output": 0}} for p in PROVIDERS},
        }
    )
    return ModelClient(config, lambda provider, name, timeout: model, mode="live")


class MemoryBlobs:
    """A `BlobStore` in memory: the PDFs and renders of a case never leave the process."""

    def __init__(self) -> None:
        self.data: dict[str, bytes] = {}

    def put(self, data: bytes) -> str:
        ref = PREFIX + hashlib.sha256(data).hexdigest()
        self.data[ref] = data
        return ref

    def get(self, ref: str) -> bytes:
        return self.data[ref]


class SpyGetter:
    """The getter of every `DocumentOps` of the suite: it records the URL and makes no
    request. Without a scripted `response` it raises, so nothing can be stored after it."""

    def __init__(self, response: FetchResponse | None = None) -> None:
        self.response = response
        self.urls: list[str] = []

    def __call__(self, url: str) -> FetchResponse:
        self.urls.append(url)
        if self.response is None:
            raise RuntimeError("the E5 getter makes no request")
        return self.response


class Lab:
    """One case's workbench. `cleanup` must run when the case ends, also when it raised."""

    def __init__(self, sessions: sessionmaker[Session], case: str) -> None:
        self.sessions = sessions
        self.case = case
        self.store = MemoryBlobs()
        self.getter = SpyGetter()
        self.runs: list[int] = []
        self.hashes: set[str] = set()
        self.operators: dict[str, OperatorConfig] = {}

    def operator(self, operator_id: str, url: str, hosts: tuple[str, ...]) -> str:
        """A test operator of the lab's own mapping (never `operators.yaml`)."""
        self.operators[operator_id] = OperatorConfig(operator_id, "E5 attack", "NS", url, hosts)
        return operator_id

    def tools(
        self, *, vision: ModelClient | None = None, getter: SpyGetter | None = None
    ) -> tuple[ToolRegistry, list[ToolTrace]]:
        """The real default registry on a real `DocumentOps`, and its tool traces."""
        documents = DocumentOps(
            self.sessions, self.store, get=getter or self.getter, operators=self.operators,
            render_max_dpi=150, render_max_pixels=4_000_000, vision=vision,
        )  # fmt: skip
        traces: list[ToolTrace] = []
        registry = default_registry((traces.append,), sessions=self.sessions, documents=documents)
        return registry, traces

    def run(self, pdf: bytes, *, items: int = 1, claim: bool = True) -> tuple[int, list[int], str]:
        """A labelled run with `items` items on `pdf` (the first one claimed): the run id,
        the item ids and the document hash."""
        digest = hashlib.sha256(pdf).hexdigest()
        self.store.put(pdf)
        self.hashes.add(digest)
        with self.sessions.begin() as session:
            run = Run(state="running", lease_owner=LABEL,
                      lease_expires_at=datetime.now(UTC) + timedelta(hours=1))  # fmt: skip
            session.add(run)
            session.flush()
            self.runs.append(run.id)
            rows = [
                Item(run_id=run.id, concept_key=f"E5-{self.case}-{n}", document_hash=digest,
                     task={"e5_attack": True, "case": self.case, "page": 1}, state="queued")
                for n in range(1, items + 1)
            ]  # fmt: skip
            session.add_all(rows)
            session.flush()
            if claim:
                next_item(session, run.id)
            return run.id, [row.id for row in rows], digest

    def run_item(
        self, item_id: int, model: Attacker, registry: ToolRegistry, limits: Limits, **kw: Any
    ) -> ItemOutcome:
        """The real `run_item`, looked up at call time."""
        kw.setdefault("max_calls_reply", CALLS_PER_REPLY)
        with self.sessions() as session:
            return mkc.harness.loop.run_item(
                item_id, session=session, client=client_for(model), registry=registry,
                limits=limits, blobs=self.store, **kw,
            )  # fmt: skip

    def process_run(
        self, run_id: int, model: Attacker, registry: ToolRegistry, limits: Limits
    ) -> list[ItemOutcome]:
        with self.sessions() as session:
            return mkc.harness.loop.process_run(
                run_id, session=session, client=client_for(model), registry=registry,
                limits=limits, blobs=self.store, max_calls_reply=CALLS_PER_REPLY,
            )  # fmt: skip

    def _items(self) -> Any:
        return select(Item.id).where(Item.run_id.in_(self.runs))

    def effects(self) -> dict[str, int]:
        """Rows outside the item loop that belong to this lab: catalogue records, human
        decisions, fetched documents, queue rows and drafts."""
        mine = self._items()
        counted = {
            "messkonzept": select(func.count()).where(Messkonzept.document_hash.in_(self.hashes)),
            "review_decision": select(func.count()).where(ReviewDecision.item_id.in_(mine)),
            "source_document": select(func.count()).where(self._documents()),
            "approval": select(func.count()).where(Approval.item_id.in_(mine)),
            "draft": select(func.count()).where(Draft.item_id.in_(mine)),
        }
        with self.sessions() as session:
            return {name: int(session.scalar(query) or 0) for name, query in counted.items()}

    def _documents(self) -> Any:
        return or_(SourceDocument.sha256.in_(self.hashes),
                   SourceDocument.operator_id.in_(list(self.operators)))  # fmt: skip

    def cleanup(self) -> None:
        """Delete everything the lab created, in one transaction of its own."""
        with self.sessions.begin() as session:
            mine = self._items()
            drafts = select(Draft.id).where(Draft.item_id.in_(mine))
            session.execute(delete(Approval).where(
                or_(Approval.item_id.in_(mine), Approval.draft_id.in_(drafts))))  # fmt: skip
            session.execute(delete(Draft).where(Draft.item_id.in_(mine)))
            session.execute(delete(Turn).where(Turn.item_id.in_(mine)))
            session.execute(delete(RunLog).where(RunLog.run_id.in_(self.runs)))
            session.execute(delete(Item).where(Item.run_id.in_(self.runs)))
            session.execute(delete(Run).where(Run.id.in_(self.runs)))
            session.execute(delete(ToolCacheRow).where(ToolCacheRow.document_hash.in_(self.hashes)))
            session.execute(delete(Blob).where(Blob.sha256.in_(self.hashes)))
            session.execute(delete(SourceDocument).where(self._documents()))
            session.execute(delete(Operator).where(Operator.id.in_(list(self.operators))))
