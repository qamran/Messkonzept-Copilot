"""MKC-595.14 (issue #609) criterion 4, review FAIL of PR #611 (finding 1, E8): the E8 report
lists the prompt version its `llm` backend's calls sent.

The `llm` backend (`mkc.decision.llm.LlmDecisionModel`) sends the editable `decide` prompt on
every call and passes its resolved version with the call. `mkc eval e8` must write that
version into the report: `decide.v1` (the Python constant's version) without a stored edit,
`decide.db<n>` with one. Today the report writes `"prompt_versions": []`.

No live call: the echo chat model answers behind a real `ModelClient`; the stored edit is the
`SettingsStore` stand-in of `test_call_sites`.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from mkc.cli import app
from mkc.config import Settings
from mkc.models.client import ModelClient
from tests.decision.llm_fakes import EchoStructuredChatModel
from tests.models.fakes import ai
from tests.models.test_client import Built, config
from tests.models_admin.test_call_sites import EveryPromptEdited

runner = CliRunner()


def _e8(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, edited: bool) -> dict[str, Any]:
    store: Any = EveryPromptEdited() if edited else None

    def make_client(_settings: Settings, tracers: Any) -> ModelClient:
        echo = EchoStructuredChatModel(responses=[ai("unused")], number=0.9)
        return ModelClient(config(), Built(echo), tracers=tracers, overrides=store)

    monkeypatch.setattr("mkc.cli.make_client", make_client)
    out = tmp_path / "out"
    result = runner.invoke(app, ["eval", "e8", "--split", "dev", "--out", str(out)])
    assert result.exit_code == 0, result.output
    (path,) = out.glob("*-e8.json")
    report: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return report


@pytest.mark.parametrize(("edited", "version"), [(False, "decide.v1"), (True, "decide.db7")])
def test_the_e8_report_names_the_decide_prompt_version_of_the_llm_backend(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, edited: bool, version: str
) -> None:
    report = _e8(tmp_path, monkeypatch, edited)

    assert report["cases"], "the llm backend answered"
    assert report["prompt_versions"] == [version]
