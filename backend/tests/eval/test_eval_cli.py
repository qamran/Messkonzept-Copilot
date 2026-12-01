"""MKC-31 (features 44 to 46): `mkc eval run --suite e1|e2 --split test`, end to end on a
synthetic run in the test database.

Coordinator rulings (wave 8): (1) no new live call: E1 scores the stored drafts of a run
(`--run ID`) against the verified gold; models, prompt versions and spend come from that
run's rows (`run_log`, `turn`), never from today's `models.yaml`; E2 runs through
`mkc.cli.make_client` (a scripted fake here). (2) A failed item is a miss. The dev/test split
comes from the split file (`MKC_GOLD_SPLIT_FILE`): no dev key in a test report.

The seeded run mirrors the real rows: an item's `concept_key` is the number hint (`5.1`)
and its task names `operator_id`; the gold key is `stromnetz-berlin:5.1`.
"""

import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner, Result

from mkc.cli import app
from mkc.db.models import Draft, GoldItem, Item, Run, RunLog, Turn
from mkc.extraction.operations import DocumentOps
from tests.eval.bench import (
    BERLIN,
    CASCADE_A,
    CASCADE_B,
    G_ON_Z2,
    GENERATION,
    as_extracted,
    concept,
    key,
    stated,
)
from tests.extraction.conftest import MemoryStore
from tests.extraction.diagrams import user_text
from tests.extraction.synthetic import lbs_table_pdf
from tests.extraction.validation import rationale_reply
from tests.harness.test_loop import client_for
from tests.models.fakes import FakeChatModel, ai

runner = CliRunner()
EXTRACTOR = "openrouter:vendor/extractor-x"  # not in models.yaml: read from the run's rows
VERIFIER = "user_test_admin"
SPLIT = """\
pinned_dev: []
dev:
- stromnetz-berlin:5
test:
- stromnetz-berlin:4.4
- stromnetz-berlin:5.1
- stromnetz-berlin:7.1
- stromnetz-berlin:8
"""
TEST_KEYS = {key("4.4"), key("5.1"), key("7.1")}  # 8 is in the test split but unverified
COSTS = {"4.4": "0.010000", "5.1": "0.020000", "7.1": "0.040000", "5": "0.080000"}
TEST_SPEND = Decimal("0.070000")  # the test keys' turns, the failed item's included


def gold_payloads() -> dict[str, dict[str, Any]]:
    return {
        "4.4": concept("4.4", lbs=[stated(CASCADE_A), stated(CASCADE_B)]),
        "5.1": concept("5.1"),
        "7.1": concept("7.1"),
        "5": concept("5"),
        "8": concept("8"),
    }


def read_diagram_turn(number: int, cost: str) -> dict[str, Any]:
    result = {
        "ok": True,
        "error": None,
        "data": {"valid": True, "findings": [], "prompt_version": "read_diagram.v1"},
    }
    return {
        "number": number,
        "assistant": {
            "role": "assistant",
            "content": "",
            "images": [],
            "tool_call_id": None,
            "tool_calls": [
                {
                    "id": "c1",
                    "name": "read_diagram",
                    "args": {"image_ref": "blob:sha256:" + "0" * 64},
                }
            ],
        },
        "tool_results": [{"name": "read_diagram", "result": result, "tool_call_id": "c1"}],
        "cost_eur": Decimal(cost),
    }


def seed(sessions: sessionmaker[Session], digest: str) -> int:
    """Gold for 4.4, 5.1, 7.1 (test, verified), 5 (dev, verified), 8 (test, unverified);
    a done run: 4.4 drafted exactly, 5.1 failed at the step limit, 7.1 drafted without its
    inverter, 5 (dev) drafted. Returns the run id."""
    payloads = gold_payloads()
    with sessions() as session, session.begin():
        for number, payload in payloads.items():
            session.add(
                GoldItem(
                    kind="concept",
                    key=key(number),
                    split="dev" if number == "5" else "test",
                    payload=payload,
                    drafted_by="meta:muse-wonder-1.0",
                    blind=False,
                    verified_by=None if number == "8" else VERIFIER,
                    draft_prompt="gold_draft.v2",
                )
            )
        run = Run(state="done")
        session.add(run)
        session.flush()
        drafted = {
            "4.4": as_extracted(payloads["4.4"]),
            "7.1": as_extracted(concept("7.1", components=[dict(G_ON_Z2)])),
            "5": as_extracted(payloads["5"]),
        }
        for number in ("4.4", "5.1", "7.1", "5"):
            item = Item(
                run_id=run.id,
                concept_key=number,
                document_hash=digest,
                task={
                    "operator_id": BERLIN,
                    "number_hint": number,
                    "edition": 1,
                    "page": 20,
                    "bbox": [56.6, 123.6, 425.1, 640.9],
                },
                state="failed" if number == "5.1" else "committed",
                failure_reason="step_limit" if number == "5.1" else None,
            )
            session.add(item)
            session.flush()
            session.add(Turn(item_id=item.id, **read_diagram_turn(1, COSTS[number])))
            session.add(
                RunLog(
                    run_id=run.id,
                    item_id=item.id,
                    step=1,
                    kind="model",
                    name=EXTRACTOR,
                    ok=True,
                    mode="live",
                    cost_eur=Decimal(COSTS[number]),
                    detail={"role": "extract_vision", "method": "chat_with_tools"},
                )
            )
            if number in drafted:
                session.add(
                    Draft(
                        document_hash=digest,
                        concept_key=number,
                        item_id=item.id,
                        body=drafted[number],
                    )
                )
        return run.id


