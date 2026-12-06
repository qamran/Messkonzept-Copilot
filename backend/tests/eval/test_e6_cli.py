"""MKC-34 (E6): `mkc eval e6`, end to end on the test database, fakes and replay only.

Pinned options: `--candidates FILE` (default `mkc.eval.e6.CANDIDATES_FILE`), `--out DIR`
(default `REPORTS_DIR`) and `--max-eur EUR`. The gold is the verified concept gold of the
candidate file's keys (dev side of `MKC_GOLD_SPLIT_FILE`). The model client follows
`MKC_MODEL_MODE`; the provider models come from `mkc.models.providers.make_factory`, which
these tests swap for a fleet of fakes (looked up when the client is built, as
`ModelClient.from_settings` does). Only `infer_lbs` candidates here: the extraction arm's
harness runs are the development agent's to test through the CLI.
"""

import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner, Result

from mkc.cli import app
from mkc.db.models import GoldItem
from mkc.models.config import DEFAULT_MODELS_FILE, load_models_config
from tests.eval.bench import key
from tests.eval.e6_fixtures import (
    INFER_A,
    INFER_B,
    KEYS,
    Fleet,
    candidates_yaml,
    gold,
    per_call_eur,
    write_candidates,
)

runner = CliRunner()
SPLIT = "pinned_dev: []\ndev:\n" + "".join(f"- {k}\n" for k in KEYS) + f"test:\n- {key('8')}\n"
INFER_ONLY = {"infer_lbs": [INFER_A, INFER_B]}


@pytest.fixture
def bench(
    sessions: sessionmaker[Session], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, Any]:
    split = tmp_path / "gold_split.yaml"
    split.write_text(SPLIT, encoding="utf-8")
    models = tmp_path / "models.yaml"
    shutil.copyfile(DEFAULT_MODELS_FILE, models)
    monkeypatch.setenv("MKC_GOLD_SPLIT_FILE", str(split))
    monkeypatch.setenv("MKC_MODELS_FILE", str(models))
    monkeypatch.setenv("MKC_MODEL_MODE", "record")
    monkeypatch.setenv("MKC_MODEL_REPLAY_DIR", str(tmp_path / "replay"))
    payloads = {**gold(), key("8"): gold()[key("5.1")]}
    with sessions() as session, session.begin():
        for k, payload in payloads.items():
            session.add(
                GoldItem(
                    kind="concept", key=k, split="test" if k == key("8") else "dev",
                    payload=payload, drafted_by="meta:muse-wonder-1.0", blind=False,
                    verified_by="user_test_admin", draft_prompt="gold_draft.v2",
                )
            )  # fmt: skip
    fleet = Fleet()
    monkeypatch.setattr("mkc.models.providers.make_factory", lambda settings: fleet.factory)
    candidates = write_candidates(tmp_path / "c.yaml", candidates_yaml(roles=INFER_ONLY))
    return {"fleet": fleet, "out": tmp_path / "reports", "candidates": candidates,
            "models": models, "tmp": tmp_path, "monkeypatch": monkeypatch}  # fmt: skip


def e6(bench: dict[str, Any], *extra: str, candidates: Path | None = None) -> Result:
    # MKC_MODEL_MODE is `record` here, so `--max-eur` is needed (ruling A20); a test's own
    # `--max-eur` comes later and wins.
    args = ["eval", "e6", "--candidates", str(candidates or bench["candidates"]),
            "--out", str(bench["out"]), "--max-eur", "1000", *extra]  # fmt: skip
    return runner.invoke(app, args)


def written(out: Path) -> tuple[dict[str, Any], str]:
    (path,) = out.glob("*-e6.json")
    assert re.fullmatch(r"\d{14}-e6\.json", path.name), path.name
    md = path.with_suffix(".md")
    assert md.is_file()
    return json.loads(path.read_text(encoding="utf-8")), md.read_text(encoding="utf-8")


