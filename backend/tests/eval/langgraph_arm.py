"""Helpers for the MKC-55 tests (LangGraph comparison arm for E4; lane A, wave 15).

Two tiers, so it is always clear why a test did not run:

- **Tier A** (`test_e4_langgraph_extra.py`, `test_e4_langgraph_docs.py`): runs everywhere,
  with or without the package; the optional extra, the lazy import, the install hint, the
  default E4 report and the docs.
- **Tier B** (`test_e4_langgraph_arm.py`, `test_e4_langgraph_e4.py`): needs the package
  `langgraph`, which only `uv sync --extra langgraph-arm` installs (the image and CI's
  default sync do not). Without it, the module **skips** with that reason; with
  `MKC_TEST_LANGGRAPH=1` set it **fails** instead, so a run that must cover the arm can't
  pass by skipping. Locally: `uv sync --extra langgraph-arm` (or `uv run --with
  langgraph==<pin> pytest ...`), then `MKC_TEST_LANGGRAPH=1 uv run pytest tests/eval -k
  langgraph`.

Pinned interface (the test agent's assumptions; a change needs a reason in the PR body):

- `mkc.eval.e4_langgraph` (a module, or a package of that name): importing it never imports
  `langgraph`; `EXTRA == "langgraph-arm"`; `INSTALL_HINT` names `uv sync --extra
  langgraph-arm`; `LangGraphMissing(Exception)`; `require_langgraph()` raises
  `LangGraphMissing` with the hint when `langgraph` can't be imported.
- `execute_run_graph(run_id, *, session, sessions, client, limits, checkpointer=None,
  registry=None, tool_tracers=(), faults=None) -> list[ItemOutcome]`: the extraction item
  loop as a LangGraph graph. It serves the run's `running` items before its `queued` ones,
  runs each through the graph with `checkpointer` (a LangGraph saver; None: a new in-memory
  saver), the same system prompt, task message, tool specs (`registry.for_context("item")`,
  the full-mode `default_registry(tool_tracers, sessions=sessions)` when None), tool-result
  wrapping, re-prompt, retry (`call_model`) and limits as `mkc.harness.loop`, every model
  call through `client.chat_with_tools` (role `extract_vision`); a saved draft is queued by
  harness code (`enqueue_approval`, item `pending_approval`) as in full mode; run limits
  stop the run (`stopped`, `stop_reason`) as the harness does; an empty queue settles the
  run (`settle_run`: `awaiting_approval` while its drafts wait). The fault hooks are the
  harness's (`faults.model`, `faults.tool`, `faults.item_ended`); an `InjectedKill` leaves
  the function.
- `mkc.eval.e4.run_e4(..., langgraph=True)` adds the third arm `LANGGRAPH == "langgraph"`
  next to `full` and `baseline` for every plan; the default (`False`) report is unchanged.
  With it, `report["loops"]` maps `full`, `baseline`, `langgraph` (in that order) to the
  arms' names (the harness loop, the simple loop, the LangGraph graph), and every arm row
  carries `run_state` and `stop_reason`. Without the package it raises `LangGraphMissing`
  before any run.
- `mkc eval e4 --langgraph` runs the third arm; without the package it exits 2 with the
  install hint before any run.
"""

import os
from collections.abc import Sequence
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.db.models import Item, Run
from mkc.harness.start import ItemSpec

EXTRA = "langgraph-arm"
INSTALL = f"uv sync --extra {EXTRA}"
REQUIRE_ENV = "MKC_TEST_LANGGRAPH"
LOOPS = ("full", "baseline", "langgraph")


def require_package() -> Any:
    """`langgraph`, or skip the calling module (fail it with `MKC_TEST_LANGGRAPH=1`).

    Call it at module level, before anything imports the arm."""
    try:
        import langgraph
    except ImportError as error:
        reason = f"needs the optional extra {EXTRA!r} (`{INSTALL}`); set {REQUIRE_ENV}=1 to fail"
        if os.environ.get(REQUIRE_ENV) == "1":
            pytest.fail(f"{REQUIRE_ENV}=1 but langgraph is not installed: {error}",
                        pytrace=False)  # fmt: skip
        pytest.skip(reason, allow_module_level=True)
    return langgraph


def specs(n: int, *, document_hash: str = "sha256:lgdoc") -> list[ItemSpec]:
    """`n` synthetic items, the shape of `tests.eval.test_e4_runner.items`."""
    return [
        ItemSpec(concept_key=f"MK-{k}", document_hash=document_hash,
                 task={"operator": "Stadtwerke Musterstadt", "concept_key": f"MK-{k}",
                       "region": "page 3"})
        for k in range(1, n + 1)
    ]  # fmt: skip


def new_run(
    sessions: sessionmaker[Session], items: Sequence[ItemSpec], *, mode: str = "full"
) -> int:
    """A running run and its queued items, as `mkc.eval.e4` creates them."""
    with sessions.begin() as session:
        run = Run(state="running", mode=mode)
        session.add(run)
        session.flush()
        session.add_all(
            Item(run_id=run.id, concept_key=s.concept_key, document_hash=s.document_hash,
                 task=s.task, state="queued")
            for s in items
        )  # fmt: skip
        return run.id