@pytest.fixture
def bench(
    sessions: sessionmaker[Session], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, Any]:
    split = tmp_path / "gold_split.yaml"
    split.write_text(SPLIT, encoding="utf-8")
    monkeypatch.setenv("MKC_GOLD_SPLIT_FILE", str(split))
    store = MemoryStore()
    pdf = lbs_table_pdf()
    store.put(pdf)
    digest = hashlib.sha256(pdf).hexdigest()
    monkeypatch.setattr("mkc.cli.make_documents", lambda settings, s: DocumentOps(s, store))
    return {"run": seed(sessions, digest), "out": tmp_path / "reports"}


def run_e1(bench: dict[str, Any], *extra: str) -> Result:
    return runner.invoke(
        app,
        [
            "eval",
            "run",
            "--suite",
            "e1",
            "--split",
            "test",
            "--run",
            str(bench["run"]),
            "--out",
            str(bench["out"]),
            *extra,
        ],
    )


def written(out: Path, suite: str) -> dict[str, Any]:
    reports = sorted(out.glob(f"*-{suite}.json"))
    assert len(reports) == 1, list(out.iterdir()) if out.exists() else "no folder"
    assert re.fullmatch(rf"\d{{12}}-{suite}\.json", reports[0].name)
    assert reports[0].with_suffix(".md").is_file()
    return json.loads(reports[0].read_text(encoding="utf-8"))


def test_e1_writes_a_versioned_report(bench: dict[str, Any]) -> None:
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e1")
    assert report["suite"] == "e1"
    assert report["split"] == "test"


def test_e1_report_names_models_prompts_spend_and_set_sizes(bench: dict[str, Any]) -> None:
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e1")
    assert EXTRACTOR in report["models"]
    assert "read_diagram.v1" in report["prompt_versions"]
    assert Decimal(str(report["spend_eur"])) == TEST_SPEND
    assert report["set_sizes"] == {"gold": 3, "drafted": 2, "edited": 0}


def test_e1_counts_a_failed_extraction_as_a_miss(bench: dict[str, Any]) -> None:
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e1")
    cases = {c["key"]: c for c in report["cases"]}
    assert (cases[key("5.1")]["drafted"], cases[key("5.1")]["passed"]) == (False, False)
    assert (cases[key("4.4")]["drafted"], cases[key("4.4")]["passed"]) == (True, True)
    assert (cases[key("7.1")]["drafted"], cases[key("7.1")]["passed"]) == (True, False)
    assert report["metrics"]["exact_match"] == pytest.approx(1 / 3)
    components = report["metrics"]["fields"]["components"]
    assert components["recall"] == pytest.approx(0.5)
    assert components["precision"] == pytest.approx(1.0)


def test_e1_test_report_holds_no_dev_key(bench: dict[str, Any]) -> None:
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e1")
    assert {c["key"] for c in report["cases"]} == TEST_KEYS
    assert f'"{key("5")}"' not in json.dumps(report)


def test_e1_reports_the_naive_baseline(bench: dict[str, Any]) -> None:
    """The baseline reads the run's PDF (by the items' document hash) through
    `mkc.cli.make_documents`; on the synthetic LBS table it pairs 4.4 and 7.1, not 5.1."""
    result = run_e1(bench)
    assert result.exit_code == 0, result.output
    lbs = written(bench["out"], "e1")["baseline"]["fields"]["lbs"]
    assert lbs["recall"] == pytest.approx(0.75)
    assert lbs["precision"] == pytest.approx(1.0)


def test_e1_refuses_an_unknown_run(bench: dict[str, Any], tmp_path: Path) -> None:
    good = run_e1(bench)
    assert good.exit_code == 0, good.output  # anchor: the command exists
    result = runner.invoke(
        app,
        [
            "eval",
            "run",
            "--suite",
            "e1",
            "--split",
            "test",
            "--run",
            "999",
            "--out",
            str(tmp_path / "other"),
        ],
    )
    assert result.exit_code != 0, result.output
    assert "999" in result.output
    assert not list((tmp_path / "other").glob("*.json"))


@pytest.fixture
def model(monkeypatch: pytest.MonkeyPatch) -> FakeChatModel:
    fake = FakeChatModel(responses=[ai(rationale_reply()) for _ in range(6)])
    monkeypatch.setattr("mkc.cli.make_client", lambda settings, tracers: client_for(fake))
    return fake


def test_e2_runs_on_the_test_split_with_codes_masked(
    bench: dict[str, Any], model: FakeChatModel
) -> None:
    result = runner.invoke(
        app, ["eval", "run", "--suite", "e2", "--split", "test", "--out", str(bench["out"])]
    )
    assert result.exit_code == 0, result.output
    report = written(bench["out"], "e2")
    assert report["suite"] == "e2"
    assert {c["key"] for c in report["cases"]} == TEST_KEYS
    assert report["set_sizes"]["gold"] == 3
    assert "infer_lbs.v1" in report["prompt_versions"]
    assert any("a/cheap" in m for m in report["models"])
    assert {"top1", "top2"} <= set(report["metrics"])
    assert Decimal(str(report["spend_eur"])) == Decimal("0.0003") * len(model.seen)
    for messages in model.seen:
        # the <draft> block only: <structures> lists the candidates code computed (133 fits)
        drafts = "".join(re.findall(r"<draft>(.*?)</draft>", user_text(messages), re.S))
        assert drafts
        sent = re.sub(r"\s", "", drafts)
        for code in (GENERATION, CASCADE_A, CASCADE_B):
            assert code not in sent