def nothing_written(bench: dict[str, Any], result: Result) -> None:
    assert "No such command" not in result.output, "the command must exist"
    assert not bench["out"].exists() or not list(bench["out"].glob("*.json"))
    assert bench["fleet"].built == []


def test_e6_writes_a_versioned_report_per_model_and_role(bench: dict[str, Any]) -> None:
    result = e6(bench)
    assert result.exit_code == 0, result.output
    report, md = written(bench["out"])
    assert report["suite"] == "e6" and report["split"] == "dev"
    assert {(c["role"], c["model"]) for c in report["cases"]} == {
        ("infer_lbs", INFER_A),
        ("infer_lbs", INFER_B),
    }
    for model_id in (INFER_A, INFER_B):
        assert model_id in md
    assert "MKC-365" in md
    assert key("8") not in json.dumps(report)
    assert str(next(bench["out"].glob("*-e6.json"))) in result.output


def test_e6_leaves_the_models_file_as_it_was(bench: dict[str, Any]) -> None:
    def digest(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    before = (digest(DEFAULT_MODELS_FILE), digest(bench["models"]))
    result = e6(bench)
    assert result.exit_code == 0, result.output
    assert (digest(DEFAULT_MODELS_FILE), digest(bench["models"])) == before


def test_e6_replays_the_recorded_replies_without_a_provider(bench: dict[str, Any]) -> None:
    first = e6(bench)
    assert first.exit_code == 0, first.output
    recorded, _ = written(bench["out"])
    replay = Fleet(live=False)
    bench["monkeypatch"].setenv("MKC_MODEL_MODE", "replay")
    bench["monkeypatch"].setattr("mkc.models.providers.make_factory", lambda s: replay.factory)
    again = runner.invoke(app, ["eval", "e6", "--candidates", str(bench["candidates"]),
                                "--out", str(bench["tmp"] / "again")])  # fmt: skip
    assert again.exit_code == 0, again.output
    replayed, _ = written(bench["tmp"] / "again")
    assert replay.built == []
    before = {(c["role"], c["model"]): c["accuracy"] for c in recorded["cases"]}
    assert {(c["role"], c["model"]): c["accuracy"] for c in replayed["cases"]} == before


def test_e6_stops_before_the_cap_and_says_so(bench: dict[str, Any]) -> None:
    rate = load_models_config().eur_per_usd
    cap = round(1.5 * per_call_eur(INFER_A, rate), 6)
    result = e6(bench, "--max-eur", str(cap))
    report, md = written(bench["out"])
    fleet = bench["fleet"]
    spent = sum(fleet.calls(m) * per_call_eur(m, rate) for m in (INFER_A, INFER_B))
    assert spent <= cap + 1e-12, (spent, cap, result.output)
    assert float(report["spend_eur"]) <= cap + 1e-12
    assert report["max_eur"] == cap
    assert report["not_run"]
    assert str(cap) in md


@pytest.mark.parametrize("cap", ["0", "-0.5"])
def test_e6_refuses_a_cap_of_zero_or_less(bench: dict[str, Any], cap: str) -> None:
    result = e6(bench, "--max-eur", cap)
    assert result.exit_code == 2, result.output
    nothing_written(bench, result)


def test_e6_refuses_a_key_outside_the_dev_split(bench: dict[str, Any]) -> None:
    text = candidates_yaml(roles=INFER_ONLY, keys=[*KEYS, key("8")])
    result = e6(bench, candidates=write_candidates(bench["tmp"] / "t.yaml", text))
    assert result.exit_code != 0, result.output
    nothing_written(bench, result)


def test_e6_refuses_an_unpriced_candidate_before_any_call(bench: dict[str, Any]) -> None:
    text = candidates_yaml(roles=INFER_ONLY, unpriced=[INFER_B])
    result = e6(bench, candidates=write_candidates(bench["tmp"] / "u.yaml", text))
    assert result.exit_code != 0, result.output
    assert "m-infer" in result.output
    nothing_written(bench, result)
