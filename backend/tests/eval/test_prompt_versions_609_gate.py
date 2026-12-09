"""MKC-595.14 (issue #609) criterion 4, review FAIL of PR #611 (finding 1, the E1 gate): the
gate's E1 report lists every prompt version its extraction calls sent.

The gate's `evaluate` (`mkc.eval.gate_e1.e1_evaluate`) makes model calls: its default
`extract` (`mkc.cli.gate_extract`) runs the harness with the gate's client, which sends
`extract_system` on every call and `read_diagram` on each diagram read. Its result is the
report the gate compares with the baseline that MKC-365 records from it, so it is an eval
report and names the versions it ran on (key `prompt_versions`, sorted, as every report):
`extract_system.db<n>` when the store holds an edit.

The client is the one `run_gate` hands to `evaluate`: a `CappedClient` over a `ModelClient`.
The extraction arm here sends what the harness sends; no live call, no database.
"""

from typing import Any

from mkc.eval import gate, gate_e1
from mkc.models.client import ModelClient
from mkc.models.types import Message, ToolSpec
from tests.eval.test_gate_e1 import GOLD, KEYS, _draft
from tests.harness.test_loop import PageArgs
from tests.models.fakes import ai, fake
from tests.models.test_client import Built, config
from tests.models_admin.test_call_sites import EveryPromptEdited

TOOL = ToolSpec("extract_text", "Read a page.", PageArgs)


def harness_like_extract(client: Any, operator: str) -> dict[str, Any]:
    system, read = client.prompt("extract_system"), client.prompt("read_diagram")
    sent = [Message(role="system", content=system.text), Message(role="user", content=operator)]
    client.chat_with_tools("extract_vision", sent, [TOOL], prompt_version=system.version)
    client.chat("extract_vision", [Message(role="user", content=read.text)],
                prompt_version=read.version)  # fmt: skip
    return {"stromnetz-berlin:1": _draft("1")} if operator == "stromnetz-berlin" else {}


def _gold(keys: Any) -> dict[str, Any]:
    return {k: GOLD[k] for k in keys if k in GOLD}


def test_the_gate_report_names_the_prompt_versions_its_extraction_sent() -> None:
    store: Any = EveryPromptEdited()
    model = ModelClient(config(), Built(fake(ai("read"))), overrides=store)
    client = gate.CappedClient(model, max_eur=1.0)

    report = gate_e1.e1_evaluate(KEYS, gold=_gold, extract=harness_like_extract)(client)

    assert report["cases"], "the gate scored its keys"
    assert report.get("prompt_versions") == ["extract_system.db7", "read_diagram.db7"]
