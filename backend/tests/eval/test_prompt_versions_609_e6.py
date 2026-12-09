"""MKC-595.14 (issue #609) criterion 4, review FAIL of PR #611 (finding 1, E6): the E6 report
lists every prompt version its candidates' calls sent, not only `infer_lbs`.

An `extract_vision` candidate runs the harness (`mkc.eval.e6.harness_extract`), which sends the
system prompt `extract_system` on every call and the `read_diagram` prompt on each diagram
read, each call passing its resolved version. E6 builds its clients without the store, so these
are the file versions: `extract_system.v1` and `read_diagram.v1`. Today the report lists only
`infer_lbs.v1`.

The extraction arm here sends what the harness sends (both prompts, each with its version) and
then drafts as `fake_extract` does; no live call.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from mkc.models.types import Message, ToolSpec
from tests.eval.bench import module
from tests.eval.e6_fixtures import Fleet, base_config, fake_extract, gold, write_candidates
from tests.harness.test_loop import PageArgs

TOOL = ToolSpec("extract_text", "Read a page.", PageArgs)


def harness_like_extract(payloads: Any) -> Any:
    drafts = fake_extract(payloads)

    def extract(client: Any, keys: Sequence[str]) -> dict[str, Any]:
        system, read = client.prompt("extract_system"), client.prompt("read_diagram")
        for k in keys:
            sent = [Message(role="system", content=system.text), Message(role="user", content=k)]
            client.chat_with_tools("extract_vision", sent, [TOOL], prompt_version=system.version)
            asked = [Message(role="user", content=read.text)]
            client.chat("extract_vision", asked, prompt_version=read.version)
        found: dict[str, Any] = drafts(client, keys)
        return found

    return extract


def test_the_e6_report_names_the_extraction_prompts_beside_infer_lbs(tmp_path: Path) -> None:
    e6 = module("e6")
    candidates = e6.load_candidates(write_candidates(tmp_path / "c.yaml"))
    payloads = gold()

    report = e6.run_e6(
        payloads, candidates, config=base_config(), make_client=Fleet().make_client(),
        extract=harness_like_extract(payloads),
    )  # fmt: skip

    assert {c["status"] for c in report["cases"]} == {"ran"}
    versions = report["prompt_versions"]
    assert {"extract_system.v1", "read_diagram.v1", "infer_lbs.v1"} <= set(versions), versions
