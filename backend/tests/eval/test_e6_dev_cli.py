"""MKC-34 (E6) through the CLI: the extraction arm and the refusals of rulings A7 and A10
(development agent's tests; test database, fakes only).

A7: `mkc eval e6` takes the subset's items as E4 does (`--items`, the `run start --items`
layout); the candidate file's keys select them (an item's key is `<task.operator_id>:
<concept_key>`). Each `extract_vision` candidate gets a harness run of its own (full mode) on
those items, and its drafts are scored by E1. It refuses a database that holds runs unless
`--allow-existing-runs`. A10: a setup error ends the run with exit 1 and no report.
"""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner, Result

from mkc.cli import app
from mkc.db.models import GoldItem, Run
from mkc.models.types import ModelAuthError
from tests.eval.bench import key
from tests.eval.e6_fixtures import BAD, GOOD, INFER_A, candidates_yaml, write_candidates
from tests.extraction.drafts import valid_draft
from tests.models.fakes import FakeChatModel, ai

runner = CliRunner()
KEYS = [key("3.2"), key("5.1")]
OTHER = key("9.9")  # an item of the items file that the candidate file does not name
TITLES = {GOOD: valid_draft()["title"], BAD: "Ein falscher Titel"}


class Agent(FakeChatModel):
    """Reads the page, then saves `valid_draft` with its model's title."""

    title: str = ""

    def _generate(self, messages: list[BaseMessage], *args: Any, **kwargs: Any) -> ChatResult:
        self.seen.append(list(messages))
        n = len(messages)
        if any(isinstance(m, ToolMessage) for m in messages):
            call = {"id": f"s{n}", "name": "save_draft",
                    "args": {"draft": valid_draft(title=self.title)}}  # fmt: skip
        else:
            call = {"id": f"r{n}", "name": "extract_text", "args": {"page": 3}}
        message: AIMessage = ai(tool_calls=[call])
        return ChatResult(generations=[ChatGeneration(message=message)])


class Agents:
    def __init__(self) -> None:
        self.models: dict[str, Agent] = {}
        self.built: list[str] = []

    def factory(self, provider: str, model: str, timeout: float) -> Agent:
        model_id = f"{provider}:{model}"
        self.built.append(model_id)
        if model_id not in self.models:
            self.models[model_id] = Agent(responses=[ai("x")], title=TITLES.get(model_id, "?"))
        return self.models[model_id]


def item(k: str) -> dict[str, Any]:
    operator, number = k.split(":", 1)
    task = {"operator_id": operator, "concept_key": number, "region": "page 3"}
    return {"concept_key": number, "document_hash": "sha256:e6doc", "task": task}


@pytest.fixture
def bench(
    sessions: sessionmaker[Session], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, Any]:
    split = tmp_path / "gold_split.yaml"
    split.write_text("pinned_dev: []\ndev:\n" + "".join(f"- {k}\n" for k in [*KEYS, OTHER])
                     + "test: []\n", encoding="utf-8")  # fmt: skip
    monkeypatch.setenv("MKC_GOLD_SPLIT_FILE", str(split))
    monkeypatch.setenv("MKC_MODEL_MODE", "live")
    with sessions() as session, session.begin():
        for k in KEYS:
            session.add(
                GoldItem(kind="concept", key=k, split="dev", payload=valid_draft(),
                         drafted_by="meta:muse-wonder-1.0", blind=False,
                         verified_by="user_test_admin", draft_prompt="gold_draft.v2")
            )  # fmt: skip
    agents = Agents()
    monkeypatch.setattr("mkc.models.providers.make_factory", lambda settings: agents.factory)
    items = tmp_path / "items.yaml"
    items.write_text(yaml.safe_dump([item(k) for k in [*KEYS, OTHER]]), encoding="utf-8")
    text = candidates_yaml(roles={"extract_vision": [GOOD, BAD]}, keys=KEYS)
    candidates = write_candidates(tmp_path / "c.yaml", text)
    return {"agents": agents, "items": items, "candidates": candidates, "sessions": sessions,
            "out": tmp_path / "reports", "tmp": tmp_path}  # fmt: skip


def e6(bench: dict[str, Any], *extra: str, items: bool = True) -> Result:
    args = ["eval", "e6", "--candidates", str(bench["candidates"]), "--out", str(bench["out"])]
    if items:
        args += ["--items", str(bench["items"])]
    return runner.invoke(app, [*args, "--max-eur", "1000", *extra])  # live mode: A20


def runs(bench: dict[str, Any]) -> int:
    with bench["sessions"]() as session:
        return session.scalar(select(func.count()).select_from(Run)) or 0


def nothing_written(bench: dict[str, Any]) -> None:
    assert not bench["out"].exists() or not list(bench["out"].glob("*.json"))
    assert bench["agents"].built == []


