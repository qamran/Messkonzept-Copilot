"""MKC-595.14 (issue #609) criterion 4, review FAIL of PR #611 (finding 1, E4): the E4 report
lists every prompt version its arms' model calls sent.

Each arm runs the harness loop, which sends `extract_system` on every call. The report must
name its resolved version: the file default `extract_system.v2`, or `extract_system.db<n>`
when the store holds an edit. Today it writes `"prompt_versions": []`.
"""

from collections.abc import Sequence
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from mkc.eval.e4 import run_e4
from mkc.harness.faults import load_fault_plans
from mkc.models.client import ModelClient
from tests.eval.test_e4_runner import E4_FILE, LIMITS, ScriptedAgent, items
from tests.harness.test_loop import config
from tests.models.fakes import ai
from tests.models_admin.test_call_sites import EveryPromptEdited

STORED = "extract_system.db7"  # row 7 of `EveryPromptEdited`


def _report(sessions: sessionmaker[Session], edited: bool) -> dict[str, Any]:
    agent = ScriptedAgent(responses=[ai("unused")])
    store: Any = EveryPromptEdited() if edited else None

    def make_client(tracers: Sequence[Any]) -> ModelClient:
        return ModelClient(config(), lambda provider, name, timeout: agent, mode="live",
                           tracers=list(tracers), overrides=store)  # fmt: skip

    plans = {"no_faults": load_fault_plans(E4_FILE)["no_faults"]}
    return run_e4(sessions=sessions, make_client=make_client, items=items(), plans=plans,
                  limits=LIMITS)  # fmt: skip


@pytest.mark.parametrize(("edited", "version"), [(False, "extract_system.v2"), (True, STORED)])
def test_the_e4_report_names_the_system_prompt_version_its_arms_sent(
    sessions: sessionmaker[Session], edited: bool, version: str
) -> None:
    report = _report(sessions, edited)

    assert report["arms"]["no_faults"], "the arms ran"
    assert version in report["prompt_versions"], report["prompt_versions"]
