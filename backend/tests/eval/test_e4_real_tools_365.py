"""MKC-365 (decision 340): E4's runs get the real item tools for the item's document.

J5's first live E4 run (11.12.2026) was invalid: `run_e4` called `execute_run` without
`documents=`, so `default_registry` kept the placeholder item tools and every `extract_text`,
`render_region` and `extract_tables` call answered `not_implemented`. The test runs
`mkc eval e4` as J5 does (the CLI, an items file, only the no-fault plan) on a synthetic PDF
built in the test and held in a blob store by its hash, with a scripted model that reads the
page and then saves the draft. The store is the CLI's own `make_documents` (as `mkc run`
and the gate use), pointed at a temporary folder. No PDF is committed; no live call.
"""

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from mkc.cli import app
from mkc.config import Settings
from mkc.db.models import RunLog
from mkc.extraction.operations import DocumentOps
from mkc.harness.storage import FileBlobStore
from mkc.models.client import ModelClient
from tests.extraction.conftest import make_pdf
from tests.extraction.drafts import valid_draft
from tests.harness.test_loop import config
from tests.models.fakes import FakeChatModel, ai

PAGE_LINE = "3.2 Ueberschusseinspeisung mit Erzeugungsmessung"


class ReadThenSave(FakeChatModel):
    """Reads page 1 with `extract_text`; once a tool result is in the conversation, saves."""

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        self.seen.append(list(messages))
        if any(isinstance(m, ToolMessage) for m in messages):
            call = {"id": f"s{len(messages)}", "name": "save_draft",
                    "args": {"draft": valid_draft()}}  # fmt: skip
        else:
            call = {"id": f"r{len(messages)}", "name": "extract_text", "args": {"page": 1}}
        message: AIMessage = ai(tool_calls=[call])
        return ChatResult(generations=[ChatGeneration(message=message)])


@pytest.fixture
def bench(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    pdf = make_pdf([[PAGE_LINE, "Zaehler Z1 misst die Erzeugung"]])
    store = FileBlobStore(tmp_path / "blobs")
    ref = store.put(pdf)
    digest = hashlib.sha256(pdf).hexdigest()
    assert ref.endswith(digest)

    def make_documents(settings: Settings, sessions: sessionmaker[Session]) -> DocumentOps:
        return DocumentOps(sessions, store)

    agent = ReadThenSave(responses=[ai("unused")])

    def make_client(settings: Settings, tracers: Sequence[Any]) -> ModelClient:
        return ModelClient(config(), lambda provider, name, timeout: agent, mode="live",
                           tracers=list(tracers))  # fmt: skip

    monkeypatch.setattr("mkc.cli.make_documents", make_documents)
    monkeypatch.setattr("mkc.cli.make_client", make_client)
    items = [{"concept_key": "3.2", "document_hash": digest,
              "task": {"operator": "stromnetz-berlin", "concept_key": "3.2", "page": 1}}]  # fmt: skip
    items_path = tmp_path / "items.yaml"
    items_path.write_text(yaml.safe_dump(items), encoding="utf-8")
    faults = tmp_path / "faults.yaml"
    faults.write_text("no_faults: {}\n", encoding="utf-8")
    return {"engine": engine, "items": items_path, "faults": faults, "out": tmp_path / "out"}


def test_e4_runs_use_the_real_item_tools_on_the_items_document(bench: dict[str, Any]) -> None:
    args = ["eval", "e4", "--items", str(bench["items"]), "--faults", str(bench["faults"]),
            "--out", str(bench["out"])]  # fmt: skip
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    with Session(bench["engine"]) as session:
        tools = session.scalars(
            select(RunLog).where(RunLog.kind == "tool", RunLog.name == "extract_text")
        ).all()
    assert tools, "no extract_text call was logged"
    errors = [t.error for t in tools if not t.ok]
    assert not any("not_implemented" in (e or "") for e in errors), errors
    assert all(t.ok for t in tools), errors
    (path,) = bench["out"].glob("*-e4.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    for mode in ("full", "baseline"):
        assert report["arms"]["no_faults"][mode]["completion_rate"] > 0, report["arms"]