def test_each_extraction_candidate_gets_a_harness_run_scored_by_e1(bench: dict[str, Any]) -> None:
    result = e6(bench)
    assert result.exit_code == 0, result.output
    (path,) = bench["out"].glob("*-e6.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    found = {c["model"]: c for c in report["cases"]}
    assert set(found) == {GOOD, BAD}
    assert found[GOOD]["accuracy"]["exact_match"] == pytest.approx(1.0)
    assert found[BAD]["accuracy"]["exact_match"] == pytest.approx(0.0)
    assert runs(bench) == 2  # one run per candidate
    for model_id in (GOOD, BAD):
        # two items (not OTHER's), two model calls each: read the page, save the draft
        assert len(bench["agents"].models[model_id].seen) == 2 * len(KEYS), model_id
        assert found[model_id]["status"] == "ran"
        assert float(found[model_id]["cost_eur"]) > 0
    assert OTHER not in json.dumps(report)


def test_extraction_candidates_need_items(bench: dict[str, Any]) -> None:
    result = e6(bench, items=False)
    assert result.exit_code == 2, result.output
    assert "--items" in result.output
    nothing_written(bench)
    assert runs(bench) == 0


def test_a_key_without_an_item_is_refused(bench: dict[str, Any]) -> None:
    bench["items"].write_text(yaml.safe_dump([item(KEYS[0])]), encoding="utf-8")
    result = e6(bench)
    assert result.exit_code == 2, result.output
    assert KEYS[1] in result.output
    nothing_written(bench)
    assert runs(bench) == 0


def test_a_database_that_holds_runs_is_refused_unless_allowed(bench: dict[str, Any]) -> None:
    with bench["sessions"]() as session, session.begin():
        session.add(Run(state="done", mode="full"))
    refused = e6(bench)
    assert refused.exit_code == 2, refused.output
    assert "--allow-existing-runs" in refused.output
    nothing_written(bench)
    allowed = e6(bench, "--allow-existing-runs")
    assert allowed.exit_code == 0, allowed.output
    assert runs(bench) == 3


def test_inference_only_needs_no_items_and_no_empty_database(bench: dict[str, Any]) -> None:
    """Guard of the scope: an `infer_lbs`-only file creates no run, so neither applies."""
    with bench["sessions"]() as session, session.begin():
        session.add(Run(state="done", mode="full"))
    text = candidates_yaml(roles={"infer_lbs": [INFER_A, "meta:m-infer"]}, keys=KEYS)
    bench["candidates"] = write_candidates(bench["tmp"] / "i.yaml", text)
    result = e6(bench, items=False)
    assert result.exit_code == 0, result.output
    assert runs(bench) == 1


def test_a_setup_error_exits_1_without_a_report(
    bench: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(provider: str, model: str, timeout: float) -> Any:
        raise ModelAuthError("401: key refused")

    monkeypatch.setattr("mkc.models.providers.make_factory", lambda settings: refuse)
    result = e6(bench)
    assert result.exit_code == 1, result.output
    assert "ModelAuthError" in result.output or "key refused" in result.output
    assert not bench["out"].exists() or not list(bench["out"].glob("*"))


def test_a_run_stopped_by_a_limit_marks_the_candidate_run_stopped(
    bench: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ruling A17 (review round 1 of PR #522, finding 1): with `MKC_RUN_MAX_STEPS=2` each
    candidate's run stops after its first item; the second item is never reached. Its row
    must not read as a score: `run_stopped`, no accuracy, in `not_run`, the stop reason in
    the note, exit 1."""
    monkeypatch.setenv("MKC_RUN_MAX_STEPS", "2")
    result = e6(bench)
    assert result.exit_code == 1, result.output
    (path,) = bench["out"].glob("*-e6.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    found = {c["model"]: c for c in report["cases"]}
    for model_id in (GOOD, BAD):
        assert found[model_id]["status"] == "run_stopped", model_id
        assert found[model_id]["accuracy"] is None, model_id
    assert set(report["not_run"]) == {found[GOOD]["key"], found[BAD]["key"]}
    assert any(found[GOOD]["key"] in n and "run_step_limit" in n for n in report["notes"])


def test_a_paid_mode_needs_max_eur(bench: dict[str, Any]) -> None:
    """Ruling A20: with `MKC_MODEL_MODE` other than `replay`, `--max-eur` is required."""
    args = ["eval", "e6", "--candidates", str(bench["candidates"]), "--out", str(bench["out"]),
            "--items", str(bench["items"])]  # fmt: skip
    result = runner.invoke(app, args)
    assert result.exit_code == 2, result.output
    assert "--max-eur" in result.output
    nothing_written(bench)
    assert runs(bench) == 0
